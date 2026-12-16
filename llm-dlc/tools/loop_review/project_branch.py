"""Recover one measured public comparison from Git for a separate worker attempt."""
import json
from pathlib import Path
import re
import tempfile

from . import claim_capture, digest, encode, jvm_comparison, prepared_logs
from .jvm_comparison import OUTPUTS

COMMAND = re.compile(r"python3 llm-dlc/tools/project_worker\.py "
                     r"(verification/projects/(?:[a-zA-Z0-9_-][a-zA-Z0-9_.-]*/)*[a-zA-Z0-9_-][a-zA-Z0-9_.-]*) "
                     r"([a-f0-9]{64})")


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
    data = tree.read_many(names)
    records = {p: (digest(data[p]), json.loads(data[p])) for p in names}
    for path, (sha, _) in records.items():
        if (inventory[path]["change"] != "added" or inventory[path]["sha256"] != sha
                or inventory[path]["bytes"] != len(data[path])):
            raise ValueError("comparison output differs from the collector inventory")
    (_, run), (_, obs), (runtime_sha, runtime) = (records[p] for p in names)
    jvm_comparison.readings(run, obs, runtime, runtime_sha, key)
    return records, run, obs, {p.removeprefix(prefix): raw.decode() for p, raw in data.items()}


def measurement(tree, directory, job, result, refs, jdk):
    records, run, obs, files = outputs(tree, directory, job, result)
    step, = prepared_logs.collect(tree, job, result, refs, comparison=True)
    layout, = result["readiness"]
    if not any(r.get("verified") is True and r.get("sha256") == jdk for r in layout["reads"]):
        raise ValueError("the worker did not verify the original JDK")
    return records, run, obs, dict(step=step, files=files, jdkTreeSha256=jdk)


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
        base = Path.home() / ".cache/in-the-loop"
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base, prefix="project-branch-") as temp:
            root = Path(temp)
            (root / path).parent.mkdir(parents=True)
            (root / path).write_bytes(source.read_many([path])[path])
            jars = project_evidence.original_jars(handoff, task)
            registered = project_evidence.scoped_runtime(root, registered, task, jars, worker=True)
    if encode(registered) != encode(executed):
        raise ValueError("the worker used different runtime inputs from the source registration")


def original(tree, source, job, result, refs, operation, graph):
    """Connect the historical worker's exact registration to the published measurements, including controls."""
    import pipeline
    import project_pr

    directory, _ = registration(job)
    if problems := pipeline.project_problems(job, source.sha):
        raise ValueError(problems[0])
    paths = [f"{directory}/{p}.json" for p in ("comparison", "plan", "handoff")]
    records = claim_capture._read(source, paths)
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
    artifacts, run, obs, before = measurement(tree, directory, job, result, refs, handoff["jdk"]["treeSha256"])
    records.update(artifacts)
    sources(source, route, obs, handoff, task, records[f"{directory}/runs/{job['id']}/runtime.json"][1])
    published = tree.read_text(directory + "/review.json")
    doc, questions = jvm_comparison.claims(published, graph, directory, job["id"])
    collectors = {job["id"]: dict(fulfilled=True, source=source.sha,
                                  outputs={o["path"]: o["sha256"] for o in result["outputs"]})}
    registration_rows = [{k: v for k, v in r.items() if k != "sides"} for r in doc["claims"]]
    if encode(registration_rows) != encode(plan["claims"]):
        raise ValueError("published claims differ from the registered plan")
    ids = [q["id"] for _, q in questions]
    if sorted(ids) != sorted(c["id"] for c in plan["claims"]) or set(ids) != {r["claim"] for r in run["rows"]}:
        raise ValueError("the publication must cover every registered and measured question and control")
    for index, q in questions:
        try:
            if index is None:
                claim_capture._observations(directory, plan, run, obs, q)
                continue
            link = claim_capture._link(directory, doc, q, records, collectors, evidence_class=q["evidenceClass"])
        except claim_capture.Gap as exc:
            raise ValueError(str(exc)) from exc
        if (link["job"] != job["id"]
                or link["receiptSha256"] != graph["nodes"]["job/" + job["id"]]["receiptSha256"]):
            raise ValueError("the measured project question differs from the signed history")
    return dict(directory=directory, ids=ids, published=published,
                observationsSha256=digest(before["files"]["observations.json"].encode()), measurement=before)


def collect(tree, fresh, result, refs, original):
    directory = original["directory"]
    _, _, _, after = measurement(tree, directory, fresh, result, refs, original["measurement"]["jdkTreeSha256"])
    return dict(directory=directory, published=original["published"],
                before=original["measurement"], after=after)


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
