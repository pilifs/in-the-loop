"""Run the registered model through the project protocol worker and test its independent successor reader."""
import argparse
from collections import deque
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools"),
                str(ROOT / "verification/experiments/pr-intake-routing")]
import project_protocol
import protocol_model
import slot_permission as slot
from targets import runtime_jdk


def faulty_history(fault):
    """Find a prefix that violates conservation and one that actually enters the selected callback twice."""
    initial = slot.State()
    todo, paths = deque([initial]), {initial: []}
    first_loss = None
    while todo:
        state = todo.popleft()
        path = paths[state]
        if not state.conserved() and first_loss is None:
            first_loss = path
        if state.entries == 2:
            return {"firstConservationFailure": first_loss, "twoEntries": path, "finalState": state._asdict()}
        steps = {}
        for action, target in slot.successors(state).items():
            who, op = divmod(action, len(slot.ACTIONS))
            if fault == "copy" and op == 4:
                target = target._replace(slot=state.slot)
            steps[f"{who} {slot.ACTIONS[op]}"] = target
        if fault == "replay":
            for who, token, inside in ((0, state.left, state.inLeft), (1, state.right, state.inRight)):
                if inside and token < 0:
                    steps[f"{who} replay callback"] = state._replace(entries=state.entries + 1)
        for label, target in steps.items():
            if target not in paths:
                paths[target] = path + [label]
                todo.append(target)
    raise ValueError(f"the {fault} control reached no double entry")


def check_controls(rows):
    index = next(i for i, r in enumerate(rows) if r["action"] == 7 and r["entries"] == 1)
    returned = dict(rows[index], action=6)
    if returned not in rows:
        raise ValueError("the independent normal exit did not reach the same semantic state")
    wrong = next(i for i, r in enumerate(rows) if r["action"] == 4 and r["left"] == -1)
    changed = list(rows)
    changed[wrong] = dict(rows[wrong], left=-2)
    controls = {}
    for name, trial in (("omitThrow", rows[:index] + rows[index + 1:]),
                        ("wrongPool", changed), ("omitActor", [r for r in rows if r["action"] < 8])):
        try:
            slot.check(trial)
        except ValueError as exc:
            controls[name] = str(exc)
        else:
            raise ValueError(f"the independent reader accepted {name}")
    return {"rejected": controls, "abstractFaults": {f: faulty_history(f) for f in ("copy", "replay")}}


def read_result(folder):
    req = json.loads((HERE / "protocol-question.json").read_bytes())
    recorded = json.loads((folder / "result.json").read_bytes())
    if (recorded["registrationSha256"] != protocol_model.digest((HERE / "protocol-question.json").read_bytes())
            or recorded["arguments"] != project_protocol.configuration(req, (HERE / req["config"]).read_text())
            or any(recorded[k] != req[k] for k in ("jdkReleaseSha256", "toolSha256", "assessment", "url"))):
        raise ValueError("the original registration, checker, or toolchain differs")
    for name, sha in req["inputs"].items():
        if protocol_model.digest((ROOT / name).read_bytes()) != sha:
            raise ValueError(f"the registered input changed: {name}")
    dump = (folder / "states.txt").read_text()
    result = project_protocol.exploration(req, (folder / "tlc-output.txt").read_text(), dump, recorded["exitCode"])
    if result != recorded["exploration"]:
        raise ValueError("the collected exploration differs from the original TLC record")
    return {"exploration": result, **check_controls(project_protocol.scalar_states(dump))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--run", metavar="REGISTRATION_SHA256")
    action.add_argument("--read", type=Path, metavar="COLLECTED_DIRECTORY")
    args = parser.parse_args()
    if args.run:
        jdk = runtime_jdk.home("21")
        if not jdk:
            raise ValueError("the registered Java 21 toolchain is unavailable")
        protocol_model.main(HERE, args.run, jdk=Path(jdk))
        folder = HERE / "model-runs" / os.environ["VERIFY_JOB_ID"]
        result = read_result(folder)
        (folder / "controls.json").write_text(json.dumps(result, indent=2) + "\n")
    else:
        result = read_result(args.read)
        if json.loads((args.read / "controls.json").read_bytes()) != result:
            raise ValueError("the collected controls differ from their independent readback")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
