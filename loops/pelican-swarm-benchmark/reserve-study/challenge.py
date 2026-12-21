"""Check the independent forecast and compare a change of inputs with a fresh debate."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LOOPS = HERE.parents[1]
sys.path.insert(0,str(LOOPS.parent/"engine/python"))
from itl_inference import Ledger, decode, pin, require


def openings(data):
    """Rederive winning slots from the three votes, including the default for unclear votes."""
    h = Ledger()
    events = data["events"]
    unclear = []
    for c in data["cases"]:
        t,story = c["reserve"],c["id"]
        original = t["original"]
        for arm in ("rivals","plain","repeat","swap"):
            b = t["control"] if arm=="rivals" else t["branches"].get(arm)
            if b is None:
                continue
            opening = b["opening"]
            pair,vote_keys = opening[:2],opening[-3:]
            require(len(opening)==10 and len(set(pair))==2,"unexpected opening")
            if arm in ("rivals","plain"):
                require(pair==original,"control changed the pair")
            votes = [events[k]["code"] for k in vote_keys]
            require(set(votes)<={"?","KEEP","TAKE"},"unexpected vote")
            if arm=="rivals":
                require("?" not in votes,"unclear earlier vote")
                divided = len(set(votes))>1
            unclear.extend(k for k in vote_keys if events[k]["code"]=="?")
            winner = int(votes.count("KEEP")<2)
            require(pair[winner]==b["start"],"votes disagree with advancement")
            h.add(story+"/"+arm,"opening",data["reserve"],mode="derived",
                  facts=dict(story=story,arm=arm,split=divided,slot=("critic","defender")[winner],
                             pair=pair,book=pair[winner],votes=vote_keys))
    print("Unclear votes",len(unclear),*unclear)
    return h


def forecast(h):
    watch = h.watch_pairs(kind="opening",by=["story"],arm="arm",left="rivals",
                          right="plain",measure="slot")
    cells = Counter()
    for r in watch.strata("split")["strata"]:
        require(r["state"]=="known","unclassified prior vote")
        cells[r["value"],r["status"]] += r["cases"]
        print("split" if r["value"] else "unanimous",r["status"],*r.get("values",[]),
              r["cases"],"including",r["example"]["story"])

    def switches(split,n):
        changed = cells[split,"changed"]
        high = changed+cells[split,"unresolved"]
        require(high+cells[split,"same"]==n,"different prior cohort")
        print("Earlier split" if split else "Earlier unanimous","· switches",changed,"to",high,"of",n)
        return changed,high

    lo,hi = switches(True,23)
    a,b = switches(False,31)
    print("Forecast","supported" if lo*31>b*23 else "defeated" if hi*31<=a*23 else "open")


def compare(h,kind,key,arms,decision,material):
    """Describe when the third answer differs and whether the inputs changed too."""
    watch = h.watch_patterns(kind=kind,by=[key],arm="arm",arms=arms,measure=decision)
    print(*arms,"·",decision,"/",material,"· equal numbers within each list mean agreement")
    for row in watch.joint_agreements(material)["joint"]:
        print(row["pattern"],row["other"],row["cases"],"including",row["example"][key])


def pool():
    sys.path.insert(0,str(LOOPS/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool · parent recommendation and added status")
    compare(h,"reading","lookup",["selected","repeat","status"],"parent","attached")


def check(raw,index):
    require(pin(raw)==index["compact_sha256"],"different compact file")
    data = decode(raw)
    require(data["reserve"]==index["revision"],"different public history")
    h = openings(data)
    forecast(h)
    for variant in ("repeat","swap"):
        for field in ("slot","book"):
            compare(h,"opening","story",["rivals","plain",variant],field,"pair")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("compact",type=Path,help="compact JSON exported by review.py")
    args = parser.parse_args()
    check(args.compact.read_bytes(),decode((HERE/"selection.json").read_bytes()))
    pool()
