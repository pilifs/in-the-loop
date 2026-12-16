"""Recover one measured public comparison from Git for a separate worker attempt."""
import json
from pathlib import Path
import re
import tempfile

from . import claim_capture, digest, encode, prepared_logs

COMMAND = re.compile(r"python3 llm-dlc/tools/project_worker\.py "
                     r"(verification/projects/(?:[a-zA-Z0-9_-][a-zA-Z0-9_.-]*/)*[a-zA-Z0-9_-][a-zA-Z0-9_.-]*) "
                     r"([a-f0-9]{64})")
OUTPUTS = ("execution.json", "observations.json", "runtime.json")


def registration(job):
    step, = job["steps"]
    command = COMMAND.fullmatch(step["run"])
    if (not command or set(step) != {"name", "run", "phase"} or step["phase"] != "other"
            or job.get("outputs") != [command[1] + "/runs"] or job.get("labels") != {"capability": ["public:jvm"]}):
        raise ValueError("expected one registered public JVM comparison")
    return command.groups()


def outputs(tree, directory, job, result):
    """Read only the new attempt's three named files. Require the inventory and installed bytes to agree."""
    key = job["id"]
    prefix = f"{directory}/runs/{key}/"
    names = [prefix + name for name in OUTPUTS]
    inventory = {o["path"]: o for o in result["outputs"]}
    if (result["status"] != "passed" or result["id"] != key or result["fulfillment"]["state"] != "fulfilled"
            or len(inventory) != len(result["outputs"]) or set(names) != inventory.keys()):
        raise ValueError("expected one fulfilled comparison with execution, observations and runtime")
    records = claim_capture._read(tree, names)
    for path, (sha, _) in records.items():
        if inventory[path]["change"] != "added" or inventory[path]["sha256"] != sha:
            raise ValueError("comparison output differs from the collector inventory")
    (_, run), (_, obs), (runtime_sha, runtime) = (records[p] for p in names)
    if (run["schema"] != "project-execution/v1" or run["job"] != key or run.get("blocker")
            or run.get("measurement", {}).get("reused") or run.get("freshBuilds")
            or run["observations"] != "observations.json" or obs["schema"] != "public-observations/v1"
            or obs["runtimeSha256"] != runtime_sha or len(obs["deployments"]) != 1
            or not run["rows"] or any(r["kind"] != "finite" for r in run["rows"])):
        raise ValueError("need fresh finite observations on a single deployment without substituted builds")
    deployment, = obs["deployments"]
    expected = {side: [dict(file=f, sha256=runtime["sha256"][f]) for f in paths]
                for side, paths in runtime["deployments"][deployment]["classpath"].items()}
    if set(expected) != {"parent", "fix"} or run["classpath"] != {deployment: expected}:
        raise ValueError("execution differs from the ordered runtime classpaths")
    return records, run, obs


def sources(source, route, obs, handoff, task, executed):
    """Check the worker's reported inputs against the asset tree without executing its worker."""
    import project_evidence

    asset = route["asset"]
    paths = source.list_paths(*(f"{asset}/{folder}" for folder in ("caller", "adapters", "fixtures")))
    inputs = {p.removeprefix(asset + "/"): p for p in paths
              if p.startswith(asset + "/fixtures/") or p.endswith(".java")
              or p.startswith(asset + "/caller/") and p.endswith(".kt")}
    launcher = "examples/tools/targets/java/UpgradeObservation.java"
    comparison, runtime = (asset + "/" + name + ".json" for name in ("comparison", "runtime"))
    data = source.read_many([launcher, comparison, runtime, *inputs.values()])
    if (digest(data[launcher]) != obs["launcherSha256"] or digest(data[comparison]) != obs["comparisonSha256"]
            or digest(data[runtime]) != route["runtimeSha256"] or not inputs
            or {k: digest(data[p]) for k, p in inputs.items()} != obs["inputs"]):
        raise ValueError("JVM caller, launcher or runtime registration differs at the original source")
    registered = json.loads(data[runtime])
    if any("receipt" in d["classpath"] for d in registered["deployments"].values()):
        # Expand a module with the source commit's receipt, never a newer local receipt.
        path = f"verification/readiness/receipts/{task['receiptKey']}.json"
        if path != task["receipt"]:
            raise ValueError("unexpected prepared runtime receipt path")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / path).parent.mkdir(parents=True)
            (root / path).write_bytes(source.read_many([path])[path])
            jars = project_evidence.original_jars(handoff, task)
            registered = project_evidence.scoped_runtime(root, registered, task, jars, worker=True)
    if encode(registered) != encode(executed):
        raise ValueError("the worker used different runtime inputs from the source registration")


def original(tree, source, job, result, refs, operation, review):
    """Connect the historical worker's exact registration to the published measurements, including controls."""
    import pipeline
    import project_pr

    directory, key = registration(job)
    if problems := pipeline.project_problems(job, source.sha):
        raise ValueError(problems[0])
    records, run, obs = outputs(tree, directory, job, result)
    prepared_logs.collect(tree, job, result, refs, comparison=True)
    paths = [f"{directory}/{p}.json" for p in ("comparison", "plan", "handoff")]
    records.update(claim_capture._read(source, paths))
    (_, pair), (_, plan), (_, handoff) = (records[p] for p in paths)
    spec = operation["describes"]
    route = plan["route"]
    task = claim_capture._single(handoff["tasks"], task=route["setupTask"])
    if (str(project_pr.folder(pair)) != directory
            or dict(parent=pair["before"], fix=pair["after"]) != plan["revisions"] or pair["url"] != plan["url"]
            or pair["entry"] != job["case"] or pair["setup"]["case"] != handoff["setup"]["case"]
            or spec["case"] != handoff["setup"]["case"] or spec["task"] != task["task"]
            or spec["revisions"] != plan["revisions"] or task["receiptKey"] != job["needs"][0]["readiness"]
            or route["kind"] != "public-comparison" or route.get("formalAttempt") or route.get("discovery")
            or route["asset"] != directory + "/public"):
        raise ValueError("project worker must use its registered public caller and prepared task")
    sources(source, route, obs, handoff, task, records[f"{directory}/runs/{job['id']}/runtime.json"][1])
    published = tree.read_text(directory + "/review.json")
    doc = json.loads(published)
    graph = review.report["paths"]
    questions = [q for q in graph["questions"] if q["case"] == directory and any(
        w["job"] == job["id"] and w["role"] == "measurement" for w in q["workers"])]
    collectors = {job["id"]: dict(fulfilled=True, source=source.sha,
                                  outputs={o["path"]: o["sha256"] for o in result["outputs"]})}
    if not questions or sorted(q["id"] for q in questions) != sorted(c["id"] for c in plan["claims"]):
        raise ValueError("the signed review must cover every measured question and control")
    expected = sorted((q["id"], side) for q in questions for side in ("parent", "fix"))
    deployment, = obs["deployments"].values()
    if (not deployment["callerClasses"] or sorted((r["id"], r["side"]) for r in deployment["observations"]) != expected
            or sorted((r["claim"], r["side"]) for r in run["rows"]) != expected):
        raise ValueError("expected one result per claim and revision")
    for question in questions:
        q = claim_capture._single(doc["qualifiedQuestions"], id=question["id"])
        try:
            link = claim_capture._link(directory, doc, q, records, collectors)
        except claim_capture.Gap as exc:
            raise ValueError(str(exc)) from exc
        if (question["reviewSha256"] != digest(published.encode()) or question["statement"] != q["statement"]
                or link["job"] != job["id"] or question["verdict"] != q["verdict"]
                or link["receiptSha256"] != graph["nodes"]["job/" + job["id"]]["receiptSha256"]):
            raise ValueError("the measured project question differs from the signed history")
    return dict(directory=directory, workKey=key, ids=[q["id"] for q in questions],
                observationsSha256=link["observationsSha256"], executionSha256=link["executionSha256"],
                runtimeSha256=obs["runtimeSha256"], planSha256=run["planSha256"], handoffSha256=run["handoffSha256"])


def draft(job, intent, stamp, row):
    directory, _ = registration(job)
    if job.get("projectWork"):
        intent["projectWork"] = job["projectWork"]
    intent["labels"]["capability"].append("public:jvm")
    effect = digest(encode(["public-comparison-branch/v1", intent, OUTPUTS]))
    key = f"{stamp}-loop-test-{effect[:20]}"
    return dict(intent, id=key, outputs=[f"{directory}/runs/{key}/{name}" for name in OUTPUTS],
                title=("Repeat the JVM comparison at the reviewed threshold · " + job["title"])[:200],
                description=f"Run the pinned public caller and its controls from {job['id']} on both revisions. "
                            f"Request stall checks at {row['after']['timeout']:g}s instead of {row['before']['timeout']:g}s. "
                            "Keep the original source and prepared inputs. Record the new measurements separately "
                            "without changing the published verdicts or deploying a policy.",
                expected="Collect the execution, JVM observations and runtime for a separate comparison.")
