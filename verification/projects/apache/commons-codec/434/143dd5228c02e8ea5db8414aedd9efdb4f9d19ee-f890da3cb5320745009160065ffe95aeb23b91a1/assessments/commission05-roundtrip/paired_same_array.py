"""Run the registered change plan for the seven public Base16 histories on both original JARs."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path.cwd()
CASE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import case_helpers
import project_environment
import project_evidence as evidence
import project_worker


def main():
    pair = evidence.load(CASE / "comparison.json")
    plan = evidence.registered_plan(CASE, pair)
    registered = plan["supportingChangePlan"]
    public = CASE / "public"
    handoff = evidence.load(CASE / "handoff.json")
    task = evidence.route_task(plan, handoff)
    gate = project_environment.admission(ROOT, pair, plan, handoff)
    if task["receiptKey"] != os.environ["ITL_READINESS_KEY"] or gate["blocked"]:
        raise ValueError("The pinned task must admit each history and its control.")
    for name, expected in registered["tools"].items():
        if evidence.digest((ROOT / name).read_bytes()) != expected:
            raise ValueError(f"Change-plan tool identity differs at {name}")
    out = CASE / "runs" / os.environ["VERIFY_JOB_ID"]
    out.mkdir(parents=True, exist_ok=False)
    step = "recover both original JARs from the prepared inputs"
    try:
        with tempfile.TemporaryDirectory(prefix="paired-base16-") as tmp:
            work = Path(tmp)
            jars, _, changes = project_worker.rebuilt(handoff, task, work)
            runtime = evidence.pinned_runtime(ROOT, plan)
            if changes or any(evidence.digest((jars / name).read_bytes()) != sha
                              for name, sha in runtime["sha256"].items()):
                raise ValueError("The rebuilt archives differ from the pinned JAR bytes.")
            spec = evidence.load(public / "comparison.json")
            chosen = {q["id"]: q for q in spec["questions"]}
            spec["questions"] = [chosen[q] for q in registered["claims"]]
            selected = work / "selected"
            shutil.copytree(public / "caller", selected / "public/caller")
            evidence.write(selected / "public/comparison.json", spec)
            scratch = work / "change"
            scratch.mkdir()
            step = "compare the registered calls on both original deployments through the application change plan"
            trace = case_helpers.load(ROOT / "verification/experiments/java-pr-fast-follow/measure.py").trace
            jdk = Path(handoff["jdk"]["path"]).expanduser()
            trace(selected, jars, runtime, jdk, out, scratch)
            report = evidence.load(out / "change-plan/result.json")
            if report["executionState"] != "complete":
                raise ValueError("The change plan stopped before grading every history.")
            evidence.write(out / "paired-same-array.json", {
                "revisions": plan["revisions"], "claims": {q["id"]: q["status"] for q in report["claims"]},
                "runtimeSha256": plan["route"]["runtimeSha256"], "jars": runtime["sha256"],
                "callerSha256": evidence.digest((scratch / "classes/PublicCaller.class").read_bytes()),
                "planSha256": evidence.digest((CASE / "plan.json").read_bytes()),
                "control": registered["control"], "source": os.environ["VERIFY_SOURCE_COMMIT"],
                "resultSha256": evidence.digest((out / "change-plan/result.json").read_bytes())})
    except Exception as exc:
        evidence.write(out / "paired-first-stop.json", {"operation": step, "reason": str(exc)})
        raise


if __name__ == "__main__":
    main()
