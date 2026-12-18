"""Rebuild the Rivals ledger, replay worker choices and reopen a shared question."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import rivals_question as questions
import rivals_review as view
from itl_inference import decode, encode, require
import shortlist
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['085a0b699105331233cff0609cb1e13583fa56e4468499cad78e03330bd9fae0', '2fbaa3eb2c54dd147dd20703d9bf6ca4866580132813244c56b9bd543d7a263c']


def load():
    h,data = view.decode_rows(read("rivals.csv",SOURCE),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,view.compact(data)


def discussion(h,drafts=None):
    notes = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="rivals-draft" and "arms" in q,
                "expected a Rivals pattern question")
        notes.append(d)
    pins = [h.review_pin(**d) for d in notes] if drafts else PINS
    return h.discuss_drafts(*notes,expected=pins)


def comparisons(h):
    result = {}
    for name,conflict,field in (("same",True,"addressed"),("different",False,"both")):
        w = h.watch_patterns(**dict(view.DESIGN,measure=field,where=dict(conflict=conflict)))
        result[name] = w.crossed(view.FACTORS,bounds=True)
    result["shortlists"] = questions.shortlists(h,questions.selection())
    return result


def counts(h,data):
    events = data["events"]
    crews = [c["rivals"] for c in data["cases"]]
    results = comparisons(h)
    for label in ("same","different"):
        print("Requested positions",label)
        for row in results[label]["factors"]:
            b = row["bounds"]
            print(row["field"],row["edges"],b["complete"],"range",b["low"],b["high"])
    subsets = results["shortlists"].values()
    print("Additional crews with both requests met by a withheld draft",
          sum(r["low"] for r in subsets),"to",sum(r["high"] for r in subsets))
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
    ids = ["rivals/draft/"+k for c in data["cases"] for role in c["rivals"]["audits"].values()
           for pair in role.values() for k in pair]
    part = h.excerpt(ids)
    shortlist.check(h,part)
    require(part.revision==shortlist.PIN,"different shortlist excerpt")
    with (path/"drafts.jsonl").open("xb") as f:
        part.write(f)
    view.write_page(path/"rivals.html",data)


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
    parser.add_argument("--binary",help="trace the original drafts to the cited turns")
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
