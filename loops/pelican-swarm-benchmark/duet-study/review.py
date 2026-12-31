"""Reconstruct Duet, answer a saved question or compare worker policies offline."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import duet
import duet_question as questions
import duet_review as view
from itl_inference import decode, encode, pin, require  # noqa: F401  Others read it through this module.
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['24730a11518425d6bdf218ed1bb21b8e14cc96e6a335fb446237eb0819146372', '32ec5960e0501617b9119501e6de83154bd5adb5eabdc4883cd109789007bb21']


def load():
    h,data = view.decode_rows(read("duet.csv",SOURCE),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,view.compact(data)


def discussion(h,drafts=None):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="duet-reading" and "arms" in q,
                "expected a Duet pattern question")
        raw.append(d)
    return h.discuss_drafts(*raw,expected=[h.review_pin(**d) for d in raw] if drafts else PINS)


def counts(h,data):
    events = data["events"]
    crews = [c["duet"] for c in data["cases"]]
    for when in view.WHEN:
        for texts in ("","diff","same"):
            w = h.watch_patterns(**questions.selection(when,texts))
            answer = w.crossed(duet.FACTORS)
            print(when,texts or "all","· all eight picks",answer["cases"])
            for row in answer["factors"]:
                print(" ",row["field"],row["edges"],"· crews",row["cases"])
        # If a retry changed the successful request, exclude both copies
        # of that question and order. The other six slots stay available.
        where = dict(when=when,input=True)
        checked = h.watch_patterns(**view.DESIGN,where=where).crossed(duet.FACTORS)
        print(when,"· matching successful inputs only",[(r["field"],r["edges"]) for r in checked["factors"]])
    for n in range(1,5):
        rounds = [t["rounds"][n-1] for t in crews if len(t["rounds"])>=n]
        print("Round",n,"·",len(rounds),"revisions ·",sum(r["kept"] for r in rounds),"vetoed ·",
              sum(events[r["edit"]]["check"]["identical"] for r in rounds),"identical to incumbent")
        print("  Access",dict(Counter(events[r["lookup"]]["code"] for r in rounds)),
              "· peers",dict(Counter(tuple(events[r[s]]["code"] for s in ("critic","defender")) for r in rounds)))
    print("Ballot choice and ruling",dict(Counter((t["pick"],t["ruling"]) for t in crews)))


def export(path,h,data,discussion):
    path.mkdir(mode=0o700)
    with (path/"history.jsonl").open("xb") as f:
        h.write(f)
    for name,obj in (("discussion",discussion),("policies",questions.compare(data)),
                     ("comparisons",h.watch_patterns(**view.DESIGN).crossed(duet.FACTORS))):
        (path/(name+".json")).write_bytes(encode(obj))
    view.write_page(path/"duet.html",data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--access",choices=questions.ACCESS,default="chosen")
    parser.add_argument("--keep",choices=questions.KEEP,default="majority")
    parser.add_argument("--poll",choices=questions.POLL,default="either")
    parser.add_argument("--cap",type=int,choices=questions.CAP,default=4)
    parser.add_argument("--question",type=Path,help="recompute a saved question as JSON")
    parser.add_argument("--binary",help="trace the original readings to the cited turns")
    args = parser.parse_args()
    policy = args.access,args.keep,args.poll,args.cap
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or policy!=("chosen","majority","either",4):
            parser.error("use the settings in the saved question")
        with args.question.open("rb") as f:
            raw = f.read(32769)
        require(len(raw)<=32768,"oversize question")
        print(encode(questions.answer(*load(),raw,binary=args.binary)).decode())
        return
    if args.story is not None:
        quick(args.story)
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is None:
        counts(h,data)
    scenario = questions.replay(data,*policy)
    print("Replay",scenario["selected"])
    if args.story is not None:
        for row in scenario["stories"]:
            if row["story"]==f"story-{args.story:04}":
                print(row)
    reviews = discussion(h,args.drafts)
    for r in reviews["reviews"]:
        print(r["reviewer"],"·",r["interpretation"])
    if args.out:
        export(args.out,h,data,reviews)


if __name__=="__main__":
    main()
