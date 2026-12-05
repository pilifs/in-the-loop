"""Observe the real class origins and extension controls on the two prepared Maven deployments."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    directory = Path(__file__).resolve().parents[1]
    lock = directory / "observer-inputs.json"
    spec = json.loads(lock.read_bytes())
    if sha(lock) != sys.argv[1] or os.environ["ITL_READINESS_KEY"] != spec["readinessKey"]:
        raise ValueError("the observer requires the registered original consumer operation")
    job = os.environ["VERIFY_JOB_ID"]
    output = directory / "measurements" / job / "result.json"
    output.parent.mkdir(parents=True)
    recipe = Path(spec["recipe"])
    if sha(recipe) != spec["recipeSha256"]:
        raise ValueError("the original consumer build recipe changed")
    op = json.loads(Path("verification/readiness", spec["readinessKey"] + ".json").read_bytes())
    mirror, java, maven = op["reads"]
    jdk = Path(java["path"]).expanduser()
    result = {"registrationSha256": sha(lock), "job": job, "revisions": spec["revisions"],
              "jdkReleaseSha256": sha(jdk / "release"), "sides": {}}
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        env = dict(os.environ, PR558_MIRROR=os.path.expanduser(mirror), PR558_JDK=str(jdk),
                   PR558_MAVEN=os.path.expanduser(maven["path"]), CASE_JARS_TO=str(work / "artifacts"))
        classes = work / "classes"
        classes.mkdir()
        for side in ("parent", "fix"):
            dest = work / side
            dest.mkdir()
            row = result["sides"][side] = {"revision": spec["revisions"][side], "stage": "prepare consumer deployment"}
            try:
                subprocess.run([sys.executable, "-I", recipe, side, dest], env=env, check=True)
                graph = json.loads((dest / f"consumer-{side}-baseline.json").read_bytes())
                revision = json.loads((dest / f"imaging-{side}.json").read_bytes())["revision"]
                if graph["flags"] or revision != row["revision"]:
                    raise ValueError("the resolved consumer setting or revision changed")
                paths, order = [], []
                for entry in graph["entries"]:
                    jar = work / "artifacts" / side / "baseline" / f"{entry['index']:03d}-{entry['file']}"
                    paths.append(str(jar))
                    order.append({"file": entry["file"], "sha256": sha(jar)})
                if order != spec["sides"][side]:
                    raise ValueError("the ordered archives differ from the frozen downstream deployment")
                row.update(orderedArchives=order, stage="execute consumer")
                cp = os.pathsep.join(paths)
                if not (classes / "Consumer.class").is_file():
                    subprocess.run([jdk / "bin/javac", "-proc:none", "-cp", cp, "-d", classes,
                                    directory / "observer/Consumer.java"], check=True)
                read = subprocess.run([jdk / "bin/java", "-cp", str(classes) + os.pathsep + cp, "Consumer"],
                                      capture_output=True, text=True, check=True)
                row.update(stage="observed", readback=dict(line.split("=", 1) for line in read.stdout.splitlines()),
                           callerClassSha256=sha(classes / "Consumer.class"))
            finally:
                output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
