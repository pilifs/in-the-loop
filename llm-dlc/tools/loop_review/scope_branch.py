"""Draft one prepared test from a verified implementation and the checkout's own history."""
from datetime import datetime, timezone
import json
import re

from . import ROOT, branch_result, branch, capture, digest, encode, files, impact, observation
from . import prepared_logs, prepared_test, proposal, scope_case


def original(row, link, graph):
    """Take the command only from local Git. Check both the reviewed result and the worker source."""
    import readiness

    key = row["id"]
    git = capture.LocalTree(ROOT, impact.REVISION)
    job, result, refs = branch.recorded(git, key)
    fact = capture.project(job, result, {}, [])
    old = row["evidence"]
    receipt, = [s["sha256"] for s in old["sources"] if s["path"].endswith("/result.json")]
    if (encode(fact) != encode(dict(old, sources=[], lineage=None))
            or not any(r["format"] == "itl-job-result/v2" and r["sha256"] == receipt for r in refs)):
        raise ValueError("local test differs from the reviewed occurrence")
    source = capture.LocalTree(ROOT, fact["sourceCommit"])
    path = f"{readiness.FOLDER}/{link['key']}.json"
    operation = json.loads(source.read_many([path])[path])
    if (source.sha != fact["sourceCommit"] or readiness.key(operation) != link["key"]
            or operation["level"] != "tests-run" or not operation.get("door")):
        raise ValueError("expected an original tests-run operation with an isolated repository door")
    if job.get("labels") == {"capability": ["public:jvm"]}:
        from . import project_branch
        return job, operation, project_branch.original(git, source, job, result, refs, operation, graph)
    if operation["describes"]["case"] != job["case"]:
        raise ValueError("the prepared operation belongs to a different case")
    original_steps = prepared_logs.collect(git, job, result, refs)
    revisions = operation["describes"]["revisions"]
    if any(step["revision"] != revisions[step["name"]] for step in original_steps):
        raise ValueError("a recorded test revision differs from the prepared operation")
    return job, operation, original_steps


def available(link, operation):
    """Check local availability before drafting. The queue owns admission and execution."""
    import pipeline
    import readiness
    import storage

    runner = pipeline.load_config()["runner"]
    store = readiness.Store(runner["readiness_dir"], storage.Router.from_runner(runner))
    k = link["key"]
    receipt = store.receipt(k)
    installed = pipeline.request_operation(k)
    if (not installed or readiness.key(installed) != k or not receipt or receipt.get("state") != "ready"
            or receipt["bundle"]["digest"] != link["bundleSha256"] or store.verify(k)):
        raise ValueError("the prepared bundle and declared reads must be available locally at their original digests")
    try:
        readiness.check_reads(operation)
    except readiness.Withheld as exc:
        raise ValueError("the original preparation inputs are unavailable") from exc


def draft(job, row, link, links, stamp):
    project = job.get("labels") == {"capability": ["public:jvm"]}
    extra = {"projectWork", "format", "supersedes"} if project else set()
    if (job["schema"] != "itl-job/v2" or job["purpose"] != "test" or job.get("workload", "generic") != "generic"
            or set(job) - extra - {"$schema", "schema", "id", "title", "description", "purpose", "labels", "expected",
                           "case", "batch", "submitted", "resources", "needs", "requires", "steps", "outputs",
                           "environment", "source", "workload", "stopOnFailure"}
            or (not project and set(job.get("labels", {})) - {"setup"})
            or job["environment"] != {"network": "none"} or job["needs"] != [{"readiness": link["key"]}]
            or not {"cpus", "memory", "duration"} <= job["resources"].keys()
            or len(job["steps"]) != len(row["steps"]) or not row["steps"] or row["evidence"]["explicit"] is not None):
        raise ValueError("expected a generic prepared test with a single readiness dependency")
    for i, (step, decision) in enumerate(zip(job["steps"], row["steps"], strict=True), 1):
        if (decision["index"] != i or decision["after"] != row["after"]["timeout"]
                or decision["before"] == decision["after"]):
            raise ValueError("each step must use the reviewed threshold")
        if project:
            continue
        tests = step["promises"]["tests"]
        if (set(step) != {"run", "name", "phase", "promises"} or step["phase"] != "test"
                or set(step["promises"]) != {"tests"} or set(tests) != {"min", "reports"}
                or not tests["reports"] or tests["min"] < 1):
            raise ValueError("each step must be a changed test with report-backed evidence")
    duration = f"{float(row['after']['timeout'])}s"
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?s", duration):
        raise ValueError("timeout cannot be expressed as a job duration")
    intent = dict(schema="itl-job/v2", purpose="test", links=links,
                  source=dict(revision=row["evidence"]["sourceCommit"]), needs=job["needs"],
                  resources=dict(job["resources"], timeout=duration), environment=job["environment"],
                  labels=dict(capability=["factory-policy-review"]), steps=job["steps"],
                  stopOnFailure=job.get("stopOnFailure", True))
    intent["requires"] = sorted(set(job.get("requires", ())) | {"bash", "git", "python3"})
    if project:
        from . import project_branch
        return project_branch.draft(job, intent, stamp, row)
    effect = digest(encode(["prepared-test-branch/v1", intent]))
    return dict(intent, id=f"{stamp}-loop-test-{effect[:20]}",
                title=("Test the reviewed budget on " + job["title"])[:200],
                description=f"Repeat {row['id']} at its original source on the prepared inputs with networking disabled. "
                            f"Request stall checks at {row['after']['timeout']:g}s instead of {row['before']['timeout']:g}s. "
                            "Keep this test separate from the original setup and collect no output patch. "
                            "An explicit budget tests the new request without deploying the proposed rule.",
                expected="Every step runs the promised tests and the worker records the reviewed threshold.")


def check(fresh, job, row, link, links):
    if not observation.ID.fullmatch(fresh["id"]):
        raise ValueError("expected a separate test job ID")
    requested = draft(job, row, link, links, fresh["id"][:15])
    if encode(requested) != encode({k: v for k, v in fresh.items() if k not in ("$schema", "submitted")}):
        raise ValueError("job differs from the reviewed prepared test")


def _target(review, pick):
    """Rebuild supplementary links solely from the committed registration before preparing a command."""
    from . import control_focus, control_source, controls, finite_capture, finite_forks, finite_paths, finite_worker
    from . import precision

    scope_case.reference(review.plan["scope"])
    if pick is None:
        return prepared_test.Target(review)
    planner = precision.Planner(review)
    if pick.get("schema") not in finite_forks.FULL:
        selection = planner.replay(pick)
        result = prepared_test.Target(review, selection)
    else:
        study = planner.study
        data = controls._capture(impact.REVISION)
        rows = controls.compare(data, control_focus.INVENTORY, set(), set())["rows"]
        primary = [dict(indices=indices) for indices, _ in control_source._primary(data, rows)]
        links = finite_capture.collect(study.history, rows)
        joined = finite_paths.bind(data, study.start, rows, links)
        if pick["schema"] == finite_forks.EVIDENCE:
            print("Rechecking the selection under its declared assumptions. No earlier answers follow this request.")
        selection = finite_forks.Menu(planner, joined, primary).replay(pick)
        rows, requests, _ = finite_paths.trace(selection.paths, joined, study.ordered, selection.time["rows"])
        result = finite_worker.target(review, selection, rows, requests)
    print("Budget choice · unsigned · report SHA-256", selection.sha)
    return result


def run(args):
    review = proposal.verify(args.receipt.read_bytes(), expected=args.expect, selected=args.attempt)
    pick = json.loads(args.pick.read_bytes()) if args.pick else None
    if args.pick and not isinstance(pick, dict):
        raise ValueError("expected a budget pick object")
    target = _target(review, pick)
    row, link = target.select(args.job, args.question)
    links = target.binding(row, link)
    job, operation, before = original(row, link, target.graph)
    if isinstance(before, dict) != (target.schema(row["id"]) == target.jvm):
        raise ValueError("the original test evidence differs from its role in the linked review")
    print("Changed request ·", row["id"], "·", row["candidateRequest"])
    print("Prepared inputs ·", link["bundleSha256"])
    if isinstance(before, dict):
        print("Original JVM comparison ·", before["directory"], "·", len(before["ids"]), "questions")
        print("Observations SHA-256", before["observationsSha256"])
    if args.check_job:
        fresh = json.loads(args.check_job.read_bytes())
        check(fresh, job, row, link, links)
        print("Job matches the reviewed prepared test ·", fresh["id"])
        return 0
    if args.out.resolve().is_relative_to(ROOT):
        raise ValueError("write outside the checkout, separate from the queue")
    if args.result:
        rev = branch_result.revision(args, lambda stamp: draft(job, row, link, links, stamp))
        packet, comparison = collect(rev, args.result, target, job, row, link, links, before)
        print("Private worker observation · SHA-256", files.save(args.out, packet))
        prepared_test.describe(packet, source=True, comparison=comparison)
        return int(prepared_test.failed(packet, comparison))
    fresh = draft(job, row, link, links, datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"))
    available(link, operation)
    files.put(args.out, json.dumps(fresh, indent=2).encode() + b"\n")
    r = fresh["resources"]
    count = len(fresh["steps"])
    print(f"Draft only · {fresh['id']} · {count} {'step' if count == 1 else 'steps'} at {fresh['source']['revision']}")
    print(f"{r['cpus']:g} CPU · {r['memory']} estimated peak · {r['duration']} estimate · {r['timeout']} threshold")
    print("Review the original commands before submission. No worker started.")
    return 0


def collect(revision, key, target, job, row, link, links, before):
    """Reconcile the collector's declaration, preparation and tests at one immutable commit."""
    from . import worker_version

    if not re.fullmatch("[a-f0-9]{40}", revision) or not observation.ID.fullmatch(key):
        raise ValueError("expected an exact collector commit and a loop test job")
    git = capture.LocalTree(ROOT, revision)
    fresh, result, refs = branch.recorded(git, key)
    check(fresh, job, row, link, links)
    if git.sha != revision or not result or (result["outputs"] and not isinstance(before, dict)):
        raise ValueError("expected a separate collected observation with the declared outputs")
    layout, = result["readiness"]
    if (layout["level"] != "tests-run" or layout["key"] != link["key"] or layout["bundleDigest"] != link["bundleSha256"]
            or layout["receiptAt"] != link["receiptAt"]
            or layout["resolvedBy"]["job"] != link["resolver"]):
        raise ValueError("branch used different prepared inputs")
    fact = capture.project(fresh, result, {}, [])
    roles = result["runnerRoles"]
    inputs = [{k: layout[k] for k in ("key", "bundleDigest", "resolvedBy")}]
    if (roles["source"] != fact["sourceCommit"] or roles["preparation"]["inputs"] != inputs
            or fact["runnerDigest"] not in worker_version.read(git, fact["runnerCommit"])["digests"]):
        raise ValueError("worker evidence differs from the prepared inputs or the reported runner revision")
    for name in ("preparation", "interpretation"):
        role = roles[name]
        if (role["state"] != "completed" or role["code"]["digest"] != fact["runnerDigest"]
                or role["code"]["commit"] != fact["runnerCommit"]):
            raise ValueError(f"cannot establish the runner that handled {name}")
    sources = {r["format"]: r["sha256"] for r in refs if r["disposition"] == "imported"}
    if isinstance(before, dict):
        from . import project_branch
        evidence = dict(project_branch.collect(git, fresh, result, refs, before), schema=target.jvm)
    else:
        evidence = dict(schema=target.junit, before=before, after=prepared_logs.collect(git, fresh, result, refs))
    packet = dict(evidence, **target.origin, original=row["id"],
                  links=fresh["links"], revision=revision, fact=fact, input=link,
                  receiptSha256=sources["itl-job-result/v2"], indexSha256=sources["verification-results-index/v1"],
                  fulfillment=result["fulfillment"]["state"])
    return packet, prepared_test.verify(packet, target)
