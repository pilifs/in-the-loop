"""Project the pinned eight-turn stand-in into dense keys and request/reply digests."""
import json
import os
from pathlib import Path
import sys

os.environ["ITL_ENGINE"] = "python"  # Keep the example independent of the native implementation.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "llm-dlc/tools"))
from loop import offline  # noqa: E402
from loop_review import turn_protocol as protocol, turns  # noqa: E402


def expected(decision):
    blocker = decision["blockedBy"]
    return decision["outcome"], None if blocker is None else blocker - 1, decision["historicalReply"]


def projection():
    receipts, proposal = turns.example()  # Checks the file against turns.EXAMPLE.
    rows, digest = turns._history(receipts)  # Verifies signatures, stream and parent links.
    baseline = turns.compare(rows, digest)["rows"]
    proposed = turns.compare(rows, digest, proposal)["rows"]
    keys = {}

    def intern(key):
        return keys.setdefault(key, len(keys))

    events = []
    for row, old, new in zip(rows, baseline, proposed, strict=True):
        request = row["request"]
        session = intern(request["session"])
        run = intern(request["launch"]["run"]) if request["launch"] else None
        # Compute the candidate even where Python left the decision open.
        # Rust must discover the dependencies from the ordered inputs itself.
        if proposal and row["number"] == proposal["at"]:
            request = dict(request, prompt=proposal["prompt"])
        candidate = protocol.request_id(row["signer"], request)
        events.append((session, run, row["gap"], row["before"], candidate, row["reply"],
                       expected(old), expected(new)))
    return len(keys), events


if __name__ == "__main__":
    sys.addaudithook(offline)
    json.dump(projection(), sys.stdout)
    print()
