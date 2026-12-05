"""Execute one registered arm/position in a queued job and retain each side's first stop."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import deployment as dep

HERE, ROOT = dep.HERE, dep.ROOT
sys.path.insert(0, str(ROOT / "lib/benchmark"))
import run as benchmark


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def invoke(cmd, limit=120):
    result = benchmark.measure([str(a) for a in cmd], limit)
    result["argv"] = [str(a) for a in cmd]
    return result


def sources(side, pin, work, position):
    mirror = str(Path(pin["mirror"]).expanduser())
    rev = pin["parent" if side == "parent" else "merge"]
    path = ("spring-webmvc/src/test/java/org/springframework/web/servlet/mvc/method/annotation/ExceptionHandlerExceptionResolverTests.java"
            if position == 2 else "pom.xml")
    target = work / side / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(subprocess.check_output(["git", "--git-dir", mirror, "show", f"{rev}:{path}"]))
    return target.parents[len(Path(path).parts)-1]


def checker_result(result, method, native):
    """Store exact target/control identities and bounds failures before discarding bulky solver traces."""
    out = {k: v for k, v in result.items() if k not in ("stdout", "stderr")}
    out["stdoutSha256"] = digest_bytes(result["stdout"].encode())
    out["stderr"] = result["stderr"][-1200:]
    try:
        raw = json.loads(result["stdout"])
    except ValueError:
        out["diagnostic"] = result["stdout"][-1200:]
        return out
    if native:
        decoded = benchmark.wire.decode(result["stdout"], "prove")
        out["outcomes"] = [{k: v for k, v in r.items() if k not in ("search", "profile")}
                           for r in decoded.outcomes] if decoded.ok else []
        if not out["outcomes"]:
            out["diagnostic"] = result["stdout"][-1600:]
    else:
        props = [p for block in raw if isinstance(block, dict) for p in block.get("result", [])]
        out["properties"] = []
        for p in props:
            if method not in p.get("property", "") and p.get("status") == "SUCCESS":
                continue
            item = {k: p.get(k) for k in ("property", "status", "description", "sourceLocation")}
            if p.get("status") == "FAILURE":
                item["inputs"] = [s.get("values", [s.get("value")]) for s in p.get("trace", [])
                                  if s.get("stepType") == "input" and method in s.get("sourceLocation", {}).get("function", "")]
            out["properties"].append(item)
        out["propertyCount"] = len(props)
        out["messages"] = [b.get("messageText") for b in raw if isinstance(b, dict) and b.get("messageType") == "ERROR"][:4]
    return out


def run_stock(cl, cp, signature):
    stock = Path("/usr/bin/jbmc")
    model = Path("/usr/lib/core-models.jar")
    if (dep.sha(stock), dep.sha(model)) != ("200f4cbb273d94268cdf933ee1f7c5ea96c8abc95af83836c2ffc082a722ec35",
                                          "a31ef93bfe898d373bb7eca6aef3b9ee2ebf05b0fe8efb305f86528396ea49df"):
        raise ValueError("stock executable or stock model differs from registration")
    method = signature.split(":", 1)[0]
    cmd = [stock, cl, "--classpath", os.pathsep.join([*map(str, cp), str(model)]),
           "--function", method, "--unwind", "32", "--unwinding-assertions", "--throw-runtime-exceptions",
           "--max-nondet-array-length", "16", "--max-nondet-tree-depth", "4", "--sat-solver", "cadical", "--trace", "--json-ui"]
    return checker_result(invoke(cmd), method, False)


def run_native(classes, cp, spec, prop, work):
    exe = os.environ.get("JVMCONTRACT")
    if not exe or not os.environ.get("JVMCONTRACT_LIB_TREE"):
        raise ValueError("the runner did not supply the checker built from this job's source")
    cmd = [exe, "prove", "--classes", str(classes), spec["class"] + "#" + spec["nativeMethod"],
           "--classpath", os.pathsep.join(map(str, cp)), "--assert", prop, "--assume", spec.get("assume","true"),
           "--engine", "native", "--gaps", "strict", "--unwind", "32", "--max-array-length", "16",
           "--timeout", "120", "--work", str(work), "--json"]
    result = checker_result(invoke(cmd), spec["nativeMethod"], True)
    result["libTree"] = os.environ["JVMCONTRACT_LIB_TREE"]
    result["binarySha256"] = dep.sha(Path(exe))
    return result


def run_side(spec, side, row, classes, cp, jdk, work, pin):
    name, position = spec["class"], spec["position"]
    group = spec["arm"]
    original_cp = os.pathsep.join(map(str, cp))
    base = [jdk / "bin/java", "-Xmx384m", *spec.get("options", ["-ea"]), "-Djava.io.tmpdir=" + str(work)]
    if position == 17 and group in ("guided", "reproduction"):
        base += ["-cp", str(classes), name]
        args = [[mode, original_cp] for mode in ("api", "context", "neither")]
        if group == "reproduction":
            api = [p for p in cp if p.name.startswith("maven-api-")]
            impl = [p for p in cp if p not in api]
            args = [[side_label(side), mode, os.pathsep.join(map(str, api)), os.pathsep.join(map(str, impl))]
                    for mode in ("api", "context", "neither")]
    else:
        base += ["-cp", os.pathsep.join(map(str, [classes, *cp])), name]
        if position == 19 and group in ("guided","reproduction"):
            database = str(work / (side + ".mv"))
            args = [["write", database], ["read", database]]
            if group == "reproduction":
                args += [["order"]]
        elif spec.get("upstreamSource"):
            args = [[str(sources(side, pin, work, position))]]
        elif group == "reproduction":
            args = [[side_label(side)]]
        else:
            args = spec.get("calls", [[]])
    row["stage"] = "observe caller on original JVM"
    row["calls"] = []
    for arguments in args:
        call = invoke([*base, *arguments])
        row["calls"].append(call)
        if call["exit"] or call["killed"]:
            raise ValueError("original JVM caller stopped: " + (call["stderr"] or call["stdout"])[-1100:])
    if position == 17 and group in ("guided","reproduction"):
        # The API and adapter bytes are held fixed within a side. Bind each cold result to
        # the actual loader graph before trying to use one deployment's receipt on another.
        identities = {}
        records = row["orderedArchives"]
        for mode in ("api","context","neither"):
            api = [r["sha256"] for r in records if r["file"].startswith("maven-api-")]
            providers = [r["sha256"] for r in records if not r["file"].startswith("maven-api-")]
            config = {"revision":row["revision"],"jdkRelease":dep.sha(jdk/"release"),
                      "caller":dep.sha(classes/(name+".class")),"startup":"fresh process",
                      "api":api+providers if mode=="api" else api,
                      "context":providers if mode=="context" else [],
                      "contextParent":"api" if mode=="context" else "platform"}
            identities[mode] = digest_bytes(json.dumps(config,sort_keys=True).encode())
        row["coldDeploymentKeys"] = identities
        row["receiptTransfer"] = [{"from":old,"to":new,"accepted":identities[old]==identities[new]}
                                  for old in identities for new in identities]
        if len(set(identities.values())) != len(identities):
            raise ValueError("a changed provider deployment accepted a prior receipt")
    if spec.get("checker"):
        row["stage"] = "stock original and reachable post-call control"
        if spec.get("replayArgs"):
            row["jvmReplays"] = [invoke([*base, *a]) for a in spec["replayArgs"]]
        row["stock"] = {role: run_stock(name, [classes, *cp], signature)
                        for role, signature in spec["checker"].items()}
    if spec.get("nativeMethod"):
        row["stage"] = "strict native original and reachable post-call control"
        row["native"] = {role: run_native(classes, cp, spec, prop, work / (side + role))
                         for role, prop in (("property", "result"), ("falseControl", "false"))}
    row["stage"] = "measured"


def side_label(side):
    return "merge" if side == "fix" else side


def execute(spec, job, supplied=None):
    pin = dep.INPUTS[spec["position"]-1]
    if (spec["parent"], spec["merge"]) != (pin["parent"], pin["merge"]):
        raise ValueError("registration differs from the frozen pair")
    source = HERE / spec["source"]
    if dep.sha(source) != spec["sourceSha256"]:
        raise ValueError("caller source differs from the frozen observer")
    jdk, release = dep.stock_jdk(pin)
    row = {"schema":"transfer-execution/v1","job":job,"position":spec["position"],"arm":spec["arm"],
           "statementSha256":spec["statementSha256"],"sourceSha256":dep.sha(source),"jdk":release,"sides":{}}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        classes = work / "caller"
        classes.mkdir()
        paths = {}
        for side in ("fix", "parent"):
            observed = row["sides"][side] = {"revision": pin["merge" if side=="fix" else "parent"], "stage":"bind original deployment"}
            try:
                if supplied:
                    cp,identity=supplied(side)
                elif spec.get("upstreamSource"):
                    cp,identity=[],[]
                else:
                    cp,identity=dep.original_archives(spec["receipt"],side,spec["position"],spec["modules"],spec.get("auxiliary"))
                paths[side] = cp
                observed["orderedArchives"] = identity
            except (OSError, ValueError, KeyError, dep.classpath.Problem) as err:
                observed["firstFailedOperation"] = str(err)
        if "fix" in paths:
            javac = [jdk/"bin/javac","-proc:none","-g","-parameters","--release",str(spec.get("release",17))]
            if paths["fix"]:
                javac += ["-cp",os.pathsep.join(map(str,paths["fix"]))]
            row["compile"] = invoke([*javac,"-d",classes,source])
            if not row["compile"]["exit"]:
                row["callerClasses"] = {str(p.relative_to(classes)):dep.sha(p) for p in sorted(classes.rglob("*.class"))}
        for side, cp in paths.items():
            observed = row["sides"][side]
            if not row.get("callerClasses"):
                observed.update(stage="compile identical caller against merge", firstFailedOperation="merge class path unavailable or javac failed")
                continue
            try:
                run_side(spec, side, observed, classes, cp, jdk, work, pin)
            except (OSError, ValueError, KeyError, RuntimeError) as err:
                observed["firstFailedOperation"] = str(err)
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("registration", type=Path)
    ap.add_argument("digest")
    a = ap.parse_args()
    if dep.sha(a.registration) != a.digest:
        raise SystemExit("registration digest mismatch")
    job = os.environ["VERIFY_JOB_ID"]
    specification = json.loads(a.registration.read_bytes())
    result = execute(specification, job)
    result["registrationSha256"] = a.digest
    dest = HERE / "measurements" / specification["arm"] / f"{specification['position']:02}" / job / "result.json"
    dump(dest, result)
    print([(k, v["stage"], v.get("firstFailedOperation","")[:140]) for k,v in result["sides"].items()])
    # This measurement promises a receipt on each side, including the first unsupported operation.
    # It is a build failure if the observer could not compile or run on the registered deployment.
    sys.exit(int(any(s["stage"] != "measured" for s in result["sides"].values())))
