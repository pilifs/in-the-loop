"""Trusted, offline projection of Reserve's opening ballots. No recorded outcomes cross over."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "engine/python"), str(ROOT / "loops/pelican-swarm-benchmark/reserve-study")]
from itl_inference import Ledger, require
import quick

OPENINGS = "55c8fe3df6b9edb684a2775d8e3c1065ca7cfc7fa713303e74e5c57c21819bda"


def vote(h, line, row):
    """Only a legible binary vote can fill a position in this study."""
    facts, gaps = {"record": row["id"]}, {}
    if row["code"] in ("KEEP", "TAKE"):
        facts["value"] = row["code"]
    else:
        gaps["value"] = "unrecognized Reserve vote"
    return h.add(str(line), "evidence", "reserve.csv#" + quick.SOURCE,
                 mode="gap" if gaps else "external", facts=facts, gaps=gaps)


def project():
    # load checks the original CSV and selection pins before reading any ballots.
    selection, table = quick.load()
    with (Path(__file__).resolve().parents[1] / "fixtures/reserve.jsonl").open("rb") as stream:
        openings = Ledger.read(stream, expected=OPENINGS)
    h = Ledger()
    roster = []
    for crew in selection["cases"]:
        branches = quick.timeline(crew, table)["branches"]
        for arm in quick.ARMS:
            key = f"{crew['id']}/{arm}"
            roster.append(key)
            branch, recorded = branches[arm], openings[key]
            facts = recorded["facts"]
            ballot = [table[k] for k in branch["opening"][-3:]]
            require(recorded["source"] == "reserve.csv#" + quick.SOURCE
                    and facts["vote_lines"] == [n for n, _ in ballot]
                    and facts["nominees"] == branch["books"], f"different opening at {key}")
            ids = [vote(h, line, row) for line, row in ballot]
            if all(row["code"] in ("KEEP", "TAKE") for _, row in ballot):
                winner = 0 if sum(row["code"] == "KEEP" for _, row in ballot) >= 2 else 1
                require(facts["slot"] == quick.PEERS[winner]
                        and facts["manuscript"] == branch["books"][winner], f"wrong winner at {key}")
            h.add(key, "case", "reserve.jsonl#" + OPENINGS, mode="derived",
                  facts=dict(crew=crew["id"], arm=arm, nominees=branch["books"], groups={"votes": ids}),
                  links=[("uses", line, role) for line, role in zip(ids, quick.VOTERS, strict=True)])
    require(roster == [row["id"] for row in openings.rows()], "different Reserve roster or order")
    return h
