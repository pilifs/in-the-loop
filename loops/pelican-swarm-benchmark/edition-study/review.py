"""Rebuild the public edition comparison, discussion and alternative handoffs offline."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import challenge
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import edition_review
from itl_inference import pin, require

PINS = ["cc04b258c123e212ca662467c7c0f5c1d116b14f0de31697875a59827db838a7", "6794112f792bb36a6854a992ce26c736288d706d392a0c6054bad821eb55fc2d"]


def summarize(data):
    for changed in (True,False):
        print("Swapped" if changed else "Unchanged")
        print("Model    Handoff      N   Read   Pass  Return   Fixed   Lost  Final   Calls")
        for m in edition_review.MODELS:
            group = [c["votes"][m] for c in data["cases"] if c["selected"] and c["changed"] == changed]
            for arm in edition_review.ARMS:
                counts = Counter()
                for votes in group:
                    v = votes[arm]
                    counts.update(dict(read=v["lookup"]=="read", initial=v["initial"], repair=v["repair"],
                                       fixed=v["final"] and not v["initial"], lost=v["initial"] and not v["final"],
                                       final=v["final"], calls=v["calls"]))
                print(f"{m:8} {arm:9} {len(group):4} {counts['read']:6} {counts['initial']:6} "
                      f"{counts['repair']:7} {counts['fixed']:7} {counts['lost']:6} "
                      f"{counts['final']:6} {counts['calls']:7}")
    controls = Counter()
    for c in data["cases"]:
        if c["selected"]:
            for votes in c["votes"].values():
                for arm in ("plain","named"):
                    v = votes[arm]
                    fixed = votes["push" if v["shown"] else "carry"]
                    controls[arm,v["initial"],fixed["initial"]] += 1
    for arm in ("plain","named"):
        print(arm, "versus identical first prompt · both pass, optional only, fixed only, neither",
              *(controls[arm,a,b] for a in (True,False) for b in (True,False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new directory for the review")
    args = parser.parse_args()
    counts = (ROOT/"lines.csv").read_bytes()
    require(pin(counts) == "c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd", "changed counts table")
    h, data = edition_review.decode_rows(counts, (ROOT.parent/"roundtable-study/scores.csv").read_bytes())
    print("Inventory",h.revision)
    articles = [h.review(**json.loads((ROOT/name).read_bytes())) for name in ("investigator.json","independent.json")]
    discussion = h.discuss(*articles, expected=PINS)
    for r in discussion["reviews"]:
        print(r["reviewer"],r["interpretation"])
    summarize(data)
    if args.out:
        args.out.mkdir(mode=0o700)
        for name,payload in (("edition.html",edition_review.page(data)),("history.jsonl",h.export()),
                             ("discussion.json",json.dumps(discussion,indent=2).encode()),
                             ("policies.json",json.dumps(challenge.report(data),indent=2).encode())):
            (args.out/name).write_bytes(payload)
        print("Open", (args.out/"edition.html").resolve())


if __name__ == "__main__":
    main()
