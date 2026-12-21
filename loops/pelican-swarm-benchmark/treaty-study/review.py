"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import treaty_policy as policy
import treaty_review as view
from treaty_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['cf28f51d2a2df31eb8da060831bb07ef9e07dffcd9df39241a1bb4c083c5d97d', '4db05d02a7d8bd2caee884d4ca3d933cde17d81edde181566c15541ddbe8e453']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["treaty"] for c in data["cases"] if "treaty" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · outside",len(data["cases"])-len(crews))
    print("Earlier grade and two fresh readings of the same text",dict(Counter(
        tuple(events[k]["code"] for k in [t["advice"],*t["grades"]]) for t in crews)))
    for a in view.treaty.ARMS:
        rows = [r for t in crews for r in t[a]]
        print(a,"rounds",len(rows),"third debates",sum(len(t[a])==3 for t in crews),
              "rewrites identical to preceding text",sum(events[r["edit"]]["check"]["identical"] for r in rows))
    for step in ("first","second","terminal"):
        for measure in ("first","repeat","agreed"):
            watch = h.watch_patterns(**dict(QUESTION,measure=measure,where={"step":step}))
            result = watch.directions()
            print(step,measure,result["cases"],"excluded readings from other steps",result["excluded"],
                  "unknown",result["unknown"])
            for row in result["directions"]:
                print(" Without and with advice",row["values"],row["cases"])
            if step=="second":
                for row in watch.strata("baseline")["strata"]:
                    print("  Starting verdict",row["value"],row.get("values","unresolved"),row["cases"],
                          row["example"]["story"])
    print("Ballots",dict(Counter(t["pick"] for t in crews)),
          "rulings",dict(Counter(t["ruling"] for t in crews)))


def discussion(h,drafts):
    raw = []
    options = dict(step=("first","second","terminal"),requested=(True,False),prior=("YES","NO","?"),
                   baseline=("YES","NO","mixed"),pick=view.treaty.SLOTS,room=range(1,11),
                   same_text=(True,False),no_retries=(True,False),clean=(True,False),
                   unchanged=(True,False),passed=(True,False))
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(q["measure"] in ("first","repeat","agreed","unchanged","passed") and
                q==dict(QUESTION,where=q["where"],measure=q["measure"]) and "step" in q["where"],
                "expected a paired reading at one step")
        for k,v in q["where"].items():
            require(k in options and any(encode(v)==encode(choice) for choice in options[k]),
                    "unknown reading filter")
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--rule",choices=policy.RULES,default="either")
    parser.add_argument("--minimum",type=int,choices=policy.MINIMUM,default=2)
    parser.add_argument("--cap",type=int,choices=policy.CAP,default=3)
    args = parser.parse_args()
    if args.story is not None and not 1<=args.story<=1000:
        parser.error("story must be between 1 and 1000")
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story:
        quick(args.story)
    else:
        counts(h,data)
    replay = policy.compare(data,args.rule,args.minimum,args.cap)
    print("Replay",replay["selected"])
    if args.story:
        for row in replay["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    for r in reviews["reviews"]:
        a = r["answer"]
        print(encode([r["reviewer"],r["interpretation"]]).decode())
        print("Changed",len(a["changed"]),"same",len(a["same"]),"unresolved",len(a["unresolved"]),
              "excluded observations",len(a["excluded"]),"unknown",len(a["unknown"]))
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as f:
            h.write(f)
        for name,obj in (("discussion",reviews),("policies",replay)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        view.write_page(args.out/"treaty.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
