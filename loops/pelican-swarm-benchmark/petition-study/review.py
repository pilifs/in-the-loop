"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import petition_policy as policy
import petition_review as view
from petition_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['52063f35175a6dd661682dc9fc4e15597827045f5d6a985240058c304dbb447f', '4ad23c097d5bc4100f7ebb20f8a264d8536e17b4e702e1126ebe9e2f198230fb']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["petition"] for c in data["cases"] if "petition" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · outside",len(data["cases"])-len(crews))
    print("Critic, defender, author",dict(Counter(
        tuple(events[k]["code"] for k in t["petitions"]) for t in crews)))
    for a in view.petition.ARMS:
        rows = [r for t in crews for r in t[a]]
        print(a,"rounds",len(rows),"third debates",sum(len(t[a])==3 for t in crews),
              "rewrites identical to preceding text",sum(events[r["edit"]]["check"]["identical"] for r in rows))
    for step in ("first","second","terminal"):
        for measure in ("majority","agreed","first"):
            watch = h.watch_patterns(**dict(QUESTION,measure=measure,where={"step":step}))
            result = watch.strata("opened")
            print(step,measure,result["cases"],"excluded readings from other steps",result["excluded"],
                  "unknown",result["unknown"])
            for row in result["strata"]:
                print("  Opened",row["value"],"· Sealed, Choice",row.get("values","unresolved"),row["cases"],
                      row["example"]["story"])
    for by in (["story","identity"],["story","identity","reader"]):
        watch = h.watch_repeats(**dict(view.REPEATS,by=by))
        answer = watch.summary()
        print("Grouped by",by,answer["cases"],"pairs",answer["pairs"],"first difference",answer["first_change"])
    print("Ballots",dict(Counter(t["pick"] for t in crews)),
          "rulings",dict(Counter(t["ruling"] for t in crews)))


def discussion(h,drafts):
    raw = []
    options = dict(step=("first","second","terminal"),requested=(True,False),opened=(True,False),prior=("YES","NO","mixed"),
                   baseline=("YES","NO","?"),pick=view.petition.SLOTS,room=range(1,11),
                   same_text=(True,False),no_retries=(True,False),
                   unchanged=(True,False),passed=(True,False))
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(q["measure"] in ("first","majority","agreed","unchanged","passed") and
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
    parser.add_argument("--rule",choices=policy.RULES,default="both")
    parser.add_argument("--access",choices=policy.ACCESS,default="author")
    parser.add_argument("--cap",type=int,choices=policy.CAP,default=3)
    args = parser.parse_args()
    if args.story is not None and not 1<=args.story<=1000:
        parser.error("story must be between 1 and 1000")
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is not None:
        quick(args.story)
    else:
        counts(h,data)
    replay = policy.compare(data,args.access,args.rule,args.cap)
    print("Replay",replay["selected"])
    if args.story is not None:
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
        view.write_page(args.out/"petition.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
