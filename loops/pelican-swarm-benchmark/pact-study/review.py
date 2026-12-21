"""Rebuild the Pact ledger, replay worker choices and reopen a shared question."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import pact_question as questions
import pact_review as view
from itl_inference import decode, encode, require
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['6d50f8906c1ed8aa5c4dcd50f09f3f6ad14e289cf159229a4106661fd6f97f35', '9781d19816860c543a314cd45d241d88d00058e411060b8e804f7ac25e664219']

def load():
    h,data = view.decode_rows(read("pact.csv",SOURCE),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,view.compact(data)


def discussion(h,drafts=None):
    notes = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="pact-reading" and "arms" in q,
                "expected a Pact pattern question")
        notes.append(d)
    pins = [h.review_pin(**d) for d in notes] if drafts else PINS
    return h.discuss_drafts(*notes,expected=pins)


def comparisons(h):
    return {name:h.watch_patterns(**dict(view.DESIGN,where=where)).interaction(
                view.FACTORS,"display","peer",bounds="KEEP")
            for name,where in (("all",{}),("loss",{"loss":True}),
                               ("same spread",{"loss":True,"conflict":True}),
                               ("different spreads",{"loss":True,"conflict":False}))}


def counts(h,data):
    events = data["events"]
    crews = [c["pact"] for c in data["cases"]]
    for group,r in comparisons(h).items():
        print(group,r["groups"],"groups ·",r["complete"],"range",r["low"],r["high"])
    result = h.watch_patterns(**view.DESIGN).crossed(view.FACTORS,bounds="KEEP")
    for row in result["factors"]:
        b = row["bounds"]
        print(row["field"],row["edges"],b["complete"],"range",b["low"],b["high"])
    for n in range(1,8):
        rounds = [t["rounds"][n-1] for t in crews if len(t["rounds"])>=n]
        print("Round",n,"·",len(rounds),"revisions ·",sum(r["kept"] for r in rounds),"vetoed ·",
              sum(events[r["edit"]]["check"]["identical"] for r in rounds),"identical to incumbent")
        print("  Peers",dict(Counter(tuple(events[r[s]]["code"] for s in ("critic","defender")) for r in rounds)))
    print("Ballot choice and ruling",dict(Counter((t["pick"],t["ruling"]) for t in crews)))


def export(path,h,data,discussion):
    path.mkdir(mode=0o700)
    with (path/"history.jsonl").open("xb") as f:
        h.write(f)
    for name,obj in (("discussion",discussion),("policies",questions.compare(data)),
                     ("comparisons",comparisons(h))):
        (path/(name+".json")).write_bytes(encode(obj))
    view.write_page(path/"pact.html",data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int,choices=range(1,1001),metavar="NUMBER")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--display",choices=questions.DISPLAY,default="chosen")
    parser.add_argument("--keep",choices=questions.KEEP,default="majority")
    parser.add_argument("--poll",choices=questions.POLL,default="staged")
    parser.add_argument("--cap",type=int,choices=questions.CAP,default=7)
    parser.add_argument("--question",type=Path,help="recompute a saved question as JSON")
    parser.add_argument("--binary",help="trace the original readings to the cited turns")
    args = parser.parse_args()
    policy = args.display,args.keep,args.poll,args.cap
    if args.binary and not args.question:
        parser.error("--binary needs --question")
    if args.question:
        if args.out or args.drafts or args.story is not None or policy!=("chosen","majority","staged",7):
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
