"""Run one registered arm on the prepared release. Every return keeps its first operation."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "examples/tools"))
import checker_output
from targets import interfaces, recipes, route, runtime, runtime_maven, sidecar, workflow

SETUP = ROOT / "verification/setups/formal-verification-opportunities"
MATCHED = "20261205-100000-formal-verification-matched-checker-matc-ee0c81c7"
REG = HERE / "registration.json"
ARM_SECONDS = 600


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return runtime.sha256(path)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def checked(path, expected):
    if not path.is_file() or sha(path) != expected:
        raise ValueError(f"missing or changed input {path.name} ({expected})")
    return path


def checker_source(reg):
    receipt = read(ROOT / "verification/results/2026/12/05" / MATCHED / "result.json")
    record = next(o for o in receipt["outputs"] if o["path"].endswith("/checker/jvmcontract"))
    if receipt["status"] != "passed" or record["sha256"] != reg["checkerSha256"]:
        raise ValueError("matched-checker collector identity differs")
    origins = [ROOT, Path.home() / "code/in-the-loop"]
    for base in origins:
        candidate = base / record["path"]
        if candidate.is_file():
            return checked(candidate, record["sha256"])
    raise FileNotFoundError(f"{MATCHED} output {record['path']} ({record['sha256']})")


def launch(command, cwd, dest, label, seconds, env):
    usage = {}
    stdout, stderr = dest / (label + ".stdout"), dest / (label + ".stderr")
    status, rc, wall = runtime._run_one([str(s) for s in command], cwd, stdout, stderr,
                                        max(1, seconds), env=env, usage=usage)
    return dict(status=status, exit=rc, wallSeconds=round(wall, 4), **usage,
                stdout=stdout.name, stdoutSha256=sha(stdout), stderr=stderr.name,
                stderrSha256=sha(stderr))


def recorded_caller(row, folder, home, directory, made):
    """Reproduce setup's exact class and put it in the same adapter slot in both matched arms."""
    spec = read(HERE/"setup-caller.json")
    if row["id"] not in spec["cases"] or sha(REG) != spec["priorRegistration"]:
        raise ValueError("setup caller does not belong to this registered pair")
    receipt = read(ROOT/"verification/results/2026/12/05"/spec["setupJob"]/"result.json")
    name = "side-" + row["side"] + ".json"
    output = next(o for o in receipt["outputs"] if o["path"].endswith("/"+name))
    if receipt["status"] != "passed" or output["sha256"] != spec["sideReports"][name]:
        raise ValueError("setup lost the per-release caller receipt")
    source = checked(folder/"adapter/Incremental.java",spec["sourceSha256"])
    raw = next(a for a in made.artifacts if a.role=="original")
    adapter = next(a for a in made.artifacts if a.role=="adapter")
    jar = directory/adapter.path
    classes = directory/"setup-class"
    classes.mkdir()
    subprocess.run([home/"bin/javac",*spec["compile"],"-cp",directory/raw.path,"-d",classes,source],
                   check=True,timeout=30,capture_output=True)
    compiled = checked(classes/"Incremental.class",spec["classSha256"])
    candidate = jar.with_suffix(".rebound")
    with zipfile.ZipFile(jar) as old, zipfile.ZipFile(candidate,"w") as new:
        checked_old = False
        for entry in old.infolist():
            data = old.read(entry)
            if entry.filename == "Incremental.class":
                import hashlib
                if hashlib.sha256(data).hexdigest() != spec["firstTargetClass"]:
                    raise ValueError("old adapter differs from its first measured class")
                data = compiled.read_bytes()
                checked_old = True
            new.writestr(entry,data)
        if not checked_old:
            raise ValueError("target adapter did not contain Incremental")
    candidate.replace(jar)
    return replace(made, artifacts=tuple(replace(a,sha256=sha(jar)) if a==adapter else a for a in made.artifacts))


def prepared(row, reg, work, trial):
    lock = read(checked(ROOT / reg["inputLock"]["path"], reg["inputLock"]["sha256"]))
    home = Path(next(e["path"] for e in lock["entries"] if e["id"] == "tool:jdk-21.0.13-9")).expanduser()
    checked(home / "lib/modules", reg["jdkModulesSha256"])
    receipt = read(ROOT / "verification/readiness/receipts" / (row["readiness"] + ".json"))
    if receipt["state"] != "ready" or receipt["key"] != row["readiness"] or not receipt["offline"]["network"]["enforced"]:
        raise ValueError("original offline readiness was withheld")
    folder = next((ROOT / "examples").glob(row["example"] + "-*"))
    frozen = HERE/"original-targets"/(row["example"]+".json")
    if frozen.is_file() and trial not in ("numbered-observer","paired-replay"):
        # Measured arms keep their original driver, classpath and oracle. The standard numbered
        # replay has a separate registration for its structured JVM observations.
        manifest = read(HERE/"numbered-observer.json")["targets"][row["example"]]
        checked(frozen,manifest["matchedTargetSha256"])
        if sha(folder/"target.json") != manifest["matchedTargetSha256"]:
            copied = work/"registered-target"/folder.name
            shutil.copytree(folder,copied,ignore=shutil.ignore_patterns("records","receipts","__pycache__"))
            shutil.copyfile(frozen,copied/"target.json")
            folder=copied
    example = read(folder / "example.json")
    target = sidecar.load(folder, example)
    plan = route.resolve(folder, example, target, row["task"])
    if isinstance(plan, interfaces.Unsupported):
        raise ValueError(plan.describe())
    revision, = plan.revisions
    cache = runtime_maven.Cache(work / "verified-inputs")
    if row["example"] != "341":
        locked = next(a for a in target["preparation"]["artifacts"] if a["revision"] == revision)
        for artifact in (target["preparation"]["artifacts"] if trial=="paired-replay" else [locked]):
            f = next(f for f in receipt["bundle"]["files"] if f["sha256"] == artifact["sha256"])
            cache.store(checked(Path(receipt["bundle"]["path"]) / f["path"], f["sha256"]), f["sha256"])
    elif revision == "bom":
        pin = read(folder / "controls/libraries.json")["io-fix"]["sha256"]
        held = runtime_maven.Cache().path(pin)
        cache.store(checked(held, pin), pin)
    runtime_maven.CACHE = cache.root
    os.environ["JAVA_HOME"] = str(home)
    before = time.monotonic()
    directory = work / "prepare" / revision
    made = runtime.prepare(plan, revision, directory)
    if getattr(made, "stage", None) != "artifacts-ready":
        raise ValueError(f"target preparation {getattr(made, 'failedStage', '')}: {getattr(made, 'diagnostic', made)}")
    if trial in ("setup-class", "confirm-setup", "whole-setup", "kernel-identity", "kernel-congruence"):
        made = recorded_caller(row,folder,home,directory,made)
    cp = [directory / name for name in made.classpath]
    artifacts = {a.path: a for a in made.artifacts}
    ordered = [artifacts[name] for name in made.classpath]
    sides = {revision: (directory, made, ordered)}
    inv = recipes.translate(plan).bind(plan, "jvmcontract", sides, "native", 600)
    classpath = [{"path": a.path, "sha256": sha(directory / a.path), "role": a.role} for a in ordered]
    if row["example"] == "341":
        original = read(folder / "records/partitions.json")[revision]["classpath"]
        if [(a["path"], a["sha256"]) for a in classpath] != [(a["path"], a["sha256"]) for a in original]:
            raise ValueError("current fixture classpath differs from example 341's recorded deployment")
    elif made.commit != row["revision"]:
        raise ValueError("published target resolved a different source revision")
    binding = dict(checkedEntry=inv.entry, entry=inv.entries[revision], classpath=classpath,
                   checkerSha256=reg["checkerSha256"], jdkModulesSha256=reg["jdkModulesSha256"],
                   claimSha256=plan.claim["sha256"] if "sha256" in plan.claim else workflow.canonical_digest(plan.claim),
                   guard=plan.claim.get("assume"), assertion=plan.claim["assert"], bounds=plan.claim["bounds"],
                   subject=row["subject"], revision=made.commit, task=row["task"], inputLock=reg["inputLock"]["sha256"])
    return folder, home, plan, cp, list(inv.argv), binding, round(time.monotonic()-before, 4)


def evidence(raw, ran):
    if ran["status"] != "exited":
        return {"status": "open", "firstBlocker": ran["status"]}
    decoded, exit_ = checker_output.wire.read(raw.read_text(errors="replace"), "prove", ran["exit"], rows=1)
    if not exit_.ok:
        return {"status": "open", "firstBlocker": exit_.reason}
    answer, = decoded.outcomes
    facts = checker_output.wire.facts(answer)
    return {"verdict": facts["verdict"], "complete": facts["complete"], "vacuity": facts["vacuity"],
            "status": "checker-result", "reason": checker_output.wire.text(answer.get("problem")) or
            checker_output.wire.text(answer.get("output")), "search": answer.get("search"),
            "counterexample": answer.get("counterexample")}


def baseline(row, data, work, dest, deadline):
    folder, home, plan, cp, argv, binding, prep = data
    executable = work / "jvmcontract"
    shutil.copyfile(checker_source(read(REG)), executable)
    executable.chmod(0o700)
    left = max(1, int(deadline-time.monotonic())-3)
    argv[0] = str(executable)
    argv[argv.index("--timeout")+1] = str(left)
    ran = launch(argv, work, dest, "checker", left+1, runtime._verifier_env({"home":str(home)}))
    obs = evidence(dest / ran["stdout"], ran)
    return dict(binding=binding, targetPreparationSeconds=prep, argv=["jvmcontract", *argv[1:]], execution=ran, observation=obs)


def census(row, data, work, dest, deadline):
    folder, home, plan, cp, _, binding, prep = data
    main = {"341": "chunks.DecodeCases", "648": "CodecCases", "649": "streams.HistoryCases"}[row["example"]]
    env = runtime._verifier_env({"home":str(home)})
    ran = launch([home/"bin/java", "-XX:-UsePerfData","-cp",os.pathsep.join(map(str, cp)),main], work, dest,
                 "jvm", deadline-time.monotonic()-2, env)
    if ran["exit"] != 0:
        raise ValueError("original JVM failed: " + (dest / ran["stderr"]).read_text()[-1200:])
    lines = (dest / ran["stdout"]).read_text().splitlines()
    if row["example"] == "341":
        import itertools
        bad_text = bad_eof = count = 0
        first = None
        for n in range(4):
            for letters in itertools.product("Aé😀", repeat=n):
                word = "".join(letters)
                for mask in range(1 << max(0, len(word.encode())-1)):
                    event = json.loads(lines[count])
                    if event["id"] != count:
                        raise ValueError("out of order selector")
                    bad_text += event["units"] != word.encode("utf-16-be").hex()
                    bad_eof += event["eof"] is not True
                    if count == 3:
                        first = dict(word=word,mask=mask,**event)
                    count += 1
        if len(lines) != count or count != 5578:
            raise ValueError("incomplete UTF-8 census")
        readback = dict(histories=count, incorrectUnits=bad_text, incorrectEOF=bad_eof, cutE=first)
    else:
        import re
        match = re.fullmatch(r"histories (\d+) failures (\d+)", lines[-1])
        expect = 262144 if row["example"] == "649" else 990
        if not match or int(match[1]) != expect:
            raise ValueError("incomplete JVM census")
        readback = dict(histories=expect, failures=int(match[2]), controls=lines[:-1])
    return dict(binding=binding, targetPreparationSeconds=prep, execution=ran, observation=readback)


def whole_deadline(start):
    job=os.environ.get("VERIFY_JOB_ID")
    if not job:
        raise ValueError("runner attempt identity is required for the 600-second whole-job cap")
    locations=[ROOT.parent/"attempt.json"]
    for home in (Path(os.environ.get("VERIFY_REPO",ROOT)),Path.home()/"code/in-the-loop"):
        locations.extend(sorted((home/"verification/.state/attempts"/job).glob("*/attempt.json"),reverse=True))
    for path in locations:
        if not path.is_file():
            continue
        attempt=read(path)
        if attempt.get("job")!=job or attempt.get("state")!="running":
            continue
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(attempt["startedAt"])).total_seconds()
        if age<0 or age>=ARM_SECONDS-10:
            raise ValueError("no remaining whole-job budget after checkout export")
        return start+ARM_SECONDS-age-8,{"runnerStartedAt":attempt["startedAt"],"attempt":attempt["id"],
                                       "secondsUsedBeforeWorker":round(age,3),"captureReserveSeconds":8}
    raise ValueError("cannot bind the original runner attempt start for the whole-job cap")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("arm", choices=["monolith","jvm","ranges","transition","controls","replay","kernel","pilots","mapping","pair-replay"])
    parser.add_argument("--trial", default="first")
    args=parser.parse_args()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start=time.monotonic()
    reg=read(REG)
    row=next(r for r in reg["claims"] if r["id"]==args.task)
    dest=HERE/"attempts"/args.trial/args.arm/args.task
    dest.mkdir(parents=True,exist_ok=True)
    record=dict(schema="stream-arm/v1",task=args.task,arm=args.arm,trial=args.trial,registrationSha256=sha(REG),
                environment={"cold":True,"osPageCache":"unknown","cpus":1,"memoryLimitBytes":4*1024**3},
                subject=row["subject"], side=row["side"])
    with tempfile.TemporaryDirectory(prefix="stream-arm-") as temp:
        work=Path(temp)
        operation="check frozen sources and prepare numbered target"
        try:
            deadline=start+ARM_SECONDS
            if args.trial in ("whole-job","whole-setup"):
                deadline,record["wholeJobBudget"]=whole_deadline(start)
            for name, wanted in reg["sources"].items():
                checked(ROOT/name, wanted)
            data=prepared(row,reg,work,args.trial)
            record["binding"]=data[5]
            operation=args.arm+" at "+row["entry"]
            if args.arm in ("monolith","jvm"):
                process=baseline if args.arm=="monolith" else census
            else:
                from methods import run
                process=lambda *a:run(args.arm,*a)
            record.update(process(row,data,work,dest,deadline))
        except Exception as e:
            record["firstFailedOperation"]=operation
            record["error"]=f"{type(e).__name__}: {e}"
            save(dest/"attempt.json",{**record,"elapsedSeconds":round(time.monotonic()-start,4)})
            raise
    record["elapsedSeconds"]=round(time.monotonic()-start,4)
    save(dest/"attempt.json",record)


if __name__ == "__main__":
    main()
