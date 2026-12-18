"""Compare optional access, the unchanged manuscript and two fixed routes offline."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import hearing
import hearing_policy
import hearing_review
from itl_inference import decode, encode, pin, require

SOURCE = "808a0d3ef2afa26ce33d1b2f89f608886a99a7bab9d777735220ce0323de79aa"
PINS = ['14b89373327ff11a99e330e2fd974aa03faac09e4a5ea48f61796234351acd35', '21b7f17782a763c720883f58af4311d14c08438899de9828a7950f7a3bfcd68b']
QUESTION = dict(kind="hearing",by=["story","round"],arm="arm",arms=list(hearing.VERSIONS),measure="resolved")


def load():
    raw = (HERE/"hearing.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed hearing table")
    prior = [HERE.parent/f"{name}-study"/f"{name}.csv" for name in ("board","clinic","council")]
    return hearing_review.decode_rows(raw,*(p.read_bytes() for p in [*prior,HERE.parent/"room-study/posts.csv"]))


def explain(h,data,story):
    require(1<=story<=len(data["cases"]), "no such story")
    i = story-1
    c,e = data["cases"][i],data["events"]
    print(c["id"],c["theme"],c["model"],"required word",c["word"])
    if not c["active"]:
        print("Outside the hearing, earlier election",c["group"]+1,"version",c["base"])
        return
    print("Earlier board rounds",len(c["board"]),"last manuscript",c["base"])
    for r in c["rounds"]:
        end = f"{r['n']}-{i}"
        print("Round",r["n"],"change",r["target"],"protect",r["protect"],"memo recommends",r["memo"])
        print("Request",r["request"],"so Link repeats", "Push" if r["request"]=="OPEN" else "Memo")
        for j,arm in enumerate(hearing.VERSIONS):
            text = r["base"] if not j else arm+end
            v = e[text]["check"]
            print(f"  {arm:4} {text:14}","grade",r["grades"][arm],"pass",v["passed"],
                  "parts",v["beats"],"matches",v["open"],v["middle"],v["close"],"forbidden",v["stale"])
            if j:
                print("   ",v["words"],"words, changes",v["changed"],"initial bytes",e[text]["bytes"],
                      "attempts",e[text]["attempts"],"reader attempts",e["rate"+arm+end]["attempts"])
                if r["identities"][j]=="1":
                    print("    Exactly the original manuscript. Same initial reader input.")
            print("   ",h["post/rate"+arm+end]["source"])
        print("Ballot",r["pick"],"critic",r["left"],"defender",r["right"])
    print("Final version",c["last"],"reached supervisor",c["finalist"])
    if c["finalist"]:
        print("Question for",e[f"grill-{i}"]["code"],"ruling",e[f"ruling-{i}"]["code"])


def outcome(h,data):
    e = data["events"]
    print("Does the reader say the manuscript resolves the objection?")
    print("Base is unchanged. Memo gives a summary, Push adds both arguments.")
    print("Link repeats Push on OPEN and Memo otherwise. Each judgment is a separate call.")
    print("Debate rounds per story",dict(sorted(Counter(len(c["rounds"]) for c in data["cases"]).items())))
    print("YES on rounds with four clear judgments. Repeat is the fixed route matching Link.")
    print("Scope          Rounds  Clear  Base  Memo  Link  Push  Repeat  Link alone vs repeat  Reverse")
    rows = [(f"{r['n']}-{i}",r) for i,c in enumerate(data["cases"]) for r in c["rounds"]]

    def show(label,group):
        clear = [r for _,r in group if "?" not in r["grades"].values()]
        def yes(r,a):
            return r["grades"][a]=="YES"
        fixed = [yes(r,"push" if r["request"]=="OPEN" else "memo") for r in clear]
        wins = sum(yes(r,"link") and not f for r,f in zip(clear,fixed))
        losses = sum(not yes(r,"link") and f for r,f in zip(clear,fixed))
        print(f"{label:15} {len(group):5} {len(clear):6}",
              *(f"{sum(yes(r,a) for r in clear):5}" for a in hearing.VERSIONS),
              f"{sum(fixed):7} {wins:21} {losses:8}")

    print("First requests by author and original check",dict(Counter(
        (c["model"],c["rounds"][0]["request"],e[c["base"]]["check"]["passed"])
        for c in data["cases"] if c["active"])))
    show("All",rows)
    for n in range(1,5):
        group = [(s,r) for s,r in rows if r["n"]==n]
        show(f"Round {n}",group)
        if n==1:
            for v in ("OPEN","SKIP","?"):
                show("  "+v,[(s,r) for s,r in group if r["request"]==v])
    show("No retries",[(s,r) for s,r in rows if all(e[a+s]["attempts"]==1 for a in
          [*hearing.EDITS,*("rate"+x for x in hearing.VERSIONS)])])
    for group in ([(s,r) for s,r in rows if r["n"]==1],rows):
        pairs = Counter()
        for s,r in group:
            for i,j in combinations(range(4),2):
                if r["identities"][i]!=r["identities"][j]:
                    continue
                a,b = [r["grades"][hearing.VERSIONS[k]] for k in (i,j)]
                pairs["unclear" if "?" in (a,b) else "split" if a!=b else "agree"] += 1
        print(len(group),"rounds, pairs with identical text",dict(pairs))
        for arm in hearing.VERSIONS:
            checks = [e[r["base"] if arm=="base" else arm+s]["check"] for s,r in group]
            print(" ",arm,"pass",sum(v["passed"] for v in checks),"grades",
                  dict(Counter(r["grades"][arm] for s,r in group)),
                  "median words",median(v["words"] for v in checks) if arm!="base" else "—")
    print("Total initial client bytes", {a:sum(e[a+s]["bytes"] for s,r in rows)
                                         for a in ("lookup",*hearing.EDITS)})
    print("Chair and literal check",dict(Counter((e[f"ruling-{i}"]["code"],e[c["last"]]["check"]["passed"])
                                         for i,c in enumerate(data["cases"]) if c["finalist"])))
    for j in (0,1):
        x = e[f"recommendhearing-{j}"]
        winner = e[x["parents"][int(x["code"])-1]] if x["code"]!="?" else None
        print(x["model"],(winner["story"],winner["id"],winner["check"]["passed"]) if winner else "unclear")


def discussion(h,drafts=None):
    paths = drafts or [HERE/"investigator.json",HERE/"independent.json"]
    returns = []
    for path in paths:
        draft = decode(path.read_bytes())
        require(draft["revision"]==h.revision,"draft inventory differs")
        q = draft["question"]
        where = q.get("where",{})
        require(isinstance(where,dict) and {k:v for k,v in q.items() if k!="where"}==QUESTION,
                "expected a hearing comparison")
        for k,v in where.items():
            require((k in ("conflict","base_passed") and type(v) is bool)
                    or (k in ("room","round") and type(v) is int and 1<=v<=(10 if k=="room" else 4))
                    or (k=="request" and v in ("OPEN","SKIP","?")) or (k=="model" and v in ("Haiku","Luna")), "unknown hearing filter")
        returns.append(h.review(**draft))
    return h.discuss(*returns,expected=[pin(r) for r in returns] if drafts else PINS)


def annotated(data,reviews):
    accounts = []
    for r in reviews["reviews"]:
        answer = r["answer"]
        counts = {k:len(answer[k]) for k in ("same","changed","unresolved")}
        fields = ("reviewer","sha256","cites","interpretation","challenge","experiment")
        accounts.append(dict(counts=counts,where=answer["question"]["where"],**{k:r[k] for k in fields}))
    return hearing_review.page(dict(data,accounts=accounts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="new directory for the offline page and checked answers")
    parser.add_argument("--story",type=int,help="story number, 1 to 1000")
    parser.add_argument("--access",choices=hearing_policy.ACCESS,default="optional")
    parser.add_argument("--extend",choices=hearing_policy.EXTEND,default="either")
    parser.add_argument("--cap",type=int,choices=range(2,5),default=4)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    args = parser.parse_args()
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is None:
        outcome(h,data)
    else:
        explain(h,data,args.story)
    result = hearing_policy.compare(data,args.access,args.extend,args.cap)
    print("Replay",result["selected"])
    if args.story is not None and data["cases"][args.story-1]["active"]:
        key = data["cases"][args.story-1]["id"]
        print(next(s for s in result["stories"] if s["story"]==key))
    reviews = discussion(h,args.drafts)
    if args.story is None:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as out:
            h.write(out)
        for name,raw in (("hearing.html",annotated(data,reviews)), ("discussion.json",encode(reviews)),
                         ("policies.json",encode(result))):
            (args.out/name).write_bytes(raw)


if __name__=="__main__":
    main()
