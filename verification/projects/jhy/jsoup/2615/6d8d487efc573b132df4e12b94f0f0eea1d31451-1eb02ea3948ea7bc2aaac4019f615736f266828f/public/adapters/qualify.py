"""Run the application change plan on a second build of the exact classpaths the public caller used."""
import os
from pathlib import Path
import runpy
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs")]

import classpath
from project_evidence import load, write
from project_worker import rebuilt


def main():
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    execution = load(out / "execution.json")
    handoff = load(CASE / "handoff.json")
    registration = load(CASE / "plan.json")
    task = next(t for t in handoff["tasks"] if t["task"] == registration["route"]["setupTask"])
    runtime = load(out / "runtime.json")
    inputs = classpath.written(classpath.receipt_at(str(ROOT / task["receipt"])), registration["route"]["module"])
    jdk = Path(handoff["jdk"]["path"]).expanduser()
    with tempfile.TemporaryDirectory(prefix="jsoup-change-plan-") as tmp:
        work = Path(tmp)
        operation = "Rebuild and bind both ordered classpaths to the independent JVM execution"
        try:
            jars, _, _ = rebuilt(handoff, task, work, fresh=True)
            cache = work / "classpath"
            laid = classpath.laid(inputs, jars, Path(os.environ["ITL_READINESS_M2"]), cache)
            for side, entries in laid["bound"].items():
                actual = [{"file": e["file"], "sha256": e["sha256"]} for e in entries]
                if actual != execution["classpath"]["pins"][side]:
                    raise ValueError(f"The {side} classpath differs from the public observation")
            operation = "Qualify the twelve registered predictions through the application change plan"
            os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            trace = runpy.run_path(str(ROOT / "verification/experiments/java-pr-fast-follow/measure.py"))["trace"]
            trace(CASE, cache, runtime, jdk, out, work)
        except Exception as exc:
            write(out / "change-plan/first-stop.json", {"operation": operation, "diagnostic": str(exc)})
            raise


if __name__ == "__main__":
    main()
