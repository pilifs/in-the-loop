"""Rebuild the Recess ledger, replay worker choices and reopen a shared question."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import recess_question as questions
import recess_review as view
from itl_inference import decode, encode, require
import ballots
from quick import INDEX, SOURCE, quick, read, selection

PINS = ['a472558654af501615f129d9be32e01cabffb4999f04773bcbb357e464e950f3', '7d5af4205578f76df5b0360b4aff7b3d12346c83f20fa51df466ec3613246fb4']
BALLOTS = "4b2b758a14fb6ac30357c3a555238e2b381638885a1a17c5502d08e7e05e3fe2"

def load():
    h,data = view.decode_rows(read("recess.csv",SOURCE),*view.tables())
    data = view.compact(data)
    require(selection(data)==read("selection.json",INDEX),"different selection or inventory")
    return h,data


def discussion(h,drafts=None):
    notes = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require(isinstance(q,dict) and q.get("kind")=="recess-reading" and "arms" in q,
                "expected a Recess pattern question")
        notes.append(d)
    pins = [h.review_pin(**d) for d in notes] if drafts else PINS
    return h.discuss_drafts(*notes,expected=pins)


def comparisons(h):
    return {label:questions.thresholds(h,where) for label,where in (
        ("all",{}),("new",dict(early_same=True,late_same=False)),
        ("identical",dict(early_same=True,late_same=True)),("distinct",dict(early_same=False)))}


def counts(h,data):
    events = data["events"]
    crews = [c["recess"] for c in data["cases"]]
    for group,answers in comparisons(h).items():
        for r in answers:
            print(group,sum(r["cases"].values()),"crews · minimum",r["minimum"],r["matches"],
                  "· late minus early",r["low"],"to",r["high"])
    for part in ("first","second"):
        w = h.watch_patterns(kind="recess-reading",by=["story","peer"],arm="display",
                             arms=["marks","notes"],measure="answer",where=dict(copy=part))
        r = w.threshold_match(["marks"],["notes"],minimum=1,bounds="KEEP")
        print(part,"votes",r["matches"],"· Notes minus Marks",r["low"],"to",r["high"])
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
    keys = ["recess/ballot/"+k for c in data["cases"] for group in c["recess"]["reads"].values()
            for k in group]
    part = h.excerpt(keys)
    for group,answers in comparisons(h).items():
        rebuilt = questions.thresholds(part,ballots.GROUPS[group])
        require(all(x==dict(y,revision=h.revision,through=len(h)) for x,y in zip(answers,rebuilt,strict=True)),
                "different excerpt counts")
    require(part.revision==BALLOTS,"different ballot excerpt")
    with (path/"ballots.jsonl").open("xb") as f:
        part.write(f)
    (path/"compact.json").write_bytes(encode(data))
    view.write_page(path/"recess.html",data)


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
    parser.add_argument("--binary",help="trace the earlier votes to the cited turns")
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
