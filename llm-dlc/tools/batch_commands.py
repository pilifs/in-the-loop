"""Operator and phase-owner commands for the whole-brief queue policy."""
from __future__ import annotations

from contextlib import nullcontext
import json
import math
import subprocess
import sys
from pathlib import Path

import batch_evidence
import batch_queue
import batch_rollout
import brief_batch as batch
import families
import project_pr
import queue_state
from queue_settings import Problem


def parser(sub):
    actions = sub.add_parser("batch", help="whole-brief rosters, preparation and landed phase receipts").add_subparsers(
        dest="operation", required=True)
    roster = actions.add_parser("roster", help="preview the authorized PR positions without queuing work")
    roster.add_argument("file", type=Path)
    roster.add_argument("--roster", type=Path)
    roster.add_argument("--name", required=True)
    status = actions.add_parser("status", help="inspect phase owners, barriers and receipt identities")
    status.add_argument("name", nargs="?")
    inspect = actions.add_parser("inspect", help="reopen the landed files in this checkout without a queue or provider")
    inspect.add_argument("directory", type=Path)
    inspect.add_argument("--position", type=int)
    prepare = actions.add_parser("prepare", help="select advance preparation without moving the domain turn")
    prepare.add_argument("names", nargs="*")
    select = prepare.add_mutually_exclusive_group()
    select.add_argument("--all", action="store_true")
    select.add_argument("--window", type=int)
    select.add_argument("--pause", action="store_true")
    prepare.add_argument("--phase", choices=("generate", "setup", "both"), default="both")
    prepare.add_argument("--preview", action="store_true")
    external = actions.add_parser("import", help="preview or land an externally reviewed generation")
    external.add_argument("name")
    external.add_argument("file", type=Path)
    external.add_argument("--revision", required=True)
    external.add_argument("--author", required=True)
    external.add_argument("--source")
    external.add_argument("--cost-usd", type=float)
    external.add_argument("--landing-cost-usd", type=float)
    external.add_argument("--amend")
    external.add_argument("--preview", action="store_true")
    row = actions.add_parser("row", help="record one position in the owning phase's workspace")
    row.add_argument("name")
    row.add_argument("phase", choices=("setup", "domain"))
    row.add_argument("position", type=int)
    row.add_argument("file", type=Path)
    row.add_argument("--after")
    submit = actions.add_parser("submit", help="register and submit one case's bounded runner manifest")
    submit.add_argument("name")
    submit.add_argument("phase", choices=("setup", "domain"))
    submit.add_argument("position", type=lambda value: "all" if value == "all" else int(value),
                        help="a position, or all for a whole-brief setup manifest")
    submit.add_argument("file", type=Path)
    submit.add_argument("--cents", default=0, type=int)
    resume = actions.add_parser("resume", help="give a blocked phase materially changed authorized input")
    resume.add_argument("name")
    resume.add_argument("phase", choices=batch.STAGES)
    resume.add_argument("--input", required=True, type=Path)
    resume.add_argument("--reason", required=True)
    revise = actions.add_parser("revise", help="amend pins or scope before domain admission and retain matching row receipts")
    revise.add_argument("name")
    revise.add_argument("--roster", type=Path, required=True)
    revise.add_argument("--revision", required=True)
    revise.add_argument("--reason", required=True)
    revise.add_argument("--source", type=Path)
    rollout = actions.add_parser("rollout", help="verify a completed live batch before enabling the ordinary multi-PR default")
    rollout.add_argument("name")
    rollout.add_argument("--apply", action="store_true")


def prepare(api, root, data, args):
    entries = [e for e in families.live(data) if e.get("wholeBrief")]
    if args.names and (args.all or args.window is not None or args.pause):
        raise Problem("select names, a window, all eligible briefs or pause")
    if args.window is not None and args.window < 1:
        raise Problem("the preparation window must be positive")
    if args.names:
        selected = [batch_queue.named(data, n) for n in dict.fromkeys(args.names)]
        if any(e not in entries for e in selected):
            raise Problem("preparation needs a live whole-brief entry")
    elif args.all or args.window is not None:
        selected = entries
    elif args.pause:
        selected = []
    else:
        raise Problem("select names, --window N, --all or --pause")
    phases = list(batch.STAGES[:2]) if args.phase == "both" else [args.phase]
    policy = {"entries": {e["name"]: phases for e in selected}}
    proposed = {**data, "batchPreparation": policy}
    preview = {}
    for e in selected:
        directory, roster = batch.reopen(root, e["wholeBrief"])
        stage = batch_queue.due(directory)
        reason = batch_queue.gating(api, root, proposed, e, roster, stage, False) if stage else "complete"
        if not reason and stage:
            reason = batch_queue.launch_gate(api, root, proposed, e, stage, None, False, None, preview=True)
        preview[e["name"]] = {"phase": stage, "why": reason or "eligible at the next watcher poll"}
    if args.window is not None:
        eligible = [name for name, choice in preview.items() if choice["why"] == "eligible at the next watcher poll"]
        policy["entries"] = {name: phases for name in eligible[:args.window]}
    return policy, preview


def submit_setup(api, root, folder, generated, path, claim, session, cents):
    """Submit the setup tool's one manifest, preserving per-position budgets, labels and wait sets."""
    import pipeline
    import assembly_records
    manifest = batch.document(path)
    groups, setup_root, request = batch_evidence.shared_positions(root, generated, manifest)
    kind = "pin" if manifest["batch"] == request["batch"]+"-pin" else "tasks"
    if path.resolve() != (setup_root / f"{kind}.manifest.json").resolve():
        raise Problem("use the manifest beside the shared setup request")
    roster = batch.document(folder / "roster.json")
    members, sources = {}, {}
    for row, plans in zip(manifest["rows"], groups, strict=True):
        item = row.setdefault("override", {})
        plan = plans[0]
        scope = {"case":str(project_pr.folder(batch.pair_for(plan))),"generation":plan["inputKey"],"producer":claim["run"],
                 "family":roster["family"],"setup":str(setup_root.relative_to(root))}
        item.setdefault("labels",dict(manifest["template"].get("labels",{})))
        assembly_records.attach(item,scope)
        settings = {**manifest["template"],**item}
        resources = settings.get("resources",{})
        limit = min(p["limits"]["seconds"] for p in plans)
        if pipeline.parse_seconds(resources.get("duration",pipeline.DEFAULTS["defaults"]["duration"])) > limit:
            raise Problem("the job duration exceeds a participating position's setup allowance")
        cap = min(limit,pipeline.parse_seconds(resources.get("timeout",str(limit)+"s")))
        item["resources"] = {**resources,"timeout":f"{cap:g}s"}
        for p in plans:
            members[p["position"]] = p
            sources.setdefault(p["position"],set(request.get("resolveFrom",[])))
        for need in item.get("needs", []):
            if key := need.get("readiness"):
                op = batch.document(batch.inside(root, f"verification/readiness/{key}.json"))
                if (pipeline.readiness.key(op) != key or op["describes"]["revisions"] != plan["revisions"]
                        or op["describes"].get("pullRequest","").lower() != plan["url"]):
                    raise Problem("the shared operation belongs to a different setup position")
                sources[plan["position"]].update(op.get("repositories",[]))
                sources[plan["position"]].update(op.get("door",{}).get("ivy",[]))
    manifest["submitted"] = pipeline.family_gate.bind_submission(manifest.get("submitted", {}), claim["run"], "setup")
    raw = batch.encoded(manifest)
    digest = batch.sha(raw)
    target = folder / "setup-manifests" / (digest + ".json")
    events, ready = {}, {}
    for pos, plan in members.items():
        chain = batch_evidence.events(folder,"setup",plan)
        if prior := next((e for e in chain if e["event"].get("manifest") == digest), None):
            ready[pos] = prior
            continue
        event = {"state":"attempt","requestSha256":digest,"route":manifest["batch"],
                 "reservedCents":cents,"sources":sorted(sources[pos])}
        if not any(e["event"] == event for e in chain):
            events[pos] = (plan,event,chain[-1]["seal"] if chain else None)
    if len(ready) == len(members):
        return ready
    now = api.now()
    for write in (False,True):
        for plan,event,after in events.values():
            batch_evidence.record(root,folder,plan,"setup",event,by=session,now=now,view=None,after=after,write=write)
    batch.put(target,raw)
    result = subprocess.run([sys.executable,str(root / "jobs/pipeline.py"),"submit","--manifest",str(target),"--json"],
                            cwd=root,capture_output=True,text=True)
    if result.returncode:
        raise Problem(f"runner refused the shared manifest: {result.stderr.strip()[-600:]}")
    jobs = {item["row"]:item["job"] for item in json.loads(result.stdout)["rows"]}
    for pos,plan in members.items():
        if pos not in ready:
            ids = [jobs[row["row"]] for row,owners in zip(manifest["rows"],groups,strict=True) if plan in owners]
            last = batch_evidence.current(folder,"setup",plan)
            ready[pos] = batch_evidence.record(root,folder,plan,"setup",{"state":"waiting","manifest":digest,"jobs":ids},
                                               by=session,now=api.now(),view=None,after=last["seal"])
    return ready


def submit_jobs(api, root, folder, plan, phase, manifest_path, claim, session, cents):
    import assembly_records
    import pipeline
    manifest = batch.document(manifest_path)
    directory = project_pr.folder(batch.pair_for(plan))
    pair = batch.document(root / directory / "comparison.json")
    scope = {"case": str(directory), "generation": plan["inputKey"], "producer": claim["run"],
             "family": batch.document(folder / "roster.json")["family"]}
    sources = []
    if pair.get("setup"):
        request = batch.inside(root, pair["setup"]["request"])
        scope["setup"] = str(request.parent.relative_to(root))
        if phase == "setup":
            sources = batch.document(request).get("resolveFrom", [])
    assembly_records.attach(manifest["template"], scope)
    for row in manifest["rows"]:
        if "labels" in row.get("override", {}):
            assembly_records.attach(row["override"], scope)
    manifest["submitted"] = pipeline.family_gate.bind_submission(manifest.get("submitted", {}), claim["run"], phase)
    if phase == "setup":
        try:
            jobs = pipeline.batch.expand(manifest, pipeline)
        except pipeline.batch.Problem as exc:
            raise Problem(str(exc)) from exc
        for row, job in zip(manifest["rows"], jobs, strict=True):
            for need in job.get("needs") or []:
                if not isinstance(need, dict) or not (key := need.get("readiness")):
                    continue
                op = batch.document(batch.inside(root, f"verification/readiness/{key}.json"))
                if (pipeline.readiness.key(op) != key or op.get("describes", {}).get("revisions") != plan["revisions"] or
                        op["describes"].get("pullRequest") != plan["url"]):
                    raise Problem("the readiness operation is for a different position")
                sources.extend(s for s in op.get("repositories", []) if s not in sources)
            resources = job.get("resources", {})
            if pipeline.parse_seconds(resources.get("duration", pipeline.DEFAULTS["defaults"]["duration"])) > plan["limits"]["seconds"]:
                raise Problem("the job duration exceeds the position's setup allowance")
            cap = min(plan["limits"]["seconds"], pipeline.parse_seconds(resources["timeout"]) if "timeout" in resources
                      else plan["limits"]["seconds"])
            timeout = f"{int(cap)}s" if float(cap).is_integer() else f"{cap:f}".rstrip("0").rstrip(".") + "s"
            row.setdefault("override", {})["resources"] = {**resources, "timeout": timeout}
    raw = batch.encoded(manifest)
    fingerprint = batch.sha(raw)
    target = batch_evidence.worker_row(folder, phase, plan) / "manifests" / (fingerprint + ".json")
    prior = batch_evidence.events(folder, phase, plan)
    if delivered := next((r for r in prior if r["event"].get("manifest") == fingerprint), None):
        return delivered
    if prior and prior[-1]["event"]["state"] in ("ready", "reviewed", "withheld"):
        raise Problem("this position already has a disposition")
    if phase == "setup":
        event = {"state": "attempt", "requestSha256": fingerprint, "route": manifest["batch"],
                 "reservedCents": cents, "sources": sources}
        if not any(r["event"] == event for r in prior):
            batch_evidence.record(root, folder, plan, phase, event, by=session, now=api.now(),
                                  view=None, after=prior[-1]["seal"] if prior else None)
    batch.put(target, raw)
    result = subprocess.run([sys.executable, str(root / "jobs/pipeline.py"), "submit", "--manifest", str(target), "--json"],
                            cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise Problem(f"runner refused the registered manifest: {result.stderr.strip()[-600:]}")
    submitted = json.loads(result.stdout)
    last = batch_evidence.current(folder, phase, plan)
    return batch_evidence.record(root, folder, plan, phase,
                                 {"state": "waiting", "jobs": submitted["jobs"], "manifest": fingerprint},
                                 by=session, now=api.now(), view=None, after=last["seal"] if last else None)


def execute(api, root, args):
    if args.operation == "inspect":
        base = root.resolve()
        folder = args.directory.resolve()
        roster = batch.document(folder / "roster.json")
        ref = {"path": str(folder.relative_to(base)), "revision": folder.name}
        batch.reopen(base, ref)
        generated = batch.generation(folder)
        if args.position is not None:
            if not generated or args.position < 1 or args.position > len(generated["positions"]):
                raise Problem("this landed generation has no such position")
            plan = generated["positions"][args.position - 1]
            return {"position": plan, "instructions": (folder / "objects" / plan["planSha256"]).read_bytes().decode(),
                    "roster": roster["positions"][args.position - 1]}
        return {"roster": roster, "generate": generated, "setup": batch.receipt(folder, "setup"),
                "domain": batch.receipt(folder, "domain")}
    home = api.watcher_root(root)
    if args.operation == "roster":
        options = batch.document(args.roster) if args.roster else {}
        return batch.commission(home, args.file, args.name, args.name, api.line(home), options)
    if args.operation == "status":
        data = api.read(home)
        entries = [batch_queue.named(data, args.name)] if args.name else [
            e for e in queue_state.everywhere(data) if e.get("wholeBrief")]
        return [batch_queue.state(api, home, e) for e in entries]
    preview = getattr(args, "preview", False) or args.operation == "rollout" and not args.apply
    with nullcontext() if preview else api.handover_lock(home):
        data = api.read(home)
        if args.operation == "prepare":
            policy, choices = prepare(api, home, data, args)
            if not preview:
                api.person_or_watcher("selecting advance preparation")
                with api.locked(home) as current:
                    queue_state.set_queue_fields(current, batchPreparation=policy)
                api.log(home, "batch-preparation", None, selection=policy)
                api.commit(home, [api.LOG], "Select advance preparation on the brief queue",
                           "Only the named preparation phases are eligible ahead of the operator's domain turn.")
            return {"selection": policy, "briefs": choices, "domainTurn": families.active(data), "preview": preview}
        entry = batch_queue.named(data, args.name)
        ref = entry["wholeBrief"]
        folder, roster = batch.reopen(home, ref)
        if entry.get("deadLetter") or entry["state"] == "removed":
            raise Problem("the commission is held or withdrawn")
        if reason := batch_queue.exclusion(home, data, roster["positions"]):
            raise Problem(reason)
        if args.operation == "rollout":
            result = batch_rollout.qualify(api, home, entry)
            if args.apply:
                api.person_or_watcher("enabling whole-brief admission for new ordinary multi-PR commissions")
                batch.put(home / batch_rollout.POLICY, batch.encoded(result))
                api.commit(home, [str(batch_rollout.POLICY)], "Enable whole-brief ownership for ordinary multi-PR commissions",
                           f"The real provider sessions and collected case reviews of {args.name} passed the live gate.")
            return {**result, "applied": args.apply}
        if args.operation == "revise":
            api.person_or_watcher("amending the authorized proof roster")
            if (args.revision != ref["revision"] or not args.reason.strip() or entry["state"] in ("done", "domain") or
                    "domain" in entry["runs"] or ref.get("claims", {}).get("domain") or batch.receipt(folder, "domain") or
                    any(not c.get("landed") for c in ref.get("claims", {}).values())):
                raise Problem("the amendment needs the current revision and reason, with preparation landed and domain unstarted")
            source = args.source or folder / "brief.md"
            options = batch.document(args.roster)
            new = batch.commission(home, source, args.name, roster["family"], api.line(home), options)
            if why := batch_queue.exclusion(home, data, new["positions"]):
                raise Problem(why)
            if all(new[key] == roster[key] for key in ("briefSha256", "rosterSha256", "after", "allReady")):
                return {"revision": ref["revision"], "changed": []}
            batch_queue.check_profiles(new, api.effective(data, entry))
            new.update(supersedes=ref["revision"], reason=args.reason, by=api.who())
            successor = batch.freeze(home, new, source.read_bytes())
            successor["earlierClaims"] = [*ref.get("earlierClaims", []), *ref.get("claims", {}).values()]
            api.commit(home, [successor["path"]], "Amend the frozen whole-brief roster", args.reason)
            with api.locked(home) as current:
                affected = batch_queue.named(current, args.name)
                queue_state.transition(affected, "revise-batch", api.actor_role(), args.reason,
                                       record={"previous": ref["revision"], "next": successor})
                queue_state.update_entry(affected, brief=str(Path(successor["path"]) / "incoming.md"))
            return {"revision": successor["revision"], "supersedes": ref["revision"],
                    "changed": [row["position"] for row in new["positions"] if row not in roster["positions"]]}
        if args.operation == "import":
            if ref["revision"] != args.revision:
                raise Problem("the supplied brief revision differs from the queued revision")
            if not args.author.strip() or any(n is not None and (not math.isfinite(n) or n < 0)
                                               for n in (args.cost_usd, args.landing_cost_usd)):
                raise Problem("external generation needs an author and a nonnegative known cost or an unpriced cost")
            result, objects = batch.preview(home, roster, args.file)
            if reason := batch_queue.protected_material(data, objects.keys()):
                raise Problem(reason)
            if preview:
                return {**result, "revision": ref["revision"]}
            if result["state"] == "draft":
                draft = folder / "drafts" / result["submissionSha256"]
                for key in result["submittedFiles"].values():
                    batch.put(draft / key, objects[key])
                batch.put(draft / "diagnostics.json", batch.encoded(result))
                api.commit(home, [str(draft.relative_to(home))], "Retain a partial external generation",
                           "The case diagnostics identify which positions still need a corrected submission.")
                return {"revision": ref["revision"], **result}
            same = batch.previous_delivery(folder, result["submissionSha256"])
            claims = ref.get("claims", {})
            if not same and (any(not c.get("landed") for c in claims.values()) or claims.get("domain")
                             or batch.receipt(folder, "domain") or entry["state"] == "done"):
                raise Problem("a phase owns this revision: keep its receipt or submit a linked successor")
            landed = batch.land_generation(home, ref, args.file, origin="external", author=args.author, importer=api.who(),
                                           now=api.now(), parent=api.line(home), amend=args.amend, cost=args.cost_usd,
                                           source=args.source or args.file.name, landing_cost=args.landing_cost_usd,
                                           validated=(result, objects))
            accepted = batch_queue.commit_handoff(api, home, ref, "generate", landed)
            return {"revision": ref["revision"], "state": "complete · " + landed["origin"], "receipt": landed,
                    "landedRevision": accepted, "newGeneratorStarts": 0}
        claim = ref.get("claims", {}).get(args.phase) or {}
        if not claim or claim.get("landed"):
            raise Problem("this phase has no open owner")
        rec = api.single_run.Run(home, claim["run"]).read()
        if args.operation == "resume":
            api.person_or_watcher("authorizing a blocked phase continuation")
            if not claim.get("blocker") or not args.reason.strip():
                raise Problem("resume needs the original claim, a recorded blocker and an authorization reason")
            if rec:
                end = api.run_end(home, claim["run"])
                if (not rec.get("session") or api.run_state(home, claim["run"]) == "running" or not end or
                        end.get("status") != 0 or end.get("stopAsked") or end.get("signIn")):
                    raise Problem("the stopped controller needs its existing watcher recovery or hold procedure")
            raw = args.input.read_bytes()
            change = batch.sha(raw)
            if not raw or any(item["sha256"] == change for item in claim.get("authorizations", [])):
                raise Problem("unchanged input cannot authorize another attempt")
            if api.proving.flag_of(data, rec.get("session")) or batch_queue.protected_material(data, {change}):
                raise Problem("use the recorded operator procedure for a policy hold")
            batch.put(folder / "authorizations" / change, raw)
            api.commit(home, [str((folder / "authorizations").relative_to(home))], "Record the changed input for a stopped phase",
                       args.reason)
            with api.locked(home) as current:
                active = batch_queue.named(current, args.name)["wholeBrief"]["claims"][args.phase]
                active.setdefault("authorizations", []).append({"sha256": change, "reason": args.reason,
                                                               "by": api.who(), "at": api.now()})
                active["resumeInput"] = change
                if not rec:
                    active.pop("blocker", None)
            return {"run": claim["run"], "input": change, "resume": "the watcher rechecks the admission policy"}
        owner = api.enclosing_run(root, home)
        if (not owner or owner["run"] != claim["run"] or Path(rec.get("folder") or home).resolve() != root.resolve()
                or (rec.get("queue") or {}).get("input") != claim["input"]):
            raise Problem("record a position from the named phase owner's workspace")
        local, _ = batch.reopen(root, ref)
        generated = batch.generation(local)
        if args.operation == "submit" and args.position == "all":
            if args.phase != "setup" or not generated:
                raise Problem("all is available for the setup of a landed generation")
            return submit_setup(api, root, local, generated, args.file, claim, rec["session"], args.cents)
        if not generated or not 1 <= args.position <= len(generated["positions"]):
            raise Problem("unknown position in the landed generation")
        plan = generated["positions"][args.position - 1]
        if args.phase == "domain":
            sealed = batch.receipt(local, "setup")
            if not sealed or sealed["seal"] != claim["input"] or sealed["positions"][args.position - 1]["state"] != "ready":
                raise Problem("this domain position lacks a qualified setup handoff")
        if args.operation == "submit":
            return submit_jobs(api, root, local, plan, args.phase, args.file, claim, rec["session"], args.cents)
        return batch_evidence.record(root, local, plan, args.phase, batch.document(args.file), by=rec["session"],
                                     now=api.now(), view=batch_evidence.collector(), after=args.after)


def cli(api, root, args):
    try:
        result = execute(api, root, args)
    except (OSError, KeyError, TypeError, batch_evidence.project_evidence.job_setup.Problem) as exc:
        raise Problem(f"invalid batch input: {exc}") from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))
