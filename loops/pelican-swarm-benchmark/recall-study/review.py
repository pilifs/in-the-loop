"""Compare unanswered votes with explicit decisions, then follow the chosen story."""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import forum_review
import recall
import placement_review
import recall_policy
import recall_review
from itl_inference import decode, encode, pin, require

SOURCE = "1c2c3bb3b99e8d4c6ba36a2938102be2eb30c0a2a7379b7b6020350c9a3b5669"
PLACEMENT = "be9e1af1beadcdfc172caa294d7fecd2f6bd5da30c76f64e839b0c449fc2445d"
PINS = ['32df0a1290b57873fa07b82e3f188efeaa96ffbedb730277e7ca73ebdd66730f', 'fe7e3d7fbca59638ddb8bf8335f87fa9aa8bbaddda4b51342fade2e0bd617fc4']
QUESTION = recall_review.QUESTION


def table():
    raw = (HERE/"recall.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed recall table")
    return raw


def load():
    root = HERE.parent
    prior = [root/f"{s}-study"/f"{s}.csv" for s in forum_review.TABLES[:-1]]
    return recall_review.decode_rows(table(),(root/"forum-study/focus.csv").read_bytes(),
                                     *(p.read_bytes() for p in [*prior,root/"room-study/posts.csv"]))


def reminders(h,data):
    raw = (HERE/"placement.csv").read_bytes()
    require(pin(raw)==PLACEMENT,"changed reminder table")
    placement_review.project(raw,h,data,SOURCE)


def quick(story):
    """Pinned top table only. No graph, earlier stages or reviewer claims."""
    lines = io.StringIO(table().decode("ascii"))
    lines.readline()
    keep = {r["id"]:(j,r) for j,r in enumerate(csv.DictReader(lines),3)
            if r["id"].endswith("-"+str(story-1))}
    print("Story",story,"· recall.csv",SOURCE)
    if f"holdlookup-{story-1}" not in keep:
        print("Outside the 100 selected stories.")
        return
    print("Each row follows the same worker. Short and Echo started on identical inputs.")
    print("? means no exact decision. Only Linked can send this debate into another round.")
    for arm in ("hold","open"):
        def row(stage):
            return keep[f"{arm}{stage}-{story-1}"]
        line,r = row("lookup")
        extra = r["code"] in ("READERS","FIRST")
        print(arm.capitalize(),"· mediator",r["code"],"at line",line,
              "· Linked", "added the packet" if extra else "also used the same input")
        for s in recall.SPEAKERS:
            print(" ",s,*(f"{v} {row(v+s)[1]['code']} (line {row(v+s)[0]})" for v in recall.VIEWS))
        n = sum(k.startswith(arm+"rewrite") for k in keep)
        print(" ",n,"extra edits", "· at the limit" if n==len(recall.TOPICS) else "· two explicit DONE votes")
    print("Use --story",story,"to include earlier work, source paths and the ballot.")


def explain(h,data,n):
    c = data["cases"][n-1]
    events = data["events"]
    print(c["id"],c["theme"],"required word",c["word"])
    if "recall" not in c:
        print("Earlier crew saw all four reviews." if c["active"] else "Outside the appeal.")
        return
    r = c["recall"]
    for arm,b in r["branches"].items():
        print(arm,"after",b["base"],"mediator",b["request"],"reopened",b["opened"])
        print(" Earlier ending",c["forum"]["branches"][arm][-1]["edit"])
        for s,views in b["votes"].items():
            for v,k in views.items():
                e = events[k]
                print(" ",s,v,e["code"],e["bytes"],"bytes","copied draft",e["copy"],h["post/"+k]["source"])
        for step in b["rounds"]:
            check = events[step["edit"]]["check"]
            print(" ",step["edit"],"change",step["target"],"keep",step["protect"],"changed",check["changed"],
                  "repeated",check["identical"],"word test",check["passed"],"phrase matches",check["phrases"],"votes",step["left"],step["right"])
    print(r["ballot"],r["order"],"text groups in",recall.SLOTS,r["identities"],
          "advanced",r["chosen"],r["last"],"supervisor",r["ruling"])


def outcomes(h,data):
    events = data["events"]
    rows = [c["recall"] for c in data["cases"] if "recall" in c]
    branches = [b for r in rows for b in r["branches"].values()]
    print(len(rows),"of",len(data["cases"]),"stories")
    print("Requests",dict(Counter(b["request"] for b in branches)),
          "copied draft",sum(events[b["lookup"]]["copy"] for b in branches))
    for scope in ({"retrieved":True},{"retrieved":False},{}):
        watch = h.watch_patterns(**QUESTION,where=scope)
        print("Scope",scope,"excluded observations",watch.summary()["excluded"])
        print("Complete",watch.summary()["cases"],watch.agreements()["agreements"])
        print("All cases",watch.coverage()["coverage"])
        for view in recall.VIEWS:
            votes = [events[s[view]] for b in branches for s in b["votes"].values()
                     if not scope or bool(b["opened"])==scope["retrieved"]]
            print(view,dict(Counter(e["code"] for e in votes)),
                  "median bytes",median(e["bytes"] for e in votes) if votes else None,
                  "copied draft",sum(e["copy"] for e in votes))
        print("Pairs",watch.pairwise([("short","echo"),("short","linked")])["pairs"])
    print("Extra rounds",dict(Counter(len(b["rounds"]) for b in branches)))
    print("Literal changes",dict(Counter((events[b["base"]]["check"]["passed"],
                                        events[b["last"]]["check"]["passed"]) for b in branches)))
    for n in range(len(recall.TOPICS)+1):
        pairs = []
        for b in branches:
            if n==0:
                pairs.append([events[v["linked"]]["code"] for v in b["votes"].values()])
            elif n<=len(b["rounds"]):
                step = b["rounds"][n-1]
                pairs.append([step["left"],step["right"]])
        print("After",n,dict(Counter("MORE" if "MORE" in pair else "unclear" if "?" in pair
                                     else "DONE" for pair in pairs)))
    checks = [events[s["edit"]]["check"] for b in branches for s in b["rounds"]]
    print(len(checks),"whole revisions",sum(bool(t["changed"]) for t in checks),"with word changes",
          sum(t["changed"] is None for t in checks),"with incomparable spreads")
    print("Exact repeats by extra round",dict(Counter((step["n"],events[step["edit"]]["check"]["identical"])
          for b in branches for step in b["rounds"])))
    matches = [t["phrases"] for t in checks]
    print("Matching roles per edit",dict(Counter(sum(map(bool,(p["object"] or p["answer"],p["guard"],p["mediate"])))
                                                for p in matches)))
    print("Edits matching each turn",{k:sum(p[k]>0 for p in matches) for k in recall_review.ARGUMENTS})
    print("Distinct manuscripts",dict(Counter(len(set(r["identities"])) for r in rows)))
    print("Ballot choices and rulings",dict(Counter((r["chosen"],r["ruling"]) for r in rows)))
    print("Fallbacks",sum(events[r["ballot"]]["code"]=="?" for r in rows))
    print("Retries",sum(e["attempts"]-1 for e in events.values() if e["id"].startswith(("hold","open","recall"))
                        and "task" in e and "position" not in e))


def compare_replies(data):
    """Count vote movements and recorded work behind a changed choice."""
    events = data["events"]
    workers,mediators,crews = Counter(),Counter(),Counter()
    revisions = 0

    def answer(k,view):
        return events[events[k]["replays"][view]]["code"]

    for c in data["cases"]:
        if "recall" not in c:
            continue
        for b in c["recall"]["branches"].values():
            mediators[answer(b["lookup"],"front"),answer(b["lookup"],"end")] += 1
            votes = [v["linked"] for v in b["votes"].values()]
            for k in votes:
                workers[answer(k,"front"),answer(k,"end")] += 1
            states = []
            for view in ("original","end"):
                pair = [answer(k,view) for k in votes]
                states.append("MORE" if "MORE" in pair else "unclear" if "?" in pair else "DONE")
            crews[tuple(states)] += 1
            if states==["unclear","DONE"]:
                revisions += len(b["rounds"])
    print("Mediator Front to End",dict(mediators))
    print("Worker Front to End",dict(workers))
    print("Crew original to End",dict(crews))
    print("Historical edits on unclear branches with two later DONE votes",revisions)


def discussion(h,drafts=None):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require({k:v for k,v in q.items() if k!="where"}==QUESTION,"expected a vote comparison")
        for k,v in q.get("where",{}).items():
            require((k in ("retrieved","clear","copy","included") and type(v) is bool)
                    or (k=="branch" and v in ("hold","open")) or (k=="speaker" and v in recall.SPEAKERS)
                    or (k=="request" and v in ("READERS","FIRST","PASS","?"))
                    or (k=="room" and type(v) is int and 1<=v<=10),"unknown vote filter")
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    parser.add_argument("--quick",type=int,metavar="STORY",help="only read the pinned decision table")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--vote",choices=recall.VIEWS,default="linked")
    parser.add_argument("--rule",choices=recall_policy.RULES,default="clear")
    parser.add_argument("--cap",type=int,choices=recall_policy.CAP,default=3)
    args = parser.parse_args()
    if args.quick is not None:
        if len(sys.argv)>3 or not 1<=args.quick<=1000:
            parser.error("use --quick STORY alone with a number from 1 to 1000")
        quick(args.quick)
        return
    if args.story is not None and not 1<=args.story<=1000:
        parser.error("story must be between 1 and 1000")
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story:
        explain(h,data,args.story)
    else:
        outcomes(h,data)
    policies = recall_policy.compare(data,args.vote,args.rule,args.cap)
    print("Replay",policies["selected"])
    if args.story:
        for row in policies["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    if not args.story:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    reminders(h,data)
    placement_review.report(h,data,args.story)
    if not args.story:
        compare_replies(data)
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as f:
            h.write(f)
        for name,obj in (("discussion",reviews),("policies",policies)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        recall_review.write_page(args.out/"recall.html",dict(data,discussion=reviews,startStory=args.story))


if __name__=="__main__":
    main()
