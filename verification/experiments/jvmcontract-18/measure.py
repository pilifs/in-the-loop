"""Offline timing probes, with the checker and pinned class paths of the assigned job."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "examples/tools"), str(HERE.parent / "pr-intake-routing")]
import checker_output
from targets import native_selectors, recipes, route, runtime, runtime_jdk, runtime_maven, sidecar

# Only immutable inputs are shared across measurements. Timeout, assertion, class order
# and observed state come from the original recorded invocation.
CASES = {
    "337": "receipts/caller-64-original/20261120T215228Z-ef138494",
    "346": "receipts/frame-64-last/20261120T222239Z-af91ad3f",
    "354": "records/foundation-180s-native/truncate-fix/20261121T232835Z-137e81f9",
    "359": "records/foundation-180s-native/contents-fix/20261121T232835Z-13364749",
    "355": "receipts/bounds-fix-lookup-startup/20261121T160956Z-f4085a4c",
    "360": "receipts/postorder-fix-node-startup/20261121T161007Z-f29152e7",
    "310": "receipts/clock-fix-observed/20261120T215155Z-bf2c3ceb",
}
JDK = Path.home() / ".sdkman/candidates/java"
CACHE = Path.home() / ".cache/in-the-loop"
BUILD = JDK / "25.0.5.0+8-tem"
JAVA = JDK / "21.0.13.0+9-tem"


def read(path):
    return json.loads(path.read_bytes())


def example(key):
    folder, = (ROOT / "examples").glob(key + "-*")
    return folder


def check(path, digest):
    if not path.is_file() or runtime.sha256(path) != digest:
        raise ValueError(f"absent or different {path} ({digest})")


def profile(row):
    search = row.get("search") or {}
    runs = search.get("runs") or []
    clocks = [r.get("phases") for r in runs]
    fields = ("symbolic", "encoding", "solving")
    times = {key: round(sum(c[key] for c in clocks), 6) if clocks and all(clocks) else None for key in fields}
    return dict(verdict=row["verdict"], target=row["target"], problem=row.get("problem"),
                complete=checker_output.wire.at(row, "stated", "bounds", "complete"),
                vacuity=checker_output.wire.at(row, "stated", "vacuity", "status"),
                replay=checker_output.wire.at(row, "replay", "reproduced"),
                assumptions=checker_output.wire.at(row, "stated", "assumptions"),
                driver=search.get("phases"), runs=len(runs), **times)


def launch(argv, work, home, name):
    cwd = work / name
    cwd.mkdir()
    (cwd / "verifier").mkdir()
    (cwd / "prepare").symlink_to(work / "prepare")
    env = runtime._verifier_env({"home": str(home)})
    env.update(JVMCONTRACT_JAR_RELEASE=runtime_jdk.feature(runtime_jdk.release(home)["JAVA_VERSION"]),
               XDG_CACHE_HOME=str(work / "cache"), HOME=str(work))
    usage = {}
    limit = int(argv[argv.index("--timeout") + 1])
    out, err = cwd / "stdout", cwd / "stderr"
    status, code, wall = runtime._run_one(argv, cwd, out, err, limit + 30, env, usage=usage)
    decoded, ended = checker_output.wire.read(out.read_text(), "prove", code, rows=1)
    if status != "exited" or not ended.ok:
        raise ValueError(f"checker {status} ({code}): {ended.reason} {err.read_text()[-350:]}")
    return dict(profile(decoded.outcomes[0]), wall=wall, exit=code, sha256=runtime.sha256(out), **usage)


def fixture(folder, task, work):
    plan = route.resolve(folder, read(folder / "example.json"), sidecar.load(folder, read(folder / "example.json")), task)
    rev, = plan.revisions
    where = work / "prepare" / rev
    if folder.name[:3] in ("346", "310"):
        # The checkout recipe accepts an explicitly named local mirror. Keep the
        # revision and the final JAR digest independent of the mirror name.
        from dataclasses import replace
        repo = "guava" if folder.name.startswith("346-") else "threetenbp"
        locked = runtime.lock(plan, rev)
        local = work / "mirrors"
        local.mkdir()
        os.environ["TARGETS_LOCAL_GIT_ROOT"] = str(local)
        # Git's local resolver requires the real folder under the selected root.
        import shutil
        shutil.copytree(CACHE / "git-mirrors" / (repo + ".git"), local / repo)
        where.mkdir(parents=True)
        locked = replace(locked, source={**locked.source, "repository": "local-git:" + repo})
        made = runtime.PREPARES[locked.source["route"]](plan, rev, locked, where)
    else:
        made = runtime.prepare(plan, rev, where)
    if getattr(made, "stage", None) != "artifacts-ready":
        raise ValueError(str(getattr(made, "diagnostic", made))[:550])
    return plan, made, where


def replay(key, work, exe):
    folder = example(key)
    path = folder / CASES[key] / "records/execution.json"
    record = read(path)["records"][-1]
    identity = record["identities"]
    (rev, ordered), = identity["classpath"].items()
    home = Path(identity["jdkHome"])
    if runtime_jdk.identity(home)["release"] != identity["jdkRelease"]:
        raise ValueError(f"runtime changed at {home}")
    where = work / "prepare" / rev
    if key in ("310", "337", "346"):
        fixture(folder, path.parents[2].name, work)
    else:
        where.mkdir(parents=True)
        cache = runtime_maven.Cache()
        adapter, *others = ordered
        if adapter["role"] != "adapter":
            raise ValueError("expected original adapter first")
        for jar in others:
            dest = where / jar["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            check(cache.path(jar["sha256"]), jar["sha256"])
            if not cache.restore(jar["sha256"], dest)[0]:
                raise ValueError("cached JAR could not be restored")
        builder = runtime._Build(where, BUILD, runtime._fixture_recipe())
        sources = [folder / name for name in read(folder / "target.json")["preparation"]["adapters"]]
        classes = builder.compile("adapter", sources, [item["path"] for item in others])
        builder.jar("adapter", classes, adapter["path"], "adapter", CASES[key])
    argv = [exe, *record["argv"][1:]]
    paths = [argv[i+1] for i, arg in enumerate(argv) if arg in ("--classes", "--classpath")]
    if paths != [f"prepare/{rev}/" + jar["path"] for jar in ordered]:
        raise ValueError("class path order differs")
    for jar in ordered:
        check(where / jar["path"], jar["sha256"])
    runs = [launch(argv, work, home, "first")]
    if "--observed-initializer" in argv and runs[0]["verdict"] == "verified":
        runs.append(launch(argv, work, home, "warm"))
    return dict(receipt=str(path.relative_to(ROOT)), receiptSha256=runtime.sha256(path),
                jdk=home.name, argv=argv[1:], measurements=runs)


def guava(work, exe):
    from inspect_bytecode import original_inputs
    from targets.public_comparison import class_digests
    base, = (ROOT / "verification/projects/google/guava/8921").glob("*-*")
    directory = base / "assessments/routing-1"
    spec = read(directory / "bytecode-question.json")
    jars, home, _ = original_inputs(directory, spec)
    old = read(base / "caller-target.json")["previousReceipts"]["parent"]
    jar = jars["parent"]
    classes = work / "prepare/caller"
    classes.mkdir(parents=True)
    subprocess.run([home / "bin/javac", "-parameters", "-cp", jar, "-d", classes,
                    *sorted((base / "public/caller").rglob("*.java"))], check=True)
    if class_digests(classes) != old["callerClasses"]:
        raise ValueError("different Guava caller")
    argv = [exe, *read(base / old["path"])["argv"][1:]]
    argv[argv.index("--classes") + 1] = "prepare/caller"
    argv[argv.index("--classpath") + 1] = str(jar)
    argv += ["--observed-initializer", spec["initializer"], "--work", "verifier/work"]
    first = launch(argv, work, home, "first")
    rows = [first]
    if first["verdict"] == "verified":
        rows.append(launch(argv, work, home, "warm"))
    return dict(receipt=old["path"], jdk=home.name, argv=argv[1:], measurements=rows)


def intervals(work, exe):
    plan, made, where = fixture(example("341"), "units-stream", work)
    expected = read(example("341") / "records/partitions.json")["stream"]["classpath"]
    if list(made.classpath) != [a["path"] for a in expected]:
        raise ValueError("different stream classpath")
    for a in expected:
        check(where / a["path"], a["sha256"])
    artifacts = {a.path: a for a in made.artifacts}
    inv = recipes.translate(plan).bind(plan, exe, {"stream": (where, made, [artifacts[n] for n in made.classpath])},
                                       "verifier", 60)
    argv = list(inv.argv)
    at = argv.index("--assume") + 1
    guard = argv[at]
    if "--batch-json" in subprocess.run([exe, "prove", "--help"], capture_output=True, check=True, text=True).stdout:
        from targets import interval_cover
        cells = [{"lo": i, "hi": i+1} for i in range(8)]
        # The registered slice is [0,8). Keep the original guard in every emitted leaf.
        rows, usage = interval_cover.batch(guard, cells, cells, argv, work,
            runtime._verifier_env({"home": str(JAVA)}), workers=max(1,int(float(os.environ["VERIFY_CPUS"]))),
            slice_end=8)
        return dict(guard=guard, slice=[0,8], batch=usage, measurements=[
            dict(profile(row["outcome"]), wall=row["seconds"], exit=row["exit"], **cell)
            for row, cell in zip(rows, cells, strict=True)])
    rows = []
    for i in range(8):
        argv[at] = f"{guard} && code >= {i} && code < {i+1}"
        row = launch(argv, work, JAVA, str(i))
        rows.append(dict(row, lo=i, hi=i+1))
        if row["verdict"] != "verified":
            break
    return dict(guard=guard, slice=[0, 8], measurements=rows)


def selectors(work):
    folder = example("345")
    tasks = [f"{name}-fix-fix" for name in ("bytes", "count", "page", "positive")]
    before = set((folder / "records/native-selectors/fix-fix").iterdir())
    start = time.monotonic()
    code = native_selectors.main(["345", ",".join(tasks)])
    elapsed = time.monotonic() - start
    created, = set((folder / "records/native-selectors/fix-fix").iterdir()) - before
    results = []
    for name in tasks:
        data = read(created / "tasks" / name / "result.json")
        if [c["selector"] for c in data["checked"]] != data["admitted"]:
            raise ValueError("selector coverage incomplete for " + name)
        results.append({k: data[k] for k in ("task", "wallSeconds", "status", "admitted", "checked", "batch", "cost") if k in data})
    if code or sum(len(r["checked"]) for r in results) != 312:
        raise ValueError("the registered 312 selectors did not all pass")
    return dict(wall=elapsed, tasks=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=[*CASES, "341", "345", "guava"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    exe = os.environ["JVMCONTRACT"]
    os.environ["JAVA_HOME"] = str(BUILD)
    for name in ("JVMCONTRACT_SOLVER", "JVMCONTRACT_BITWUZLA"):
        os.environ.pop(name, None)
    data = dict(schema="jvmcontract-measure/v1", case=args.key, job=os.environ["VERIFY_JOB_ID"],
                commit=os.environ["VERIFY_SOURCE_COMMIT"], tree=os.environ["JVMCONTRACT_LIB_TREE"],
                checker=runtime.sha256(exe))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        try:
            if args.key == "345":
                data.update(selectors(work))
            elif args.key == "341":
                data.update(intervals(work, exe))
            elif args.key == "guava":
                data.update(guava(work, exe))
            else:
                data.update(replay(args.key, work, exe))
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, runtime.Refused) as error:
            data["firstBlocker"] = str(error)[:700]
            raise
        finally:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
