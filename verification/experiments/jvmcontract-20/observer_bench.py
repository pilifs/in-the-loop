"""Matched Brief 18 command plus two unstripped assembly-flag controls."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "jvmcontract-18"))
import measure


def helper(work, name):
    return measure.read(work / name / "verifier/work/observed-helper.json")


def launches(work, name):
    return len(list((work / name / "verifier/work/observed").glob("*.stdout")))


def assembly(work, name, data, exe):
    op = measure.read(HERE.parents[2] / "verification/readiness" / (os.environ["ITL_READINESS_KEY"] + ".json"))
    home, = [Path(item).expanduser() for item in op["reads"] if isinstance(item, str) and Path(item).name == data["jdk"]]
    cwd = work / name
    cwd.mkdir()
    (cwd / "prepare").symlink_to(work / "prepare")
    (cwd / "verifier").mkdir()
    env = measure.runtime._verifier_env({"home": str(home)})
    flags = "-XX:ActiveProcessorCount=2"
    env.update(JVMCONTRACT_JAR_RELEASE=measure.runtime_jdk.feature(measure.runtime_jdk.release(home)["JAVA_VERSION"]),
               XDG_CACHE_HOME=str(work / "cache"), HOME=str(work), JAVA_TOOL_OPTIONS=flags)
    usage = {}
    out, err = cwd / "stdout", cwd / "stderr"
    status, code, wall = measure.runtime._run_one([exe, *data["argv"]], cwd, out, err, 90, env, usage=usage)
    rows, end = measure.checker_output.wire.read(out.read_text(), "prove", code, rows=1)
    if status != "exited" or not end.ok:
        raise ValueError("missing assembly proof")
    row = measure.profile(rows.outcomes[0])
    return dict(javaToolOptions=flags, helper=helper(work, name), wall=wall,
                verdict=row["verdict"], complete=row["complete"], vacuity=row["vacuity"], **usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=["guava", "355", "360"])
    args = parser.parse_args()
    exe = os.environ["JVMCONTRACT"]
    os.environ["JAVA_HOME"] = str(measure.BUILD)
    for name in ("JVMCONTRACT_SOLVER", "JVMCONTRACT_BITWUZLA"):
        os.environ.pop(name, None)
    out = HERE / "after" / (args.key + ".json")
    out.parent.mkdir(exist_ok=True)
    data = dict(schema="jvmcontract-measure/v1", case=args.key, job=os.environ["VERIFY_JOB_ID"],
                commit=os.environ["VERIFY_SOURCE_COMMIT"], tree=os.environ["JVMCONTRACT_LIB_TREE"],
                checker=measure.runtime.sha256(exe))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            data.update(measure.guava(work, exe) if args.key == "guava" else measure.replay(args.key, work, exe))
            for name, row in zip(("first", "warm"), data["measurements"], strict=True):
                row.update(helper=helper(work, name), launches=launches(work, name))
            index, = (work / "cache/in-the-loop/observed").glob("*/index.json")
            recorder = index.parent / "ObservedInitializer.class"
            original = measure.runtime.sha256(recorder)
            recorder.write_bytes(b"damaged")
            data["assembly"] = [assembly(work, "repair", data, exe), assembly(work, "reuse", data, exe)]
            rows = data["measurements"] + data["assembly"]
            if [r["helper"]["origin"] for r in rows] != ["embedded", "cache", "embedded", "cache"]:
                raise ValueError("unexpected cache path")
            if measure.runtime.sha256(recorder) != original:
                raise ValueError("failed cache recovery")
            if not all(r["verdict"] == "verified" and r["complete"] and r["vacuity"] == "non-vacuous" for r in rows):
                raise ValueError("missing complete non-vacuous result")
    except Exception as error:
        data["firstBlocker"] = str(error)[:300]
        raise
    finally:
        out.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
