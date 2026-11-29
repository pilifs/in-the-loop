"""Run one registered pair, inside the job's prepared offline view."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SETUP = ROOT / "verification/setups/spring-boot-t01-t10"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def registration_sha(case_spec):
    return hashlib.sha256(json.dumps(case_spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def replay(case):
    from assess import assess
    if not os.environ.get("ITL_READINESS_DOOR") or not os.environ.get("T_BASE"):
        raise SystemExit("Run this comparison as a consumer of its prepared readiness operation.")
    case_spec = read(HERE / "claims.json")[case]
    task = next(r["override"] for r in read(SETUP / "tasks.manifest.json")["rows"] if r["override"]["case"] == case)
    operation = read(ROOT / "verification/readiness" / (task["needs"][0]["readiness"] + ".json"))
    pins = operation["describes"]["revisions"]
    mirror = Path.home() / ".cache/in-the-loop/git-mirrors/spring-boot.git"
    parent = subprocess.check_output(["git", "-C", mirror, "rev-parse", pins["fix"] + "^1"], text=True).strip()
    if parent != pins["parent"]:
        raise ValueError("Pinned parent is not the merge's first parent")
    env = dict(os.environ, CASE_MIRROR=str(mirror), CASE_FIX=pins["fix"], CASE_PARENT=parent,
               T_TEST_PROJECT=case_spec["testProject"])
    if case in ("T03", "T07"):
        env["CASE_GRADLE"] = str(Path.home() / ".cache/in-the-loop/spring-pr-links-p01-p30/tools/gradle-9.4.1")
    if case == "T08":
        env.update(CASE_INIT_IN_HOME="1", CASE_BUILDSRC_CHECKS_OFF="1")
    # The consumer's /tmp is a private on-disk directory mounted by jobs/sandbox.py.
    scratch = Path(os.environ.get("ITL_READINESS_SCRATCH", "/tmp"))
    with tempfile.TemporaryDirectory(dir=scratch, prefix=case + "-") as work:
        env["ITL_READINESS_SCRATCH"] = work
        failures = []
        signed = {"case": case, "readiness": task["needs"][0]["readiness"], "pins": pins,
                  "registrationSha256": registration_sha(case_spec), "sides": {}}
        for side in ("parent", "fix"):
            rc = subprocess.run(["bash", SETUP / "case_task.sh", case, "public-" + side, work], env=env).returncode
            path = Path(work) / (side + ".json")
            if path.exists():
                signed["sides"][side] = read(path)
            if rc:
                failures.append(side)
        dest = HERE / "measurements" / (case + ".json")
        signed["assessment"] = assess(case, signed)
        dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n")
        if failures:
            raise SystemExit(f"Unfinished measurements at {', '.join(failures)}")


if __name__ == "__main__":
    replay(sys.argv[1])
