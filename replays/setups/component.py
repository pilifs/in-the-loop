"""Whether a setup accounts for every task that its comparison's plan names. What was handed over had landed as complete."""
import json
from pathlib import Path
import subprocess

import setup

WATCH = [setup]
ROOT = Path(__file__).parents[2]


def history():
    listed = subprocess.run(["git", "-C", ROOT, "ls-files", "verification/projects"], capture_output=True, text=True, check=True)
    for path in (ROOT / p for p in listed.stdout.splitlines() if p.endswith("/handoff.json")):
        handed, plan = json.loads(path.read_bytes()), path.with_name("plan.json")
        if not handed.get("setup") or not plan.is_file():
            continue
        request, name = json.loads((ROOT / handed["setup"]["request"]).read_bytes()), handed["setup"]["case"]
        case = next(c for c in request["cases"] if c["case"] == name)
        receipts = {t["receiptKey"]: json.loads(r.read_bytes()) for t in handed["tasks"] if (r := ROOT / t["receipt"]).is_file()}
        if len(receipts) == len(handed["tasks"]) and not any("metadata" in r for r in receipts.values()):  # else kept in private
            yield str(path.parent.relative_to(ROOT / "verification/projects")), {
                "plan": json.loads(plan.read_bytes()), "ready": {t["task"]: {"key": t["receiptKey"], "level": t["level"]} for t in handed["tasks"]},
                "asked": [t["name"] for t in case.get("tasks") or []], "serves": handed.get("serves", []),
                "receipts": receipts, "held": sorted(setup.revision_named(path.parent)), "copies": sorted(setup.copies_of(case))}, []


def answer(given):
    rows = setup.plan_coverage(given["plan"], given["ready"], given["asked"], given["serves"], given["receipts"].get,
                               held=set(given["held"]), copies=set(given["copies"]))
    return [[row["planTask"], row["state"]] for row in setup.incomplete(rows)]
