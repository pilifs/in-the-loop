"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import crossing_question
import crossing_review as view
from crossing_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['4579f0162e8ca1d5c59b9ac0d26b9b9c15805927406b4a90cf3b47d120033df7', 'fd6df48df93087fa4c5181faf52b61c314cab748fe2b8aa901e96b8934e5d43c']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["crossing"] for c in data["cases"] if "crossing" in c]
    print(len(crews),"crews continued · eligible paths",sum(len(t["eligible"]) for t in crews),
          "· dormant",sum("quorum" in c and "crossing" not in c for c in data["cases"]),
          "· outside Quorum",sum("quorum" not in c for c in data["cases"]))
    print("Brief and Echo share a request. File also sees both versions, arguments and votes.")
    for step,question in (("opening",view.CONTROL),("first",QUESTION),
                          ("terminal",dict(QUESTION,where=dict(step="terminal")))):
        print(step,"·",*question["arms"])
        for measure in ("matched","majority","passed","unchanged"):
            w = h.watch_patterns(**dict(question,measure=measure))
            result = w.directions()
            print(measure,result["cases"],[(r["values"],r["cases"]) for r in result["directions"]])
    for a in view.ARMS:
        rows = [r for t in crews for r in t[a]]
        print(a,len(rows),"rewrites · unchanged from incumbent",
              sum(events[r["edit"]]["check"]["identical"] for r in rows),"· vetoed",sum(r["kept"] for r in rows))
        print("Polls",dict(Counter((r["n"],events[r["critic"]]["code"],events[r["defender"]]["code"]) for r in rows)))
    print("First vote, kept incumbent",dict(Counter(tuple(t[a][0]["kept"] for a in view.ARMS) for t in crews)))
    print("Advance and ruling",dict(Counter((t["pick"],t["ruling"]) for t in crews)))
    summary = h.watch_repeats(**view.REPEATS).summary()
    print("Same reader on identical text",summary["pairs"],"first difference",summary["first_change"])
    print("The outside readings were hidden. A ruling is advice.")
    from traces import report
    report(data)


def discussion(h,drafts):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        crossing_question.validate(d["question"])
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--rule",choices=crossing_question.RULES,default="both")
    parser.add_argument("--keep",choices=crossing_question.KEEP,default="majority")
    parser.add_argument("--cap",type=int,choices=crossing_question.CAP,default=3)
    parser.add_argument("--question",type=Path,help="recompute a saved question as JSON")
    parser.add_argument("--binary",help="show the losing draft’s routes to the selected requests")
    args = parser.parse_args()
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or (args.rule,args.keep,args.cap)!=("both","majority",3):
            parser.error("use the settings in the saved question")
        with args.question.open("rb") as f:
            raw = f.read(32769)
        require(len(raw)<=32768,"oversize question")
        print(encode(crossing_question.answer(*load(),raw,binary=args.binary)).decode())
        return
    if args.story is not None and not 1<=args.story<=1000:
        parser.error("story must be between 1 and 1000")
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is not None:
        quick(args.story)
    else:
        counts(h,data)
    replay = crossing_question.compare(data,args.keep,args.rule,args.cap)
    print("Replay",replay["selected"])
    if args.story is not None:
        for row in replay["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    for r in reviews["reviews"]:
        a = r["answer"]
        print(r["reviewer"],"·",r["interpretation"])
        print("Changed",len(a["changed"]),"same",len(a["same"]),"unresolved",len(a["unresolved"]),
              "excluded observations",len(a["excluded"]),"unknown",len(a["unknown"]))
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as f:
            h.write(f)
        for name,obj in (("discussion",reviews),("policies",replay)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        view.write_page(args.out/"crossing.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
