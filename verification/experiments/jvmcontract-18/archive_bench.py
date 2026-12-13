"""Measure both implementations against the immutable XTable setup receipt."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import archives


def main():
    pin = json.loads((HERE / "xtable.json").read_bytes())
    jar = Path(pin["path"]).expanduser()
    checker = os.environ["JVMCONTRACT"]
    if sys.argv[1:] == ["python"]:
        print(json.dumps(archives._python_identity(jar)))
        return
    expected = {key: pin[key] for key in ("sha256", "bytes", "entries")}
    samples = []
    result = {"schema": "jvmcontract-archive-measure/v1", "job": os.environ["VERIFY_JOB_ID"],
              "libTree": os.environ["JVMCONTRACT_LIB_TREE"], "identity": expected, "measurements": samples}
    for implementation in ("python", "rust", "rust", "python"):
        cmd = ([sys.executable, __file__, "python"] if implementation == "python" else
               [checker, "archive-id", "--json", "--jobs", "8", str(jar)])
        start = time.perf_counter()
        child = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        raw = child.stdout.read()
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        wall = time.perf_counter() - start
        if child.returncode:
            raise RuntimeError(f"{implementation} exited {child.returncode}")
        record = json.loads(raw)
        if implementation == "rust" and record.pop("schema") != "jvmcontract-archive-id/v1":
            raise ValueError("unknown archive schema")
        if record != expected:
            raise ValueError(f"{implementation} disagreed with setup: {record}")
        samples.append(dict(engine=implementation, seconds=wall, cpu=usage.ru_utime + usage.ru_stime,
                            peakKiB=usage.ru_maxrss))
        (HERE / "archive.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
