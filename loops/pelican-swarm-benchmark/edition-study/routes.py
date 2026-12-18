"""Check the two routes to an editor and a Java reviewer, with an optional late-reading exercise."""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT.parents[1]/"java-formal-verification"))
import edition_review
import pool_status
from itl_inference import Ledger, encode, pin, require


def pelican(h, binary):
    counts = Counter()
    with h.native(binary) as index:
        for row in h.rows():
            if row["kind"] != "edition":
                continue
            fields = row["facts"]
            key = row["id"]
            rule = "current/" + fields["case"]
            result = index.via("check/"+key, "draft/"+key)
            route = "both" if fields["shown"] else "bypass_only"
            require(result["reached"] and rule in result[route], "incorrect draft provenance")
            counts[route,fields["final"]] += 1
            if fields["repair"]:
                repair = index.via("repair/"+key, "check/"+key)
                require(rule in repair["both"], "missing repair path")
    print("Where did the peer's rule come from?")
    for route in ("both","bypass_only"):
        print(route, "final passes",counts[route,True],"misses",counts[route,False])


def java(binary):
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    with h.native(binary) as index:
        for arm in ("selected","repeat","status"):
            result = index.via("0-2-"+arm, "0-2-ask")
            require(result["reached"] and "diagnostic-26" in result["both"], "missing diagnostic")
            require(("status/diagnostic-26" in result["bypass_only"]) == (arm=="status"),
                    "unexpected route for status extract")
            print(arm, "via and around lookup",result["both"],"around only",result["bypass_only"])


def append(h):
    """Replay the last pair as late observations, keeping the previous answer available."""
    q = dict(kind="edition", arm="arm", by=["case","model"], left="named", right="push", measure="initial")
    growing = Ledger()
    view = growing.watch_pairs(**q)
    cutoff = max(i for i,r in enumerate(h.rows()) if r["kind"]=="edition" and r["facts"]["arm"]=="push")
    for i,r in enumerate(h.rows()):
        if i==cutoff:
            before = view.answer()
            earlier = pin(encode(before))
            require(before==growing.pairs(**q), "wrong historical answer")
        growing.add(**r)
        if r["kind"]=="edition":
            view.update()
    require(view.answer()==h.pairs(**q) and earlier==pin(encode(before)), "late answer differs")
    print("Before last push reading",before["revision"],"unresolved",len(before["unresolved"]))
    print("Complete inventory",h.revision,view.summary()["cases"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    args = parser.parse_args()
    table = (ROOT/"lines.csv").read_bytes()
    require(pin(table)=="c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd","edition counts changed")
    ledger,_ = edition_review.decode_rows(table,(ROOT.parent/"roundtable-study/scores.csv").read_bytes())
    append(ledger)
    pelican(ledger,args.binary)
    java(args.binary)
