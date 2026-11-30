"""Execute a registered project plan inside a verification job, keeping new receipts and the first stop."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from project_evidence import ROOT, digest, load, work_key, write
from project_pr import Problem, folder

sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import interfaces, public_comparison, route, runtime_maven


def original_jars(handoff, task):
    sides = {}
    for output in task["outputs"]:
        doc = output["contents"]
        for side, entry in doc.get("sides", {}).items():
            if entry["revision"] != handoff["revisions"].get(side):
                raise Problem("artifact inventory belongs to another revision")
            sides[side] = entry["classpath"]
        if "jars" in doc:
            side = doc["step"]
            if doc["revision"] != handoff["revisions"].get(side):
                raise Problem("setup artifact manifest belongs to another revision")
            sides[side] = doc["jars"]
    if set(sides) != {"parent", "fix"} or not all(sides.values()):
        raise Problem("request a setup task that records both original artifact inventories")
    return sides


def rebuilt(handoff, task, work):
    if not os.environ.get("ITL_READINESS_VIEW"):
        raise Problem(f"run the build on its prepared inputs with --needs-readiness {task['operation']}")
    request = load(ROOT / handoff["setup"]["request"])
    case = next(c for c in request["cases"] if c["case"] == handoff["setup"]["case"])
    build = next(t for t in case["tasks"] if t["name"] == task["task"])
    kept, out = work / "jars", work / "build"
    out.mkdir()
    env = {**os.environ, "CASE_JARS_TO": str(kept), "ITL_READINESS_OUT": str(out)}
    for step in build["steps"]:
        subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", step["run"]], env=env, cwd=ROOT, check=True)
    for side, entries in original_jars(handoff, task).items():
        for row in entries:
            path = kept / side / row["name"]
            if not path.is_file() or digest(path.read_bytes()) != row["sha256"]:
                raise Problem(f"the rebuilt {side} {row['name']} differs from setup; compare the two builds")
    return kept


def run_targets(plan, handoff, task, asset, out, work, result):
    example, target = load(asset / "example.json"), load(asset / "target.json")
    jars = original_jars(handoff, task)
    cache = runtime_maven.Cache()
    if not all(cache.path(a["sha256"]).is_file() for entries in jars.values() for a in entries):
        kept = rebuilt(handoff, task, work)
        os.environ["TARGETS_CACHE"] = str(work / "cache")
        runtime_maven.CACHE = work / "cache"
        for side, entries in jars.items():
            for item in entries:
                runtime_maven.Cache().store(kept / side / item["name"], item["sha256"])
    shared = {}
    for claim in plan["claims"]:
        for side, name in claim["tasks"].items():
            commit = handoff["revisions"][side]
            if target["history"]["revisions"][side]["commit"] != commit:
                raise Problem(f"{name}: the numbered target selects another revision")
            frozen = load(asset / target["preparation"]["capturedBuilds"][side])
            original = [a["sha256"] for a in frozen["artifacts"] if a["role"] == "original"]
            if not original or not set(original) <= {a["sha256"] for a in jars[side]}:
                raise Problem(f"{name}: selected original bytes differ from the setup receipt")
            prior = set((asset / "receipts" / name / "executions").glob("*"))
            receipt = route.run(asset, example, target, name, work / "proof", shared=shared, checker_seconds=120)
            attempts = set((asset / "receipts" / name / "executions").glob("*")) - prior
            if len(attempts) != 1:
                raise Problem(f"{name}: expected one new execution, found {len(attempts)}")
            execution = attempts.pop()
            saved = out / "receipts" / name
            shutil.copytree(execution, saved / "executions" / execution.name)
            row = {"claim": claim["id"], "side": side, "task": name, "execution": execution.name}
            if isinstance(receipt, interfaces.Unsupported):
                row.update(kind="open", blocker=receipt.describe())
            else:
                if receipt.attempt != execution.name:
                    raise Problem(f"{name}: receipt belongs to another execution")
                shutil.copytree((asset / receipt.path).parent, saved / execution.name)
                row.update(kind="target", receipt=f"receipts/{name}/{execution.name}/result.json")
            result["rows"].append(row)


def run_public(plan, handoff, task, asset, out, work, result):
    from targets import runtime_jdk
    jars = original_jars(handoff, task)
    kept = rebuilt(handoff, task, work)
    case = work / "public"
    shutil.copytree(asset / "caller", case / "caller")
    comparison = load(asset / "comparison.json")
    if comparison["revisions"] != handoff["revisions"] or comparison["source"].lower() != handoff["url"]:
        raise Problem("public caller registration belongs to a different comparison")
    write(case / "comparison.json", comparison)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    release = digest((jdk / "release").read_bytes())
    if (asset / "runtime.json").exists():
        runtime = load(asset / "runtime.json")
        if runtime["jdkReleaseSha256"] != release:
            raise Problem("the project caller and setup selected different JDKs")
    else:
        if any(len(rows) != 1 for rows in jars.values()):
            raise Problem("recover the original dependency order from the build task")
        runtime = {"cache": "prepared", "jdk": jdk.name, "jdkReleaseSha256": release, "sha256": {},
                   "deployments": {"pins": {"classpath": {s: [f"{s}/{v[0]['name']}"] for s,v in jars.items()},
                                            "providers": {plan["route"]["provider"]: 0}}}}
    cache = work / "classpath"
    bound = {}
    for name, deployment in runtime["deployments"].items():
        bound[name] = {}
        for side, order in deployment["classpath"].items():
            products = {row["name"]: row["sha256"] for row in jars[side]}
            bound[name][side] = []
            for item in order:
                path = Path(item)
                if path.is_absolute() or ".." in path.parts:
                    raise Problem("invalid original classpath entry")
                expected = products.get(path.name)
                if expected:
                    source = kept / side / path.name
                else:
                    expected = runtime["sha256"][item]
                    m2 = Path(os.environ["ITL_READINESS_M2"])
                    source = next((p for p in m2.rglob(path.name) if digest(p.read_bytes()) == expected), None)
                    if not source:
                        raise Problem(f"prepare the runtime dependency {path.name} at its registered digest")
                if digest(source.read_bytes()) != expected:
                    raise Problem(f"the classpath bytes differ for {item}")
                dest = cache / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists() and digest(dest.read_bytes()) != expected:
                    raise Problem("two deployments give the same classpath name different contents")
                shutil.copyfile(source, dest)
                runtime["sha256"][item] = expected
                bound[name][side].append({"file": item, "sha256": expected})
    write(case / "runtime.json", runtime)
    os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache), PUBLIC_COMPARISON_JDK=str(jdk))
    measured = public_comparison.replay(case, record=True, authored=True)
    write(out / "runtime.json", runtime)
    write(out / "observations.json", measured)
    result.update(classpath=bound, observations="observations.json", jdk=runtime_jdk.release(jdk)["JAVA_VERSION"])
    result["rows"] = [{"claim": row["id"], "kind": "finite", "side": row["side"], "outcome": row["outcome"]}
                      for deployment in measured["deployments"].values() for row in deployment["observations"]]


def main(directory):
    pair = load(directory / "comparison.json")
    plan, handoff = (load(directory / f"{stem}.json") for stem in ("plan", "handoff"))
    job = os.environ.get("VERIFY_JOB_ID")
    if not job or directory != ROOT / folder(pair):
        raise Problem("run the project check as a verification job on its registered directory")
    revisions = {"parent": pair["before"], "fix": pair["after"]}
    for document in (plan, handoff):
        if document["url"] != pair["url"] or document["revisions"] != revisions:
            raise Problem("project plan and setup must both match the submitted comparison")
    if digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]:
        raise Problem("the setup input lock has changed")
    asset = (ROOT / plan["route"]["asset"]).resolve()
    if not asset.is_relative_to(ROOT):
        raise Problem("project assets must be inside the checkout")
    task = next(row for row in handoff["tasks"] if row["task"] == plan["route"]["setupTask"])
    out = directory / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "project-execution/v1", "url": pair["url"], "revisions": revisions, "job": job,
              "planSha256": digest((directory / "plan.json").read_bytes()),
              "handoffSha256": digest((directory / "handoff.json").read_bytes()), "rows": []}
    try:
        with tempfile.TemporaryDirectory(prefix="project-proof-") as tmp:
            worker = {"numbered-target": run_targets, "public-comparison": run_public}[plan["route"]["kind"]]
            worker(plan, handoff, task, asset, out, Path(tmp), result)
    except (Problem, ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        result["blocker"] = str(exc)
        raise
    finally:
        write(out / "execution.json", result)


if __name__ == "__main__":
    location = Path(sys.argv[1]).resolve()
    if len(sys.argv) != 3 or work_key(ROOT, location) != sys.argv[2]:
        raise SystemExit("the job's source plan, caller, worker or setup handoff has changed")
    main(location)
