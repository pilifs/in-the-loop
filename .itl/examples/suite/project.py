"""Explicit source adapter for the public Rust test cost inventories. Runs no tests."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "before": ("3dcd1a2b285fe5e97304450409283de4bc53044f", "01fb3256287cdf60f0f28e3e08020d5d3a7a5b913d9b3382af0e52e2ef554db4"),
    "change": ("ea2e5c7efe8945a7d9b09c5f8ba19bf0a327416d", "e3b354d7b7d824a5bc8ac3ccaed87e795ec11120267a0f16fc2f7003c8e2bb41"),
    "later": ("970785e0e054bdafb9366d28efcc34f7bc2bc0d7", "ec85938c98fe57729489842aa33452125484e5cf798dfddfefa8b4c235f9aa57"),
}


def read(revision):
    commit, pin = PINS[revision]
    source = commit + ":lib/tests/costs.json"
    raw = subprocess.check_output(["git", "cat-file", "blob", source], cwd=HERE)
    if sha256(raw).hexdigest() != pin:
        raise ValueError("cost inventory differs at " + commit)
    seen = set()
    for i, row in enumerate(json.loads(raw)["rust"]):
        key = row["file"], row["name"]
        if key in seen or row.get("retier") not in (None, "pending"):
            raise ValueError("ambiguous test or unsupported retier marker")
        seen.add(key)
        yield source + "#/rust/" + str(i), dict(file=key[0], test=key[1], tier=row["tier"],
                                               pending=row.get("retier") == "pending", ignored="ignored" in row)


def project(ledger, revision):
    h = ledger()
    for side, cutoff in (("before", "before"), ("after", revision)):
        for source, facts in read(cutoff):
            key = f'{side}/{facts["file"]}::{facts["test"]}'
            h.add(key, "test", source, facts=dict(facts, snapshot=side))
    return h


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from itl_inference import Ledger
    for revision in ("change", "later"):
        result = project(Ledger, revision)
        with (Path(sys.argv[2]) / (revision + ".jsonl")).open("xb") as f:
            f.write(result.export())
        print(revision, len(result), result.revision)
