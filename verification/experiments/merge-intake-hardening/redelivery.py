"""Reoffer a completed historical wave and compare its original owners, assessments, queue entries and jobs."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import pair_evidence as pe
import brief_queue
import merge_intake
from merge_provider import utc
from writer_ledger import Ledger


def census(home, members):
    family = pe.ROUNDS.name
    queue = brief_queue.read(home)
    cases = {}
    repositories = set()
    for m in members:
        path = Path(m["case"])
        if m["attempt"] == "first":
            repositories.add(path.parents[1])
        raw = (home / path / "comparison.json").read_bytes()
        pair = json.loads(raw)
        if pair["mergeIntake"]["merge"] != m["mergeIntake"]["merge"] or pair["mergeIntake"]["slot"] != m["slot"]:
            raise ValueError("a comparison owner differs from its sealed membership")
        cases[str(path)] = {"slot": m["slot"], "identity": m["mergeIntake"]["merge"], "originalOwner": pair["entry"],
                            "comparisonSha256": pe.sha(raw), "jobs": {},
                            "queue": {kind: sorted(e["name"] for e in queue[kind] if e.get("project") == str(path))
                                      for kind in ("entries", "deadLetter")}}
    owned = set()
    for repo in repositories:
        for pattern in ("*/*/comparison.json", "*/*/assessments/*/comparison.json"):
            for file in (home / repo).glob(pattern):
                if family in json.loads(file.read_bytes()).get("mergeIntake", {}).get("wave", []):
                    owned.add(str(file.parent.relative_to(home)))
    queued = {e["project"] for kind in ("entries", "deadLetter") for e in queue[kind]
              if (e.get("member") or {}).get("parent") == family and e.get("project")}
    if not owned == queued == cases.keys() or len(cases) != len(members):
        raise ValueError("family folders, sealed members and queue entries disagree")
    for path in (home / "verification/jobs").glob("*/*/*/*.json"):
        spec = json.loads(path.read_bytes())
        labels = spec.get("labels", {})
        if family in labels.get("proof-family", []):
            case, = labels["proof-line"]
            cases[case]["jobs"][spec["id"]] = spec.get("purpose")
    return cases


def check(number):
    wave = pe.EXPERIMENT / f"wave-{number}.json"
    staging = pe.document("HEAD", pe.EXPERIMENT / f"wave-{number}-staging.json")
    state = merge_intake.state_dir(pe.document("HEAD", wave))
    paths = [next((pe.ROUNDS / str(n) / "results").glob("*.json")) for n in range(1, number + 1)]
    members = [m for path in paths for m in pe.reader.read_seal(pe.ROOT, path, pe.ROUNDS.name)[0]["members"]]
    home = brief_queue.watcher_root(pe.ROOT)
    command = staging["receipt"]["command"]

    def delivery():
        with Ledger(state / "intake.sqlite") as ledger:
            event, = ledger.lookup(command=command, deliveries=True)
        return {k: event[k] for k in ("state", "tries", "event", "consumer")}

    before, initial = census(home, members), delivery()
    if not (initial == staging["delivery"] and initial["state"] == "done" and initial["tries"] == 1 and
            merge_intake.declaration(pe.ROOT, wave)["planSha256"] == staging["receipt"]["planSha256"]):
        raise ValueError("only a completed delivery of this exact wave can be reoffered")
    answer = json.loads(subprocess.check_output([sys.executable, "llm-dlc/tools/merge_intake.py", "stage", str(wave),
                                                  "--state", str(state)], cwd=pe.ROOT))
    if not (answer == staging["receipt"] and initial == delivery() and before == census(home, members)):
        raise ValueError("redelivery changed the writer receipt, owners, jobs or queue")
    return {"schema": "post-publication-redelivery/v2", "readAt": utc(), "seals": list(map(str, paths)),
            "command": command, "delivery": initial, "sameStagingReceipt": True,
            "originalCases": sum(m["attempt"] == "first" for m in members),
            "namedReassessments": sum(m["attempt"] == "reassessment" for m in members), "before": before,
            "afterMatchesBefore": True, "additionalCases": 0, "additionalJobs": 0, "additionalProofJobs": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round", type=int)
    print(json.dumps(check(parser.parse_args().round), indent=2))
