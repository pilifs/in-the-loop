"""Reconstruct guarded requests in the December reference cohort from public factory records."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
import re

import queue_state
import rounds
from proof_line import digest as event_key
from viewer_snapshot import watcher_history
from viewer_snapshot.snapshot_inventory import Audit
from . import ROOT, digest, encode, phases
from .capture import LocalTree
from .session_capture import JournalTree, _identity

# Reviewed together. bind installs the settings, start_phase refuses drift,
# single_run supplies the setup client, and the two planners preserve effort.
SOURCES = tuple(f"llm-dlc/tools/{p}.py" for p in
                ("proof_line", "round_handoff", "rounds", "brief_queue", "agent_client", "single_run", "run_record"))
GUARDS = {
    "629a31e860f048a699103df444afa8f44091b956a3685d33d36a1796282c8d3a",
    "2ac4e70cbec8b79619c3ad704b3fb04fc030b413f4ed5afddc2c60497a506bab",
    "a9028f6c7cf8a5b5c74cce3f973650b54018da47ad2e0c2b3d4dba14d5141b8a",
    "cc43611eddd328690c49e36421d5790fc35ffcb2cb28beee8c2de837e284e88e",
}


@lru_cache(maxsize=256)
def _guard(commit):
    sources = LocalTree(ROOT, commit).read_many(SOURCES)
    pin = digest(encode({p: digest(sources[p]) for p in SOURCES}))
    if pin not in GUARDS:
        raise ValueError(f"unreviewed round launch rules at {commit}")
    return pin


def _launch_guard(commit, recorded):
    """A recorded binding always reads the same reviewed files on the reference ancestry."""
    source = recorded and recorded.get(commit)
    if not source:
        return _guard(commit)
    pin = _guard(source["ancestor"])
    if pin != source["guardSha256"]:
        raise ValueError(f"recorded launch sources differ for {commit}")
    return pin


def _journal(revision):
    audit = Audit()
    events, problems = watcher_history._journal(JournalTree(ROOT, revision), audit)
    if problems:
        raise ValueError("incomplete queue journal")
    sources = (s for s in audit.inputs.values() if s["format"] in ("frozen-event", "journal-event"))
    adds, bindings, changed, ordinary = {}, {}, set(), set()
    for seq, (event, source) in enumerate(zip(events, sources, strict=True), 1):
        action, name = event["action"], event.get("name")
        if action == "add":
            if name in adds:
                changed.add(name)
            adds[name] = seq, event, source["sha256"]
        elif action == "set":
            changed.add(name)
        elif action == "start":
            ordinary.add(_identity(event["session"]))
        elif action == "transition":
            for op in event["operations"]:
                if op["event"] == "bind-run":
                    run = op["args"]["record"]
                    bindings[run] = None if run in bindings else (seq, event, source["sha256"])
    return adds, bindings, changed, ordinary


def _acknowledged(journal, row, member):
    """Replay the three operations. A recovered binding alone cannot serve as the acknowledgement."""
    adds, bindings, changed, _ = journal
    stage, run, entry = row["stage"], row["run"], member["entry"]
    name = entry if stage == "generate" else entry + "-brief"
    seq, event, pin = bindings[run]
    earlier, add, add_pin = adds[name]
    settings = member["admitted"]["settings"][stage]
    keys = {"generate": ("generate",), "setup": ("setup", "setupEffort"), "domain": ("client", "model", "effort")}
    ops = event["operations"]
    if (name in changed or entry in changed or earlier >= seq or event["name"] != name or add["project"] != row["case"]
            or stage != "generate" and add["generatedBy"] != entry
            or any(add["settings"][k] != settings[k] for k in keys[stage])
            or [o["event"] for o in ops] != ["bind-run", "phase-start", "step-finished"]
            or any(o["actor"] != "queue" for o in ops) or ops[1]["reason"] != "controller returned a run"
            or [o["args"] for o in ops] != [dict(phase=stage, record=run), dict(phase=stage), dict(step=stage+"-start")]):
        raise ValueError(f"missing matching controller acknowledgement for {run}")
    state = deepcopy(ops[0]["input"])
    if (state["generation"] != row["generation"] or state["name"] != name
            or any(state[k] != event["before"][k] for k in ("state", "done", "runs"))):
        raise ValueError(f"queue input differs at {seq}")
    with queue_state.collecting() as replayed:
        for op in ops:
            queue_state.transition(state, op["event"], op["actor"], op["reason"], **op["args"])
    if (replayed != [dict(op, name=name) for op in ops]
            or any(state[k] != event["after"][k] for k in ("state", "done", "runs", "generation"))):
        raise ValueError(f"queue transition differs at {seq}")
    return dict(sequence=seq, bindSha256=pin, addSha256=add_pin)


def _records(tree):
    paths = [p for p in tree.list_paths(rounds.FOLDER) if re.fullmatch(
        r"llm-dlc/loops/rounds/[^/]+/[^/]+/(?:(?:results|members)/[^/]+|declaration)\.json", p)]
    blobs = tree.read_many(paths)
    for path in paths:
        if "/results/" not in path:
            continue
        base = path.split("/results/")[0]
        result = json.loads(blobs[path])
        plan = json.loads(blobs[base + "/declaration.json"])
        declared = rounds.memberships(plan)
        outcomes = {m["slot"]: m["outcome"] for m in result["members"]}
        if (result["schema"] != rounds.RESULTS or plan["schema"] != rounds.DECLARATION
                or result["planSha256"] != plan["planSha256"]
                or rounds.digest({k: v for k, v in plan.items() if k != "planSha256"}) != plan["planSha256"]
                or len(outcomes) != len(declared) or rounds.seal_of(plan, outcomes) != result["sealSha256"]
                or result["sealSha256"] != Path(path).stem):
            raise ValueError(f"round seal differs at {path}")
        # The seal covers verdicts, evidence and reasons only. Pin the entire result including runs and prices.
        pin = digest(blobs[path])
        for spec, actual in zip(declared, result["members"], strict=True):
            if actual["operation"] != "delegate" or not (effective := actual["outcome"].get("effective")):
                continue
            source = base + "/members/" + spec["slot"] + ".json"
            raw = blobs[source]
            m = json.loads(raw)
            if (m["schema"] != rounds.MEMBERSHIP or m["pinned"] != spec["revisions"]
                    or any(m[k] != result[k] for k in ("family", "parent", "round", "planSha256"))
                    or any(m[k] != actual[k] for k in ("entry", "case"))
                    or any(not m[k] == actual[k] == spec[k] for k in
                           ("position", "slot", "assessment", "arm", "operation", "url", "attempt"))):
                raise ValueError(f"round membership differs at {source}")
            for stage, run in effective["runs"].items():
                info = dict(membership=source, membershipSha256=digest(raw), result=path, resultSha256=pin)
                yield m, effective, stage, run, info, result.get("costs", {}).get("executions", [])


def _request(m, stage):
    s = m["admitted"]["settings"][stage]
    client, model, effort = {"generate": ("generateClient", "generate", "generateEffort"),
                             "setup": ("setupClient", "setup", "setupEffort"),
                             "domain": ("client", "model", "effort")}[stage]
    return dict(client=s.get(client, "claude" if stage == "setup" else None), model=s[model], effort=s[effort])


def _charge(item, stage, entry, costs):
    charge, = (c for c in costs if c["run"] == item["run"])
    amount = Decimal(str(charge["actualUsd"])) * 1_000_000
    if (charge["basis"] != "the run's turns" or charge["phase"] != stage or charge["unknownTurns"]
            or charge["for"] != (entry if stage == "generate" else entry+"-brief")
            or charge["turns"] < 1 or amount != int(amount) or amount < 0):
        raise ValueError(f"unsettled or unrelated round charge for {item['run']}")
    return dict(reportedMicros=int(amount), turns=charge["turns"], legs=item["legs"])


def _commits(tree, paths):
    """Require a unique commit per event. Use raw commit parents, never a path-simplified history's parent."""
    log = tree._git_text("--literal-pathspecs", "log", "--format=%x00%H", "--name-only", "--no-renames",
                         tree.sha, "--", *paths)
    found = {}
    for chunk in log.split("\0"):
        lines = [line for line in chunk.splitlines() if line]
        for path in lines[1:]:
            if path in found:
                raise ValueError(f"assembly event changed at {path}")
            found[path] = lines[0]
    if found.keys() != set(paths):
        raise ValueError("missing assembly event commit")
    return found


def _base(tree, commit, row, member, info, recorded):
    case, stage = row["case"], row["stage"]
    before = LocalTree(ROOT, commit + "^")
    pair, plan, handoff = (case + "/" + name + ".json" for name in ("comparison", "plan", "handoff"))
    files = before.read_many([row["start"], pair, info["membership"]] +
                             ([row["brief"], plan, handoff] if stage != "generate" else []))
    raw = tree.read_many([row["start"], pair])
    start, comparison = json.loads(raw[row["start"]]), json.loads(files[pair])
    pinned = member["pinned"]
    admitted = member["admitted"]["line"]
    guard = _launch_guard(row["toolRevision"], recorded)
    if (row["start"] in files or LocalTree(ROOT, commit).read_many([row["start"]])[row["start"]] != raw[row["start"]]
            or files[pair] != raw[pair] or digest(files[info["membership"]]) != info["membershipSha256"]
            or _launch_guard(admitted, recorded) != guard or comparison["url"] != member["url"]
            or pinned != dict(parent=comparison["before"], fix=comparison["after"])
            or event_key([case, pinned["parent"], pinned["fix"], row["toolRevision"], start["profile"]]) != row["generation"]):
        raise ValueError(f"unmatched round launch base for {row['run']}")
    info.update(commit=commit, base=before.sha, admitted=admitted, guardSha256=_guard(before.sha), toolSha256=guard)
    if stage != "generate":
        if digest(files[row["brief"]]) != row["briefSha256"] or json.loads(files[plan])["revisions"] != pinned:
            raise ValueError(f"unmatched frozen plan or brief for {row['run']}")
        row.update(plan=plan, planRevision=before.sha, planSha256=digest(files[plan]))
    if stage == "domain":
        if (not row.get("tasks") or row["handoffSha256"] != start["handoffSha256"]
                or handoff in files and digest(files[handoff]) != row["handoffSha256"]):
            raise ValueError("missing or inconsistent round handoff")
        info["handoffAtBase"] = handoff in files
    row["contextSha256"] = digest(encode(["round-phase/v1", event_key(start), before.sha, info["membershipSha256"],
                                          info["bindSha256"], row.get("planSha256")]))


def _session(tree, shared):
    """One linear Git lineage, including the six returns from waiting for jobs. No timestamp sort."""
    events = {}
    for run, row in shared.items():
        original = tree.read_json(row["start"])
        directory = row["start"].rsplit("/", 1)[0]
        paths = [p for p in tree.list_paths(directory) if phases.EVENT.fullmatch(p)]
        for path, raw in tree.read_many(paths).items():
            e = json.loads(raw)
            if e["producer"] != run:
                continue
            action = e["action"]
            if action == "continue":
                if not re.fullmatch("jobs-[1-9][0-9]*", e["operation"]):
                    raise ValueError("unsupported shared continuation")
                leg = 1 + int(e["operation"][5:])
                if any(original[k] != e[k] for k in ("case", "generation", "toolRevision", "stage", "profile")):
                    raise ValueError("changed shared phase context")
            elif action in ("start", "finish"):
                leg = 1 if action == "start" else None
            else:
                continue
            events[path] = (run, leg)
    commits = _commits(tree, events)
    previous, session, seen, closed = None, [], Counter(), set()
    for path, commit in reversed(list(commits.items())):
        run, leg = events[path]
        if previous and (previous == commit or tree._git_text("merge-base", previous, commit).strip() != previous):
            raise ValueError("unordered shared session commits")
        previous = commit
        if leg is None:
            closed.add(run)
            continue
        seen[run] += 1
        if run in closed or seen[run] != leg:
            raise ValueError("missing or repeated shared leg")
        session.append(dict(run=run, leg=leg, commit=commit, path=path))
    if (closed != shared.keys() or any(seen[k] != row["round"]["legs"] for k, row in shared.items())
            or [s["run"] for s in session if s["leg"] == 1] != sorted(shared, key=lambda k: shared[k]["round"]["sequence"])):
        raise ValueError("shared session differs from queue order or reported leg counts")
    return session


def _submissions(tree, history, jobs, shared, session):
    """Bound the latest possible submitting leg by the first later start with a committed spec or attempt."""
    paths, facts = {}, {j["id"]: j for j in history["jobs"]}
    selected = [j for j in jobs if (j["scope"] or {}).get("producer") in shared]
    for job in selected:
        key = job["id"]
        sources = facts[key]["sources"]
        request, = (s["path"] for s in sources if s["path"].endswith("/" + key + ".json"))
        result, = (s["path"] for s in sources if s["path"].endswith("/result.json"))
        attempt = f"verification/assembly/attempts/{key}/{job['attempt']}"
        paths[key] = [request, result, attempt + "/manifest.json", attempt + "/spec.json"]
    all_paths = [path for group in paths.values() for path in group]
    first = {}
    for position, leg in enumerate(session, 1):
        base = LocalTree(ROOT, leg["commit"] + "^")
        files = base.read_many(all_paths)
        for job in selected:
            key = job["id"]
            request, result, manifest, spec = paths[key]
            if (result in files) != (manifest in files) or (manifest in files) != (spec in files):
                raise ValueError(f"partial shared attempt for {key}")
            for path in paths[key]:
                if path not in files:
                    if path in first:
                        raise ValueError(f"shared evidence disappeared at {path}")
                    continue
                raw = files[path]
                if path in (request, spec):
                    actual = digest(json.dumps(json.loads(raw), sort_keys=True).encode())
                    expected = job["specSha256"]
                else:
                    actual = digest(raw)
                    expected = job["receiptSha256" if path == result else "manifestSha256"]
                if actual != expected:
                    raise ValueError(f"changed shared evidence at {path}")
                first.setdefault(path, position)
    for job in selected:
        request, result, manifest, spec = paths[job["id"]]
        position = min(first[request], first[manifest])
        prior = session[position - 2]
        if position < 2 or prior["run"] != job["scope"]["producer"]:
            raise ValueError(f"cannot bound the original submission for {job['id']}")
        by_spec = first[request] == position
        job["boundary"] = dict(leg=prior["leg"], position=position, commit=session[position - 1]["commit"],
                               proof="request" if by_spec else "attempt", locator=request if by_spec else spec,
                               receiptPosition=first[result])


def _publications(tree, questions, shared, session):
    """A matched worker request does not settle a subsequent choice of which observation to cite."""
    last = {leg["run"]: leg for leg in session}
    ends = _commits(tree, [r["finish"] for r in shared.values()])
    for run, row in shared.items():
        case = row["case"]
        path = case + "/review.json"
        first = LocalTree(ROOT, last[run]["commit"] + "^")
        finish = LocalTree(ROOT, ends[row["finish"]])
        earlier = first.read_many([path]).get(path)
        previous = {v["id"]: v for v in json.loads(earlier)["qualifiedQuestions"]} if earlier else {}
        raw = finish.read_many([path])[path]
        decided = {v["id"]: v for v in json.loads(raw)["qualifiedQuestions"]}
        final = tree.read_json(path)["qualifiedQuestions"]
        if final != list(decided.values()):
            raise ValueError("published questions differ from the phase finish")
        for q in questions:
            if q["case"] != case:
                continue
            selected = decided[q["id"]]
            old = previous.get(q["id"])
            job, = (w["job"] for w in q["workers"] if w["role"] == "measurement")
            if (old == selected or selected["verdict"] != q["verdict"]
                    or selected["sides"]["parent"]["receipt"] != f"runs/{job}/observations.json"):
                raise ValueError("unbound last-leg publication")
            old_receipt = ((old or {}).get("sides", {}).get("parent") or {}).get("receipt", "")
            match = re.fullmatch(r"runs/([^/]+)/observations\.json", old_receipt or "")
            q["publication"] = dict(run=run, finish=finish.sha, finishSha256=digest(raw), before=first.sha,
                                    beforeSha256=digest(earlier) if earlier else None,
                                    previousJob=match[1] if match else None, job=job)


def _prior(proof, history, inferred, recorded):
    """Only setup inputs already collected at this measurement's admission and still present at launch."""
    jobs = {j["id"]: j for j in proof["jobs"]}
    facts = {j["id"]: j for j in history["jobs"]}
    checked = set()
    for q in proof["questions"]:
        measured, = (w["job"] for w in q["workers"] if w["role"] == "measurement")
        scope = jobs[measured]["scope"] or {}
        row = inferred.get(scope.get("producer"))
        if not row or row["stage"] != "domain" or any(row[k] != scope[k] for k in ("case", "generation")):
            continue
        info = row["round"]
        for w in q["workers"]:
            key = w["job"]
            if not w["role"].startswith("setup · ") or jobs[key]["scope"] or facts[key].get("run"):
                continue
            sha = w["receiptSha256"]
            if dict(job=key, sha256=sha) not in row["tasks"]:
                raise ValueError("earlier pass absent from the domain handoff")
            path, = (s["path"] for s in facts[key]["sources"] if s["path"].endswith("/result.json") and s["sha256"] == sha)
            for commit in (info["admitted"], info["base"]):
                if (commit, path, sha) not in checked:
                    source = recorded and recorded.get(commit)
                    if source and sha not in source["prior"]:
                        raise ValueError(f"no recorded prior setup pass for {key} at {commit}")
                    raw = LocalTree(ROOT, source["ancestor"] if source else commit).read_many([path]).get(path)
                    if not raw or digest(raw) != sha or json.loads(raw)["status"] != "passed":
                        raise ValueError(f"no matching prior setup pass for {key} at {commit}")
                    checked.add((commit, path, sha))
            w["prior"] = dict(revision=info["admitted"], path=path)


def extend(tree, history, proof, *, recorded=None):
    from . import fork_capture, impact, proof_fork

    if tree.sha != impact.REVISION or digest(encode(proof)) != proof_fork.REFERENCE:
        raise ValueError("round reconstruction needs the reviewed December cohort")
    journal = _journal(tree.sha)
    rows = {r["run"]: r for r in proof["launches"]}
    records = list(_records(tree))
    sessions = Counter(_identity(item["session"]) for _, _, _, item, _, _ in records)
    inferred, controls, seen = {}, set(), set()
    for m, effective, stage, item, info, costs in records:
        run = item["run"]
        if run not in rows:
            continue
        row = rows[run]
        request = _request(m, stage)
        selected = phases.invoke(request, stage)
        if (run in seen or row["stage"] != stage or m["case"] != row["case"]
                or any(row[k] != effective[k] for k in ("generation", "toolRevision"))
                or any(selected[k] != item[k] for k in ("client", "model"))):
            raise ValueError(f"unrelated or repeated round run {run}")
        seen.add(run)
        if row.get("effortReceipt"):
            if selected != row["invocation"]:
                raise ValueError(f"reconstruction disagrees with recorded intake choice for {run}")
            controls.add(run)
            continue
        if row.get("gap") != "no recorded invocation" or not journal[1].get(run):
            continue
        session = _identity(item["session"])
        shared = sessions[session] > 1
        if (session in journal[3] or shared and stage != "domain" or not shared and item["legs"] != 1
                or effective["viewSha256"] != m["requested"]["viewSha256"] or selected != request):
            raise ValueError(f"unsupported session, view or planner for {run}")
        info.update(_acknowledged(journal, row, m), session=session, shared=shared)
        info.update(_charge(item, stage, m["entry"], costs))
        row.update(round=info, requested=request, invocation=selected, choices=fork_capture.choices(request, stage))
        del row["gap"]
        inferred[run] = row
    if controls != {k for k, r in rows.items() if r.get("effortReceipt")}:
        raise ValueError("incomplete intake controls for reconstructed choices")
    commits = _commits(tree, [r["start"] for r in inferred.values()])
    for m, _, _, item, _, _ in records:
        if row := inferred.get(item["run"]):
            _base(tree, commits[row["start"]], row, m, row["round"], recorded)
    shared = {k: r for k, r in inferred.items() if r["round"]["shared"]}
    session, = {row["round"]["session"] for row in shared.values()}
    if sessions[session] != len(shared):
        raise ValueError("shared context extends beyond the reconstructed launches")
    proof.update(schema=proof_fork.ROUND_SCHEMA, session=_session(tree, shared), controls=len(controls))
    _submissions(tree, history, proof["jobs"], shared, proof["session"])
    _publications(tree, proof["questions"], shared, proof["session"])
    _prior(proof, history, inferred, recorded)
    return proof
