"""Qualify the first owed live multi-PR run before changing ordinary admission."""
from __future__ import annotations

from pathlib import Path

import brief_batch as batch
import batch_evidence
import project_evidence
import project_pr
import run_common
from queue_settings import Problem


POLICY = Path("llm-dlc/loops/whole-brief-policy.json")


def enabled(api, root):
    path = root / POLICY
    if not path.is_file():
        return False
    raw = api.landed_bytes(root, str(POLICY))
    if raw != path.read_bytes():
        raise Problem("the whole-brief rollout policy differs from the committed queue line")
    record = batch.document(path)
    if record.get("schema") != "whole-brief-rollout/v1" or record.get("qualified") is not True:
        raise Problem("the whole-brief rollout policy lacks an accepted live qualification")
    return True


def ordinary(api, root, path, settings, *, proof=False):
    if settings.get("proofMode") or not path.is_file():
        return False
    home = api.watcher_root(root)
    if not (home / POLICY).is_file():
        return False
    text = path.read_text()
    if (settings.get("kind", "pull-requests") != "pull-requests" or
            settings.get("generateKind", "pull-requests") != "pull-requests" or
            not (proof or api.is_pull_request_list(text) or settings.get("kind") == "pull-requests")):
        return False
    urls = batch.urls(text)
    if len(urls) < 2 or api.enclosing_run(root, home) or not enabled(api, home):
        return False
    paths = {tuple(project_pr.identity(url)) for url in urls}
    return not any(tuple(Path(e.get("project", "")).parts[2:5]) in paths and e["state"] not in ("done", "removed")
                   for e in api.dead_letter.everywhere(api.read(home)))


def qualify(api, root, entry):
    ref = entry["wholeBrief"]
    folder, roster = batch.reopen(root, ref)
    gen = batch.generation(folder)
    setup = batch.receipt(folder, "setup")
    domain = batch.receipt(folder, "domain")
    if entry["state"] != "done" or not domain:
        raise Problem("the live gate awaits an ordinary multi-PR commission with a sealed domain result")
    if not gen or gen.get("origin") != "internal" or not setup or setup["input"] != gen["seal"] or domain["input"] != setup["seal"]:
        raise Problem("the live gate needs one internal generation and its two consuming handoffs")
    if ref.get("earlierClaims"):
        raise Problem("the live gate requires a healthy commission with one owner of each applicable phase")
    claims = ref.get("claims", {})
    sessions = {}
    for phase in batch.STAGES:
        claim = claims.get(phase)
        if not claim and phase == "setup" and setup["by"] == "queue":
            continue
        if not claim or not claim.get("landed"):
            raise Problem(f"the live {phase} phase lacks a landed owner")
        run = api.single_run.Run(root, claim["run"])
        actual = run.read()
        session = actual.get("session")
        owned = actual.get("queue") or {}
        published = batch.history(folder, phase)[-1]
        if (not session or not run_common.SESSION.fullmatch(session) or session != claim.get("session")
                or owned.get("phase") != phase or owned.get("wholeBrief", {}).get("revision") != ref["revision"]
                or owned.get("input") != claim["input"] or not actual.get("legs") or not actual["legs"][-1].get("ended")
                or api.landed_bytes(root, str(published.relative_to(root)), claim["landed"]) != published.read_bytes()):
            raise Problem(f"the live {phase} run, session and landed receipt must match the admission")
        costs = api.single_run.session_costs
        turns = costs.rows_of(costs.journal_path(run.dir))
        if {row.get("session") for row in turns} != {session}:
            raise Problem(f"the live {phase} phase lacks matching provider turn records")
        sessions[phase] = {"session": session, "run": run.name, "legs": len(actual["legs"]), "turns": len(turns),
                           "cost": costs.spent(run.dir), "landed": claim["landed"]}
    if len({r["session"] for r in sessions.values()}) != len(sessions):
        raise Problem("each live phase needs its own provider identity")
    owners = {r["run"] for r in sessions.values()}
    data = api.read(root)
    if any((e.get("generatorRun") or {}).get("run") in owners and e.get("runs")
           for e in api.dead_letter.everywhere(data)):
        raise Problem("a per-PR session was dispatched by this commission")
    case_jobs, sequence = [], []
    view = batch_evidence.collector()
    for plan, row in zip(gen["positions"], domain["positions"], strict=True):
        if plan["kind"] != "work" or row["state"] != "reviewed":
            continue
        ref_review = row["review"]
        report = batch.review_at(root, plan, ref_review)
        case = str(project_pr.folder(batch.pair_for(plan)))
        jobs = []
        for attempt in report.get("attempts", []):
            result = project_evidence.JobOutput(root, attempt["job"])
            labels = result.receipt["job"]["spec"].get("labels") or {}
            if (labels.get("proof-producer") == [sessions["domain"]["run"]] and labels.get("proof-line") == [case]
                    and labels.get("proof-generation") == [plan["inputKey"]] and result.receipt["status"] == "passed"
                    and attempt.get("receiptSha256") == batch.sha(result.raw)):
                jobs.append({"id": attempt["job"], "sha256": batch.sha(result.raw)})
        if jobs:
            batch_evidence.verified_review(root, plan, ref_review, view)
            case_jobs.append({"position": plan["position"], "url": plan["url"], "review": ref_review, "jobs": jobs})
            sequence.extend((e["at"], plan["position"]) for e in batch_evidence.events(folder, "domain", plan))
    if len({r["url"] for r in case_jobs}) < 2:
        raise Problem("two distinct runnable PRs need this domain owner's own collected jobs and verified reviews")
    order = [p for _, p in sorted(sequence)]
    if not any(p in order[:i - 1] and order[i - 1] != p for i, p in enumerate(order) if i >= 2):
        raise Problem("the domain row history must show interleaving or a return to a previous PR")
    return {"schema": "whole-brief-rollout/v1", "qualified": True, "commission": ref["revision"], "entry": entry["name"],
            "roster": roster["rosterSha256"], "phases": sessions, "cases": case_jobs, "workOrder": order,
            "perPRStarts": 0, "domainSeal": domain["seal"]}
