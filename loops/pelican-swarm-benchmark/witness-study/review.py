"""Rebuild the Witness ledger, replay worker choices and reopen a shared question."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import witness_question as questions
import witness_review as view
from itl_inference import decode, encode, require
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['36e6b23b7f89df22916d47d094eb6476ffda0a3c3dcb950dca55e232bbc1c47a', 'ad0bfa5c53a9904b3e5decac7e2a4fd60413e2d7e6773b688fffb3213244274e']


def load():
    h,data = view.decode_rows(read("witness.csv",SOURCE),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,view.compact(data)


def discussion(h,drafts=None):
    notes = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="witness-report" and "arms" in q,
                "expected a Witness pattern question")
        notes.append(d)
    pins = [h.review_pin(**d) for d in notes] if drafts else PINS
    return h.discuss_drafts(*notes,expected=pins)


def counts(h,data):
    events = data["events"]
    crews = [c["witness"] for c in data["cases"]]
    for texts in ("","diff","same"):
        for metric in ("labels","exact","swap"):
            q = dict(questions.selection(texts=texts),measure=metric)
            found = h.watch_patterns(**q).crossed(view.FACTORS)
            print(texts or "all",metric,found["cases"])
            for row in found["factors"]:
                print(" ",row["field"],row["edges"])
    for split in (True,False):
        for field in ("swap","exact"):
            watch = h.watch_pairs(kind="witness-report",by=["story","peer","copy"],arm="timing",
                                  where=dict(step="initial",split=split),left="late",right="early",measure=field)
            r = watch.bounds(True)
            print("Split votes",split,field,r["complete"],"Early minus Late",r["low"],"to",r["high"])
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
                     ("comparisons",h.watch_patterns(**view.DESIGN).crossed(view.FACTORS))):
        (path/(name+".json")).write_bytes(encode(obj))
    view.write_page(path/"witness.html",data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int,choices=range(1,1001),metavar="NUMBER")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--timing",choices=questions.TIMING,default="chosen")
    parser.add_argument("--keep",choices=questions.KEEP,default="majority")
    parser.add_argument("--poll",choices=questions.POLL,default="staged")
    parser.add_argument("--cap",type=int,choices=questions.CAP,default=7)
    parser.add_argument("--question",type=Path,help="recompute a saved question as JSON")
    parser.add_argument("--binary",help="trace the original readings to the cited turns")
    args = parser.parse_args()
    policy = args.timing,args.keep,args.poll,args.cap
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
