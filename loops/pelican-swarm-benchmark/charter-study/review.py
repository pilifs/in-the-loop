"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import charter_policy as policy
import charter_question
import charter_review as view
from charter_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['5338b9918d0942b64523bcebdf1ac520e379b759a798b81e8500bb8e81d8a2ea', '05bf4302b2557e424359010a8bf2632a8dafd8d528bac68e6cb4ebc79e0b3486']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["charter"] for c in data["cases"] if "charter" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · outside",len(data["cases"])-len(crews))
    print("Opening reversals · Marks, Notes")
    result = h.watch_patterns(**QUESTION).strata("prior_keep")
    for row in result["strata"]:
        print("  Originally kept",row["value"],row.get("values","unresolved"),row["cases"],row["example"]["story"])
    print("Earlier decision vs both new majority votes")
    splits = Counter()
    checks = Counter()
    for t in crews:
        both = [t[a][0] for a in view.charter.ARMS]
        advice = tuple(events[r["memo"]]["code"] for r in both)
        splits["unclear" if "?" in advice else "opposite" if advice[0]!=advice[1] else "same",
               "same" if both[0]["last"]==both[1]["last"] else "opposite"] += 1
        for book in t["grades"]:
            readings = tuple(view.majority([events[k]["code"] for k in record[book]])
                             for record in (t["grades"],t["repeat"]))
            checks["opening" if book in (t["base"],t["proposal"]) else "new",*readings] += 1
    print("Advice, crew decision",dict(sorted(splits.items())))
    print("All submissions, first and second majorities",dict(sorted(checks.items())))
    for a in view.charter.ARMS:
        rows = [r for t in crews for r in t[a][1:]]
        print(a,"rewrites",len(rows),"second debates",len(rows)-len(crews),
              "vetoes",sum(r["kept"] for r in rows),"identical proposals",
              sum(events[r["edit"]]["check"]["identical"] for r in rows))
        memos = [events[t[a][0]["memo"]] for t in crews]
        new = [h["phrase/"+t[a][0]["memo"]]["facts"] for t in crews]
        print("  Memo bytes",sum(m["bytes"] for m in memos),
              "· memos sharing a phrase with a reason",sum(f["matched"] for f in new))
    for step in ("reopen","first","terminal"):
        watch = h.watch_patterns(**dict(QUESTION,where={"step":step},measure="majority"))
        result = watch.sensitivity(["repeat"])
        print(step,result["cases"],"excluded readings from other steps",result["excluded"],
              "unknown",result["unknown"])
        for row in result["cells"]:
            print("  Initial, repeat in Marks, Notes order",*row["values"],row["cases"],row["example"]["story"])
    summary = h.watch_repeats(**view.REPEATS).summary()
    print("Same reader on identical text",summary["pairs"],"first difference",summary["first_change"])
    print("Ballots",dict(Counter(t["pick"] for t in crews)),
          "rulings",dict(Counter(t["ruling"] for t in crews)))


def discussion(h,drafts):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        charter_question.validate(d["question"])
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
    parser.add_argument("--binary",help="also compare the two prompts in a question using this itl binary")
    args = parser.parse_args()
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or (args.rule,args.keep,args.cap)!=("both","majority",2):
            parser.error("use the settings in the saved question")
        with args.question.open("rb") as f:
            raw = f.read(32769)
        require(len(raw)<=32768,"oversize question")
        print(encode(charter_question.answer(*load(),raw,binary=args.binary)).decode())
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
        print(encode([r["reviewer"],r["interpretation"]]).decode())
        print("Changed",len(a["changed"]),"same",len(a["same"]),"unresolved",len(a["unresolved"]),
              "excluded observations",len(a["excluded"]),"unknown",len(a["unknown"]))
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as f:
            h.write(f)
        for name,obj in (("discussion",reviews),("policies",replay)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        view.write_page(args.out/"charter.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
