"""Follow a story from the opening reviews through the last recorded vote."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import forum
import forum_policy
import focus_review
import forum_review
from itl_inference import decode, encode, pin, require

SOURCE = "7226bb9ae7c7e1885dd650b54861844f763545a3cfb556a08050c2f43f3cb06f"
FOCUS = "94df8eb1941401ce14393dd9499c122fb2244bcbb35c6f90197d3013a47ee1c9"
PINS = ['7c74a6cffe5c75005ecb22ad26342e17f4df0430b823d939ec98dd675e7da2e3', 'f4d4fdb110a08d8fe612e3d23901a6ffaf668a1da9a53f5fd2c09ef0ef7fd027']
QUESTION = dict(kind="forum",by=["story"],arm="slot",arms=list(forum.SLOTS),measure="pick")


def load():
    raw = (HERE/"forum.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed forum table")
    prior = [HERE.parent/f"{name}-study"/f"{name}.csv" for name in forum_review.TABLES[1:-1]]
    return forum_review.decode_rows(raw,*(p.read_bytes() for p in [*prior,HERE.parent/"room-study/posts.csv"]))


def reactions(h,data):
    raw = (HERE/"focus.csv").read_bytes()
    require(pin(raw)==FOCUS,"changed reaction table")
    start = len(h)
    focus_review.project(raw,h,data,SOURCE)
    return start


def explain(h,data,story):
    require(1<=story<=len(data["cases"]), "no such story")
    i = story-1
    c,events = data["cases"][i],data["events"]
    print(c["id"],c["theme"],"required word",c["word"])
    if "forum" not in c:
        print("Outside this study.", "Earlier crew saw all four reviews." if c["active"] else "Outside the appeal.")
        return
    f = c["forum"]
    print("Starting version",f["base"],"word test",events[f["base"]]["check"]["passed"])
    print("Reviews on",c["base"],"in order",[(s,c["rounds"][0]["before"][s]) for s in c["order"]])
    for arm,rounds in f["branches"].items():
        print(arm,"sees",c["order"][:1] if arm=="hold" else c["order"])
        for r in rounds:
            e = events[r["edit"]]
            v = e["check"]
            print(" ",r["edit"],"change",r["target"],"keep",r["protect"],"changed",v["changed"],
                  "words",v["words"],"passed",v["passed"],"replies",r["left"],r["right"],
                  "prepared bytes",e["bytes"])
    print("Identities in start, hold and open order",f["identities"])
    for key,v in f["ballots"].items():
        e = events[v["id"]]
        print(key,*v["order"],"→",v["pick"],e["status"],h["post/"+v["id"]]["source"])
    print("Advanced",f["chosen"],"supervisor",f["ruling"],"see",f"post/forumgrill-{i}")


def outcomes(h,data):
    events = data["events"]
    rows = [(i,c["forum"]) for i,c in enumerate(data["cases"]) if "forum" in c]
    print(len(rows),"paired stories and",len(data["cases"])-len(rows),"outside")
    for scope in ({"split":True},{"split":False},{}):
        w = h.watch_patterns(**QUESTION,where=scope)
        print("Scope",scope,"excluded ballots",w.summary()["excluded"])
        print("Complete",w.summary()["cases"],w.agreements()["agreements"])
        for pair in w.pairwise(combinations(forum.SLOTS,2))["pairs"]:
            print(" ",pair["left"],pair["right"],"same",pair["same"],"different",pair["changed"],
                  "unresolved",pair["unresolved"])
        subset = [f for i,f in rows if not scope or f["split"]==scope["split"]]
        print("First",dict(Counter(f["ballots"]["first"]["pick"] for f in subset)))
        print("Unanimous",dict(Counter(f["ballots"]["first"]["pick"] for f in subset if
              len({f["ballots"][k]["pick"] for k in forum.SLOTS})==1)))
        print("Shortlist and ruling",dict(Counter((f["chosen"],f["ruling"]) for f in subset)))
    for arm in forum.ARMS:
        branches = [f["branches"][arm] for i,f in rows]
        edits = [events[r["edit"]] for rounds in branches for r in rounds]
        print(arm,"rounds",dict(Counter(map(len,branches))),"edits",len(edits),
              "median words",median(e["check"]["words"] for e in edits))
        print(" Literal change",dict(Counter((events[f["base"]]["check"]["passed"],
             events[f["branches"][arm][-1]["edit"]]["check"]["passed"]) for i,f in rows)))
        for n in range(1,len(forum.TOPICS)+1):
            pairs = [(r["left"],r["right"]) for rounds in branches for r in rounds if r["n"]==n]
            if pairs:
                print(" ",n,"worker replies",dict(Counter(pairs)))
        print(" Prepared bytes",sum(e["bytes"] for e in events.values() if e["stage"].startswith(arm)))
    print("Identities",dict(Counter(f["identities"] for i,f in rows)))
    print("Fallback selections",sum(f["ballots"]["shortlist"]["pick"] is None for i,f in rows))
    print("Executive advice",[(c["id"],c["forum"]["chosen"]) for c in data["cases"]
            if any(events[k]["stage"]=="forumrecommendhearing" and events[k]["code"]!="?"
                   and events[k]["parents"][int(events[k]["code"])-1]==c["forum"]["last"] for k in c["events"])])


def discussion(h,drafts=None):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"wrong inventory")
        q = d["question"]
        require({k:v for k,v in q.items() if k!="where"}==QUESTION,"expected a ballot comparison")
        for k,v in q.get("where",{}).items():
            require((k in ("split","identical","passed") and type(v) is bool)
                    or (k=="room" and type(v) is int and 1<=v<=10)
                    or (k=="attempts" and type(v) is int and 1<=v<=3)
                    or (k=="chosen" and v in ("base","hold","open"))
                    or (k=="ruling" and v in ("YES","NO","?")),"unknown ballot filter")
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int,help="story number, 1 to 1000")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--reactions",action="store_true",help="inspect the later decision replay")
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--cap",type=int,choices=forum_policy.CAP,default=5)
    parser.add_argument("--extend",choices=forum_policy.EXTEND,default="either")
    parser.add_argument("--rule",choices=forum_policy.RULE,default="shortlist")
    args = parser.parse_args()
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is not None:
        explain(h,data,args.story)
    else:
        outcomes(h,data)
    result = forum_policy.compare(data,args.cap,args.extend,args.rule)
    print("Replay",result["selected"])
    if args.story is not None:
        for row in result["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    if args.story is None:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    if args.out or args.reactions or args.story is None:
        start = reactions(h,data)
        if args.story is None or args.reactions:
            focus_review.report(h,args.story,start=start)
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as stream:
            h.write(stream)
        for name,obj in (("discussion",reviews),("policies",result)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        forum_review.write_page(args.out/"forum.html",dict(data,discussion=reviews,startStory=args.story,
                                focus=focus_review.for_page(h,start=start)))


if __name__=="__main__":
    main()
