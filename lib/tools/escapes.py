"""VF-150, a defect found after the worker's final handoff."""
import json

import replay


# Hand-written from VF-150. An empty list means the reader accepted that entry.
VF_150 = {
    "id": "VF-150",
    "finding": "verification/findings.md#vf-150",
    "observed": "llm-dlc/loops/boot-u06-u10-json-conversion-setup.md#what-was-decided",
    "defect": "The first pin completed a shallow mirror. The lock refused unshallowed. Retrying reported held and hid the failure.",
    "case": "replays/setups/made-up-vf-150.json",
    "reader": "jobs/setup.py::lock_problems",
    "schema": "jobs/schema/input-lock.schema.json",
    "producer": "jobs/test_setup.py::TheRequestAndTheRecord.test_first_mirror_entries_pass_the_lock_reader",
    "adapter": "jobs/test_setup.py::WhatThePinJobFinds.test_shallow_mirror_is_unshallowed_or_flagged_and_gradle_rebuild_names_gradle_properties",
    "before": "aca4df77ca7ba435f3b6409b6558a660f15b84fc",
    "after": "da185afa0a3212e0f41b28d67b34b199cf3f781f",
    "failure": {"unshallowed": ["entries/0/how"], "held": [], "other": ["entries/0/how"]},
    "fixed": {"unshallowed": [], "held": [], "other": ["entries/0/how"]},
    "lesson": "Pass the first object a producer emits to its real reader before retrying. Include an invalid sibling that must fail.",
    "remaining": "Keep VF-150 open until a real setup with a shallow mirror gets its lock from the first pin.",
}


def check_pin():
    """Check just this saved case. Neither a successful replay process nor a different failure proves the claim."""
    try:
        setups, = replay.components(["setups"])
        if setups.broken:
            return "unverified", setups.broken
        case = json.loads((replay.ROOT / VF_150["case"]).read_bytes())
        if case["id"] != "made-up/vf-150" or replay.right(case) != VF_150["fixed"]:
            return "unverified", "the saved case or its expected answer changed"
        answer = replay.ask(setups, case["input"])
    except (SystemExit, OSError, KeyError, TypeError, ValueError, replay.Refused) as error:
        return "unverified", str(error)
    if answer == VF_150["fixed"]:
        return "matched", answer
    if answer == VF_150["failure"]:
        return "reproduced", answer
    return "unverified", answer


def outcomes(answer):
    if isinstance(answer, dict) and set(answer) == {"unshallowed", "held", "other"}:
        return ", ".join(f"{how} " + ("rejected at " + ", ".join(errors) if errors else "accepted")
                         for how, errors in answer.items())
    if isinstance(answer, dict) and "raises" in answer:
        return f"{answer['raises']} {answer.get('says', '')}"
    return str(answer)


def show_pin():
    status, answer = check_pin()
    record = VF_150
    lines = [
        f"VF-150  {record['finding']}  (open)",
        record["defect"],
        record["observed"],
        f"Replay  {record['case']}  (python3 lib/tools/replay.py run setups)",
        f"Reader  {record['reader']} with {record['schema']}",
        f"Scripted Git  {record['producer']}",
        f"Local Git  {record['adapter']}",
        f"{record['before'][:12]}  {outcomes(record['failure'])}",
        f"{record['after'][:12]}  {outcomes(record['fixed'])}",
        f"Current replay  {status}  {outcomes(answer)}",
        record["lesson"],
        record["remaining"],
    ]
    return lines, {**record, "status": status, "current": answer}
