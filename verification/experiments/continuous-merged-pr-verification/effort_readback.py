"""Reopen the first 2.x planning stop and offer the same deployment evidence to the effort gate twice."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import merge_intake
import merge_wave_view
import project_environment
import rounds


def read(path):
    return json.loads(path.read_bytes())


def evaluate():
    project = read(HERE / "project-view.json")
    registration = HERE.relative_to(ROOT) / "commissioning.json"
    plan = merge_intake.declaration(ROOT, str(registration))
    member, = [m for m in rounds.memberships(plan) if m["position"] == "backport-readback"]
    rows = {r["number"]: r for r in project["repositories"]["core"]["rows"]}
    history = next(h for h in rows[1847]["waveHistory"] if h["round"] == "1")
    report = history["publication"]
    case = Path(report["path"]).parent
    pair = read(ROOT / case / "comparison.json")
    handoff = read(ROOT / case / "handoff.json")
    earliest = report["earliestPlan"]
    original = json.loads(merge_wave_view.blob(ROOT, earliest["revision"], earliest["path"]))
    stop = read(ROOT / case / "setup-stop.json")["firstBlocker"]
    try:
        project_environment.qualify(ROOT, pair, original, handoff)
    except (KeyError, ValueError) as exc:
        original_stop = str(exc)
    else:
        raise ValueError("the original plan unexpectedly supplied the missing role")
    if original_stop != stop:
        raise ValueError("the first role stop differs from the published setup result")
    phases = {p["phase"]: p for p in history["phases"]}
    source = phases["domain"]["effortReceipt"]
    authorized = read(ROOT / source)
    admitted_plan = json.loads(merge_wave_view.blob(ROOT, report["revision"], case / "plan-revisions/1.plan.json"))
    resolved = project_environment.qualify(ROOT, pair, admitted_plan, handoff)
    if (not authorized["automaticIncrease"] or phases["generate"]["invocation"]["effort"] != "low"
            or phases["domain"]["invocation"]["effort"] != "high" or set(resolved) != {"observation", "compile"}
            or authorized["evidence"]["handoff"] != hashlib.sha256((ROOT / case / "handoff.json").read_bytes()).hexdigest()):
        raise ValueError("the low-to-high launch lacks its authorized handoff and roles")
    entry = {"project": str(case), "generation": "controlled-effort-readback", "member": member}
    with tempfile.TemporaryDirectory(prefix="intake-effort-") as temp:
        work = Path(temp)
        def copy(path):
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, work / path)
        for path in [registration, *(case / n for n in ("comparison.json", "handoff.json", "plan.json")),
                     *(Path(p["effortReceipt"]) for p in phases.values())]:
            copy(path)
        refusals = []
        for index in range(2):
            if index:
                sibling = next(h["publication"] for h in rows[1775]["waveHistory"] if h["round"] == "1")
                copy(Path(sibling["path"]))
            try:
                merge_intake.effort_at(work, entry, "domain")
            except ValueError as exc:
                refusals.append(str(exc))
            else:
                raise ValueError("the same handoff authorized another automatic increase")
        if refusals[0] != refusals[1] or "new deployment evidence" not in refusals[0]:
            raise ValueError("an unrelated published comparison changed the blocked escalation")
        if (work / case / "assembly" / entry["generation"]).exists():
            raise ValueError("the refused escalation wrote a new launch decision")
    return {"schema": "merge-intake-effort-readback/v1", "seal": history["seal"], "slot": history["slot"],
            "earliestPlan": earliest, "firstSetupStop": stop, "rolesAfterRepair": resolved,
            "actualLaunches": {stage: {k: p[k] for k in ("at", "run", "startEvent", "effortReceipt", "invocation", "automaticIncrease")}
                               for stage, p in phases.items()},
            "repeatedHandoff": authorized["evidence"]["handoff"], "refusedEscalations": refusals,
            "independentLanding": sibling["publicationCommit"], "newPaidStarts": 0,
            "scope": "Historical low-to-high launch and original role failure; duplicate escalation exercised in an isolated input copy."}


if __name__ == "__main__":
    result = evaluate()
    target = HERE / "effort-readback.json"
    if "--record" in sys.argv:
        target.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    elif result != read(target):
        raise ValueError("saved effort evidence differs from the replay")
    print("The original setup stop and low-to-high launch match. Both repeat escalations refused the same handoff.")
