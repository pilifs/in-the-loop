"""Compare native method records to the previous Python inventory on two real deployments."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import entry_discovery as old, jvm_inspect


def main(case, calls_only=False):
    spec = json.loads((HERE / "deployments.json").read_bytes())[case]
    checker = os.environ["JVMCONTRACT"]
    # Force the historical branch for the independent reference measurement.
    os.environ["JVMCONTRACT"] = str(HERE / "no-checker")
    os.environ["JAVA_HOME"] = str(Path(spec["jdk"]).expanduser())
    paths = {}
    for side, deployment in spec["sides"].items():
        paths[side] = []
        for row in deployment["jars"]:
            jar = Path(row["path"]).expanduser()
            if hashlib.sha256(jar.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("different deployment " + jar.name)
            paths[side].append(jar)
    expected = {}
    start = time.perf_counter()
    index = old.Index()
    for side, files in paths.items():
        hashes = [a["sha256"] for a in spec["sides"][side]["jars"]]
        view = index.view(files, hashes, 21)
        methods, classes = {}, {}
        for owner, (provider, item) in view.winners.items():
            classes[owner] = [provider, item.entry, item.sha]
            counts = {}
            for key, (digest, uncertain) in old.fingerprints(item, instruction_counts=counts).items():
                access, calls = item.methods()[key]
                methods[owner+"#"+"".join(key)] = [access, digest, uncertain, counts[key],
                    sorted(o+"#"+n+d for o,n,d in calls)]
        expected[side] = classes, methods
    elapsed = time.perf_counter() - start
    start = time.perf_counter()
    graph = jvm_inspect.deployment(paths["parent"], paths["fix"], 21, exe=checker, calls_only=calls_only)
    native = time.perf_counter() - start
    report = {"schema":"jvmcontract-deploy-measure/v1", "job":os.environ["VERIFY_JOB_ID"],
              "libTree":os.environ["JVMCONTRACT_LIB_TREE"], "case":case, "detail":graph.get("detail","full"), "python":elapsed, "rust":native,
              "classesChanged":len(graph["classes"]), "methodsChanged":len(graph["methods"]), "sides":{}}
    for side, name in (("parent", "before"), ("fix", "after")):
        classes, methods = expected[side]
        result = graph[name]
        actual = {key:[r["access"], r["bodyDigest"], r["classReview"], r["instructions"], r["calls"]]
                  for key, r in result["methods"].items()}
        mismatches = sorted(k for k in set(actual) | set(methods) if actual.get(k) != methods.get(k))
        report["sides"][side] = dict(classCount=len(classes), methodCount=len(methods), sameClasses=classes==result["effective"],
            differences=len(mismatches), firstMismatch=mismatches[:1],
            methodsSha256=hashlib.sha256(json.dumps(methods,sort_keys=True).encode()).hexdigest())
    path = HERE / ("calls" if calls_only else "diff") / (case + ".json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report,indent=2)+"\n")
    if not all(s["sameClasses"] and not s["differences"] for s in report["sides"].values()):
        raise ValueError("native inventory differs from the independent Python reading")


if __name__ == "__main__":
    main(sys.argv[1], "--calls-only" in sys.argv[2:])
