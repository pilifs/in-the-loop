"""Run only the registered ordinary caller histories and observe selected implementation entries."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
from project_evidence import digest, load, within, write
from project_environment import qualify
from targets import public_comparison, public_histories, runtime_jdk

PREP = HERE.parent / "java-pr-fast-follow/measure.py"
AGENT = ROOT / "examples/tools/targets/java/PublicHistoryAgent.cpp"


def trace(work, cache, runtime, jdk, public, side, spec, classes, agent, args):
    order = runtime["deployments"]["pins"]["classpath"][side]
    graph = [{"file":str(cache / path), "sha256":runtime["sha256"][path]} for path in order]
    classpath = os.pathsep.join([str(classes), *[r["file"] for r in graph]])
    folder = work / (side + "-" + args[0])
    folder.mkdir()
    config = folder / "coverage.tsv"
    targets = spec["methods"]
    config.write_text("directory\t"+str(folder)+"\nlimit\t8192\ntest\tPublicCaller\n"
                      + "".join("changed\t"+m+"\n" for m in targets)
                      + "".join("prefix\t"+m+"\n" for m in sorted({m.split("#")[0] for m in targets})))
    command = [str(jdk/"bin/java"), "-Xmx192m", "-cp", classpath, "RoutingMain", *args]
    values = {}
    diagnostics = {}
    for mode in ("plain","instrumented"):
        options = (["-agentpath:"+str(agent)+"="+str(config),
                    "-Xlog:class+load=info:file="+str(folder/"%p.loads")] if mode == "instrumented" else [])
        output = folder/(mode+".return")
        run = subprocess.run([command[0],"-Drouting.return="+str(output),*options,*command[1:]],cwd=folder,
                             capture_output=True,timeout=30,check=True)
        values[mode] = output.read_text()
        diagnostics[mode] = {"stdoutSha256":digest(run.stdout),"stderrSha256":digest(run.stderr)}
    plain, traced = values["plain"],values["instrumented"]
    if traced != plain:
        raise ValueError(f"instrumented and plain public return values differ: {values!r}")
    events, = list(folder.glob("*.events"))
    feature = int(runtime_jdk.feature(runtime_jdk.release(jdk)["JAVA_VERSION"]))
    evidence = public_histories.read_fork(events, graph, classes, "registered public caller", spec["revisions"][side],
                                          digest((jdk/"release").read_bytes()), feature)
    if evidence["stop"]:
        raise ValueError(evidence["stop"])
    hits = []
    for event in evidence["sequence"]:
        if event[0] != "hit":
            continue
        stack = [public_histories.method_frame(frame) for frame in event[4:]]
        top = stack[0]
        if top["member"] not in targets or not any(f["member"].startswith("PublicCaller#observe(") for f in stack):
            continue
        identity = evidence["classes"][str(top["loader"]) + ":" + top["member"].split("#")[0]]
        if not identity["originalProvider"]:
            raise ValueError("method-entry bytes or code source differ from the pinned artifact")
        hits.append({"method":top["member"], "callerBci":stack[1]["bci"], "caller":stack[1]["member"],
                     "classSha256":identity["classSha256"], "provider":identity["originalProvider"]})
    return {"args":args, "plain":plain, "instrumented":traced, "processDiagnostics":diagnostics, "eventSha256":evidence["rawSha256"],
            "originsSha256":evidence["loadOriginsSha256"], "classBytesSha256":evidence["classBytesSha256"], "entries":hits}


def main(directory, expected):
    registration = directory/"observation-request.json"
    request = load(registration)
    if digest(registration.read_bytes()) != expected:
        raise ValueError("the frozen supplemental registration differs")
    for name,sha in request["inputs"].items():
        if digest(within(ROOT,name).read_bytes()) != sha:
            raise ValueError("the registered input differs: "+name)
    job = os.environ["VERIFY_JOB_ID"]
    original = within(ROOT,request["original"])
    pair, plan, handoff = (load(original/(name+".json")) for name in ("comparison","plan","handoff"))
    if handoff["revisions"] != request["revisions"] or pair["url"] != request["url"]:
        raise ValueError("the original deployment belongs to another PR")
    out = directory/"runs"/job
    out.mkdir(parents=True,exist_ok=False)
    handoff["lock"] = request["originalLock"]
    roles = qualify(ROOT,pair,request,handoff)
    task = next(t for t in handoff["tasks"] if t["task"] == request["task"])
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    result = {"schema":"project-routing-observation/v1","job":job,"url":pair["url"],"revisions":handoff["revisions"],
              "registrationSha256":expected,"environments":roles}
    spec = importlib.util.spec_from_file_location("registered_intake_preparation", PREP)
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    stage = "recover original ordered artifacts"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            cache,runtime,changes = prep.prepare(original,work,handoff,task)
            public = work/"public"
            if request.get("caller"):
                if within(ROOT, request["caller"]) != directory or request["methods"]:
                    raise ValueError("the linked caller must run its own finite comparison on the original runtime")
                shutil.copytree(directory/"public", public)
                shutil.copyfile(original/"public/runtime.json", public/"runtime.json")
            else:
                shutil.copytree(original/"public",public)
            os.environ.update(PUBLIC_COMPARISON_CACHE=str(cache),PUBLIC_COMPARISON_JDK=str(jdk))
            stage = "run all registered public histories with their original providers"
            observed = public_comparison.replay(public,record=True,authored=True)
            write(out/"observations.json",observed)
            result["observationsSha256"] = digest((out/"observations.json").read_bytes())
            result["originalJars"] = runtime["sha256"]
            result["freshBuilds"] = changes
            if request["methods"]:
                stage = "bind actual method entry to loaded original bytes and compare the uninstrumented result"
                runner = work/"RoutingMain.java"
                runner.write_text("public class RoutingMain { public static void main(String[] args) throws Exception {"
                                  "java.nio.file.Files.writeString(java.nio.file.Path.of(System.getProperty(\"routing.return\")), PublicCaller.observe(args)); } }")
                classes = work/"caller-classes"; classes.mkdir()
                cp = os.pathsep.join(str(cache / f) for f in runtime["deployments"]["pins"]["classpath"]["fix"])
                public_comparison.compile_java(jdk,cp,classes,[runner,*sorted((public/"caller").rglob("*.java"))])
                agent = work/"history.so"
                subprocess.run(["g++","-std=c++17","-shared","-fPIC","-O2","-I"+str(jdk/"include"),
                                "-I"+str(jdk/"include/linux"),str(AGENT),"-o",str(agent)],check=True, timeout=60)
                result["methodEntries"] = {side:[trace(work,cache,runtime,jdk,public,side,request,classes,agent,args)
                                                 for args in request["tracedInputs"]] for side in ("parent","fix")}
    except Exception as exc:
        result["firstBlocker"] = {"operation":stage,"reason":str(exc)[:800]}
        raise
    finally:
        write(out/"measurement.json",result)


if __name__ == "__main__":
    main(within(ROOT,sys.argv[1]),sys.argv[2])
