"""Observe one reserved controller in its agent worktree. Never drive the writer."""
import json
from pathlib import Path

from factory.landing.commit_writer import key
from factory_events import Group, checked_link, fields, identity
from factory_launch import destination  # noqa: F401  Others read it through this module.
from factory.landing.writer_ledger import Ledger, fact_document
import writer_events


STAGES = ("ContinueRun", "LaunchAgentLeg", "AgentLegStarted", "AgentLegEnded")


def position(repository, run, command, kind):
    """Command events and facts use different native identity rules."""
    if kind == "ContinueRun":
        return key([repository, kind, command])
    return fact_document(repository, kind, "run/" + run, command, {})["id"]


def record(authority, run, command, history, *, ended=False):
    """Copy the three or four committed rows by primary key, outside any launch transaction."""
    repo = authority.baseline()["repository"]
    stages = STAGES if ended else STAGES[:-1]
    ids = [position(repo, run.name, command, kind) for kind in stages]
    with Ledger(authority.directory / "events.sqlite", readonly=True) as ledger:
        where = ",".join("?" for _ in ids)
        rows = [dict(row, payload=json.loads(row["payload"])) for row in ledger.db.execute(
            f"SELECT seq,id,kind,payload FROM events WHERE id IN ({where}) ORDER BY seq", ids)]
    if [row["id"] for row in rows] != ids or tuple(row["kind"] for row in rows) != stages:
        raise ValueError("missing or out-of-order launch receipts")
    group = Group(history)
    writer_events.observe_records(group, rows)
    chain = legs([dict(row, id=identity(row["source"], row["key"])) for row in group.rows], [])
    if len(chain) != 1 or not chain[0]["start"] or (ended and not chain[0]["end"]):
        raise ValueError("expected the matching controller receipts")
    if ended:
        group.flush()
        return chain[0]["end"]["event"]
    state = run.read()
    cmd = rows[0]["payload"]["payload"]
    queue = state.get("queue") or {}
    brief = fields(cmd.get("brief") or {}, "briefId revision definitionSha256 digest")
    if (state.get("launchIntent") != command or not state.get("session")
            or state.get("memberGeneration") != cmd["memberGeneration"]
            or Path(state["folder"]).resolve() != history.root
            or queue.get("phase") != cmd.get("phase") or queue.get("entry") != cmd.get("entry")
            or (queue.get("definitionSha256") and queue["definitionSha256"] != brief.get("definitionSha256"))
            or (queue.get("briefId") and queue["briefId"] != brief.get("briefId"))
            or (queue.get("briefRevision") is not None and queue["briefRevision"] != brief.get("revision"))
            or chain[0]["parent"] != cmd["parent"]):
        raise ValueError("controller selection changed")
    data = dict(repository=repo, command=command, session=state["session"], brief=brief,
                **fields(cmd, "run phase entry leg memberGeneration parent dependency"))
    source = "writer-run/" + repo
    binding = identity(source, command)
    # A later import of the admission or predecessor must not change an existing binding.
    admission = identity("intake", brief["definitionSha256"]) if brief.get("definitionSha256") else None
    previous = identity("writer/" + repo, cmd["dependency"]) if cmd.get("dependency") else None
    prior = history.lookup([ref for ref in (binding, admission, previous) if ref])
    refs = [chain[0]["start"]]
    if binding in prior:
        refs = prior[binding]["inputs"]
    else:
        if admission in prior and matches(prior[admission], data):
            refs.append(admission)
        if previous in prior:
            refs.append(previous)
    group.add(source, command, "AgentLegBound", data, *refs)
    group.flush()
    return binding


def matches(row, binding):
    brief = binding["brief"]
    data = row["data"]
    return (row["source"] == "intake" and row["kind"] == "BriefAdmitted" and row["version"] == 1
            and row["key"] == data.get("definitionSha256") == brief.get("definitionSha256")
            and data.get("name") == binding.get("entry") and data.get("brief") == brief.get("briefId")
            and data.get("revision") == brief.get("revision"))


def legs(rows, turns, *, on_gap=None):
    """Select one chain per repository and command. Session reuse never assigns a turn."""
    commands, bindings, admissions, selections = {}, {}, {}, {}

    def observe(row):
        source, kind, data, ref = row["source"], row["kind"], row["data"], row["id"]
        if kind == "AgentLegBound":
            leg = commands.get((data["repository"], row["key"]))
            if (not leg or not leg["start"] or row["inputs"][:1] != [leg["start"]]
                    or source != "writer-run/" + data["repository"] or row["key"] != data["command"]
                    or any(data.get(k) != leg[k] for k in ("run", "entry", "phase", "leg", "parent"))):
                raise ValueError("unmatched controller binding")
            if not isinstance(data.get("session"), str) or not data["session"] or leg["binding"]:
                raise ValueError("missing or duplicate controller session")
            brief = data["brief"]
            if not isinstance(brief, dict) or (brief.get("definitionSha256") and type(brief.get("revision")) is not int):
                raise ValueError("invalid controller brief")
            # Check every input before attaching anything to the started leg.
            binding = dict(binding=ref, session=data["session"], brief=brief,
                           memberGeneration=data["memberGeneration"], dependency=data.get("dependency"))
            for link in row["inputs"][1:]:
                if link in admissions and matches(admissions[link], data):
                    binding["admission"] = link
                elif binding["dependency"] and identity("writer/" + leg["repository"], binding["dependency"]) == link:
                    binding["predecessor"] = link
                else:
                    raise ValueError("unexpected input to controller binding")
            leg.update(binding)
            bindings[ref] = leg
            return
        p = data["payload"]
        repo = p["repository"]
        if kind == "ContinueRun":
            selected = p.get("payload") or {}
            if not selected.get("run") or selected.get("leg") is None:
                return  # older sparse imports
            command, run = p["command"], selected["run"]
            if (not isinstance(command, str) or type(p["generation"]) is not int
                    or p["aggregate"] != "run/" + run or source != "writer/" + repo
                    or row["key"] != position(repo, run, command, kind)):
                raise ValueError("unexpected controller command")
            commands[repo, command] = dict(repository=repo, command=command, request=ref, run=run,
                phase=selected.get("phase"), entry=selected.get("entry"), leg=selected["leg"],
                generation=p["generation"], reservation=None, parent=None, start=None, end=None,
                session=None, binding=None, admission=None, predecessor=None, turns=[])
            return
        leg = commands.get((repo, p["cause"]))
        if not leg:
            return
        expected = [leg["request"]]
        if kind != "LaunchAgentLeg":
            expected.append(leg["reservation"] if kind == "AgentLegStarted" else leg["start"])
        if (source != "writer/" + repo or p["aggregate"] != "run/" + leg["run"]
                or p["run"] != leg["run"] or p["leg"] != leg["leg"] or row["inputs"] != expected
                or row["key"] != position(repo, leg["run"], leg["command"], kind)
                or (kind != "AgentLegEnded" and p["reservation"] != leg["command"])):
            raise ValueError("unexpected controller receipt")
        if kind == "LaunchAgentLeg":
            leg.update(reservation=ref, parent=p["parent"])
        elif kind == "AgentLegStarted":
            if p["parent"] != leg["parent"]:
                raise ValueError("controller started on a different parent")
            leg.update(start=ref)
        else:
            if type(p["status"]) is not int or not isinstance(p["outcome"], str):
                raise ValueError("invalid controller outcome")
            leg.update(end=dict(event=ref, outcome=p["outcome"], status=p["status"]))

    def recording(row):
        from managed_recording import FEATURES, PROTOCOL, TOOLS
        data = row["data"]
        binding, = row["inputs"]
        leg = bindings[binding]
        gap = data.get("gap")
        features = data.get("workerFeatures", {})
        if (not isinstance(features, dict) or not features.keys() <= FEATURES.keys()
                or any(type(v) is not bool for v in features.values())):
            raise ValueError("invalid worker feature markers")
        if (binding != row["key"] or "recording" in leg or data["protocol"] != PROTOCOL
                or row["kind"] != ("ManagedRecordingGap" if gap else "ManagedRecordingSelected")
                or any(type(data[k]) is not bool for k in ("attempts", "roster", "journalWrite", "required"))
                or gap is not None and (not isinstance(gap, str) or not gap.startswith("worker-missing-")
                                        or set(gap.removeprefix("worker-missing-").split(",")) - TOOLS.keys())):
            raise ValueError("invalid managed recording declaration")
        leg["recording"] = dict(event=row["id"], **fields(data, "protocol required attempts roster journalWrite gap workerFeatures"))

    progress = []
    for row in rows:
        if row["version"] != 1:
            continue
        source, kind = row["source"], row["kind"]
        if source == "managed-recording":
            checked_link(row, recording, on_gap=on_gap)
        elif source == "feature-loop":
            progress.append(row)
        elif source == "intake" and kind == "BriefAdmitted":
            admissions[row["id"]] = row
        elif on_gap is not None and kind == "ContextSelected":
            selections[row["id"]] = row
        elif (source.startswith("writer-run/") and kind == "AgentLegBound"
              or source.startswith("writer/") and kind in STAGES):
            checked_link(row, observe, on_gap=on_gap)
    attached = []
    for turn in turns:
        ref = turn.get("legBinding")
        if not ref:
            continue
        leg = bindings.get(ref)
        if (not leg or ref not in turn["inputs"]
                or any(leg[k] != turn.get(k) for k in ("run", "session", "phase"))):
            if on_gap is not None and turn["selection"] in selections:
                on_gap(selections[turn["selection"]])
                continue
            raise ValueError("turn refers to a different controller")
        attached.append(turn)
        leg["turns"].append(fields(turn, "client selection invocation supplied result interruption submissions jobs "
                                        "planActions itlSession cycle purpose policy streamStatus progress captureFailure"))
    if progress:
        import loop_events
        loop_events.attach(progress, bindings, attached, on_gap)
    return sorted(commands.values(), key=lambda leg: (leg["repository"], leg["run"], leg["generation"]))


def describe(reports):
    from client_events import describe_interruption, describe_plans, describe_policy, describe_progress, describe_submissions
    if not reports:
        print("No recorded controller requests.")
    for leg in reports:
        print("run", json.dumps(leg["run"]), "phase", json.dumps(leg["phase"]), "leg", json.dumps(leg["leg"]),
              "generation", leg["generation"])
        print("  command", leg["command"], "request", leg["request"])
        if leg["reservation"]:
            print("  reserved", leg["reservation"], "parent", leg["parent"])
        if leg["start"]:
            print("  controller started", leg["start"])
        if leg["binding"]:
            print("  factory session", leg["session"], "binding", leg["binding"])
            if leg["brief"].get("definitionSha256"):
                print("  brief", json.dumps(leg["entry"]), "revision", leg["brief"]["revision"],
                      leg["brief"]["definitionSha256"], "admission", leg["admission"] or "unobserved")
            if leg["dependency"]:
                print("  prerequisite", leg["dependency"], leg["predecessor"] or "unobserved")
        for turn in leg["turns"]:
            print("  invocation", turn["invocation"], turn.get("client", "legacy"), "selection", turn["selection"],
                  "supplied", turn["supplied"] or "unobserved")
            if turn["result"]:
                print("    client", turn["result"]["outcome"], turn["result"]["event"])
            describe_policy(turn, "    ")
            describe_progress(turn, "    ")
            describe_interruption(turn, "    ")
            describe_plans(turn, "    ", detailed=False)
            describe_submissions(turn, "    ")
        for item in leg.get("results", []):
            usd = "cost unknown" if item["turnUsd"] is None else f'${item["turnUsd"]:.2f}'
            print("  cycle", item["cycle"], item["purpose"], "result", item["ordinal"], item["outcome"],
                  "· steps", item["steps"] if item["steps"] is not None else "unknown", "·", usd, item["event"])
        for item in leg.get("cycleDecisions", []):
            question = f' · conductor event {item["question"]}' if item["question"] else ""
            print("  cycle", item["cycle"], item["decision"], item["basis"] + question, item["event"])
        for item in leg.get("compactionPolicy", []):
            print("  cycle", item["cycle"], item["requested"], item["outcome"], item["event"])
        for item in leg.get("compactions", []):
            print("  compaction", item["invocation"], json.dumps(item.get("results", item.get("decision"))))
        if (leg.get("recording") or {}).get("gap"):
            print("  recording gap", leg["recording"]["gap"])
        if not leg["turns"]:
            print("  no linked client attempts")
        if end := leg["end"]:
            print("  controller ended", end["outcome"], "exit", end["status"], end["event"])
        else:
            print("  no recorded controller exit")
