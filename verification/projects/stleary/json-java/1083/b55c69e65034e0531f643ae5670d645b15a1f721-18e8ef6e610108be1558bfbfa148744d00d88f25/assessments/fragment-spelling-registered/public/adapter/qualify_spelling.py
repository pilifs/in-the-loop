"""Qualify seven fragment spelling histories against separate change-plan replays on the same JARs."""
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_environment
import project_evidence as evidence
import project_worker
from targets.public_comparison import jar_classes


def qualify():
    pair = evidence.load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    handoff = evidence.load(CASE / "handoff.json")
    task = evidence.route_task(plan, handoff)
    if (evidence.work_key(ROOT, CASE) != sys.argv[1] or CASE != ROOT / project_worker.folder(pair)
            or handoff["url"] != plan["url"] or handoff["revisions"] != plan["revisions"]
            or evidence.digest((ROOT / handoff["lock"]).read_bytes()) != handoff["lockSha256"]
            or os.environ["ITL_READINESS_KEY"] != task["receiptKey"]):
        raise ValueError("The comparison, caller registration or readiness receipt changed")
    for path, pinned in plan["pairedQualification"]["tools"].items():
        if evidence.digest((ROOT / path).read_bytes()) != pinned:
            raise ValueError("Qualification tool differs from its registration: " + path)

    job = os.environ["VERIFY_JOB_ID"]
    out = CASE / "runs" / job
    out.mkdir(parents=True, exist_ok=False)
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    record = {"schema": "project-execution/v1", "url": plan["url"], "revisions": plan["revisions"],
              "job": job, "planSha256": evidence.digest((CASE / "plan.json").read_bytes()),
              "handoffSha256": evidence.digest((CASE / "handoff.json").read_bytes()),
              "roleAdmission": gate, "rows": []}
    operation = "Admit the seven registered String histories and isolated slash predicate"
    try:
        if gate["blocked"]:
            raise ValueError(str(gate["blocked"]))
        with tempfile.TemporaryDirectory(prefix="json-pointer-fragments-") as scratch:
            work = Path(scratch)
            operation = "Measure fragment spelling, plain readbacks and slashSpelling(0) on both revisions"
            project_worker.run_public(plan, handoff, task, CASE / "public", out, work, record)
            operation = "Replay the seven String predictions through the registered change plan"
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            paired = work / "paired"
            paired.mkdir()
            trace = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py").trace
            trace(CASE, work / "classpath", evidence.load(out / "runtime.json"), jdk, out, paired)
            if not (out / "change-plan/result.json").is_file():
                raise ValueError(evidence.load(out / "change-plan/first-stop.json")["diagnostic"])
            operation = "Bind the change-plan caller to the bytecode observed by the independent JVM"
            measured = evidence.load(out / "observations.json")["deployments"]["pins"]["callerClasses"]
            if jar_classes(paired / "client.jar") != {"PublicCaller.class": measured["PublicCaller.class"]}:
                raise ValueError("The two readers used different caller bytes")
    except Exception as exc:
        record["blocker"] = f"{operation}. {exc}"
        evidence.write(out / "first-stop.json", {"operation": operation, "reason": str(exc)})
        raise
    finally:
        evidence.write(out / "execution.json", record)


if __name__ == "__main__":
    qualify()
