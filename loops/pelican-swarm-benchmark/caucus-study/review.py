"""Reproduce the paired debate, challenge a selection or inspect a stopping rule offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import caucus_policy as policy
import caucus_question
import caucus_review as view
from caucus_review import QUESTION
from itl_inference import decode, encode, pin, require
from quick import START, INDEX, read, selection, table, quick

PINS = ['e4efaec26698530c981e75bdef4ffe0fcb7045cb5b0a23f025f58ac68b0df721', '93d5f0296aaccca18cf8259eb28fcaef7594f218777d07c6b137d956ff2ac013']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def counts(h,data):
    events = data["events"]
    crews = [c["caucus"] for c in data["cases"] if "caucus" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · outside",len(data["cases"])-len(crews))
    print("First votes by story and role · Marks, Closed, Open")
    votes = h.watch_patterns(**view.SWITCHES)
    print(votes.agreements()["agreements"],votes.summary()["cases"])
    for measure in ("initial_reversed","reversed"):
        q = dict(QUESTION,measure=measure)
        print(measure,"· Closed then Open · all crews")
        for cell in h.watch_patterns(**q).directions()["directions"]:
            print(cell["values"],cell["cases"])
        for attr in ("turncoat","retried"):
            print("Grouped by",attr)
            for row in h.watch_patterns(**q).strata(attr)["strata"]:
                print(row["value"],row.get("values","unresolved"),row["cases"],row["example"]["story"])
    checks = Counter()
    for t in crews:
        for book,first in t["grades"].items():
            repeat = t["repeat"][book]
            codes = tuple(view.majority([events[k]["code"] for k in group]) if group else "not measured"
                          for group in (first,repeat))
            checks["opening" if book in (t["base"],t["proposal"]) else "new",*codes] += 1
    print("All submissions, first and second majorities",dict(sorted(checks.items())))
    for a in view.caucus.ARMS:
        rows = [r for t in crews for r in t[a][1:]]
        print(a,"proposals",len(rows),"identical to incumbent",
              sum(events[r["edit"]]["check"]["identical"] for r in rows))
        for s in ("scout","guard","judge"):
            first = [events[t[a][0][s]] for t in crews]
            print(a,s,len(first),"turns · matched a phrase",sum(bool(e["phrases"]) for e in first),
                  "· extra attempts",sum(e["attempts"]-1 for e in first))
    for step in ("reopen","first"):
        watch = h.watch_patterns(**dict(QUESTION,where={"step":step},measure="majority"))
        result = watch.sensitivity(["repeat"])
        print(step,result["cases"],"excluded readings from other steps",result["excluded"],
              "unknown",result["unknown"])
        for row in result["cells"]:
            print("  Initial, repeat in Closed, Open order",*row["values"],row["cases"],row["example"]["story"])
    summary = h.watch_repeats(**view.REPEATS).summary()
    print("Same reader on identical text",summary["pairs"],"first difference",summary["first_change"])
    print("Missing replies",len(data["caucusMissing"]),"· no ballot or ruling")
    for k in data["caucusMissing"]:
        if events[k]["attempts"]:
            print(k,events[k]["status"],"· caucus.csv line",events[k]["line"])
    print("Number of missing replies per crew",dict(Counter(len(t["missing"]) for t in crews)))


def discussion(h,drafts):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        caucus_question.validate(d["question"],interrupted=True)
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
    parser.add_argument("--binary",help="locate the reports in each pinned input and compare two prompts")
    args = parser.parse_args()
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or (args.rule,args.keep,args.cap)!=("both","majority",2):
            parser.error("use the settings in the saved question")
        with args.question.open("rb") as f:
            raw = f.read(32769)
        require(len(raw)<=32768,"oversize question")
        print(encode(caucus_question.answer(*load(),raw,binary=args.binary)).decode())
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
        view.write_page(args.out/"caucus.html",dict(data,discussion=reviews,startStory=args.story or START))


if __name__=="__main__":
    main()
