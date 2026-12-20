#!/usr/bin/env python3
"""Bind a bounded proof-workflow round to reconciled discovery receipts."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

import merge_discovery as discovery
from merge_provider import GitHub, Unavailable, digest, instant, utc
import effort_policy
import project_pr
import rounds
import agent_client
from writer_ledger import Ledger

ROOT = Path(__file__).resolve().parents[2]
POLICY = "merge-intake/v1"
POOLS = ("catch-up", "incoming", "evaluation", "novel")
CONSUMER = "stage-merge-wave"
ADVISORY = re.compile(r"\b(?:CVE-\d{4}-\d{4,}|GHSA-[a-z0-9]{4}(?:-[a-z0-9]{4}){2})\b", re.I)


def local(root, relative):
    path = Path(relative)
    resolved = (root / path).resolve()
    if path.is_absolute() or ".." in path.parts or not resolved.is_relative_to(root.resolve()):
        raise ValueError("an intake input must be a repository-relative path")
    return resolved


def hashed_file(root, ref):
    content = local(root, ref["path"]).read_bytes()
    if hashlib.sha256(content).hexdigest() != ref["sha256"]:
        raise ValueError(f"intake input changed: {ref['path']}")
    return content


def frozen_events(root, source):
    directory = local(root, source["directory"])
    journal = discovery.Journal(Path(":memory:"), writable=True)
    try:
        discovery.restore(journal, directory, source["digest"])
        events = journal.events()
        config = discovery.enrollment(events)["config"]
        repo = config["numericId"]
        for action in source.get("actions", []):
            actual = discovery.operator(journal, repo, action["action"], action["at"], action["reason"],
                                        action.get("start"), action.get("end"))
            if actual != action:
                raise ValueError("an operator decision does not follow the exported journal")
        return journal.events()
    finally:
        journal.close()


def snapshot(root, source, at):
    """Reopen the exported facts, including withdrawals of previous interval coverage."""
    return frozen_snapshot(root, source, at)[1]


def frozen_snapshot(root, source, at):
    """Keep the source observations and their roster on the same verified cut."""
    instant(at)
    events = frozen_events(root, source)
    start = discovery.enrollment(events)["config"]["start"]
    end = max((e["end"] for e in events if e.get("operation") == "reconcile" and e.get("end")), default=start)
    catalog = local(root, source["directory"]) / "catalog.json"
    return events, discovery.view(events, start, end, at, json.loads(catalog.read_bytes()) if catalog.exists() else None)


def state_dir(request):
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "in-the-loop" / request["stateName"]


def restore_state(root, request):
    directory = state_dir(request)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    counts = {}
    with (directory / "discovery.lock").open("a+") as lock, Ledger(directory / "events.sqlite") as ledger:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with ledger.transaction():
            for name, src in request["sources"].items():
                target = frozen_events(root, src)
                current = [json.loads(row[0]) for row in ledger.db.execute(
                    "SELECT payload FROM events WHERE json_extract(payload,'$.repository')=? ORDER BY seq", (target[0]["repository"],))]
                shared = min(len(current), len(target))
                if current[:shared] != target[:shared]:
                    raise ValueError("the frozen enrollment and this journal have diverged")
                for event in target[shared:]:
                    ledger.insert_event(event, [])
                counts[name] = len(target) - shared
    return counts


def resolved(root, source, row):
    """Recover the ordinary resolver's full comparison, including the original target tip."""
    source_detail = next((ref for ref in row["source"] if ref["key"].startswith("details/")), None)
    if not source_detail:
        raise ValueError("the observation lacks its original PR detail read")
    provider = None
    for tape in source.get("tapes") or [source["tape"]]:
        hashed_file(root, tape)
        candidate = GitHub(replay=local(root, tape["path"]))
        entry = candidate.tape["reads"].get(source_detail["key"])
        if entry and entry.get("at") == source_detail["at"] and digest(entry) == source_detail["sha256"]:
            provider = candidate
            break
    if provider is None:
        raise ValueError("supply the poll tape that produced the selected observation")
    _, repo_id, batch = source_detail["key"].split("/")
    repo = provider.repo(int(repo_id))
    details = provider.details(repo, [int(n) for n in batch.split(",")])
    if provider.refs[-1] != source_detail or row["identity"] != f"github:{repo_id}:{row['number']}":
        raise ValueError("the PR detail read belongs to a different observation")
    pr = next((p for p in details["rows"] if p and p["number"] == row["number"]), None)
    if not pr or not pr["merged"] or pr["mergedAt"] != row["mergedAt"]:
        raise ValueError("the source does not confirm the selected merge")
    before = len(provider.refs)
    pair = provider.resolved({**repo, "name": details["name"]}, pr)
    recorded = row["source"][row["source"].index(source_detail) + 1:]
    if (provider.refs[before:] != recorded or pair["url"] != project_pr.canonical(row["locator"])
            or pair["kind"] != "landed" or pair["submittedHead"] != row["head"] or pair["after"] != row["landing"]
            or {k: pair[k] for k in ("before", "after", "method")} != row["pin"]):
        raise ValueError("the source no longer reproduces the enrolled comparison")
    return pair


def checked_link(link):
    if not isinstance(link, dict) or set(link) != {
        "path", "sha256", "subscription", "enrollment", "merge", "observation", "comparison", "pool", "capCents"
    }:
        raise ValueError("a merge-intake position needs its frozen registration and discovery identities")
    if (not isinstance(link["path"], str) or not link["path"] or Path(link["path"]).is_absolute()
            or ".." in Path(link["path"]).parts or not re.fullmatch(r"github:[1-9][0-9]*", link["subscription"])
            or not re.fullmatch(re.escape(link["subscription"]) + r":[1-9][0-9]*", link["merge"])
            or any(not re.fullmatch(r"[a-f0-9]{64}", str(link[k])) for k in ("sha256", "enrollment", "observation", "comparison"))
            or link["pool"] not in POOLS or type(link["capCents"]) is not int or link["capCents"] < 0):
        raise ValueError("invalid merge-intake source, digest or wave allowance")
    return link


def select(root, request, position, rosters):
    source = request["sources"][position["repository"]]
    roster = rosters[position["repository"]]
    row = next((r for r in roster["rows"] if r["number"] == position["number"]), None)
    if row is None or row["consumerDisposition"] != "ready-for-assessment":
        why = row["consumerDisposition"] if row else "outside the reconciled enrollment"
        raise ValueError(f"{position['position']} cannot be released: {why}")
    if ADVISORY.search(row["title"]):
        raise ValueError("the advisory-linked change is assigned to maintainer review")
    pair = resolved(root, source, row)
    pool = position["pool"]
    allowance = request["allowanceCents"]
    if set(allowance) != set(POOLS) or any(type(n) is not int or n < 0 for n in allowance.values()):
        raise ValueError("allocate nonnegative integer cents to each of the four wave shares")
    origin = {"subscription": f"github:{roster['enrollment']['numericId']}", "enrollment": roster["enrollmentReceipt"],
              "merge": row["identity"], "observation": row["receipt"],
              "comparison": digest([pair["url"], pair["before"], pair["after"]]), "pool": pool,
              "capCents": allowance[pool]}
    return origin, pair


def registration(root, ref):
    raw = hashed_file(root, ref)
    request = json.loads(raw)
    if request.get("schema") != POLICY or not request.get("positions"):
        raise ValueError("unknown or empty merge-intake registration")
    if len({p["position"] for p in request["positions"]}) != len(request["positions"]):
        raise ValueError("a registered wave repeats a position")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", str(request.get("stateName", ""))):
        raise ValueError("the wave must name its private discovery enrollment store")
    if any(k in request for k in ("effortPolicy", "effortOverrides")) or any(
            "effortOverride" in p for p in request["positions"]):
        effort_policy.for_request(root, request)
    return request


def _position_settings(root, request, position, origin, roster, policy_cfg):
    """Resolve declared settings for a position, honoring explicit settings, tier, and per-work overrides."""
    observe_only = all(m.get("operation") == "observe" for m in position.get("members") or [{}])
    has_explicit = "settings" in position and position["settings"] is not None
    has_override = position.get("effortOverride") is not None
    matched = effort_policy.match_override(
        policy_cfg,
        repo_name=position.get("repository"),
        repo_key=roster["currentName"].lower(),
        identity=origin["merge"],
        number=position.get("number"),
        position=position.get("position"),
        subject_id=position.get("subject"),
    )
    tier = position.get("tier")
    if observe_only:
        return position.get("settings")
    if has_explicit and not matched and not tier:
        return position["settings"]
    if has_explicit:
        settings = {phase: dict(fields) for phase, fields in position["settings"].items()}
        if matched and matched.get("phases"):
            for phase, patch in matched["phases"].items():
                if phase in settings and "effort" in patch and patch["effort"] is not None:
                    if settings[phase].get("effort") != patch["effort"]:
                        raise ValueError(
                            f"position {position['position']}: settings.{phase}.effort ({settings[phase].get('effort')}) "
                            f"disagrees with effortOverride ({patch['effort']})"
                        )
        return settings
    if tier is None and not (matched and matched.get("tier")):
        if has_override:
            raise ValueError(
                f"position {position['position']}: supply `settings` or a base `tier` alongside `effortOverride`"
            )
        return None
    base_tier = tier or matched["tier"]
    return effort_policy.position_settings(root, policy_cfg, base_tier, override=matched)


def declaration(root, path):
    content = local(root, path).read_bytes()
    ref = {"path": str(path), "sha256": hashlib.sha256(content).hexdigest()}
    request = registration(root, ref)
    policy_cfg = effort_policy.for_request(root, request)
    rosters = {name: snapshot(root, src, request["at"]) for name, src in request["sources"].items()}
    out = {k: request[k] for k in ("parent", "round", "decision", "accepts", "requires", "views", "policy") if k in request}
    out["positions"] = []
    for p in request["positions"]:
        if not p.get("question") or not p.get("control") or not p.get("scope"):
            raise ValueError("each selected position needs its question, preservation control and scope")
        origin, pair = select(root, request, p, rosters)
        resolved_settings = _position_settings(root, request, p, origin, rosters[p["repository"]], policy_cfg)
        entry = {k: p[k] for k in ("position", "members", "after") if k in p}
        if resolved_settings is not None:
            entry["settings"] = resolved_settings
        out["positions"].append({**entry,
                                 "url": pair["url"], "revisions": {"parent": pair["before"], "fix": pair["after"]},
                                 "mergeIntake": {**ref, **origin}})
    return rounds.declared(out)


def reopen(root, plan, member):
    link = checked_link(member["mergeIntake"])
    request = registration(root, link)
    if (request["parent"], str(request["round"])) != (plan["parent"], str(plan["round"])):
        raise ValueError("the intake registration belongs to a different family or wave")
    if declaration(root, link["path"])["planSha256"] != plan["planSha256"]:
        raise ValueError("the wave changed the registered positions, evidence view or phase settings")
    p = next((p for p in request["positions"] if p["position"] == member["position"]), None)
    if not p:
        raise ValueError("the intake registration lacks this wave position")
    source = request["sources"][p["repository"]]
    origin, pair = select(root, request, p, {p["repository"]: snapshot(root, source, request["at"])})
    if (any(link[k] != v for k, v in origin.items()) or pair["url"] != project_pr.canonical(member["url"])
            or member["revisions"] != {"parent": pair["before"], "fix": pair["after"]}):
        raise ValueError("the selected wave member differs from its registered discovery receipt")
    why = live_gate(root, link)
    if why:
        raise ValueError(why)
    return pair


def live_gate(root, link):
    """Check a subsequent pause, reservation, open interval or corrected observation before a launch."""
    try:
        request = registration(root, link)
        database = state_dir(request) / "events.sqlite"
        journal = discovery.Journal(database)
        try:
            events = journal.events(int(link["subscription"].split(":")[1]))
        finally:
            journal.close()
        first = discovery.enrollment(events)
        if first["id"] != link["enrollment"]:
            return "restore the registered discovery enrollment before admission"
        end = max((e["end"] for e in events if e.get("operation") == "reconcile" and e.get("end")), default=None)
        if not end:
            return "the enrollment has no reconciled merge interval"
        view = discovery.view(events, first["config"]["start"], end, utc())
        row = next((r for r in view["rows"] if r["identity"] == link["merge"]), None)
        if not row or row["receipt"] != link["observation"]:
            return "merge observation superseded or absent; register the current comparison"
        if row["consumerDisposition"] != "ready-for-assessment":
            return "merge admission is " + row["consumerDisposition"]
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error) as exc:
        return f"the current intake registration or enrollment cannot be read: {exc}"
    return None


def existing(root, pair, assessment, origin, entries, publication):
    """A feed subscription may follow work another submitter already owns without taking its run."""
    request = {**pair, **({"assessment": assessment} if assessment else {})}
    for variant in (None, "landed"):
        case = project_pr.folder({**request, **({"variant": variant} if variant else {})})
        path = root / case / "comparison.json"
        if not path.is_file():
            continue
        recorded = json.loads(path.read_bytes())
        if any(recorded.get(k) != request.get(k) for k in ("url", "kind", "before", "after", "assessment")):
            continue
        owner = next((e for e in entries if e.get("project") == str(case) and e.get("state") != "removed"), None)
        source = {}
        if recorded.get("mergeIntake") == origin:
            if not owner or owner["state"] != "done" or "source-handoff" not in owner.get("done", []):
                return None
            # A source-only submission can publish synchronously, before the round binds a family.
            import project_review
            if not project_review.published_scope(path.parent, recorded):
                raise ValueError("the completed source handoff does not verify against its registration")
            source["sourceReviewSha256"] = hashlib.sha256((path.parent / "review.json").read_bytes()).hexdigest()
        seen = publication(str(case))
        if owner or seen:
            return {"case": str(case), "entry": (owner or {}).get("name"), "generation": (owner or {}).get("generation"),
                    "publication": seen, "subscription": origin["subscription"], "newStarts": 0, **source}
    return None


def effort_at(root, entry, stage):
    """Freeze a stage choice against the evidence available before its first expensive turn."""
    member = entry["member"]
    link = member["mergeIntake"]
    request = registration(root, link)
    selected = next(p for p in request["positions"] if p["position"] == member["position"])
    case = root / entry["project"]
    pair = json.loads((case / "comparison.json").read_bytes())
    subject = digest([link["comparison"], selected["question"], selected["control"]])
    relative = Path(entry["project"]) / "assembly" / entry["generation"] / f"effort-{stage}.json"
    settings = member["settings"][stage]
    client = settings.get("client") or ("claude" if stage == "setup" else None)
    try:
        invocation = agent_client.plan(client, settings["model"], settings["effort"])
    except agent_client.Problem as exc:
        raise ValueError(f"unsupported intake invocation: {exc}") from exc
    evidence = {"merge": link["observation"], "routing": pair.get("routingSha256")}
    if stage in ("setup", "domain"):
        content = (case / "plan.json").read_bytes()
        plan = json.loads(content)
        if plan.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}:
            raise ValueError("the phase needs its own revision-bound plan")
        evidence["plan"] = hashlib.sha256(content).hexdigest()
    if stage == "domain":
        raw = (case / "handoff.json").read_bytes()
        handoff = json.loads(raw)
        if (handoff.get("revisions") != plan["revisions"] or not handoff.get("tasks")
                or any(t.get("jobStatus") != "passed" or not t.get("jobReceiptSha256") for t in handoff["tasks"])):
            raise ValueError("return the missing side-specific deployment or role receipt to setup")
        evidence["handoff"] = hashlib.sha256(raw).hexdigest()
    prior = root / relative
    if prior.is_file():
        old = json.loads(prior.read_bytes())
        if (old["subject"] != subject or old["selectedInvocation"] != invocation or old["evidence"] != evidence
                or old["wave"] != link["sha256"]):
            raise ValueError("a previous launch decision on this generation has different evidence or settings")
        return relative, old
    directory = root / project_pr.folder({k: pair[k] for k in ("url", "before", "after", "kind", "variant") if k in pair})
    paths = sorted([*directory.glob("assembly/*/effort-*.json"), *directory.glob("assessments/*/assembly/*/effort-*.json")])
    history = [json.loads(p.read_bytes()) for p in paths]
    past = [d for d in history if d.get("subject") == subject]
    arm = selected.get("arm") or request.get("arm")
    assessment = pair.get("assessment")
    policy_cfg = effort_policy.for_request(root, request)

    def _same_arm(decision):
        if arm is not None or decision.get("arm") is not None:
            return decision.get("arm") == arm
        if (decision.get("wave") != link["sha256"]
                and decision.get("assessment") != assessment
                and decision.get("policyConfig") is not None
                and decision.get("policyConfig") != policy_cfg["configRef"]):
            return False
        return True

    def _matches_gen(decision):
        if decision.get("stage") != "generate" or decision.get("wave") != link["sha256"]:
            return False
        if "assessment" in decision and decision.get("assessment") != assessment:
            return False
        if arm is not None or decision.get("arm") is not None:
            return decision.get("arm") == arm
        return True

    gen = next((d for d in past if _matches_gen(d)), None)
    if stage == "domain" and gen is None:
        raise ValueError("recover the initial generation effort receipt before domain admission")

    legacy_v1 = (
        policy_cfg["policy"] == effort_policy.LEGACY_POLICY
        or (gen is not None and gen.get("policy") == effort_policy.LEGACY_POLICY)
    )
    requested_settings = (selected.get("settings") or {}).get(stage) or settings
    if legacy_v1:
        increased = [d for d in past if d.get("automaticIncrease")]
        increase = (stage == "domain" and gen is not None and agent_client.EFFORTS.index(invocation["effort"])
                    > agent_client.EFFORTS.index(gen["selectedInvocation"]["effort"]))
        if increase and (len(increased) >= 2 or any(d["evidence"].get("handoff") == evidence["handoff"] for d in increased)):
            raise ValueError("automatic effort increase withheld: the subject needs new deployment evidence and has at most two increases")
        return relative, {"schema": "merge-intake-effort/v1", "policy": effort_policy.LEGACY_POLICY, "subject": subject,
                          "stage": stage, "wave": link["sha256"], "observation": link["observation"], "at": utc(),
                          "question": selected["question"], "control": selected["control"], "scope": selected["scope"],
                          "revisions": {"parent": pair["before"], "fix": pair["after"]}, "requested": requested_settings,
                          "selectedInvocation": invocation, "evidence": evidence, "evidenceCutoff": request["at"],
                          "reason": selected["effortBasis"][stage], "automaticIncrease": increase,
                          "increasesForSubject": len(increased) + int(increase), "priorDecision": digest(gen) if increase else None}

    arm_past = [d for d in past if _same_arm(d)]
    increased = [d for d in arm_past if d.get("automaticIncrease")]
    matched_override = effort_policy.match_override(
        policy_cfg,
        repo_name=selected.get("repository"),
        identity=link.get("merge"),
        number=selected.get("number"),
        position=selected.get("position"),
        subject_id=selected.get("subject"),
    )
    stage_override = None
    if matched_override and (matched_override.get("tier") is not None or stage in (matched_override.get("phases") or {})):
        stage_override = {
            "source": matched_override["source"],
            "reason": matched_override["reason"],
            **({"targets": matched_override["targets"]} if matched_override.get("targets") else {}),
            **({"tier": matched_override["tier"]} if matched_override.get("tier") is not None else {}),
            **({"phase": matched_override["phases"][stage]} if stage in (matched_override.get("phases") or {}) else {}),
        }

    same_stage = sorted(
        (d for d in arm_past if d.get("stage") == stage),
        key=lambda d: (
            d.get("phaseAttempt") if isinstance(d.get("phaseAttempt"), int)
            else (1 if not d.get("automaticIncrease") and not d.get("priorDecision") else 2),
            d.get("at", ""),
        ),
    )
    first_for_stage = same_stage[0] if same_stage else None
    increase = (
        first_for_stage is not None
        and stage_override is None
        and agent_client.EFFORTS.index(invocation["effort"])
            > agent_client.EFFORTS.index(first_for_stage["selectedInvocation"]["effort"])
    )
    prior_handoffs = {d["evidence"]["handoff"] for d in same_stage if (d.get("evidence") or {}).get("handoff")}
    if increase and (len(increased) >= 2 or not evidence.get("handoff") or evidence["handoff"] in prior_handoffs):
        raise ValueError("automatic effort increase withheld: the subject needs new deployment evidence and has at most two increases")
    basis = (selected.get("effortBasis") or {}).get(stage) or (
        stage_override["reason"] if stage_override else f"{policy_cfg['policy']} {stage} decision"
    )
    return relative, {"schema": "merge-intake-effort/v1", "policy": policy_cfg["policy"],
                      "policyConfig": policy_cfg["configRef"], "subject": subject,
                      "assessment": assessment, **({"arm": arm} if arm is not None else {}),
                      "stage": stage, "phaseAttempt": len(same_stage) + 1,
                      "wave": link["sha256"], "observation": link["observation"], "at": utc(),
                      "question": selected["question"], "control": selected["control"], "scope": selected["scope"],
                      "revisions": {"parent": pair["before"], "fix": pair["after"]}, "requested": requested_settings,
                      "selectedInvocation": invocation, "evidence": evidence, "evidenceCutoff": request["at"],
                      "reason": basis, "automaticIncrease": increase,
                      "increasesForSubject": len(increased) + int(increase),
                      "priorDecision": digest(first_for_stage) if increase else None,
                      "operatorOverride": bool(stage_override),
                      **({"override": stage_override} if stage_override else {})}


def issue(ledger, plan):
    aggregate = f"{plan['parent']}/{plan['round']}"
    ident = digest([POLICY, aggregate, plan["planSha256"]])
    return ledger.issue(POLICY, ident, "MergeWaveRequested", aggregate, plan, [CONSUMER], expected=0)


def deliver(ledger, command, stage, *, clock=None, interrupt=None):
    """Stage once through the normal queue. A restart reoffers the identical declaration."""
    if command["state"] == "completed":
        return command["answer"]
    event = ledger.lookup(command=command["id"])[0]
    lease = ledger.claim(CONSUMER, event=event["id"], seconds=120, now=clock)
    if lease is None:
        return {"state": "waiting", "command": command["id"]}
    plan = command["payload"]
    try:
        response = stage(plan)
        if response.get("planSha256") != plan["planSha256"] or not response.get("declaration"):
            raise ValueError("the queue acknowledged a different wave")
    except Exception as exc:
        ledger.settle(lease, "retry", {"reason": str(exc)}, now=clock)
        raise
    if interrupt:
        interrupt()
    answer = {"state": "staged", "parent": plan["parent"], "round": plan["round"],
              "planSha256": plan["planSha256"], "command": command["id"], "declaration": response["declaration"]}
    with ledger.transaction():
        if not ledger.settle(lease, "done", answer, now=clock):
            raise ValueError("the staging lease expired; reconcile the same command")
        ledger.answer(command["id"], "completed", answer)
    return answer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("restore", "plan", "stage"):
        cli = subs.add_parser(action)
        cli.add_argument("registration", type=Path, help="repository-relative frozen wave registration")
        if action == "stage":
            cli.add_argument("--state", type=Path, required=True, help="private intake ledger directory")
    args = parser.parse_args(argv)
    try:
        if args.action == "restore":
            raw = local(ROOT, args.registration).read_bytes()
            req = registration(ROOT, {"path": str(args.registration), "sha256": hashlib.sha256(raw).hexdigest()})
            print(json.dumps(restore_state(ROOT, req), indent=2))
            return 0
        plan = declaration(ROOT, args.registration)
        if args.action == "plan":
            print(json.dumps(plan, indent=2))
            return 0
        import brief_queue
        import round_handoff
        import tempfile
        def stage(selected):
            with tempfile.NamedTemporaryFile(mode="w+", suffix=".json", dir=args.state) as f:
                json.dump(selected, f)
                f.flush()
                return round_handoff.delegate(brief_queue, ROOT, Path(f.name))
        with Ledger(args.state / "intake.sqlite") as ledger:
            answer = deliver(ledger, issue(ledger, plan), stage)
        print(json.dumps(answer, indent=2))
        return 0 if answer["state"] == "staged" else 3
    except (ValueError, OSError, KeyError, Unavailable, sqlite3.Error, rounds.Problem) as exc:
        print(f"merge intake: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
