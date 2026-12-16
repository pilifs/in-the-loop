"""Recheck the factory's phase invocation choices. No model responses enter this comparison."""
import json
import re
import sys

import agent_client
from proof_line import STAGES, digest as event_key
from . import ROOT, digest, encode, phase_replay
from .capture import LocalTree
from viewer_snapshot import job_history
from viewer_snapshot.snapshot_inventory import Audit

EVENT = re.compile(r"(verification/projects/.+)/assembly/([0-9a-f]{64})/([0-9a-f]{64})\.json")


def _bytes_at(git, path, current, expected):
    """Setup or domain work can replace a handoff or plan after launch. Require exact bytes at this path."""
    if current and digest(current) == expected:
        return git.sha, current
    revisions = git._git_text("--literal-pathspecs", "log", "-32", "--format=%H", git.sha, "--", path)
    for rev in revisions.splitlines():
        prior = LocalTree(ROOT, rev).read_many([path]).get(path)
        if prior and digest(prior) == expected:
            return rev, prior
    return None


def read(git, *, all_handoffs=False):
    paths = git.list_paths("verification/projects")
    events = {path: m.groups() for path in paths if (m := EVENT.fullmatch(path))}
    groups = {}
    raw_events = git.read_many(list(events))
    if raw_events.keys() != events.keys():
        raise ValueError("incomplete phase journal")
    for path, raw in raw_events.items():
        case, generation, key = events[path]
        e = json.loads(raw)
        stage, action = e["stage"], e["action"]
        if (e["schema"] != "proof-line-event/v1" or e["generation"] != generation or e["case"] != case
                or event_key([e["producer"], stage, action, e.get("operation")]) != key):
            raise ValueError(f"invalid phase event at {path}")
        if action not in ("start", "finish", "freeze"):
            continue
        group = groups.setdefault((case, generation), {})
        if (stage, action) in group or stage not in STAGES:
            raise ValueError(f"ambiguous {stage} {action} at {path}")
        group[stage, action] = (path, e)
    if not groups:
        raise ValueError("missing phase starts")
    for group in groups.values():
        stages = [stage for stage in STAGES if (stage, "start") in group]
        domain = group.get(("domain", "start"))
        expected = STAGES[:len(stages)]
        if domain and domain[1].get("reusedSetup") is True:
            expected = ("generate", "domain")
        if not stages or tuple(stages) != expected or any(s not in stages for s, _ in group):
            raise ValueError("missing phase start or predecessor")
    if len({generation for _, generation in groups}) != len(groups):
        raise ValueError("one generation belongs to several comparisons")
    wanted = set()
    for case, generation in groups:
        base = f"{case}/assembly/{generation}"
        wanted.update(f"{base}/effort-{s}.json" for s in STAGES)
        wanted.add(f"{base}/brief.md")
        wanted.update(f"{case}/{p}.json" for p in ("comparison", "routing", "plan", "handoff"))
    cases = {case for case, _ in groups}
    for p in paths:
        case, sep, name = p.partition("/plan-revisions/")
        if sep and case in cases and re.fullmatch(r"frozen\.json|[0-9]+\.plan\.json", name):
            wanted.add(p)
    blobs = git.read_many(sorted(wanted.intersection(paths)))
    plans = {}
    for p, raw in blobs.items():
        if p.endswith("/plan.json") or "/plan-revisions/" in p:
            case = p.partition("/plan-revisions/")[0].removesuffix("/plan.json")
            plans[case, digest(raw)] = p
    jobs, handoffs = set(), {}
    for (case, generation), group in groups.items():
        for stage in ("setup", "domain"):
            if not (began := group.get((stage, "start"))):
                continue
            expected = (began[1].get("launchChoice") or {}).get("planSha256")
            if expected and (case, expected) not in plans:
                path = f"{case}/plan.json"
                earlier = _bytes_at(git, path, blobs.get(path), expected)
                if earlier:
                    revision, raw = earlier
                    plans[case, expected] = revision, path
                    blobs[revision, path] = raw
        domain = group.get(("domain", "start"))
        if not domain or not (all_handoffs or domain[1].get("intakeEffortSha256") or domain[1].get("launchChoice")):
            continue
        path = f"{case}/handoff.json"
        found = _bytes_at(git, path, blobs.get(path), domain[1]["handoffSha256"])
        if found:
            revision, raw = found
            bound = json.loads(raw)
            handoffs[generation] = revision, bound
            jobs.update(task["job"] for task in bound["tasks"])
    receipts, audit = {}, Audit()
    for batch, refs in job_history.reconciled(git, audit, only=jobs):
        for key, (_, result) in batch.items():
            if result and result["status"] == "passed":
                receipts[key] = {src["sha256"] for ref in refs[key] if (src := audit.inputs[ref])["format"] in job_history.RESULT}
    return groups, blobs, plans, handoffs, receipts


def invoke(request, stage, effort=None):
    client = request.get("client") or ("claude" if stage == "setup" else None)
    try:
        return agent_client.plan(client, request["model"], effort or request["effort"])
    except agent_client.Problem as exc:
        raise ValueError(f"unsupported {stage} invocation: {exc}") from exc


def setup_tasks(generation, start, pair, handoffs, receipts, path):
    revs = dict(parent=pair["before"], fix=pair["after"])
    if generation not in handoffs:
        return dict(gap="launch handoff unavailable")
    revision, bound = handoffs[generation]
    if (bound["revisions"] != revs or bound["url"] != pair["url"] or not bound["tasks"]
            or [t["receiptKey"] for t in bound["tasks"]] != start["receiptKeys"]
            or any(t["jobStatus"] != "passed" or not t["jobReceiptSha256"] for t in bound["tasks"])):
        raise ValueError(f"handoff differs at {path}")
    if any(t["jobReceiptSha256"] not in receipts.get(t["job"], ()) for t in bound["tasks"]):
        return dict(gap="matching collected task receipt unavailable")
    return dict(handoffRevision=revision, handoffSha256=start["handoffSha256"],
                tasks=[dict(job=t["job"], sha256=t["jobReceiptSha256"]) for t in bound["tasks"]])


def baseline(case, generation, group, stage, blobs, plans, handoffs, receipts, *, cost=None):
    path, start = group[stage, "start"]
    base = f"{case}/assembly/{generation}"
    row = dict(case=case, generation=generation, stage=stage, start=path, run=start["producer"],
               toolRevision=start["toolRevision"], finish=None)
    if start.get("reusedSetup") is True:
        pair = json.loads(blobs[f"{case}/comparison.json"])
        if stage != "domain" or (pair.get("setup") or {}).get("created") is not False:
            raise ValueError(f"unconfirmed setup reuse at {path}")
        row["reusedSetup"] = True
    if end := group.get((stage, "finish")):
        if any(start[k] != end[1][k] for k in ("producer", "toolRevision", "profile")):
            raise ValueError(f"unrelated phase finish at {end[0]}")
        row["finish"] = end[0]
    if stage != "generate":
        brief = f"{base}/brief.md"
        freeze = group.get(("generate", "freeze"))
        if not freeze or brief not in blobs:
            return dict(row, gap="missing frozen brief")
        sha = digest(blobs[brief])
        if (sha != start["briefSha256"] or sha != freeze[1]["briefSha256"]
                or freeze[1]["producer"] != group["generate", "start"][1]["producer"]):
            raise ValueError(f"frozen question differs at {path}")
        row.update(brief=brief, briefSha256=sha)
    if (not cost and "launchChoice" not in start
            and not start.get("intakeEffortReceipt") and not start.get("intakeEffortSha256")):
        return dict(row, gap="no recorded invocation")
    pair = json.loads(blobs[f"{case}/comparison.json"])
    revs = dict(parent=pair["before"], fix=pair["after"])
    if "launchChoice" in start:
        choice = start["launchChoice"]
        requested = choice["requested"]
        if (choice["schema"] != "proof-launch-choice/v1" or set(requested) != {"client", "model", "effort"}
                or not requested["client"] or stage == "generate" and choice["planSha256"] is not None
                or invoke(requested, stage) != choice["selectedInvocation"] or cost is not None
                or start.get("intakeEffortReceipt") or start.get("intakeEffortSha256")):
            raise ValueError(f"launch choice does not reproduce at {path}")
        row.update(launchChoice=event_key(choice), requested=requested, invocation=choice["selectedInvocation"])
        evidence = dict(plan=choice["planSha256"], handoff=start.get("handoffSha256"))
    elif cost is not None:
        if start.get("intakeEffortReceipt") or start.get("intakeEffortSha256"):
            raise ValueError("two invocation sources for the same start")
        original = {k: cost[k] for k in ("client", "model", "effort")}
        if invoke(original, stage) != original:
            raise ValueError(f"watcher invocation differs at {path}")
        row.update(cost=cost, requested=original, invocation=original)
        if stage != "generate":
            row.update(plan=f"{case}/plan.json", planRevision=cost["baseCommit"], planSha256=cost["planSha256"])
        evidence = dict(handoff=start.get("handoffSha256"))
    else:
        effort = f"{base}/effort-{stage}.json"
        if effort not in blobs:
            return dict(row, gap="missing effort receipt")
        decision = json.loads(blobs[effort])
        evidence = decision["evidence"]
        member = pair["mergeIntake"]
        if (start["intakeEffortReceipt"] != effort or start["intakeEffortSha256"] != event_key(decision)
                or decision["schema"] != "merge-intake-effort/v1" or decision["stage"] != stage
                or decision["wave"] != member["sha256"] or decision["revisions"] != revs
                or not decision["observation"] == member["observation"] == evidence["merge"]
                or not evidence["routing"] == pair["routingSha256"] == event_key(json.loads(blobs[f"{case}/routing.json"]))
                or invoke(decision["requested"], stage) != decision["selectedInvocation"]):
            raise ValueError(f"launch decision does not reproduce at {effort}")
        row.update(effortReceipt=effort, requested=decision["requested"], invocation=decision["selectedInvocation"])
    if stage != "generate" and not cost:
        plan = plans.get((case, evidence["plan"]))
        if not plan:
            return dict(row, gap="launch plan unavailable")
        if json.loads(blobs[plan])["revisions"] != revs:
            raise ValueError(f"plan belongs to another revision pair at {plan}")
        if isinstance(plan, tuple):
            row["planRevision"], plan = plan
        row.update(plan=plan, planSha256=evidence["plan"])
    if stage == "domain":
        if start["handoffSha256"] != evidence["handoff"]:
            raise ValueError(f"handoff digest differs at {path}")
        row.update(setup_tasks(generation, start, pair, handoffs, receipts, path))
        if row.get("gap"):
            return row
    row["contextSha256"] = event_key(start)
    return row


def compare(rows, phase, effort, generation, replacement):
    return phase_replay.compare(rows, phase, effort, generation, replacement, invoke)


def run(args, offline):
    if not re.fullmatch("[0-9a-f]{40}", args.rev):
        raise ValueError("supply an exact factory commit")
    if args.brief and (not args.generation or args.effort or args.stage):
        raise ValueError("a replacement brief needs just --generation and --brief")
    if bool(args.stage) != bool(args.effort):
        raise ValueError("choose both --stage and --effort")
    phase = "setup" if args.brief else args.stage
    replacement = None
    if args.brief:
        raw = args.brief.read_bytes()
        if not raw.strip():
            raise ValueError("empty replacement brief")
        replacement = digest(raw)
    groups, blobs, plans, handoffs, receipts = read(LocalTree(ROOT, args.rev))
    sys.addaudithook(offline)
    baselines = [baseline(case, gen, group, stage, blobs, plans, handoffs, receipts)
                 for (case, gen), group in sorted(groups.items()) for stage in STAGES if (stage, "start") in group]
    rows, summary = compare(baselines, phase, args.effort, args.generation, replacement)
    chosen = [r for r in rows if r["generation"] == args.generation]
    if args.generation and not any(not phase or r["stage"] == phase and r["outcome"] in ("fresh", "preserved") for r in chosen):
        raise ValueError("choose a recorded generation with the requested phase and its inputs")
    report = dict(schema="factory-phase-review/v1", revision=args.rev, generation=args.generation, stage=phase,
                  effort=args.effort, replacementBriefSha256=replacement, rows=rows, summary=summary)
    sha = digest(encode(report))
    if args.expect and args.expect != sha:
        raise ValueError("phase report differs from the supplied pin")
    if args.html:
        from . import files, phase_page
        files.put(args.html, phase_page.render(report, sha).encode())
    if args.json:
        print(encode(report).decode())
    else:
        print(f"{len(rows)} launches across {len(groups)} generations · {summary['invocations']} invocation choices reproduced")
        print(f"{summary['keptPlans']} launches using retained plan versions · {summary['tasks']} linked tasks")
        print(" · ".join(f"{summary['counts'].get(k, 0)} {k}" for k in ("preserved", "fresh", "dependent", "unknown")))
        for gap, count in summary["gaps"].items():
            print(f"  {count} {gap}")
        for r in chosen or [r for r in rows if r["run"] == summary["first"]]:
            detail = r.get("blockedBy") or r.get("gap")
            if r["outcome"] == "fresh":
                detail = ("brief changed" if replacement else
                          f"effort {r['invocation']['effort']} → {r['proposed']['effort']}")
            print(f"{r['stage']} · {r['run']} · {r['outcome']}" + (f" · {detail}" if detail else ""))
            if r.get("handoffRevision") and r["handoffRevision"] != args.rev:
                print("  Original handoff at", r["handoffRevision"])
        print(f"{summary['finishes']} matching historical phase finishes. No provider response replayed.")
        print("Report SHA-256", sha)
    return 0
