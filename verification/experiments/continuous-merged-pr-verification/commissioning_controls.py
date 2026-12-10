"""Reopen the earliest family plan and reproduce the isolated operator decisions recorded at handoff."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import merge_discovery
import merge_intake
import merge_wave_view
import project_environment
import project_pr


def family_roles(project):
    cuts = []
    for row in project["repositories"]["core"]["rows"]:
        for wave in row.get("waveHistory", []):
            if wave["phases"] and wave["publication"]:
                report = wave["publication"]
                revision = report["earliestPlan"]["revision"]
                stamp = merge_wave_view.git(ROOT, "show", "-s", "--format=%cI", revision).decode().strip()
                cuts.append((stamp, row["number"], wave))
    at, number, first = min(cuts, key=lambda cut: cut[:2])
    if number != 1775:
        raise ValueError("the earliest frozen plan differs from the commissioning roster")
    sibling = next(w["publication"] for _, n, w in cuts if n == 1825)
    report = first["publication"]
    line = report["revision"]
    plan_ref = report["earliestPlan"]
    plan = json.loads(merge_wave_view.blob(ROOT, plan_ref["revision"], plan_ref["path"]))
    case = Path(report["path"]).parent
    pair = json.loads(merge_wave_view.blob(ROOT, line, case / "comparison.json"))
    handoff = json.loads(raw := merge_wave_view.blob(ROOT, line, case / "handoff.json"))
    launch = next(p for p in first["phases"] if p["phase"] == "domain")
    if launch["evidence"]["handoff"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("the domain start used a different setup")
    required = {spec["task"] for spec in plan["environments"].values()}
    if required != {"caller-runtime"}:
        raise ValueError("the frozen member did not request the expected caller task")
    with tempfile.TemporaryDirectory() as directory:
        checkout = Path(directory)
        def materialize(revision, name):
            data = merge_wave_view.blob(ROOT, revision, name)
            dest = merge_intake.local(checkout, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return data
        materialize(line, handoff["lock"])
        for task in handoff["tasks"]:
            materialize(line, task["receipt"])
        qualified = project_environment.qualify(checkout, pair, plan, handoff)
        if set(qualified) != {"compile", "observation"} or any(v["resolved"]["treeSha256"] != handoff["jdk"]["treeSha256"] for v in qualified.values()):
            raise ValueError("the earliest member's required roles differ from the selected JDK")
        missing = {**handoff, "tasks": [t for t in handoff["tasks"] if t["task"] not in required]}
        stops = []
        for after in (False, True):
            if after:
                sibling_raw = materialize(sibling["revision"], sibling["path"])
                if hashlib.sha256(sibling_raw).hexdigest() != sibling["sha256"]:
                    raise ValueError("the unrelated landed sibling differs from its receipt")
            try:
                project_environment.qualify(checkout, pair, plan, missing)
            except project_pr.Problem as exc:
                stops.append(str(exc))
            else:
                raise ValueError("the earliest plan qualified without its required task")
        if stops[0] != stops[1] or "caller-runtime" not in stops[0] or "no passed readiness receipt" not in stops[0]:
            raise ValueError(f"the missing task changed reason across the unrelated landing: {stops}")
    return {"scope": "Frozen plan and actual launch lock. The missing caller task is an isolated negative control.",
            "merge": number, "plan": plan_ref, "planCommittedAt": at, "lock": handoff["lock"], "lockSha256": handoff["lockSha256"],
            "domainStartedAt": launch["at"], "domainEffortReceipt": launch["effortReceipt"], "qualifiedRoles": qualified,
            "missingTask": "caller-runtime", "stops": stops, "sibling": {k: sibling[k] for k in ("path", "sha256", "publishedAt")},
            "newPaidStarts": 0}


def replay_mode(request, saved):
    source = request["sources"]["databind"]
    journal = merge_discovery.Journal(Path(":memory:"), True)
    try:
        events = merge_intake.frozen_events(ROOT, source)
        with journal.ledger.transaction():
            for event in events:
                journal.ledger.insert_event(event, [])
        first = merge_discovery.enrollment(events)
        repo = first["config"]["numericId"]
        def check(expected, at):
            data = merge_discovery.view(journal.events(repo), first["config"]["start"], request["watermark"], at)
            state = {"enrollment": data["enrollmentReceipt"], "mode": data.get("effectiveMode", data["enrollment"]["mode"]),
                     "gate": data["admission"], "frontier": data["lastCompleteFrontier"], "updateWatermark": data["updateWatermark"],
                     "population": data["population"], "dispositions": dict(Counter(r["consumerDisposition"] for r in data["rows"]))}
            if state != saved[expected]:
                raise ValueError(f"enrollment readback differs at {expected}")
        check("before", request["at"])
        steps = {"mode-execution": "afterSwitch", "resume": "afterResume", "mode-shadow": "afterReturn"}
        for event in saved["actions"]:
            args = (journal, repo, event["action"], event["at"], event["reason"], event["start"], event["end"])
            if merge_discovery.operator(*args) != event:
                raise ValueError("the recorded operator action did not reproduce")
            if event["action"] in steps:
                check(steps[event["action"]], event["at"])
            if event["action"] == "mode-execution" and merge_discovery.operator(*args) != event:
                raise ValueError("repeating the mode decision made a second receipt")
    finally:
        journal.close()


if __name__ == "__main__":
    record = json.loads((HERE / "commissioning-handoff.json").read_bytes())
    replay_mode(json.loads((HERE / "commissioning.json").read_bytes()), record["modeRehearsal"])
    if family_roles(json.loads((HERE / "project-view.json").read_bytes())) != record["familyRoleControl"]:
        sys.exit("The frozen-plan role control differs from its recorded result.")
    print("Both original roles qualify. The missing task keeps its reason across the sibling publication. All operator receipts replay.")
