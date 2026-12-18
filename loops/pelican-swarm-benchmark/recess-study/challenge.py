"""Check the seven-crew forecast and ask what changes under a stricter voting rule."""
from argparse import ArgumentParser
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
LOOPS = HERE.parents[1]
sys.path.insert(0,str(LOOPS.parent/"engine/python"))
from itl_inference import Ledger, decode, pin, require

EXPECTED = {"0157","0189","0503","0530","0680","0888","0989"}
SLOTS = ["direct1","direct2","reverse1","reverse2"]


def interval(slots,order,target):
    """Count a missing or ambiguous measurement both ways."""
    lo = hi = 0
    for key in order:
        rows = slots.get(key,[])
        if len(rows)!=1 or "gap" in rows[0]:
            hi += 1
        elif rows[0]["value"]==target:
            lo += 1
            hi += 1
    return lo,hi


def tally(ranges,minimum):
    return sum(lo>=minimum for lo,hi in ranges),sum(hi>=minimum for lo,hi in ranges)


def checked(watch,arms,target,ranges,minimum):
    """Check the full four-slot count against the individually inspected groups."""
    result = watch.threshold_match([],arms,minimum=minimum,bounds=target)
    lo,hi = tally(ranges,minimum)
    require(result["matches"]["right"]==dict(low=lo,high=hi),"different ballot counts")
    return lo,hi


def pool():
    """Keep a place for every lookup. Group two menus and their unchanged repeats."""
    sys.path.insert(0,str(LOOPS/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    source = h.revision
    for row in list(h.rows()):
        f = row["facts"]
        if row["kind"]=="reading" and f["arm"] in ("selected","repeat"):
            h.add("menu/"+row["id"],"menu",source,mode="derived",
                  facts=dict(f,slot=f["view"]+"/"+f["arm"]),gaps=row["gaps"],
                  links=[("from",row["id"],"recorded recommendation or gap")])
    arms = ["plain/selected","plain/repeat","domain/selected","domain/repeat"]
    print("Commons Pool · recommendation of refutation · plain twice then domain twice")
    for item,_ in pool_status.trial.CASES:
        w = h.watch_patterns(kind="menu",by=["item","model","order"],arm="slot",arms=arms,
                             measure="parent",where=dict(item=item))
        ranges = []
        for _,model in pool_status.trial.CLIENTS:
            order = list(pool_status.trial.RECORDS)
            for j in range(len(order)):
                row = w.case(dict(item=item,model=model,order=order[j:]+order[:j]))
                bounds = interval(row["slots"],arms,"refuted")
                ranges.append(bounds)
                if bounds==(3,3):
                    print("Three of four",item,model,*[row["slots"][k][0]["id"] for k in arms])
        print(item,"· across",len(ranges),"model/order groups · 3+ votes",checked(w,arms,"refuted",ranges,3),
              "· 4 votes",checked(w,arms,"refuted",ranges,4))


def cohort():
    """Recover the selection from the prior votes and book labels before reading any new reply."""
    reserve = run_path(str(HERE.parent/"reserve-study/quick.py"))
    index,rows = reserve["load"]()
    crews = {}
    for c in index["cases"]:
        t = reserve["timeline"](c,rows)
        i = int(c["id"][-4:])-1
        stop = next((r for r in t["rounds"][:3] if all(rows[k][1]["code"]=="DONE" for k in r["poll"])),None)
        if stop is None:
            continue
        books = [c["prior"]["base"],*(f"rivalsdraft{a}{s}{n}0-{i}"
                 for a in ("protect","change") for s in ("critic","defender") for n in (1,2)),
                 *(r["edit"] for r in t["rounds"])]
        labels = dict(zip(books,rows[c["final"]][1]["identities"],strict=True))
        start,early,end = t["start"],stop["last"],t["rounds"][-1]["last"]
        same = labels[start]==labels[early]
        new = labels[end]!=labels[start]
        scope = ("forecast" if new else "copies") if same else "already distinct"
        win = "KEEP" if stop["kept"] else "TAKE"
        peers = [(rows[k][1]["code"],rows[k][0]) for k in stop["votes"][:2]]
        crews[c["id"]] = dict(scope=scope,start=start,early=early,end=end,win=win,peers=peers,
                              same=labels[stop["base"]]==labels[stop["edit"]],
                              prior=t["pick"],lines=[rows[k][0] for k in stop["poll"]])
    require({s[-4:] for s,c in crews.items() if c["scope"]=="forecast"}==EXPECTED,
            "different independent forecast cohort")
    require(len(crews)==17 and len(index["cases"])==54,"different Reserve population")
    return crews


def ballots(data,crews):
    """Check the actual handoffs and translate displayed positions into manuscript slots."""
    h = Ledger()
    require({c["id"] for c in data["cases"]}==set(crews),"different crews")
    for story,c in crews.items():
        i = int(story[-4:])-1
        for when,second in (("early",c["early"]),("late",c["end"])):
            pair = [c["start"],second]
            for j,slot in enumerate(SLOTS,1):
                k = f"recessread{when}{j}-{i}"
                e = data["events"].get(k)
                order = pair if j<=2 else pair[::-1]
                facts = dict(story=story,scope=c["scope"],slot=slot)
                if e is None:
                    h.add(k,when,data["recess"],mode="gap",facts=facts,gaps=dict(other="missing ballot"))
                    continue
                require(e["parents"]==order and e["fields"]==["choice","choice"],"different ballot")
                facts["line"] = e["line"]
                code = e["code"]
                require(code in ("1","2","?"),"unexpected position")
                if code!="?":
                    # Keep both slots even when the text and submission IDs are the same.
                    facts["other"] = code==("2" if j<=2 else "1")
                gaps = {} if code!="?" else dict(other="unclear ballot")
                h.add(k,when,data["recess"],mode="derived",facts=facts,gaps=gaps)
    return h


def report(h,crews):
    def watch(kind):
        return h.watch_patterns(kind=kind,by=["story"],arm="slot",arms=SLOTS,measure="other")

    early,late = watch("early"),watch("late")
    selected = []
    print("Four votes each · direct twice, reversed twice · 0 opening / 1 other slot / ? unclear")
    print("Story · group · old pick · early · late · Reserve poll lines · Recess ballot lines")
    for story,c in crews.items():
        marks,lines = [],[]
        for group in (early,late):
            slots = group.case(dict(story=story))["slots"]
            votes = ""
            for slot in SLOTS:
                [row] = slots[slot]
                lines.append(h[row["id"]]["facts"].get("line","—"))
                votes += "?" if "gap" in row else str(int(row["value"]))
            marks.append(votes)
        print(story,c["scope"],c["prior"],*marks,*c["lines"],"·",*lines)
        if c["scope"]=="forecast":
            selected.append(interval(slots,SLOTS,True))
    subset = h.watch_patterns(kind="late",by=["story"],arm="slot",arms=SLOTS,measure="other",
                              where=dict(scope="forecast"))
    lo,hi = checked(subset,SLOTS,True,selected,3)
    print("Forecast · at least three terminal votes",lo,"to",hi,"of",len(selected),
          "·", "supported" if lo>=4 else "defeated" if hi<4 else "open")
    print("All four terminal votes",checked(subset,SLOTS,True,selected,4))
    order = subset.threshold_match(SLOTS[:2],SLOTS[2:],minimum=2,bounds=True)
    print("Both terminal votes in one order · direct then reversed",order["matches"],
          "· reversed minus direct",order["low"],"to",order["high"])
    for when in ("early","late"):
        by_order = h.watch_patterns(kind=when,by=["story"],arm="slot",arms=SLOTS,measure="other",
                                    where=dict(scope="forecast"))
        for row in by_order.crossed(dict(order=["direct","reverse"],repeat=["one","two"]))["factors"]:
            print(when,row["field"],row["edges"])


def minority(data,crews):
    """Trace voters who backed the losing slot and then said DONE."""
    events = data["events"]
    for story,c in crews.items():
        i = int(story[-4:])-1
        for peer,(vote,line),role in zip(("critic","defender"),c["peers"],("left","right"),strict=True):
            require(vote in ("KEEP","TAKE"),"unresolved original vote")
            if vote==c["win"]:
                continue
            audit = [f"recessaudit{arm}{peer}{n}-{i}" for arm in ("marks","notes") for n in (1,2)]
            keys = [*audit,f"arecess{role}0-{i}"]
            print(story,peer,"· lost before DONE · same text",c["same"],"· Reserve vote line",line)
            print("  Marks twice, Notes twice, after debate · TAKE revives the losing slot",
                  *[events[k]["code"] for k in keys],"· Recess lines",*[events[k]["line"] for k in keys])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("compact",type=Path,help="compact JSON exported by review.py")
    args = parser.parse_args()
    crews = cohort()
    raw = args.compact.read_bytes()
    index = decode((HERE/"selection.json").read_bytes())
    require(pin(raw)==index["compact_sha256"],"different compact file")
    data = decode(raw)
    require(data["recess"]==index["revision"],"different public history")
    report(ballots(data,crews),crews)
    minority(data,crews)
    pool()


if __name__=="__main__":
    main()
