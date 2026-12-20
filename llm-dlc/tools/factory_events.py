"""Read reviewed local records into the private ITL journal. No queue or delivery calls."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "engine/python"), str(ROOT / "jobs")]
from itl_events import Events, event, identity
import job_events


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def key(*parts):
    return digest(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode())


def fields(row, names):
    return {name: row[name] for name in names.split() if name in row}


class Group:
    """Return the future handle now, commit related records under one lock."""

    def __init__(self, history):
        self.history = history
        self.rows = []

    def add(self, source, position, kind, data, *inputs, at=None):
        ids = list(dict.fromkeys(i for i in inputs if i is not None))
        self.rows.append(event(source, position, kind, data, inputs=ids, occurred=at))
        return identity(source, position)

    def flush(self):
        if not self.rows:
            return []
        ids = self.history.append(self.rows)
        self.rows.clear()
        return ids


def merge(group, observation):
    from writer_ledger import fact_document
    from merge_provider import digest as merge_digest
    e = observation
    if (e["kind"] != "MergeObserved" or e["schema"] != "itl-writer-event/v1" or
            e["aggregate"] != f'{e["repository"]}:{e["number"]}' or
            merge_digest([e["supersedes"], e["facts"]]) != e["cause"] or
            fact_document(e["repository"], e["kind"], e["aggregate"], e["cause"], {})["id"] != e["id"]):
        raise ValueError("invalid discovery identity")
    prior = e["supersedes"]
    origin = "discovery/" + e["repository"]
    facts = fields(e["facts"], "locator baseBranch head landing mergedAt upstreamUpdatedAt pin blocker")
    source = e["source"]
    names = "key sha256 responseSha256 at"
    refs = [fields(ref, names) for ref in source] if isinstance(source, list) else fields(source, names)
    return group.add(origin, e["id"], e["kind"],
                     dict(**fields(e, "repository number read supersedes"),
                          source=refs, **facts),
                     identity(origin, prior) if prior else None, at=e["at"])


def admission(group, record, text, selected, receipt):
    """A journal reservation alone is still pending. Only accept a matched finish."""
    import durable_brief
    import intake_events
    # Preserve the original API's decision timestamp on retries of those observations.
    return intake_events.confirmed(group, intake_events.reviewed(record, durable_brief.parse(text)),
                                   receipt, selected, at=record.get("time"))


def import_capture(group, result, receipt, store):
    """Declare a turn's reference to one verified main-stream version.

    The provider can resume a thread across many attempts. A matching thread
    alone says nothing about which turn the caller wanted to associate.
    """
    import capture_store
    import client_events
    session = receipt["session"]
    rows = group.history.read()
    turn = next((r for r in client_events.turns(rows) if (r["result"] or {}).get("event") == result), None)
    if not session or not turn or not turn.get("binding") or turn["thread"] != session:
        raise ValueError("capture requires a result with a matching confirmed provider thread")
    main, = (c for c in receipt["cuts"] if c["stream"] == session)
    pin = main["cutId"]
    if not pin:
        raise ValueError("expected an exact capture ID")
    restored = store.restore(session, main["sha256"], pin, return_plain=False)
    if not restored:
        raise ValueError("sealed capture unavailable")
    cut, _ = restored
    if (cut["schema"] != capture_store.FORMAT or cut["stream"] != session
            or type(main["bytes"]) is not int or cut["bytes"] != main["bytes"] or not cut["segments"]):
        raise ValueError("expected a matching, nonempty main-stream capture")
    # Neither timing nor amount of work at re-seal identifies a version.
    ref = group.add("capture", pin, "SessionCaptured",
                    fields(cut, "session generation scanner policySelection sha256 bytes lines sourceEnd"))
    return group.add("capture", key(result, ref), "CaptureLinked", dict(basis="declared"), result, ref)


def job_result(group, output):
    """The same receipt adapter serves the collector and retained Java runs."""
    job = output.receipt["id"]
    group.rows.extend(job_events.receipt_events(job, output.raw))
    return identity("collector/" + job, digest(output.raw))


class Java:
    """Trusted, retained project assessment. Registration can precede collection."""

    def __init__(self, root, directory):
        import project_evidence as evidence
        import project_plan
        self.root, self.directory = Path(root), Path(directory)
        self.path = self.directory.relative_to(self.root).as_posix()
        self.pair = evidence.load(self.directory / "comparison.json")
        handoff = (self.directory / "handoff.json").read_bytes()
        self.handoff, self.handoff_pin = json.loads(handoff), digest(handoff)
        self.force = project_plan.in_force(self.directory)
        self.plans = project_plan.kept_plans(self.directory)
        self.plan = evidence.registered_plan(self.directory, self.pair)
        self.plans[self.force["planSha256"]] = dict(plan=self.plan, revision=self.force["revision"])
        self.source = "java/" + self.path
        self.claims = {}
        self.jobs = {}

    def setup_available(self, group, pin, handoff):
        return group.add(self.source, pin, "SetupAvailable", fields(handoff, "url revisions lockSha256 setup"))

    def register(self, group):
        self.setup = self.setup_available(group, self.handoff_pin, self.handoff)
        previous = {}
        for pin, edition in self.plans.items():
            for claim in edition["plan"]["claims"]:
                name = claim["id"]
                details = fields(claim, "role statement domain method tasks control guard")
                handle = group.add(self.source, key(pin, name), "ClaimRegistered",
                                   dict(**details, claim=name, revision=edition["revision"], planSha256=pin,
                                        case=self.path, revisions=edition["plan"]["revisions"]),
                                   self.setup, previous.get(name))
                previous[name] = self.claims[pin, name] = handle
        return list(previous.values())

    def collect(self, group):
        import project_evidence as evidence
        import project_review
        review = (self.directory / "review.json").read_bytes()
        report, review_pin = json.loads(review), digest(review)
        self.review_pin = review_pin
        self.report = report
        pin = self.force["planSha256"]
        if (report["url"] != self.pair["url"] or report["revisions"] != self.plan["revisions"]
                or report.get("assessment") != self.pair.get("assessment")
                or (self.pair.get("mergeIntake") and not report.get("planSha256"))
                or report.get("planSha256", pin) != pin):
            raise ValueError("review belongs to another plan")
        support = {}
        blockers = []
        for attempt in report["attempts"]:
            job = attempt["job"]
            position = key(review_pin, job)
            if not attempt.get("receiptSha256"):
                blockers.append(group.add(self.source, position, "AttemptPending",
                                fields(attempt, "job state blocker")))
                continue
            output = evidence.JobOutput(self.root, job)
            if digest(output.raw) != attempt["receiptSha256"]:
                raise ValueError("review names different collected bytes")
            collected = self.jobs[job] = job_result(group, output)
            output_name = f"{self.path}/runs/{job}/execution.json"
            if output_name not in output.outputs:
                blockers.append(group.add(self.source, position, "ExecutionUnavailable",
                                fields(attempt, "job state blocker receiptSha256"), collected))
                continue
            execution = output.output(output_name)
            raw, execution_pin = json.loads(execution), digest(execution)
            if (raw["job"] != job or raw["planSha256"] not in self.plans or
                    raw["handoffSha256"] != self.handoff_pin or
                    raw["revisions"] != self.handoff["revisions"] or raw["url"] != self.pair["url"]):
                raise ValueError("unbound checker output")
            for index, row in enumerate(raw["rows"]):
                name, side = row["claim"], row["side"]
                if side not in ("parent", "fix"):
                    raise ValueError("unknown comparison side")
                registered = self.claims[raw["planSha256"], name]
                detail = fields(row, "claim side kind task guard execution receipt")
                kind = "WorkerOutput"
                expected = row.get("receipt")
                qualified = None
                if row["kind"] == "finite":
                    expected = f"runs/{job}/observations.json"
                if row["kind"] == "target":
                    plan = self.plans[raw["planSha256"]]["plan"]
                    answer = project_review.verify_target(self.directory, row, plan, self.handoff, job)
                    expected, qualified = answer["receipt"], answer
                    detail.update(fields(answer, "checkedEntry bounds assume assert engine"))
                    kind = "CheckerExecuted"
                ref = group.add(self.source, key(job, execution_pin, index), kind,
                                dict(**detail, job=job, planSha256=raw["planSha256"],
                                     executionSha256=execution_pin, position=index), registered, collected)
                if raw["planSha256"] == pin:
                    support.setdefault((name, side, expected), []).append((ref, qualified))
        conclusions = []
        for claim in report["claims"]:
            name = claim["id"]
            for side, answer in claim["sides"].items():
                receipt = answer.get("receipt")
                matches = support.get((name, side, receipt), [])
                if answer["conclusion"] != "open" and not matches:
                    raise ValueError("missing worker evidence for reviewed claim and side")
                if receipt and not matches:
                    raise ValueError("review references a different receipt")
                refs = [ref for ref, _ in matches]
                for _, checked in matches:
                    if checked and fields(checked, "kind conclusion checkedEntry bounds assume assert") != fields(
                            answer, "kind conclusion checkedEntry bounds assume assert"):
                        raise ValueError("retained review disagrees with the qualified target")
                if not refs and blockers:
                    refs.append(blockers[-1])
                detail = fields(answer, "kind conclusion formalConclusion checkerBlocker blocker checkedEntry bounds assume assert receipt")
                conclusions.append(group.add(self.source, key(review_pin, name, side), "ClaimReviewed",
                    dict(**detail, claim=name, side=side, planSha256=pin, reviewSha256=review_pin),
                    self.claims[pin, name], *refs))
        return conclusions


def describe(rows):
    for row in rows:
        data = row["data"]
        payload = data.get("payload") if row["source"].startswith("writer/") else data
        if not isinstance(payload, dict):
            payload = {}
        visible = fields(payload, "name run phase invocation number landing case job count claim side kind conclusion formalConclusion checkerBlocker state handler status after aggregate generation destination")
        if row["source"] == "intake" and row["kind"] == "BriefAdmitted":
            visible.update(settings=data["settings"], origins=data["origins"])
        if row["source"] in ("jobs/batch", "jobs/direct") and row["kind"] == "JobResolved":
            visible.update(job=data["returned"]["job"], action=data["file_action"])
        if row["source"] == "writer-progress" and row["kind"] == "DeliveriesObserved":
            visible["outstanding"] = [d["consumer"] for d in data["deliveries"] if d["state"] != "done"]
        print(row["offset"], row["id"], row["kind"], json.dumps(visible, ensure_ascii=True))
        if row["inputs"]:
            print("   from", *row["inputs"])


def describe_jobs(groups):
    for group in groups:
        print(group["job"])
        for request in group["requests"]:
            row = f' row {request["row"]}' if request["row"] else ""
            print(f'  {request["action"]}{row}  request {json.dumps(request["request"])}  attempt {request["attempt"]}')
            if request["run"] or request["inputs"]:
                print("    run", json.dumps(request["run"]), "inputs", *request["inputs"])
            print("    resolved", request["event"], "→", " ".join(request["results"]) or "no matching receipt")
        if not group["requests"]:
            print("  no recorded request")
        for result in group["results"]:
            attempt = result["attempt"].get("id", "unknown")
            print(f'  {result["status"]}  execution {attempt}  result {result["event"]}')
            if result["supersedes"]:
                print("    supersedes", result["supersedes"])
            for field in ("admittedAt", "startedAt", "finishedAt", "collectedAt"):
                if result[field]:
                    print("   ", field, result[field])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itl", default="itl")
    sub = parser.add_subparsers(dest="action", required=True)
    show = sub.add_parser("show")
    show.add_argument("--from", dest="focus")
    show.add_argument("--offline", type=Path)
    turns = sub.add_parser("turns", help="follow the recorded client attempts of a factory session")
    turns.add_argument("session", nargs="?")
    turns.add_argument("--offline", type=Path)
    turns.add_argument("--json", action="store_true")
    capture = sub.add_parser("import-capture", help="link a verified main-stream cut to a bound Codex turn")
    capture.add_argument("result", help="result event ID from turns")
    capture.add_argument("--receipt", type=Path, required=True, help="saved writer capture JSON")
    capture.add_argument("--store", type=Path, required=True, help="matching private copy of trace-cuts")
    jobs = sub.add_parser("jobs", help="match requests to observed executions and receipts")
    jobs.add_argument("job", nargs="?")
    jobs.add_argument("--offline", type=Path)
    jobs.add_argument("--json", action="store_true")
    collect = sub.add_parser("import-job", help="record an existing collected receipt in this worktree")
    collect.add_argument("job")
    collect.add_argument("--root", type=Path, default=Path.cwd())
    intake = sub.add_parser("import-brief", help="read one accepted definition and its committed decisions")
    intake.add_argument("name")
    intake.add_argument("--root", type=Path, default=ROOT)
    source = intake.add_mutually_exclusive_group(required=True)
    source.add_argument("--rev", help="full commit containing the decision and any recorded starts")
    source.add_argument("--receipt", type=Path, help="saved JSON from confirmed intake, with the admission commit")
    briefs = sub.add_parser("briefs", help="show decisions, confirmations and phase starts by definition")
    briefs.add_argument("name", nargs="?")
    briefs.add_argument("--offline", type=Path)
    briefs.add_argument("--json", action="store_true")
    releases = sub.add_parser("releases", help="distinguish disclosure decisions, selections and delivery receipts")
    releases.add_argument("--offline", type=Path)
    releases.add_argument("--json", action="store_true")
    writer = sub.add_parser("import-writer")
    writer.add_argument("folder", type=Path)
    java = sub.add_parser("import-java")
    java.add_argument("case", type=Path)
    java.add_argument("--workflow", action="store_true", help="include the recorded merge wave and phase decisions")
    java.add_argument("--history-rev", help="search this local commit and ancestors for an earlier launch handoff")
    cases = sub.add_parser("cases", help="show retained assessments with their discovery and launch evidence")
    cases.add_argument("--offline", type=Path)
    cases.add_argument("--json", action="store_true")
    args = parser.parse_args()
    history = Events(executable=args.itl)
    if args.action == "show":
        return describe(history.read(offline=args.offline, focus=args.focus))
    if args.action == "briefs":
        import intake_events
        reports = intake_events.briefs(history.read(offline=args.offline))
        if args.name:
            reports = [r for r in reports if r["name"] == args.name]
            if not reports:
                parser.error("no recorded decision for this brief")
        return print(json.dumps(reports)) if args.json else intake_events.describe(reports)
    if args.action == "turns":
        import client_events
        reports = client_events.turns(history.read(offline=args.offline))
        if args.session:
            reports = [r for r in reports if r["session"] == args.session]
            if not reports:
                parser.error("no recorded Codex turn for session")
        return print(json.dumps(reports)) if args.json else client_events.describe(reports)
    if args.action == "releases":
        import writer_events
        observed = history.read(offline=args.offline)
        try:
            reports = writer_events.releases(observed)
        except (KeyError, TypeError, ValueError, AttributeError):
            parser.error("inconsistent disclosure decisions, selections or receipts")
        return print(json.dumps(reports)) if args.json else writer_events.describe_releases(reports)
    if args.action == "cases":
        import workflow_events
        reports = workflow_events.cases(history.read(offline=args.offline))
        return print(json.dumps(reports)) if args.json else workflow_events.describe(reports)
    if args.action == "jobs":
        groups = job_events.progress(history.read(offline=args.offline), args.job)
        if args.job and not groups:
            parser.error("no recorded request or result for job")
        return print(json.dumps(groups)) if args.json else describe_jobs(groups)
    group = Group(history)
    if args.action == "import-capture":
        from capture_store import CaptureStore
        try:
            import_capture(group, args.result, json.loads(args.receipt.read_bytes()), CaptureStore(args.store))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            parser.error("cannot verify the result binding, main-stream receipt and sealed capture")
    elif args.action == "import-job":
        import project_evidence
        job_result(group, project_evidence.JobOutput(args.root, args.job))
        print(len(job_events.append_collection(history, group.rows)), "new observations")
        return
    elif args.action == "import-brief":
        import intake_events
        import queue_settings
        import subprocess
        try:
            if args.receipt:
                intake_events.restore(group, args.root, args.name, json.loads(args.receipt.read_bytes()))
            else:
                intake_events.observe(group, intake_events.local_tree(args.root, args.rev), args.name)
        except (OSError, subprocess.CalledProcessError, queue_settings.Problem, ValueError, KeyError, TypeError, AttributeError):
            parser.error("cannot verify the reviewed definition, decision and selected receipt or history at this commit")
    elif args.action == "import-writer":
        import writer_events
        records = json.loads((args.folder / "events.json").read_bytes())
        writer_events.snapshot(group, records, json.loads((args.folder / "deliveries.json").read_bytes()),
                               links=writer_events.evidence_links(history.read(), records))
    else:
        tree = None
        if args.history_rev is not None:
            import re
            import subprocess
            from loop_review.pinned import LocalTree
            if not args.workflow or not re.fullmatch("[0-9a-f]{40}", args.history_rev):
                parser.error("--history-rev requires --workflow and a full Git commit ID")
            try:
                tree = LocalTree(ROOT, args.history_rev)
            except subprocess.CalledProcessError:
                parser.error("local history revision unavailable")
        case = Java(ROOT, args.case.resolve())
        if args.workflow:
            import workflow_events
            try:
                workflow_events.observe(group, case, tree=tree)
            except ValueError as exc:
                parser.error(str(exc))
        else:
            case.register(group)
            case.collect(group)
    print(len(group.flush()), "new observations")


if __name__ == "__main__":
    main()

