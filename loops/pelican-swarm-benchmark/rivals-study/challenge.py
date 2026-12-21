"""Check the independent forecast and the rival books omitted by the seeded pair."""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LOOPS = HERE.parents[1]
sys.path.insert(0,str(LOOPS.parent/"engine/python"))
from itl_inference import Ledger, decode, require

FACTORS = dict(priority=["protect","change"], peer=["critic","defender"], copy=["first","second"])
SLOTS = ["/".join(cell) for cell in product(*FACTORS.values())]
QUERY = dict(kind="rivals-draft", by=["story"], arm="slot", arms=SLOTS,
             measure="both", where=dict(conflict=False))


def cases(w):
    selected = w.answer()
    for group in ("same","changed","unresolved"):
        yield from selected[group]


def tally(h):
    w = h.watch_patterns(**QUERY)
    priority = w.crossed(FACTORS,bounds=True)["factors"][0]
    span = priority["bounds"]
    print("Change minus Protect",priority["edges"],"complete",span["complete"],
          "range",span["low"],span["high"])
    print("Supported" if span["low"]>0 else "Defeated" if span["high"]<=0 else "Open")
    cells = Counter()
    for case in cases(w):
        story = case["case"]["story"]
        old = h["pact/bargain/apactedit4-"+str(int(story[-4:])-1)]["facts"]
        require(old["story"]==story and old["ask"]!=old["defend"],"wrong Pact comparison")
        cells["Pact",old.get("addressed"),old.get("kept")] += 1
        for slot in SLOTS:
            [row] = case["slots"][slot]
            f = h[row["id"]]["facts"]
            cells[slot.split("/")[0],f.get("addressed"),f.get("kept")] += 1
            require(row.get("value")==(f.get("addressed") and f.get("kept")),
                    "inconsistent draft assessment")
    print("Group · both · change only · protection only · neither · unknown")
    for source in ("Pact",*FACTORS["priority"]):
        print(source,*(cells[source,x,y] for x,y in ((True,True),(True,False),
                                                   (False,True),(False,False),(None,None))))


def shortlist(h):
    # A story has one critic priority and the other defender priority.
    # Split on critic priority so each list refers to fixed slot names.
    counts,omitted = Counter(),[]
    for shown in FACTORS["priority"]:
        w = h.watch_patterns(**dict(QUERY,where=dict(conflict=False,shown=shown)))
        pair = [SLOTS[0],SLOTS[6]] if shown=="protect" else [SLOTS[4],SLOTS[2]]
        for case in cases(w):
            slots = case["slots"]
            handed = {k for k,[r] in slots.items() if h[r["id"]]["facts"]["handed"]}
            require(handed==set(pair),"different handoff")
            values = {k:r.get("value") for k,[r] in slots.items()}
            if all(values[k] is False for k in handed) and any(values.values()):
                omitted.append(case["case"]["story"])
        options = {"seeded":pair,"add repeats":pair+[k.replace("first","second") for k in pair],
                   "all first copies":SLOTS[::2],"all drafts":SLOTS}
        for label,other in options.items():
            result = w.any_match(pair,other,bounds=True)
            for end in ("low","high"):
                counts[label,end] += result["matches"]["right"][end]
                counts[label,"gain",end] += result[end]
    require(len(omitted)==counts["all drafts","gain","low"],"different lower bound")
    print("Only withheld drafts matched",*sorted(omitted))
    print("Shortlist · crews with a match · extra crews over seeded pair")
    for label in options:
        print(label,counts[label,"low"],counts[label,"high"],"gain",
              counts[label,"gain","low"],counts[label,"gain","high"])


def pool():
    """Reopen existing interrupted receipts. No provider calls."""
    sys.path.insert(0,str(LOOPS/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    for row in list(h.rows()):
        if row["kind"]=="lookup":
            f = row["facts"]
            h.add("slot/"+row["id"],"slot","lookup/v1",mode="derived",
                  facts=dict(f,slot=f["view"]+"/"+f["model"]),gaps=row["gaps"],
                  links=[("from",row["id"],"menu and model")])
    arms = ["/".join(cell) for cell in product(("plain","domain"),("claude-haiku-5-5","gpt-6-luna"))]
    w = h.watch_patterns(kind="slot",by=["item","order"],arm="slot",measure="route",arms=arms)
    print("Commons Pool · additional cases with a replay request")
    for label,pair in (("plain only",arms[:2]),("domain only",arms[2:])):
        r = w.any_match(pair,arms,bounds="replay")
        print(label,r["matches"],"gain",r["low"],r["high"])


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history",type=Path,help="history.jsonl exported by review.py")
    args = parser.parse_args()
    note = decode((HERE/"independent.json").read_bytes())
    require(note["question"]==QUERY,"different independent question")
    with args.history.open("rb") as stream, Ledger.spool(
            stream,expected=note["revision"],directory=args.history.parent) as ledger:
        tally(ledger)
        shortlist(ledger)
    pool()
