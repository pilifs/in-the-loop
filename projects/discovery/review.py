"""Verify two small investigations offline and optionally write a private browser view."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if (ROOT / "engine/python").is_dir():
    sys.path.insert(0, str(ROOT / "engine/python"))
from itl_inference import Ledger, pin, require

PINS = {
    "season.jsonl": "35bc074041a6d3d64589fa3f1d011dad071b6fcedaf8f7df72101ef33a085ccf",
    "season-review.json": "c9194d0fbc3c2c032ebf47e50b3ef6a3914bdc18e7a700866b6eb16544bcd2f5",
    "pool.jsonl": "40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e",
    "proposal.json": "3f71760b8eacde0e249a615d3aca17d7c813f31e2363f74c304576cc5ad2eb13",
    "pool-return.json": "0a1502591e58898625a71e8c874dba22d6a0f693d8522bf54ddc2f9ffb486637",
    "sample.jsonl": "9f96a80a32a1bfc5b48bd2aff443013ad90ee5a978a324963127935e0e0cdc43",
    "sample-return.json": "042406713a299bc064122beef7764e1d6da293b24768a6d7c77e02c6649136ca",
}


# A portable copy has the packets beside this file. In a checkout they stay in loops/discovery.
PACKETS = HERE if (HERE / "pool.jsonl").is_file() else ROOT / "loops/discovery"


def checked():
    for label, filename, receipts in [
        ("Commons Pool #452", "pool.jsonl", ["proposal.json", "pool-return.json"]),
        ("Pelican · simulation", "sample.jsonl", ["sample-return.json"]),
        ("Pelican · 2,048,000 turns", "season.jsonl", ["season-review.json"]),
    ]:
        with (PACKETS / filename).open("rb") as stream:
            ledger = Ledger.read(stream, expected=PINS[filename])
        reviews = []
        for file in receipts:
            data = ledger.verify((PACKETS / file).read_bytes(), expected=PINS[file])
            reviews.append({k:v for k,v in data.items() if k != "paths"})
        yield dict(label=label, revision=ledger.revision, rows=list(ledger.rows()), reviews=reviews)


def rebuild():
    """Go beyond packet verification and check against the adjacent sources."""
    sys.path.insert(0, str(ROOT / "loops/java-formal-verification"))
    sys.path.insert(0, str(ROOT / "loops/pelican-swarm-benchmark"))
    from pool_discovery import extract, proposal
    from dialogue import production, season
    from ballots import project, assess
    h = extract()
    require(h.revision == PINS["pool.jsonl"] and pin(proposal(h)) == PINS["proposal.json"], "changed factory sources")
    sample = Ledger()
    for _ in season(sample, production.roster("mixed", "swarm", 10), 24, 17):
        pass
    require(sample.revision == PINS["sample.jsonl"], "changed rehearsal")
    ballots = project()
    require(ballots.revision == PINS["season.jsonl"] and pin(assess(ballots)) == PINS["season-review.json"],
            "changed job outputs")


def page(cases):
    script = (HERE / "review.js").read_bytes()
    digest = b64encode(sha256(script).digest()).decode()
    data = json.dumps(cases, separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "review.html.in").read_text()
    return template.replace("@DIGEST@", digest).replace("@SCRIPT@", script.decode()).replace("@DATA@", data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="also re-extract both cases in a full checkout")
    parser.add_argument("--browse", type=Path, help="new HTML file for local reading")
    args = parser.parse_args()
    cases = list(checked())
    if args.rebuild:
        rebuild()
    for case in cases:
        print(f"{case['label']} · {len(case['rows'])} observations · {case['revision']}")
        for review in case["reviews"]:
            answer = review["answer"]
            print(f"  {review['reviewer']} · {len(answer['matches'])} matched · "
                  f"{len(answer['excluded'])} excluded · {len(answer['unknown'])} unknown")
            print(" ", review["interpretation"])
    if args.browse:
        with open(args.browse, "x", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            out.write(page(cases))
        print(args.browse.resolve().as_uri())


if __name__ == "__main__":
    main()
