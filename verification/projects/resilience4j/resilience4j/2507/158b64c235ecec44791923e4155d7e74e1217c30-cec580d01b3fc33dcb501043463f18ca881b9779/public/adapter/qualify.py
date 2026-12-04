"""Run the #2507 change plan on the same rebuilt archives as its independent JVM reader."""
import os
from pathlib import Path
import runpy
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
PUBLIC = CASE / "public"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import project_environment
from project_evidence import digest, load, registered_plan, work_key, write
from project_worker import run_public
from targets.public_comparison import jar_classes


def qualify():
    pair = load(CASE / "comparison.json")
    plan = registered_plan(CASE, pair)
    handoff = load(CASE / "handoff.json")
    task = next(row for row in handoff["tasks"] if row["task"] == plan["route"]["setupTask"])
    if (work_key(ROOT, CASE) != sys.argv[1] or handoff["url"] != plan["url"]
            or handoff["revisions"] != plan["revisions"]
            or digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]
            or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]):
        raise ValueError("The job inputs differ from the registered comparison or readiness task")

    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    execution = {"schema": "project-execution/v1", "url": pair["url"], "revisions": plan["revisions"],
                 "job": job, "planSha256": digest((CASE / "plan.json").read_bytes()),
                 "handoffSha256": digest((CASE / "handoff.json").read_bytes()), "roleAdmission": gate, "rows": []}
    operation = "Admit the registered inputs and toolchains"
    try:
        if gate["blocked"]:
            raise ValueError(str(gate["blocked"]))
        with tempfile.TemporaryDirectory(prefix="bulkhead-2507-") as tmp:
            work = Path(tmp)
            operation = "Run the public caller and strict queue predicate on both original deployments"
            run_public(plan, handoff, task, PUBLIC, out, work, execution)
            if execution.get("freshBuilds"):
                for archive in load(out / execution["freshBuilds"]):
                    delta = archive["memberChanges"]
                    if delta is None or set(delta) - {"META-INF/MANIFEST.MF"}:
                        raise ValueError(f"Unverified rebuilt member of {archive['side']}/{archive['jar']}")

            operation = "Qualify the seven caller histories through the application change plan"
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            os.environ.update(JAVA_HOME=str(jdk), PATH=str(jdk / "bin") + os.pathsep + os.environ["PATH"])
            trace = runpy.run_path(str(ROOT / "verification/experiments/java-pr-fast-follow/measure.py"))["trace"]
            trace(CASE, work / "classpath", load(out / "runtime.json"), jdk, out, work)
            result = out / "change-plan/result.json"
            if not result.is_file():
                raise ValueError(load(out / "change-plan/first-stop.json")["diagnostic"])
            observed = load(out / "observations.json")["deployments"]["pins"]["callerClasses"]
            if jar_classes(work / "client.jar") != {n: sha for n, sha in observed.items() if n != "UpgradeObservation.class"}:
                raise ValueError("The change plan compiled different caller bytecode")
    except Exception as error:
        execution["blocker"] = f"{operation}. {error}"
        write(out / "first-stop.json", {"operation": operation, "reason": str(error)})
        raise
    finally:
        write(out / "execution.json", execution)


if __name__ == "__main__":
    qualify()
