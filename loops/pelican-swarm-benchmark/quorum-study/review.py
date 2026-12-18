"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import quorum_policy as policy
import quorum_question
import quorum_review as view
from quorum_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['a79a13064c98cecb73d3c4081cad1f9f9d00f66903069f28aa5c71f4a6ad35c1', '424dad87222f31eacf4e7be9b8b850ed3e03b5db7bc07108b1dd06753cdc6598']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["quorum"] for c in data["cases"] if "quorum" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · outside",len(data["cases"])-len(crews))
    positions = h.watch_patterns(**view.SWITCHES)
    print("Solo, Echo and Reply · independent, unchanged repeat and critic disclosed")
    print(positions.agreements()["agreements"],positions.summary()["cases"])
    for label in ("same_opening","echo_changed"):
        for row in h.watch_patterns(**QUESTION).strata(label)["strata"]:
            print("Agreement with critic · Solo, Reply ·",label,row["value"],
                  row.get("values","unresolved"),row["cases"],row["example"]["story"])
    for step in ("reopen","first","terminal"):
        print(step,"· Solo, Reply")
        for measure in ("majority","agreed","passed","unchanged","reversed"):
            watch = h.watch_patterns(**dict(QUESTION,where={"step":step},measure=measure))
            result = watch.directions()
            print(measure,"·",result["cases"],"·",[(r["values"],r["cases"]) for r in result["directions"]])
    for a in view.quorum.ARMS:
        rows = [r for t in crews for r in t[a][1:]]
        print(a,len(rows),"rewrites · unchanged from incumbent",
              sum(events[r["edit"]]["check"]["identical"] for r in rows),"· vetoed",sum(r["kept"] for r in rows))
        print("Polls",dict(Counter((r["n"],events[r["critic"]]["code"],events[r["defender"]]["code"]) for r in rows)))
    summary = h.watch_repeats(**view.REPEATS).summary()
    print("Same reader on identical text",summary["pairs"],"first difference",summary["first_change"])
    print("Advance and ruling",dict(Counter((t["pick"],t["ruling"]) for t in crews)))
    print("The outside readings were hidden. A ruling is advice.")
    from scenes import report
    for novel in (False,True):
        report(h,data,novel=novel)


def discussion(h,drafts):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        quorum_question.validate(d["question"])
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--rule",choices=policy.RULES,default="both")
    parser.add_argument("--keep",choices=policy.KEEP,default="majority")
    parser.add_argument("--cap",type=int,choices=policy.CAP,default=2)
    parser.add_argument("--question",type=Path,help="recompute a saved question as JSON")
    parser.add_argument("--binary",help="locate the critic’s answer in each pinned input and compare two prompts")
    args = parser.parse_args()
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or (args.rule,args.keep,args.cap)!=("both","majority",2):
            parser.error("use the settings in the saved question")
        with args.question.open("rb") as f:
            raw = f.read(32769)
        require(len(raw)<=32768,"oversize question")
        print(encode(quorum_question.answer(*load(),raw,binary=args.binary)).decode())
        return
    if args.story is not None and not 1<=args.story<=1000:
        parser.error("story must be between 1 and 1000")
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is not None:
        quick(args.story)
    else:
        counts(h,data)
    replay = policy.compare(data,args.keep,args.rule,args.cap)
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
        view.write_page(args.out/"quorum.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
