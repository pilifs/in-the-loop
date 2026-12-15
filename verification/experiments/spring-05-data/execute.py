"""Run the two selector controls in the queue on fresh, entry-verified copies of the original modules."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import project_evidence as evidence
from project_evidence import digest, load, write
import project_worker as worker
from targets import public_comparison, upgrade_replay


def require(condition, message):
    if not condition:
        raise ValueError(message)


def invoke(command, env, seconds):
    argv = list(map(str, command))
    call = subprocess.run(argv, text=True, capture_output=True, env=env, timeout=seconds)
    return dict(argv=argv, exit=call.returncode, killed=False, stdout=call.stdout, stderr=call.stderr[-1500:])


def execute(path, expected, work, result):
    require(digest(path.read_bytes()) == expected, "changed selector registration")
    task = load(path)
    statement = next(q for q in load(HERE / "checks/registration.json") if q["position"] == task["position"])
    sha = digest(json.dumps(statement, sort_keys=True, ensure_ascii=False).encode())
    require(sha == task["statementSha256"], "changed property or control")
    for filename, wanted in statement["inputs"].items():
        require(digest((ROOT / filename).read_bytes()) == wanted, "changed input " + filename)
    case = ROOT / statement["comparison"]
    plan, handoff = load(case / "plan.json"), load(case / "handoff.json")
    spec = plan["route"]["formalAttempt"]
    require(spec == statement["attempt"] and handoff["revisions"] == plan["revisions"] ==
            {"parent": task["parent"], "fix": task["merge"]}, "changed guard, assertion or pins")
    selected = evidence.route_task(plan, handoff)
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    release = digest((jdk / "release").read_bytes())
    require(release == evidence.pinned_runtime(ROOT, plan)["jdkReleaseSha256"], "different JDK")
    env = dict(os.environ, JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
    result.update(position=task["position"], arm=task["arm"], registrationSha256=expected,
                  statementSha256=sha, sourceSha256=task["sourceSha256"], sides={},
                  jdk=dict(id=handoff["jdk"]["id"].removeprefix("tool:"), lockTree=handoff["jdk"]["treeSha256"],
                           release=release), stage="rebuild original deployments")
    receipt = evidence.task_receipt(ROOT, selected, worker=True)
    order = worker.scopes.written(receipt, plan["route"]["module"])
    jars, _, changes = worker.rebuilt(handoff, selected, work)
    result["archiveBindings"] = changes
    deployed = worker.scopes.laid(order, jars, Path(env["ITL_READINESS_M2"]), work / "cp",
                                  Path(env["ITL_READINESS_VIEW"]), worker.held_trees(selected))
    result["receiptKey"] = selected["receiptKey"]
    result["bundle"] = receipt["bundle"]["digest"]
    classes = work / "classes"
    classes.mkdir()
    driver = HERE / task["source"]
    require(digest(driver.read_bytes()) == task["sourceSha256"], "changed independent control")
    sources = sorted((case / "public/caller").glob("*.java"))
    result["stage"] = "compile the unchanged predicates with their controls"
    compile_call = invoke([jdk / "bin/javac", "-parameters", "-cp", deployed["classPath"]["parent"],
                           "-d", classes, *sources, driver], env, 60)
    result["compile"] = compile_call
    require(compile_call["exit"] == 0, "caller compilation failed")
    compiled = public_comparison.class_digests(classes)
    result["callerClasses"] = compiled
    original = {key: value for key, value in compiled.items() if key != task["class"] + ".class"}
    require(original == statement["predicateClasses"], "the first native caller class bytes changed")
    binary = env["JVMCONTRACT"]
    checker = digest(Path(binary).read_bytes())
    for side in ("parent", "fix"):
        cp = deployed["classPath"][side]
        bound = deployed["bound"][side]
        row = result["sides"][side] = dict(revision=plan["revisions"][side], stage="replay",
            orderedArchives=[{**e, "file": Path(e["file"]).name} for e in bound])
        log = work / (side + ".loads")
        replay = invoke([jdk / "bin/java", "-XX:-UsePerfData", "-Duser.timezone=UTC",
                         "-Xlog:class+load=info:file=" + str(log), "-cp", str(classes) + os.pathsep + cp, task["class"]], env, 25)
        row["calls"] = [replay]
        require(replay["exit"] == 0, "JVM control did not complete")
        origins = upgrade_replay.class_origins(log.read_text())
        expected_origins = {task["class"]: classes, spec["entry"].split("#")[0]: classes}
        expected_origins.update({name: Path(cp.split(os.pathsep)[slot]) for name, slot in statement["providers"].items()})
        for cls, src in expected_origins.items():
            require(origins.get(cls) == {src.resolve()}, "unexpected JVM origin of " + cls)
        row["origins"] = {cls: src.name for cls, src in expected_origins.items()}
        row["native"] = {}
        for role, assertion in (("property", spec["assert"]), ("falseControl", "false")):
            row["stage"] = role
            trial = invoke([binary, "prove", spec["entry"], "--classes", classes, "--classpath", cp,
                            "--engine", "native", "--gaps", "strict", "--assume", spec["assume"], "--assert", assertion,
                            "--timeout", "60", "--unwind", "32", "--max-array-length", "96", "--json"], env, 100)
            row["native"][role] = trial
            trial.update(binarySha256=checker, libTree=env["JVMCONTRACT_LIB_TREE"])
            trial["outcomes"] = json.loads(trial.pop("stdout"))
        row["stage"] = "measured"
    result["stage"] = "measured"


if __name__ == "__main__":
    task_path, registration = sys.argv[1:]
    job = os.environ["VERIFY_JOB_ID"]
    record = dict(job=job, stage="read registration")
    try:
        with tempfile.TemporaryDirectory() as folder:
            execute(Path(task_path), registration, Path(folder), record)
    finally:
        write(ROOT / load(task_path)["output"] / job / "selectors.json", record)
