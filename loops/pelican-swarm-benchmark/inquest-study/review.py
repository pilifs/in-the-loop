"""Rebuild the Inquest ledger, replay worker choices and reopen a shared question."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import inquest_question as questions
import inquest_review as view
from itl_inference import decode, encode, require
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['9bba0cccc8e86f3cf503b6236c81f13f14c4ab00cb97b4d71bd45a35817d3905', 'bd6f49b1f2a7f95f6086de579a8090cf5be5c5a3546e7ae8b6fa131b8cecca02']

def load():
    h,data = view.decode_rows(read("inquest.csv",SOURCE),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,view.compact(data)


def discussion(h,drafts=None):
    notes = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="inquest-reading" and "arms" in q,
                "expected a Inquest pattern question")
        notes.append(d)
    pins = [h.review_pin(**d) for d in notes] if drafts else PINS
    return h.discuss_drafts(*notes,expected=pins)


def counts(h,data):
    events = data["events"]
    crews = [c["inquest"] for c in data["cases"]]
    for metric in ("answer","exact"):
        result = h.watch_patterns(**dict(view.DESIGN,measure=metric)).crossed(view.FACTORS,bounds=True if metric=="exact" else "BRIEF")
        print(metric,"including invalid references",result["cases"])
        for row in result["factors"]:
            b = row["bounds"]
            print(row["field"],row["edges"],b["complete"],"range",b["low"],b["high"])
    for reverse in (False,True):
        w = h.watch_pairs(kind="inquest-reading",by=["story","peer","copy"],arm="display",
                          where=dict(reverse=reverse),left="raw",right="named",measure="exact")
        r = w.bounds(True)
        print("File first" if reverse else "Brief first",r["complete"],"range",r["low"],r["high"])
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
                     ("comparisons",h.watch_patterns(**dict(view.DESIGN,measure="exact")).crossed(view.FACTORS,bounds=True))):
        (path/(name+".json")).write_bytes(encode(obj))
    view.write_page(path/"inquest.html",data)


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
