"""Run or reopen a numbered two-actor field-order contract on its exact compiled receiver."""
import argparse
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from targets import field_order, interfaces, route, runtime, runtime_jar, runtime_jdk, sidecar, workflow_ingest
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "jobs"))
import immutable


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jdk_identity(home):
    jdk = Path(home)
    files = {}
    for name in ("release", "bin/java", "bin/javac", "lib/modules"):
        with (jdk / name).open("rb") as file:
            files[name] = hashlib.file_digest(file, "sha256").hexdigest()
    return {"runtimeVersion": runtime_jdk.release(jdk)["JAVA_RUNTIME_VERSION"], "files": files}


def contract(folder, target):
    path = folder / target["memoryOrderContract"]
    raw = path.read_bytes()
    spec = json.loads(raw)
    claims = spec.get("claims", [])
    if (spec.get("schema") != "two-actor-field-order/v1" or not all(spec.get(k) for k in ("owner", "domain", "controls", "javaRule"))
            or not claims or len({q["id"] for q in claims}) != len(claims)):
        raise ValueError("register the receiver, actors, SC and Java questions, controls and domain")
    tasks = {t["id"]: t for t in target["tasks"]}
    for q in claims:
        task = tasks.get(q["bindingTask"], {})
        if (task.get("kind") != "replay" or task.get("revision") != q["revision"] or len(q["actors"]) != 2
                or len(set(q["actors"])) != 2 or q["expectedJava"] not in ("established", "open")
                or sorted(r["first"] for r in q["serial"]) != [0, 1] or len({r["selector"] for r in q["serial"]}) != 2
                or not all(q.get(k) for k in ("statement", "control", "falsifier", "expectedReturns", "expectedHappensBefore"))):
            raise ValueError("incomplete two-actor registration or control binding for " + q["id"])
    return spec, sha(raw)


def prepare(folder, example, target, question, spec, work):
    rev = question["revision"]
    plan = route.resolve(folder, example, target, question["bindingTask"])
    if isinstance(plan, interfaces.Unsupported) or tuple(plan.revisions) != (rev,):
        raise ValueError(f"{rev}: the public replay plan did not bind this revision")
    build = work / "build"
    prepared = route.prepare_revision(plan, rev, build, None)
    if isinstance(prepared, interfaces.Unsupported) or prepared.stage != "artifacts-ready":
        raise ValueError(f"{rev}: {getattr(prepared, 'diagnostic', None) or prepared}")
    original, = (a for a in runtime._checked(build, prepared) if a.role == "original")
    owner = spec["owner"]
    feature, = plan.artifacts[0]["jdks"]
    data = runtime_jar.effective_class(build / original.path, owner, int(feature))
    if not data:
        raise ValueError(f"{rev}: the original archive does not contain {owner}")
    controls = runtime.run_controls(plan, {rev: prepared}, work / "controls")
    oracle, = (c for c in target["controls"] if c["kind"] == "oracle")
    if (isinstance(controls, interfaces.Unsupported) or len(controls) != 1 or controls[0].exitCode != 0
            or not controls[0].observations or workflow_ingest.read_with_oracle(plan, oracle, controls) != [{"problems": []}]):
        raise ValueError(f"{rev}: the independent JVM controls did not pass")
    control = controls[0].identities
    if (control["replay"] != "original-jvm" or any(r.get("classSha256") != sha(data) for r in controls[0].observations)
            or control["inputs"]["oracleSha256"] != sha((folder / oracle["path"]).read_bytes())):
        raise ValueError(f"{rev}: the JVM class bytes or oracle differ from the prepared original")
    jdks = {"compileJdk": jdk_identity(prepared.toolchain["jdk"]["home"]), "jdk": jdk_identity(controls[0].identities["jdkHome"])}
    for role, identity in jdks.items():
        if identity != spec[role]:
            raise ValueError(f"{rev}: the {role} toolchain differs from the registration")
    lock = runtime.lock(plan, rev)
    return data, {"classSha256": sha(data), "sourceCommit": lock.commit, "source": lock.source,
                  **jdks, "classpath": control["classpath"], "driver": control["driver"],
                  "oracleSha256": sha((folder / oracle["path"]).read_bytes()),
                  "originalJVMControls": list(controls[0].observations)}


def fault_controls(actors, result):
    histories = result["histories"]
    trials = {"omitHistory": histories[:-1], "duplicateHistory": [histories[0], *histories[:-1]],
              "omitEnabledActor": [h for h in histories if h["order"][0] == 0]}
    changed = copy.deepcopy(histories)
    changed[0]["events"][0]["actor"] = 1 - changed[0]["events"][0]["actor"]
    trials["wrongActor"] = changed
    ordered = copy.deepcopy(histories)
    event = next(p for h in ordered for p in h["happensBefore"] if p)
    event.pop()
    trials["omitOrderingEdge"] = ordered
    if any(e["volatile"] for h in histories for e in h["events"]):
        dropped = copy.deepcopy(histories)
        for h in dropped:
            h["events"] = [e for e in h["events"] if not e["volatile"]]
        trials["omitVolatileAccess"] = dropped
    refusals = {}
    for name, rows in trials.items():
        try:
            field_order.check_histories(actors, rows)
        except ValueError as exc:
            refusals[name] = str(exc)
        else:
            raise ValueError(f"accepted the changed evidence: {name}")
    return refusals


def run(folder, example, target):
    spec, seal = contract(folder, target)
    bindings, results, prepared = {}, {}, {}
    with tempfile.TemporaryDirectory(prefix="field-orders-") as temp:
        for q in spec["claims"]:
            task = q["bindingTask"]
            if task not in prepared:
                data, bindings[task] = prepare(folder, example, target, q, spec, Path(temp) / task)
                prepared[task] = data
            actors = field_order.actors_from_class(prepared[task], spec["owner"], q["actors"])
            if [[a.field for a in actor.accesses] for actor in actors] != q["fields"]:
                raise ValueError(f"{q['id']}: the registered fields or their access order differ")
            samples = {r["selector"]: r["result"] for r in bindings[task]["originalJVMControls"]}
            for row in q["serial"]:
                first = row["first"]
                _, _, returns = field_order.execution(actors, [first] * 2 + [1 - first] * 2)
                if samples.get(row["selector"]) != row["result"] or returns != row["returns"]:
                    raise ValueError(f"{q['id']}: serial JVM control or actor returns differ for actor {first} first")
            result = field_order.coverage(actors)
            if (json.dumps(result["returns"]) != json.dumps(q["expectedReturns"])
                    or json.dumps(result["happensBeforeConsistentReturns"]) != json.dumps(q["expectedHappensBefore"])
                    or result["java"] != q["expectedJava"]):
                raise ValueError(f"{q['id']}: observed SC {result['returns']}, "
                                 f"happens-before {result['happensBeforeConsistentReturns']}, Java {result['java']}")
            methods = {a.method: {"codeSha256": a.code_sha256, "accesses": [v._asdict() for v in a.accesses]} for a in actors}
            results[q["id"]] = {"bindingTask": task, "methods": methods,
                                **result, "faultControls": fault_controls(actors, result)}
    sources = [Path(__file__), Path(field_order.__file__), Path(runtime_jar.__file__), Path(runtime.__file__),
               Path(workflow_ingest.__file__), Path(field_order.proof_coverage.__file__)]
    record = {"schema": spec["schema"], "contractSha256": seal, "receiver": spec["owner"], "domain": spec["domain"],
              "methodSha256": {p.name: sha(p.read_bytes()) for p in sources}, "bindings": bindings, "claims": results}
    return record, {sha(raw): raw for raw in prepared.values()}


def main(argv):
    import example_build as build
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example")
    parser.add_argument("--check", type=Path, help="rebuild the original classes, rerun the JVM controls and compare the complete receipt")
    args = parser.parse_args(argv)
    folder, = build.EXAMPLES.glob(args.example + "-*")
    example = build.load_example(folder)
    try:
        result, classes = run(folder, example, sidecar.load(folder, example))
        raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
        if args.check:
            if args.check.read_bytes() != raw:
                raise ValueError("the recorded class bindings, controls, schedules or happens-before results differ")
            for digest, data in classes.items():
                path = args.check.parent / "classes" / (digest + ".class.gz")
                if gzip.decompress(path.read_bytes()) != data:
                    raise ValueError("the recorded original class differs from the rebuilt class")
        else:
            job = os.environ.get("VERIFY_JOB_ID") or sha(raw)
            if not re.fullmatch(r"[A-Za-z0-9_-]+", job):
                raise ValueError("invalid job identity")
            path = folder / "records/memory-order" / job / "result.json"
            for digest, data in classes.items():
                immutable.publish(path.parent / "classes" / (digest + ".class.gz"), gzip.compress(data, mtime=0))
            immutable.publish(path, raw)
        for key, row in result["claims"].items():
            print(f"{key}: {row['terminalHistories']} SC histories, returns {row['returns']}, Java {row['java']}")
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")
    return 0
