"""Priority 5b baseline: reproduce VF-118 ClassLoader.loadClass strict stop with the job's current checker."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FOLLOW_UPS = ROOT / "verification/experiments/proof-follow-ups"
sys.path.insert(0, str(FOLLOW_UPS))
sys.path.insert(0, str(ROOT / "lib/python"))
import inputs
import jvmcontract_io as wire

EXPECTED_CALLER = {
    "streams/Partitions.class": "c0492871824ce1219467da92b85a119e2c5763109f34920a87a147b913109677",
    "streams/Scalar32.class": "9c774b5024d723111b4ed4eb04dda36e249a82ad4ad378cd0cf70b1e1e636f1a",
}
RELEASES = {
    "lz4-1.7.1": {"release": "1.7.1", "site": "net.jpountz.xxhash.XXHashFactory.classInstance:164"},
    "lz4-1.8.0": {"release": "1.8.0", "site": "net.jpountz.xxhash.XXHashFactory.classInstance:166"},
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_checker(binary, work, home, classes, jar, label):
    run_dir = work / label
    run_dir.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        JAVA_HOME=str(home),
        PATH=str(home / "bin") + os.pathsep + os.environ["PATH"],
    )
    argv = [
        str(binary),
        "prove",
        "streams.Partitions#history(int)",
        "--classes",
        str(classes),
        "--classpath",
        str(jar),
        "--assume",
        inputs.REG["guard"],
        "--assert",
        inputs.REG["assertion"],
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        str(inputs.REG["bounds"]["unwind"]),
        "--max-array-length",
        str(inputs.REG["bounds"]["maxArrayLength"]),
        "--timeout",
        "120",
        "--work",
        str(run_dir / "work"),
        "--report",
        str(run_dir / "report"),
        "--json",
    ]
    before_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.monotonic()
    proc = subprocess.run(argv, cwd=run_dir, env=env, capture_output=True, text=True, timeout=150)
    wall = round(time.monotonic() - t0, 4)
    after_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = round(
        (after_children.ru_utime - before_children.ru_utime)
        + (after_children.ru_stime - before_children.ru_stime),
        4,
    )
    rows = json.loads(proc.stdout)
    row, = rows
    facts = wire.facts(row)
    problem = row.get("problem") or ""
    return {
        "checkerSha256": digest(binary),
        "exit": proc.returncode,
        "wallSeconds": wall,
        "cpuSeconds": cpu,
        "searchSeconds": row.get("search", {}).get("seconds"),
        "verdict": row["verdict"],
        "facts": facts,
        "problem": problem,
        "outcomeSha256": hashlib.sha256(proc.stdout.encode("utf-8")).hexdigest(),
    }


def main():
    try:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    except OSError:
        pass
    home = inputs.jdk()
    current_bin = Path(os.environ["JVMCONTRACT"])
    historical_src = inputs.original("checker")
    sources = sorted((ROOT / "examples/653-lz4-warm-streaming-xxh32/adapter/streams").glob("*.java"))
    receipt = {
        "schema": "cold-factory-before/v1",
        "job": os.environ["VERIFY_JOB_ID"],
        "libTree": os.environ["JVMCONTRACT_LIB_TREE"],
        "readiness": os.environ["ITL_READINESS_KEY"],
        "pinnedCpus": len(os.sched_getaffinity(0)),
        "currentCheckerSha256": digest(current_bin),
        "historicalCheckerSha256": digest(historical_src),
        "releases": {},
    }
    cache = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    with tempfile.TemporaryDirectory(prefix="cold-factory-before-", dir=cache) as tmp:
        work = Path(tmp)
        historical_bin = work / "historical-jvmcontract"
        shutil.copyfile(historical_src, historical_bin)
        historical_bin.chmod(0o700)
        for key, spec in RELEASES.items():
            jar = inputs.original(key)
            classes = work / f"caller-{key}"
            compiled = inputs.compile_at(home, classes, [jar], *sources)
            if compiled != EXPECTED_CALLER:
                raise ValueError(f"unexpected compiled caller digests on {key}: {compiled}")
            current = run_checker(current_bin, work, home, classes, jar, f"current-{key}")
            historical = run_checker(historical_bin, work, home, classes, jar, f"historical-{key}")
            for name, obs in (("current", current), ("historical", historical)):
                if (
                    obs["verdict"] != "unverifiable"
                    or "java.lang.ClassLoader.loadClass(Ljava/lang/String;)Ljava/lang/Class;" not in obs["problem"]
                    or spec["site"] not in obs["problem"]
                ):
                    raise ValueError(f"{name} checker did not stop at expected loadClass site on {key}: {obs}")
            receipt["releases"][key] = {
                "release": spec["release"],
                "jarSha256": digest(jar),
                "caller": compiled,
                "expectedStopSite": spec["site"],
                "currentChecker": current,
                "historicalChecker": historical,
            }
    out_path = HERE / "cold-factory-before.json"
    out_path.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
