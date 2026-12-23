"""Whether a setup accounts for every task that its comparison's plan names. What was handed over had landed as complete."""
from pathlib import Path

import setup

WATCH = [setup]
ROOT = Path(__file__).parents[2]


def history():
    from replay_inputs import Tree

    tree = Tree(ROOT, "verification/projects", "verification/setups", "verification/readiness")
    paths = [p for p in tree.files if p.startswith("verification/projects/") and p.endswith("/handoff.json")]
    records = []
    for path, handed in zip(paths, tree.read(paths), strict=True):
        folder = Path(path).parent
        plan, frozen = str(folder / "plan.json"), str(folder / "plan-revisions/frozen.json")
        if not handed.get("setup") or plan not in tree.files:
            continue
        request = handed["setup"]["request"]
        if request not in tree.files:
            raise FileNotFoundError(f"{path} has no committed setup request")
        inputs = [plan, request, *(t["receipt"] for t in handed["tasks"])]
        if frozen in tree.files:
            inputs.append(frozen)
        if all(p in tree.files for p in inputs):
            records.append((folder, handed, inputs, frozen))

    # Batch the Git reads, retaining only the inputs to the current setup.
    groups = tree.groups(inputs for _, _, inputs, _ in records)
    for (folder, handed, inputs, frozen), files in zip(records, groups, strict=True):
        plan, request = files[inputs[0]], files[inputs[1]]
        case = next(c for c in request["cases"] if c["case"] == handed["setup"]["case"])
        receipts = {t["receiptKey"]: files[t["receipt"]] for t in handed["tasks"]}
        if len(receipts) == len(handed["tasks"]) and not any("metadata" in r for r in receipts.values()):  # else kept in private
            held = setup.revised_tasks(files[frozen], plan) if frozen in files else set()
            yield str(folder.relative_to("verification/projects")), {
                "plan": plan, "ready": {t["task"]: {"key": t["receiptKey"], "level": t["level"]} for t in handed["tasks"]},
                "asked": [t["name"] for t in case.get("tasks") or []], "serves": handed.get("serves", []),
                "receipts": receipts, "held": sorted(held), "copies": sorted(setup.copies_of(case))}, []


def answer(given):
    rows = setup.plan_coverage(given["plan"], given["ready"], given["asked"], given["serves"], given["receipts"].get,
                               held=set(given["held"]), copies=set(given["copies"]))
    return [[row["planTask"], row["state"]] for row in setup.incomplete(rows)]
