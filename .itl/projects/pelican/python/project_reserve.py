"""Project the public Reserve opening ballots, keeping the nominee order and source lines."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "engine/python"), str(ROOT / "loops/pelican-swarm-benchmark/reserve-study")]
from itl_inference import Ledger, require
import quick


def project():
    h = Ledger()
    # load verifies both the selection and the CSV against the study's original pins.
    index, table = quick.load()
    for case in index["cases"]:
        crew = case["id"]
        branches = quick.timeline(case, table)["branches"]
        replaced = branches["plain"]["books"] != branches["repeat"]["books"]
        for arm in quick.ARMS:
            branch = branches[arm]
            books, winner = branch["books"], branch["start"]
            facts = dict(crew=crew, arm=arm, slot=quick.PEERS[books.index(winner)],
                         manuscript=winner, replaced=replaced, nominees=books,
                         vote_lines=[table[k][0] for k in branch["opening"][-3:]])
            h.add(f"{crew}/{arm}", "opening", f"reserve.csv#{quick.SOURCE}", facts=facts, mode="derived")
    return h


def check(h, spec):
    require(spec["question"]["arms"] == list(quick.ARMS), "changed opening order")
    # Recount the three votes from the cited lines without using the timeline's winner.
    index, table = quick.load()
    codes = {line: row["code"] for line, row in table.values()}
    expected = {("plain", "repeat", field): {} for field in ("slot", "manuscript")}
    replaced = set()
    for case in index["cases"]:
        crew = case["id"]
        results = {}
        for arm in quick.ARMS:
            row = h[f"{crew}/{arm}"]["facts"]
            votes = [codes[n] for n in row["vote_lines"]]
            require(len(votes) == 3 and set(votes) <= {"KEEP", "TAKE", "?"}, "unexpected vote")
            i = 0 if votes.count("KEEP") >= 2 else 1
            results[arm] = dict(slot=quick.PEERS[i], manuscript=row["nominees"][i])
            require(results[arm].items() <= row.items(), f"wrong opening winner at {crew}/{arm}")
        if h[f"{crew}/plain"]["facts"]["nominees"] != h[f"{crew}/repeat"]["facts"]["nominees"]:
            replaced.add(crew)
        for (left, right, field), cases in expected.items():
            cases[crew] = "changed" if results[left][field] != results[right][field] else "same"
    require(len(index["cases"]) == 54 and len(replaced) == 8, "changed Reserve sample")
    for field, total, subset in (("slot", 23, 2), ("manuscript", 27, 6)):
        changed = {k for k, v in expected["plain", "repeat", field].items() if v == "changed"}
        require(len(changed) == total and len(changed & replaced) == subset, "wrong " + field + " changes")
        print("Reserve · changed", field, "for", total, "of 54 crews and", subset, "of 8 with new nominees")
    return expected
