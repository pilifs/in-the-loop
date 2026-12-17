"""Trace a worker policy change to published JVM observations and their setup jobs."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import PORTABLE, budget_forks, bundle, digest, encode, files, projection
from .dependencies import Index, Projection, STATES

EVIDENCE = "factory-question-links/v1"
REUSE = "factory-question-origins/v1"
SCOPES = ("original", "refuted", "all", "purposes")


def arguments(p):
    p.add_argument("history", type=Path, help="original private time history")
    p.add_argument("receipt", type=Path, help="time review to reproduce")
    p.add_argument("--evidence", nargs=2, metavar=("FILE", "SHA256"), required=PORTABLE,
                   help="read the question links against an independent pin")
    if not PORTABLE:
        p.add_argument("--against-git", action="store_true", help="rebuild job and question evidence locally")
        p.add_argument("--follow-reuse", action="store_true", help="import earlier registrations and measuring jobs")
        p.add_argument("--save-evidence", type=Path, help="save the private projection from Git")
    p.add_argument("--protect", choices=SCOPES, default="original", help="keep the cited worker requests for this scope")
    p.add_argument("--save", type=Path, help="write the selected time receipt for verify or recheck")
    p.add_argument("--html", type=Path, help="compare all four choices and inspect original observations offline")
    p.add_argument("--json", action="store_true", help="show the full deterministic review")
    p.add_argument("--expect", help="require this digest of the question review")
    p.add_argument("--check", action="store_true", help="fail on any blocked link or unexpected time decision")
    p.add_argument("--require-all", action="store_true", help="also fail on any unassessed question")


def _links(row):
    yield row
    yield from row["tasks"]
    if "measured" in row:
        yield row["measured"]


def _dependencies(row):
    return {link["job"] for link in _links(row)}


def _check_origin(row, schema):
    if "registration" in row or "measured" in row:
        if schema != REUSE or ("registration" in row and "measured" in row):
            raise ValueError("unexpected earlier observation")
        if "measured" in row:
            if row["measured"]["job"] == row["job"]:
                raise ValueError("a job cannot reuse itself")
            for k in ("key", "runtimeSha256", "executionSha256"):
                bundle.unhex(row["measured"][k])
        else:
            origin = row["registration"]
            bundle.unhex(origin["planSha256"])
            if (type(origin["revision"]) is not int or origin["revision"] < 1
                    or origin["path"] != f"{origin['case']}/plan-revisions/{origin['revision']}.plan.json"):
                raise ValueError("inconsistent original registration")


def _bind(evidence, original):
    if (evidence["schema"] not in (EVIDENCE, REUSE) or evidence["revision"] != original["revision"]
            or evidence["historySha256"] != original["historySha256"]):
        raise ValueError("question evidence belongs to another job history")
    inventory = evidence["inventory"]
    cases = [m["case"] for m in inventory]
    if not cases or cases != sorted(set(cases)):
        raise ValueError("missing, unordered or repeated review")
    time = {r["id"]: r for r in original["rows"]}
    jobs = {}
    rows = iter(evidence["rows"])
    for item in inventory:
        bundle.unhex(item["sha256"])
        if len(item["ids"]) != len(set(item["ids"])):
            raise ValueError("duplicate question in one review")
        for key in item["ids"]:
            row = next(rows, None)
            if not row or (row["case"], row["reviewSha256"], row["id"]) != (item["case"], item["sha256"], key):
                raise ValueError("question differs from review inventory")
            if row["gap"] is not None:
                if not isinstance(row["gap"], str) or not row["gap"]:
                    raise ValueError("invalid question evidence gap")
                continue
            if (row["evidenceClass"] != "finite original JVM" or not row["tasks"]
                    or any(set(row[k]) != {"parent", "fix"} for k in ("revisions", "expected", "sides"))):
                raise ValueError("unsupported question evidence")
            for k in ("planSha256", "handoffSha256", "observationsSha256", "executionSha256"):
                bundle.unhex(row[k])
            outcomes = {s["outcome"] for s in row["sides"].values()}
            if (not outcomes <= {"matched", "unexpected difference"}
                    or row["verdict"] != ("refuted" if "unexpected difference" in outcomes else "established")):
                raise ValueError("question verdict differs from cited outcomes")
            _check_origin(row, evidence["schema"])
            for link in _links(row):
                job = link["job"]
                if not isinstance(job, str) or job not in time:
                    raise ValueError(f"question {key} cites an unknown job in this history: {job}")
                decision = time[job]
                fact = decision["evidence"]
                projection.check_result(fact)
                sources = fact.get("sources") or ()
                paths = {s["path"] for s in sources if s["path"].endswith("/result.json")
                         and s["sha256"] == link["receiptSha256"]}
                if (not paths or not any(s["path"].endswith("/index.json") for s in sources)
                        or fact.get("status") != "passed"):
                    raise ValueError(f"missing matching collected pass for {job}")
                jobs[job] = dict(receipt=min(paths), receiptSha256=link["receiptSha256"], purpose=fact["purpose"],
                                 sourceCommit=fact["sourceCommit"], wall=fact["wall"], changed=decision["open"],
                                 before=decision["before"].get("timeout"), after=decision["after"].get("timeout"),
                                 crossed=any(s["crossed"] for s in decision["steps"]))
    if any(True for _ in rows) or not evidence["rows"]:
        raise ValueError("unexpected or empty question range")
    return jobs


class _Study:
    """Job names are strings. Each integer is one question occurrence in inventory order."""

    def __init__(self, jobs, rows):
        self.jobs = tuple(jobs)
        gaps = [i for i, row in enumerate(rows) if row["gap"]]
        nodes = {job: dict(needs=[]) for job in jobs}
        for i, row in enumerate(rows):
            nodes[i] = dict(needs=[] if row["gap"] else sorted(_dependencies(row)))
        self.index = Index(nodes)
        self.refuted, self.measured, outputs = [], [], []
        for i, row in enumerate(rows):
            primary = []
            if not row["gap"]:
                primary.append(row["job"])
                if "measured" in row:
                    donor = row["measured"]["job"]
                    self.measured.append(donor)
                    primary.append(donor)
                if row["verdict"] == "refuted":
                    self.refuted.append(i)
            # Reachability includes the full setup. Only the qualification
            # and its original measurement count as direct worker changes.
            outputs.append((self.index.indices(primary), [self.index.ids[i]], row.get("verdict") == "refuted"))

        self.projection = Projection(self.index, outputs, gaps)

    def protection(self, changed):
        return (self.index.required(range(self.projection.count)) & changed,
                self.index.required(self.refuted) & changed)

    def availability(self, report):
        decisions = {row["id"]: row for row in report["rows"]}
        changed, missing = set(), []
        for job in self.jobs:
            row = decisions.get(job)
            if row and row["open"]:
                changed.add(job)
            elif not row or not row.get("recordedRequest") or row["recordedRequest"] != row.get("candidateRequest"):
                missing.append(job)
        _, result = self.projection.trial(changed, missing)
        codes, counts = result["states"], result["counts"]
        summary = dict(available=codes.count("A"), blocked=codes.count("B"), unknown=codes.count("U"),
                       blockedRefutations=counts["tagged"], setupOnly=counts["indirect"],
                       openJobs=report["summary"]["open"], unexpected=report["summary"]["unexpected"])
        if self.measured:
            summary["changedMeasurements"] = sum(job in changed for job in self.measured)
        return list(map(STATES.__getitem__, codes)), summary


def _choice(study, report, changed, receipt):
    states, summary = study.availability(report)
    restored = sorted(r["id"] for r in report["rows"] if r["id"] in changed and r.get("recordedRequest")
                      and r["recordedRequest"] == r["candidateRequest"])
    return dict(states=states, restored=restored, summary=dict(summary, restoredJobs=len(restored)),
                receipt=receipt)


def consequences(report, evidence):
    """Use the source comparison's effective worker requests, including the individual step limits."""
    jobs = _bind(evidence, report)
    rows = evidence["rows"]
    states, summary = _Study(jobs, rows).availability(report)
    paths = []
    for row, state in zip(rows, states, strict=True):
        if row["gap"]:
            continue
        workers = [dict(job=row["job"], role="qualification" if row.get("measured") else "measurement")]
        if "measured" in row:
            workers.append(dict(job=row["measured"]["job"], role="measurement"))
        workers.extend(dict(job=t["job"], role="setup · " + t["task"]) for t in row["tasks"])
        paths.append(dict(case=row["case"], id=row["id"], verdict=row["verdict"], statement=row["statement"],
                          reviewSha256=row["reviewSha256"], workers=workers, state=state))
    if not paths:
        raise ValueError("no linked JVM observations to check")
    summary.update(linked=len(paths), total=len(rows), jobs=len(jobs))
    return dict(evidenceSha256=digest(encode(evidence)), summary=summary, paths=paths)


def describe_impact(result):
    s = result["summary"]
    print(f"Published JVM questions · {s['available']:,}/{s['linked']:,} linked paths retained · "
          f"{s['blocked']:,} blocked · refutations blocked {s['blockedRefutations']} · "
          f"{s['unknown']:,} unknown across {s['total']:,} questions")
    affected = [p for p in result["paths"] if p["state"] == "blocked"]
    if affected:
        first = next((p for p in affected if p["verdict"] == "refuted"), affected[0])
        print(f"First affected {first['verdict']} question · {first['case']} · {first['id']}")
    print("Question evidence SHA-256", result["evidenceSha256"])


def compare(history, original, evidence, selected):
    """Each recorded observation requires its own job AND every setup task in the bound handoff."""
    return compare_receipt(history, original["historySha256"], files.receipt(original), evidence, selected)


def compare_receipt(history, sha, saved, evidence, selected):
    """Verify the parent once and share its compiled requests and row bytes across all restrictions."""
    by_id = {r["id"]: r.get("purpose") for r in history["jobs"]}
    for job in saved["policy"]["keepJobs"]:
        if not isinstance(job, str) or job not in by_id:
            raise ValueError(f"cannot keep an unknown job in this history: {job}")
    forks = budget_forks.Forks(history, sha, saved)
    original = forks.parent
    if original["summary"]["violations"]:
        raise ValueError("worker baseline has violations")
    jobs = _bind(evidence, original)
    rows = evidence["rows"]
    changed = {r["id"] for r in original["rows"] if r["open"]}
    study = _Study(jobs, rows)
    protect, counterexamples = study.protection(changed)
    policy = original["policy"]
    choices = {"original": _choice(study, original, changed, saved)}
    for name, required in (("refuted", counterexamples), ("all", protect), ("purposes", protect)):
        names = set(policy["keepJobs"]) | required
        if name == "purposes":
            if any(by_id[j] is None for j in names):
                raise ValueError("cannot protect a purpose without a recorded worker purpose")
            proposed = dict(policy, keep=sorted(set(policy["keep"]) | {by_id[j] for j in names}), keepJobs=[])
        else:
            proposed = dict(policy, keepJobs=sorted(names))
        if proposed == policy:
            choices[name] = choices["original"]
        else:
            fork, receipt = forks(proposed)
            choices[name] = _choice(study, fork, changed, receipt)
    return dict(schema="factory-question-review/v1", revision=original["revision"],
                historySha256=original["historySha256"], evidenceSha256=digest(encode(evidence)),
                reviews=len(evidence["inventory"]), withQuestions=sum(bool(r["ids"]) for r in evidence["inventory"]),
                rows=rows, jobs=jobs, selected=selected, choices=choices)


def describe(report, sha):
    copied = sum("registration" in q for q in report["rows"])
    reused = sum("measured" in q for q in report["rows"])
    if copied or reused:
        print(f"Earlier work · {copied} questions under retained registrations · {reused} on reused measurements")
    print(f"{len(report['rows']):,} qualified questions in {report['withQuestions']}/{report['reviews']} reviews")
    for name in SCOPES:
        s = report["choices"][name]["summary"]
        label = " *" if name == report["selected"] else ""
        print(f"{name}{label} · {s['available']} available · {s['blocked']} blocked ({s['setupOnly']} by setup alone, "
              f"{s['blockedRefutations']} refutations) · {s['unknown']} unknown · {s['restoredJobs']} requests restored "
              f"· {s['openJobs']} still open · {s['unexpected']} unexpected")
    choice = report["choices"][report["selected"]]
    affected = [r for r, state in zip(report["rows"], choice["states"]) if state == "blocked"]
    if affected:
        first = next((r for r in affected if r["verdict"] == "refuted"), affected[0])
        print(f"Inspect {first['verdict']} · {first['case']} · {first['id']}")
        if "measured" in first:
            print("  Measurements from", first["measured"]["job"])
        if "registration" in first:
            print("  Original registration", first["registration"]["path"])
        for job in sorted(_dependencies(first)):
            d = report["jobs"][job]
            if d["changed"] and job not in choice["restored"]:
                print(f"  {job} · {d['before']:g}s → {d['after']:g}s")
    for reason, n in Counter(r["gap"] for r in report["rows"] if r["gap"]).items():
        print(f"  {n} · {reason}")
    print("Original observations only. No new JVM execution, proof or cancellation inferred.")
    print("Evidence SHA-256", report["evidenceSha256"])
    print("Report SHA-256", sha)


def run(args, offline):
    history, sha = files.load(args.history)
    if args.evidence:
        bundle.unhex(args.evidence[1])
    follow = getattr(args, "follow_reuse", False)
    if follow and not args.against_git:
        raise ValueError("--follow-reuse requires --against-git at import")
    if getattr(args, "against_git", False):
        from . import claim_capture
        evidence = claim_capture.at(history["revision"], sha, follow=follow)
        if args.evidence and encode(files.read(*args.evidence)[0]) != encode(evidence):
            raise ValueError("question links differ from pinned Git evidence")
    elif not args.evidence or getattr(args, "save_evidence", None):
        raise ValueError("supply --evidence FILE SHA256 or use --against-git to import or save evidence")
    else:
        evidence, _ = files.read(*args.evidence)
    sys.addaudithook(offline)
    if args.evidence and digest(encode(evidence)) != args.evidence[1]:
        raise ValueError("question evidence has a noncanonical digest")
    report = compare_receipt(history, sha, json.loads(args.receipt.read_bytes()), evidence, args.protect)
    pin = digest(encode(report))
    if args.expect is not None and pin != args.expect:
        raise ValueError("question report differs from supplied pin")
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, evidence)
    choice = report["choices"][args.protect]
    if args.save:
        files.put(args.save, encode(choice["receipt"]) + b"\n")
    if args.html:
        from . import claims_page
        files.put(args.html, claims_page.render(report, pin).encode())
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, pin)
    s = choice["summary"]
    return int(bool((args.check or args.require_all) and (s["unexpected"] or s["blocked"]
                                                         or args.require_all and s["unknown"])))
