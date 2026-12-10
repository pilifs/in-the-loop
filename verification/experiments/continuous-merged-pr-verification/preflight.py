"""Commission the frozen intake cut without opening an evaluator or changing the live queue."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))

import merge_discovery
import merge_intake
import proof_line
import rounds
from merge_provider import save, utc
from writer_ledger import Ledger


def stamp(path):
    return {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    source = HERE / "commissioning.json"
    request = json.loads(source.read_bytes())
    plan = merge_intake.declaration(ROOT, source.relative_to(ROOT))
    members = rounds.memberships(plan)
    view = json.loads((HERE / "initial-view.json").read_bytes())
    for name, expected in (("core", 47), ("databind", 94)):
        repo = view["repositories"][name]
        assert len({row["identity"] for row in repo["rows"]}) == repo["population"] == expected
        assert repo["frontier"] == request["watermark"]
    with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {"XDG_STATE_HOME": temporary}):
        first = merge_intake.restore_state(ROOT, request)
        repeated = merge_intake.restore_state(ROOT, request)
        assert first == {"core": 60, "databind": 106} and not any(repeated.values())
        pairs = {}
        for member in members:
            pair = merge_intake.reopen(ROOT, plan, member)
            pairs[member["position"]] = {"observation": member["mergeIntake"]["observation"],
                                         "pins": [pair["before"], pair["after"]], "method": pair["method"],
                                         "comparison": member["mergeIntake"]["comparison"], "operation": member["operation"]}
        selected = next(m["mergeIntake"] for m in members if m["position"] == "backport-readback")
        state = merge_intake.state_dir(request)
        journal = merge_discovery.Journal(state / "events.sqlite", True)
        try:
            pause = merge_discovery.operator(journal, 3037907, "pause-admission", utc(), "Commission the late-pause gate")
            assert merge_intake.live_gate(ROOT, selected) == "merge admission is paused"
            assert not any(merge_intake.restore_state(ROOT, request).values())
            assert merge_intake.live_gate(ROOT, selected) == "merge admission is paused"
        finally:
            journal.close()
        submissions = set()
        def receive(declaration):
            submissions.add(declaration["planSha256"])
            return {"planSha256": declaration["planSha256"], "declaration": "isolated-queue/declaration.json"}
        def lose_ack():
            raise InterruptedError("lost the first stage acknowledgment")
        ledger_path = state / "commissioning.sqlite"
        with Ledger(ledger_path) as ledger:
            command = merge_intake.issue(ledger, plan)
            try:
                merge_intake.deliver(ledger, command, receive, clock=100, interrupt=lose_ack)
            except InterruptedError:
                pass
        with Ledger(ledger_path) as ledger:
            same = merge_intake.issue(ledger, plan)
            assert same["id"] == command["id"]
            waiting = merge_intake.deliver(ledger, same, receive, clock=110)
            answer = merge_intake.deliver(ledger, same, receive, clock=221)
            assert waiting["state"] == "waiting" and answer["state"] == "staged" and len(submissions) == 1
            assert merge_intake.deliver(ledger, merge_intake.issue(ledger, plan), receive) == answer
            delivery, = ledger.lookup(consumer=merge_intake.CONSUMER, deliveries=True)
        policy = {**proof_line.DEFAULTS, "domain": 2, "sessions": 2}
        ledger = {}
        base = {"case": "verification/projects/acme/tool/1", "age": "1", "stage": "domain", "active": False}
        older = {**base, "mergeIntake": {**selected, "pool": "catch-up", "capCents": 1}}
        peer = {**base, "case": "verification/projects/acme/tool/2", "age": "2", "mergeIntake": selected}
        busy = {**base, "stage": "setup", "active": True}
        won, reason = proof_line.choose([older, peer, busy], policy, ledger)
        assert won == peer and not reason
        won, reason = proof_line.choose([older, peer, busy, {**busy, "stage": "generate"}], policy, ledger)
        assert won is None and "capacity" in reason
    experiments = HERE.parent
    writer_file = experiments / "event-driven-commits-hardening/case-receipts.json"
    grades_file = experiments / "first-attempt-evidence-hardening/results.json"
    first_evidence = json.loads(grades_file.read_bytes())
    writer = json.loads(writer_file.read_bytes())
    assert writer["counts"]["qualifiedReleases"] == 2 and writer["counts"]["newPaidStartsDuringDeliveryReplay"] == 0
    assert first_evidence["publicationQA"]["job"] and first_evidence["functionalGate"]["liveComplete"] == 2
    result = {"schema": "merged-intake-commissioning/v1", "at": utc(), "registration": stamp(source),
              "plan": plan["planSha256"], "pairs": pairs, "initialView": stamp(HERE / "initial-view.json"),
              "inputLock": stamp(ROOT / "verification/setups/merged-pr-intake-trees/input-lock.json"),
              "profiles": [stamp(ROOT / f"jobs/profiles/fasterxml/jackson-{name}.json") for name in ("core", "databind")],
              "controls": {"sourceRestore": first, "repeatRestore": repeated, "subsequentPausePreserved": pause["id"],
                           "acceptedQueueInIsolatedReplay": len(submissions), "deliveryTries": delivery["tries"],
                           "command": answer["command"], "busyRunnerAdvanced": peer["case"], "saturated": reason,
                           "scope": "the real ledger and dispatcher selection with an isolated queue receiver"},
              "commissioned": {"writer": {"source": stamp(writer_file), "criticalPasses": writer["dependencyHandoff"]["demonstrated"],
                                          "firstStops": writer["dependencyHandoff"]["firstOutcomesRetained"],
                                          "open": writer["dependencyHandoff"]["open"]},
                               "evidence": {"source": stamp(grades_file), "writerQA": first_evidence["publicationQA"]["job"],
                                            "applicable": first_evidence["handoff07"], "functional": first_evidence["functionalGate"],
                                            "independent": first_evidence["independentGate"]}},
              "phase": "before real round release", "paidStartsByReplay": 0}
    if "--record" in sys.argv:
        save(HERE / "preflight.json", result)
    print(json.dumps({"plan": result["plan"], "verifiedPositions": len(pairs), **result["controls"]}, indent=2))


if __name__ == "__main__":
    main()
