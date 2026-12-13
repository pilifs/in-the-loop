"""Whole-brief phase admission on the watcher's queue and shared runner budget."""
from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
import subprocess

import batch_evidence
import brief_batch as batch
import dead_letter
import families
import project_pr
import proof_line
import proving
import queue_state
from queue_settings import Problem


def named(data, name):
    found = dead_letter.find(data, name, removed=True)
    if not found or not found[1].get("wholeBrief"):
        raise Problem(f"no whole-brief commission named {name}")
    return found[1]


def protected_material(data, digests):
    for entry in queue_state.everywhere(data):
        mark = entry.get("deadLetter") or {}
        cause = mark.get("blocker") or {}
        if cause.get("policy") == "provider-filter-stop" and any(
                item.get("sha256") in digests for item in cause.get("given", [])):
            return f"the supplied material is covered by the recorded provider-policy hold of {entry['name']}"
    return None


def exclusion(root, data, rows):
    subjects = {}
    for row in rows:
        url = row if isinstance(row, str) else row["url"]
        revisions = {} if isinstance(row, str) else row.get("revisions") or {}
        subjects.setdefault("/".join(project_pr.identity(url)), set()).add(
            ((revisions["parent"] + "-" + revisions["fix"]) if revisions.get("parent") and revisions.get("fix") else None))
    for entry in queue_state.everywhere(data):
        parts = Path(entry.get("project", "")).parts
        if len(parts) < 5 or "/".join(parts[2:5]) not in subjects:
            continue
        pins = subjects["/".join(parts[2:5])]
        if len(parts) > 5 and parts[5] != "unresolved" and None not in pins and not any(parts[5].startswith(p) for p in pins):
            continue
        mark = entry.get("deadLetter") or {}
        if mark.get("hold") or dead_letter.held(root, entry):
            return f"{entry['name']} has an operator or provider-policy hold"
        if entry.get("state") not in ("done", "removed") and (entry.get("member") or entry.get("view")):
            return f"{entry['name']} has a separate assessment owner or isolated view"
    return None


def register(api, root, source, name, over, *, options=None, where=None, other=None):
    root = api.watcher_root(root)
    with api.locked(root) as data:
        settings = {**api.front_matter(source.read_text()), **over}
        if settings.get("kind", "pull-requests") != "pull-requests" or settings.get("generateKind", "pull-requests") != "pull-requests":
            raise Problem("whole-brief execution is for ordinary multi-PR proof commissions")
        settings.update(kind="pull-requests", proofMode=batch.MODE)
        settings.setdefault("generate", api.single_run.GENERATE_MODEL)
        name = name or api.name_for(source, {e["name"] for e in queue_state.everywhere(data)})
        family = settings.get("family", name)
        urls = batch.urls(api.durable_brief.strip_for_body(source.read_text()))
        if stopped := exclusion(root, data, options["positions"] if options and "positions" in options else urls):
            raise Problem(stopped)
        roster = batch.commission(root, source, name, family, api.line(root), options)
        if reason := protected_material(data, {roster["briefSha256"]}):
            raise Problem(reason)
        projection = {"name": name, "kind": "pull-requests", "settings": settings,
                      **({api.SETTINGS_BY: "kind"} if data.get("kinds") else {})}
        check_profiles(roster, api.effective(data, projection))
        entry = api.make_entry(root, data, source, name, where, other, settings)
        ref = batch.freeze(root, roster, source.read_bytes())
        queue_state.update_entry(entry, wholeBrief=ref, brief=str(Path(ref["path"]) / "incoming.md"))
        api.log(root, "whole-brief", name, revision=ref["revision"], rosterSha256=roster["rosterSha256"], family=family)
        api.commit(root, [ref["path"], entry["copy"], api.LOG], f"Freeze the proof roster for {name}"[:72],
                   f"One disclosed session owns each required phase of {len(roster['positions'])} positions.")
    return {**ref, "name": name, "executionPolicy": batch.MODE, "positions": roster["positions"],
            "profiles": profiles(api.effective(data, entry))}


def profiles(settings):
    import run_record
    return {"generate": {"client": settings["generateClient"], "model": settings["generate"], "effort": settings["generateEffort"]},
            "setup": {"client": settings.get("setupClient", run_record.SETUP_CLIENT), "model": settings["setup"], "effort": settings["setupEffort"]},
            "domain": {k: settings[k] for k in ("client", "model", "effort")}}


def check_profiles(roster, settings):
    active = profiles(settings)
    for row in roster["positions"]:
        for stage, requested in row.get("profile", {}).items():
            if stage not in active or any(active[stage].get(k) != v for k, v in requested.items()):
                raise Problem(f"position {row['position']} requires a different {stage} profile: {requested}")


def selection(data, name):
    return (data.get("batchPreparation") or {}).get("entries", {}).get(name, [])


def phase_input(folder, stage):
    if stage == "generate":
        return folder.name
    predecessor = batch.receipt(folder, "generate" if stage == "setup" else "setup")
    return predecessor["seal"] if predecessor else None


def state(api, root, entry):
    ref = entry["wholeBrief"]
    folder, roster = batch.reopen(root, ref)
    generation = batch.generation(folder)
    result = {}
    for stage in batch.STAGES:
        upstream = phase_input(folder, stage)
        claim = (ref.get("claims") or {}).get(stage, {})
        run = claim.get("run")
        rec = api.single_run.Run(root, run).read() if run else {}
        active = bool(claim and not claim.get("landed"))
        phase = batch.receipt(folder, stage)
        valid = phase and (stage == "generate" or phase["input"] == upstream)
        if stage == "domain" and result["setup"]["state"] in ("pending", "blocked", "waiting on jobs", "waiting on a decision", "running"):
            valid = False
        status = "pending"
        if valid:
            status = phase["state"]
            if stage == "generate" and phase.get("origin") == "external":
                status = "complete · external"
            elif not claim and stage != "generate" and not phase["withheld"]:
                status = "not required"
        elif active:
            status = "running" if api.run_state(root, run) == "running" else claim.get("state", "pending")
        elif stage == "domain" and result["setup"]["state"] == "blocked":
            status = "blocked"
        display = {"state": status, "input": upstream, "owner": run, "session": rec.get("session") or claim.get("session"),
                   "starts": int(bool(rec.get("session"))), "continuations": max(0, len(rec.get("legs", [])) - 1),
                   "seal": phase["seal"] if valid else None, "blocker": claim.get("blocker"),
                   "jobs": claim.get("jobs", []), "authorizations": claim.get("authorizations", []),
                   "resume": f"brief_queue.py batch status {entry['name']}"}
        attempts = [c for c in ref.get("earlierClaims", []) if c["phase"] == stage] + ([claim] if claim else [])
        measured = []
        for owner in attempts:
            controller = api.single_run.Run(root, owner["run"])
            actual = controller.read()
            cost = api.single_run.session_costs.spent(controller.dir)
            measured.append({"run": owner["run"], "session": actual.get("session"), "input": owner["input"],
                             "profile": owner["profile"], "startedAt": owner["at"], "legs": len(actual.get("legs") or []),
                             "costUsd": cost["usd"] if cost else None, "unknownTurns": cost.get("unknownTurns", 0) if cost else None})
        display.update(attempts=measured, sessions=sorted({r["session"] for r in measured if r["session"]}),
                       starts=sum(bool(r["session"]) for r in measured),
                       continuations=sum(max(0, r["legs"] - 1) for r in measured))
        if claim.get("recovery") == "watcher":
            display["resume"] = f"single_run.py status {run}"
        elif claim.get("blocker"):
            display["resume"] = f"brief_queue.py batch resume {entry['name']} {stage} --input FILE --reason TEXT"
        if valid:
            display["positions"] = phase["positions"]
            display["receipt"] = str(batch.history(folder, stage)[-1].relative_to(root))
            if phase.get("origin") == "external":
                display.update(owner=phase["importer"], author=phase["author"], importer=phase["importer"],
                               externalCostUsd=phase["externalCostUsd"], landingCostUsd=phase.get("landingCostUsd"))
        elif active and stage != "generate" and generation:
            work = Path(rec.get("folder") or root)
            if (work / ref["path"]).is_dir():
                try:
                    display["positions"] = batch_evidence.rows(work, work / ref["path"], generation, stage, view=None, check=False)
                except (OSError, ValueError, TypeError, KeyError, Problem) as exc:
                    display["diagnostics"] = [str(exc)]
        elif active and stage == "generate":
            draft = Path(rec.get("folder") or root) / entry["brief"]
            if draft.is_file():
                try:
                    preview, _ = batch.preview(Path(rec.get("folder") or root), roster, draft)
                except (OSError, ValueError, TypeError, KeyError, Problem) as exc:
                    display.update(missing=[r["position"] for r in roster["positions"]], diagnostics=[str(exc)], positions=[])
                else:
                    display.update(missing=preview["missing"], diagnostics=preview["errors"], positions=preview["positions"])
        display["counts"] = dict(Counter(r.get("state", r.get("kind", "pending")) for r in display.get("positions", [])))
        result[stage] = display
    return {"name": entry["name"], "revision": ref["revision"], "phases": result, "executionPolicy": batch.MODE,
            "family": families.key_of(entry), "positions": len(roster["positions"]), "view": roster["view"],
            "drafts": [batch.document(p) for p in sorted((folder / "drafts").glob("*/diagnostics.json"))]}


def due(folder):
    gen = batch.generation(folder)
    if not gen:
        return "generate"
    setup = batch.receipt(folder, "setup")
    if not setup or setup["input"] != gen["seal"]:
        return "setup"
    domain = batch.receipt(folder, "domain")
    if not domain or domain["input"] != setup["seal"]:
        return "domain"
    return None


def standing(api, root, data, entry):
    ref = entry["wholeBrief"]
    try:
        folder, roster = batch.reopen(root, ref)
        for claim in ref.get("claims", {}).values():
            if not claim.get("landed"):
                if api.run_state(root, claim["run"]) == "running":
                    return "running"
                return {"waiting on jobs": "jobs", "waiting on a decision": "person"}.get(claim["state"], "landing")
        stage = due(folder)
        if not stage:
            return "queue-step"
        if stage == "domain" and batch.receipt(folder, "setup")["state"] == "blocked":
            return "prerequisite"
        if gating(api, root, data, entry, roster, stage, True):
            return "prerequisite"
        return "startable"
    except (OSError, ValueError, Problem):
        return "prerequisite"


def gating(api, root, data, entry, roster, stage, head):
    if data.get("hold"):
        return data["hold"].get("reason") or "queue held"
    key = families.key_of(entry)
    if key in families.parks(data):
        return families.park_text(data, key)
    if span := families.excluded(data, key):
        return families.span_text(span)
    if entry.get("deadLetter") or entry.get("state") == "removed":
        return "withdrawn or held entry"
    if reason := exclusion(root, data, roster["positions"]):
        return reason
    for dependency in roster.get("after", {}).get(stage, []):
        if not families.landed(data, dependency):
            return f"{stage} awaits {dependency}"
    if head:
        return None
    if stage == "domain":
        return "awaits its domain turn"
    if stage not in selection(data, entry["name"]):
        return "advance preparation is paused or unselected"
    if families.keepers(data, api):
        return "an active brief holds later work"
    if (data.get("assembly") or {}).get("sessions", proof_line.DEFAULTS["sessions"]) <= 1:
        return "capacity reserved for the active domain turn"
    return None


def phase_activity(api, root, data):
    busy = []
    for entry in data["entries"]:
        if entry["state"] in ("done", "removed"):
            continue
        for stage, run in entry.get("runs", {}).items():
            if stage not in batch.STAGES or f"{stage}-land" in entry.get("done", []):
                continue
            if api.run_state(root, run) == "running":
                busy.append({"name": entry["name"], "stage": stage, "active": True, "case": entry.get("project") or
                             f"verification/batches/{entry['name']}/phase", "run": run})
    return busy


def workspace_holder(api, root, data, workspace, entry, *, only_batches=False):
    for other in families.live(data):
        if other["name"] == entry["name"] or only_batches and not other.get("wholeBrief"):
            continue
        for stage, run in other.get("runs", {}).items():
            if stage + "-land" not in other.get("done", []) and api.single_run.Run(root, run).read().get("workspace") == workspace:
                return run
    return None


def launch_gate(api, root, data, entry, stage, budget, head, run, continuation=None, *, preview=False):
    policy = proof_line.configured(data.get("assembly") or {})
    live = phase_activity(api, root, data)
    if not head and (policy["mode"] != "pipeline" or len(live) >= policy["sessions"] - 1):
        return "capacity reserved for the active domain turn"
    ledger = deepcopy(data.get("assemblyLedger", {})) if preview else queue_state.assembly_ledger(data)
    proof_line.settle_spend(ledger, budget, policy)
    candidate = {"case": f"verification/batches/{entry['name']}/phase", "stage": stage, "age": 0,
                 "batch": entry["wholeBrief"]["revision"], "opens": not entry.get("runs"), "resume": bool(continuation)}
    flying = len(proof_line.cases_in_flight(data)) + sum(bool(e.get("wholeBrief") and e.get("runs")) for e in families.live(data))
    chosen, reason = proof_line.choose([*live, candidate], policy, ledger, usage=lambda row=None:
                                       proof_line.scope_usage(ledger, policy, (row or {}).get("batch"), api.epoch()), in_flight=flying)
    if not chosen:
        return reason
    if preview:
        return None
    budget.configure(policy)
    spare = not head and not any(r["stage"] == "domain" for r in live)
    if reason := budget.reserve(run, stage, policy, leave_for_domain=spare):
        return reason
    proof_line.charge_admission(ledger, policy, run, continuation, stage, batch=candidate["batch"],
                                at=api.now(), epoch=api.epoch(), family=families.key_of(entry), turn=families.record(data).get("epoch"))
    return None


def save_launch(api, data, admission, budget, run):
    """A declined admission owes neither a host reservation nor a queued start or continuation."""
    saved = False
    try:
        saved = api.save_admission(data, admission)
        if not saved:
            return (data.get("hold") or {}).get("reason") or "queue changed during admission, recheck on the next poll"
    finally:
        if not saved:
            budget.release(run)


def prompt(ref, stage):
    path = ref["path"]
    return (f"Own the complete {stage} phase of the ordinary shared-view commission in {path}/roster.json. "
            f"Read its original instructions in {path}/brief.md and llm-dlc/whole-brief.md in full. "
            f"Use the {stage} procedure there. Work the positions in the order you choose. "
            f"Read the phase status and any authorized input. Preserve each position's first outcome. "
            f"Use brief_queue.py batch submit for each prepared job manifest. "
            f"Commit the phase outputs in your workspace. The watcher seals the complete roster.")


def start(api, root, data, entry, stage, settings, budget, head):
    ref = entry["wholeBrief"]
    folder, roster = batch.reopen(root, ref)
    qname = entry["name"]
    api.sync(data)
    entry = named(data, qname)
    if entry["wholeBrief"] != ref or api.effective(data, entry) != settings:
        return {"blocked": "phase inputs or settings changed during selection, recheck on the next poll"}
    if head:
        lane = api.lane(data)
        head = bool(lane and lane[0]["name"] == qname)
    if reason := gating(api, root, data, entry, roster, stage, head):
        return {"blocked": reason}
    check_profiles(roster, settings)
    profile = profiles(settings)[stage]
    if profile["model"] == "none":
        return {"blocked": f"{stage} requires an agent or a qualifying handoff"}
    upstream = phase_input(folder, stage)
    old = ref.get("claims", {}).get(stage)
    earlier = [c for c in ref.get("earlierClaims", []) if c["phase"] == stage]
    attempt = len(earlier)
    run = (old["run"] if old and old["input"] == upstream else
           api.agent_workspace(stage, entry["name"] + "-" + upstream[:8]))
    workspace = settings["workspace"] if stage == "domain" else api.agent_workspace(stage, entry["name"])
    selected = None
    if stage == "domain":
        selected = (api.previous_session(data, profile["client"], settings["kind"]) if settings["session"] == "previous"
                    else None if settings["session"] == "new" else settings["session"])
    if earlier:
        if earlier[-1]["profile"]["client"] != profile["client"]:
            return {"blocked": "the previous phase session belongs to a different provider client"}
        selected = earlier[-1].get("session")
    if old and old["input"] != upstream:
        if old["profile"]["client"] != profile["client"]:
            return {"blocked": "the previous phase session belongs to a different provider client"}
        selected = old.get("session")
    if proving.flag_of(data, selected):
        return {"blocked": "the selected provider session has a recorded policy stop"}
    if selected and api.session_holder(root, data, selected, entry):
        return {"blocked": f"provider session {selected} is already owned"}
    if holder := workspace_holder(api, root, data, workspace, entry):
        return {"blocked": f"workspace {workspace} belongs to {holder}"}
    admission = deepcopy(data)
    proposed = named(admission, qname)
    ref = proposed["wholeBrief"]
    claims = ref.setdefault("claims", {})
    if old and old["input"] != upstream:
        ref.setdefault("earlierClaims", []).append(old)
    if not old or old["input"] != upstream:
        claims[stage] = {
            "run": run, "phase": stage, "input": upstream, "profile": profile, "workspace": workspace,
            "at": api.now(), "state": "pending", "amendment": attempt}
    record = {"entry": qname, "phase": stage, "kind": settings["kind"], "wholeBrief": {k: ref[k] for k in ("path", "revision")},
              "input": upstream, "settings": {**profile, "proofMode": batch.MODE}, "view": roster["view"]}
    if why := launch_gate(api, root, admission, proposed, stage, budget, head, run):
        return {"blocked": why}
    try:
        moved = api.onto_line(root, workspace)
        compact = []
        if stage == "domain" and selected:
            how = api.handover(root, settings, selected)
            if how["did"] == "compact-first":
                compact = ["--compact-first"]
            elif how["did"] == "new-session":
                selected = None
        first = prompt(ref, stage)
    except (OSError, ValueError, Problem):
        budget.release(run)
        raise
    if why := save_launch(api, data, admission, budget, run):
        return {"blocked": why}
    entry = named(data, qname)
    claim = entry["wholeBrief"]["claims"][stage]
    try:
        out = api.run_tool(root, "start", run, "--workspace", workspace, "--brief", str(Path(ref["path"]) / "brief.md"),
                           "--prompt", first, "--continue", first, "--client", profile["client"], "--model", profile["model"],
                           "--effort", profile["effort"], "--memory", settings["memory"], "--cycles", settings["cycles"],
                           "--queue-record", json.dumps(record), *(["--session", selected] if selected else []), *compact)
    except (OSError, ValueError, Problem) as exc:
        budget.release(run)
        claim.update(state="waiting on a decision", blocker=str(exc))
        return {"blocked": str(exc), "run": run}
    session = out.get("session") or selected
    claim.update(state="running", session=session)
    bind(api, data, entry, stage, run, record, session)
    return {"started": run, "phase": stage, "session": session, "workspace": moved}


def bind(api, data, entry, stage, run, record, session):
    queue_state.bind_run(entry, stage, run)
    queue_state.transition(entry, "phase-start", "queue", "the whole brief owns this phase", phase=stage)
    queue_state.transition(entry, "step-finished", "queue", "the phase controller started", step=stage + "-start")
    queue_state.run_settings(entry, stage, record)
    if session:
        claim = entry["wholeBrief"]["claims"][stage]
        api.session_record.note(data, session, client=claim["profile"]["client"], kind=record["kind"], entry=entry["name"],
                                phase=stage, run=run, at=claim["at"], workspace=claim["workspace"])
        if stage == "domain":
            api.record_session(data, claim["profile"]["client"], session, record["kind"])


def commit_handoff(api, root, ref, stage, result):
    folder = Path(ref["path"])
    receipt = folder / stage / f"{result['sequence']:08}.json"
    files = [str(receipt)]
    if stage == "generate":
        digests = {*result["submittedFiles"].values(), result["routingSha256"], *(p["planSha256"] for p in result["positions"])}
        files.extend(str(folder / "objects" / digest) for digest in sorted(digests))
    api.commit(root, files, f"Seal the whole-brief {stage} handoff",
               f"Revision {ref['revision']} has one {stage} receipt {result['seal']} covering every authorized position.")
    head = api.line(root)
    if api.landed_bytes(root, str(receipt), head) != batch.encoded(result):
        raise Problem("the writer has yet to acknowledge this phase receipt")
    if (root / ".jj").exists():
        commit = subprocess.run(["git", "log", "-1", "--format=%H", "--diff-filter=A", head, "--", str(receipt)],
                                cwd=root, check=True, capture_output=True, text=True)
        if not commit.stdout.strip():
            raise Problem("the phase receipt lacks its canonical landing revision")
        return commit.stdout.strip()
    return head


def landed_inputs(api, root, ref, folder, stage):
    revision = api.line(root)
    if not revision:
        raise Problem("phase admission awaits a committed queue line")
    files = [folder / "roster.json", folder / "brief.md"]
    for prior in batch.STAGES[:batch.STAGES.index(stage)]:
        files.append(batch.history(folder, prior)[-1])
    for path in files:
        if api.landed_bytes(root, str(path.relative_to(root)), revision) != path.read_bytes():
            raise Problem(f"phase admission awaits the landed input {path.relative_to(root)}")


def advance(api, root, data, entry, budget, *, head, finished=False):
    ref = entry["wholeBrief"]
    folder, roster = batch.reopen(root, ref)
    active = next(((stage, claim) for stage, claim in ref.get("claims", {}).items() if not claim.get("landed")), None)
    stage = active[0] if active else due(folder)
    if not stage:
        if head:
            landed_inputs(api, root, ref, folder, "domain")
            final = batch.history(folder, "domain")[-1]
            if api.landed_bytes(root, str(final.relative_to(root)), api.line(root)) != final.read_bytes():
                raise Problem("the final domain receipt awaits its landing")
            batch.preserve(root, roster)
            queue_state.transition(entry, "complete", "queue", "the domain handoff accounts for the roster")
            queue_state.update_entry(entry, ended=api.now())
            if api.effective(data, entry)["holdAfter"] == "yes" and not data.get("hold"):
                queue_state.transition(data, "hold", "queue", "holdAfter", record={"since": api.now(), "by": "the queue",
                                       "reason": f"{entry['name']} has finished"})
        return {"complete": entry["name"]}
    generation = batch.generation(folder)
    previous_setup = ref.get("claims", {}).get("setup") or {}
    if generation and previous_setup.get("landed") and previous_setup["input"] != generation["seal"]:
        queue_state.transition(entry, "amend-batch-setup", "queue", "requalify amended case plans",
                               record={"previous": previous_setup["input"], "generation": generation["seal"]})
    view = batch_evidence.collector()
    if active:
        claim = active[1]
        run = claim["run"]
        rec = api.single_run.Run(root, run).read()
        if not rec.get("session"):
            if not rec and not claim.get("blocker") and api.run_state(root, run) == "none":
                if why := gating(api, root, data, entry, roster, stage, head):
                    return {"blocked": why}
                return start(api, root, data, entry, stage, api.effective(data, entry), budget, head)
            return {"blocked": claim.get("blocker") or "the admitted controller has no session acknowledgement", "run": run}
        admitted = rec.get("queue") or {}
        if (admitted.get("input") != claim["input"] or phase_input(folder, stage) != claim["input"] or
                admitted.get("phase") != stage or admitted.get("wholeBrief", {}).get("revision") != ref["revision"]):
            raise Problem(f"{run} belongs to another phase input")
        if proving.flag_of(data, rec["session"]):
            return {"blocked": "the phase owner has a recorded provider-policy stop", "run": run}
        if entry["runs"].get(stage) != run:
            bind(api, data, entry, stage, run, rec["queue"], rec["session"])
        claim["session"] = rec["session"]
        if api.run_state(root, run) == "running":
            return {"running": run}
        end = api.run_end(root, run)
        jobs = budget.jobs(run, end.get("ended") if end else None)
        work = Path(rec.get("folder") or root)
        if stage == "setup" and jobs is not None and end and end.get("status") == 0 and not end.get("stopAsked"):
            jobs, expired = batch_evidence.expired_jobs(work, work / ref["path"], generation, api.now(), run, jobs)
            if expired:
                api.commit(work, expired, "Record the expired setup allowances",
                           "The stopped phase retains the attempted routes, job identities and conditions for a later amendment.")
        status, why = proof_line.phase_of(root, {**entry, "generation": ref["revision"]}, stage, run, end, jobs)
        claim["jobs"] = (jobs or {}).get("outstanding", [])
        if status in ("waiting", "attention"):
            budget.release(run)
            claim.update(state="waiting on jobs" if status == "waiting" else "waiting on a decision", blocker=why)
            if status == "waiting":
                queue_state.update_entry(entry, waiting={"run": run, "legs": end["legs"]})
            else:
                claim["recovery"] = "watcher"
            return {"waiting": run, "reason": why}
        batch.reopen(work, ref)
        batch.preserve(work, roster)
        if stage == "generate":
            packet = work / entry["brief"]
            try:
                progress = batch.preview(work, roster, packet)[0] if packet.is_file() else {"state": "draft", "missing": "all"}
            except (OSError, ValueError, TypeError, KeyError, Problem) as exc:
                progress = {"state": "draft", "errors": [str(exc)]}
            outstanding = progress.get("missing") or progress.get("errors") or []
        else:
            positions = batch_evidence.rows(work, work / ref["path"], generation, stage, view=view)
            outstanding = batch_evidence.barrier(positions, stage)["pending"]
        if outstanding:
            budget.release(run)
            if status == "resume" or claim.get("resumeInput"):
                reason = gating(api, root, data, entry, roster, stage, head)
                change = claim.get("resumeInput")
                token = f"jobs-{end['legs']}-{change[:12]}" if change else f"jobs-{end['legs']}"
                if reason or claim.get("lastContinuation") == token:
                    return {"waiting": run, "reason": reason or "the continuation awaits its run acknowledgement"}
                if change:
                    path = Path("authorizations") / change
                    raw = (folder / path).read_bytes()
                    if batch.sha(raw) != change:
                        raise Problem("the authorized change differs from its recorded digest")
                    batch.put(work / ref["path"] / path, raw)
                    api.commit(work, [str(Path(ref["path"]) / path)],
                               "Deliver the authorized change to the phase workspace",
                               f"Authorization {change} for {entry['name']} {stage}.")
                qname = entry["name"]
                admission = deepcopy(data)
                proposed = named(admission, qname)
                if reason := launch_gate(api, root, admission, proposed, stage, budget, head, run, token):
                    return {"blocked": reason}
                pending = proposed["wholeBrief"]["claims"][stage]
                pending.update(lastContinuation=token, state="running", blocker=None)
                pending.pop("recovery", None)
                pending.pop("resumeInput", None)
                if reason := save_launch(api, data, admission, budget, run):
                    return {"blocked": reason, "run": run}
                claim = named(data, qname)["wholeBrief"]["claims"][stage]
                try:
                    api.run_tool(root, "start", run)
                except (OSError, ValueError, Problem) as exc:
                    budget.release(run)
                    claim.update(state="waiting on a decision", blocker=str(exc))
                    return {"blocked": str(exc), "run": run}
                return {"continued": run, "session": rec["session"]}
            why = f"{stage} still owes positions {outstanding}"
            claim.pop("recovery", None)
            claim.update(state="waiting on a decision", blocker=why)
            return {"blocked": why, "run": run}
        if stop := api.land_phase(root, data, entry, stage + "-land", True):
            return stop
        if stage == "generate":
            result = batch.land_generation(root, ref, root / entry["brief"], origin="internal", author=rec["session"],
                                           importer=run, now=api.now(), parent=api.line(root))
        else:
            result = batch_evidence.seal(root, folder, roster, generation, stage, view=view, now=api.now(), owner=rec["session"])
        accepted = commit_handoff(api, root, ref, stage, result)
        claim.update(landed=accepted, state=result["state"], seal=result["seal"], blocker=None)
        queue_state.transition(entry, "step-finished", "queue", "the aggregate landed", step=stage + "-land")
        queue_state.discard_field(entry, "waiting", None)
        ledger = queue_state.assembly_ledger(data)
        proof_line.phases_of(ledger)[run]["open"] = False
        proof_line.settle_spend(ledger, budget)
        budget.release(run)
        return {"landed": run, "seal": result["seal"]}
    if why := gating(api, root, data, entry, roster, stage, head):
        return {"blocked": why, "stage": stage}
    landed_inputs(api, root, ref, folder, stage)
    if stage == "domain":
        setup = batch.receipt(folder, "setup")
        actual = batch_evidence.rows(root, folder, generation, "setup", view=view)
        if setup["positions"] != actual or setup["input"] != generation["seal"]:
            raise Problem("requalify the changed setup positions and reseal the aggregate")
        if setup["state"] == "blocked":
            return {"blocked": "the setup handoff withheld a shared or all-ready prerequisite", "withheld": setup["withheld"]}
    if stage != "generate":
        positions = batch_evidence.rows(root, folder, generation, stage, view=view)
        if not batch_evidence.barrier(positions, stage)["pending"]:
            result = batch_evidence.seal(root, folder, roster, generation, stage, view=view, now=api.now(), owner="queue")
            commit_handoff(api, root, ref, stage, result)
            return {"sealed": stage, "seal": result["seal"], "starts": 0}
    return start(api, root, data, entry, stage, api.effective(data, entry), budget, head)


def poll(api, root, data, head, finished=False):
    names = [e["name"] for e in families.live(data) if e.get("wholeBrief") and
             (e["name"] == head or selection(data, e["name"]) or any(
                 not c.get("landed") for c in e["wholeBrief"].get("claims", {}).values()))]
    if not names:
        return {}
    budget = proof_line.HostBudget(root)
    out = {}
    for name in sorted(names, key=lambda n: n != head):
        entry = named(data, name)
        try:
            result = advance(api, root, data, entry, budget, head=name == head, finished=finished)
        except (OSError, KeyError, ValueError, Problem, batch_evidence.project_evidence.job_setup.Problem) as exc:
            result = {"blocked": str(exc)}
        out[name] = result
        entry = named(data, name)
        if result.get("blocked"):
            queue_state.update_entry(entry, problem=result["blocked"])
        else:
            queue_state.discard_field(entry, "problem", None)
        if result.get("landed") or result.get("sealed"):
            break
    return out
