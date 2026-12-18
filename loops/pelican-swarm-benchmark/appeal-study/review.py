"""See which judgments changed, what reached the writer and what is still unknown."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import appeal
import appeal_policy
import appeal_review
from itl_inference import decode, encode, pin, require

SOURCE = "fb4b0b3f163c3a20129f4884ba3b44352d15dabdb1db7150594b9aedbdc2ecd5"
PINS = ['ec31cf45fd900860496558594158bf256388d80dc1d819fc6c1cdde8e8649a85', '0cff73f331b9c15d74c967cd247c635350184e9b6e87c4bfe9de60c773109e24']
QUESTION = dict(kind="appeal",by=["story","version"],arm="slot",arms=list(appeal.SLOTS),measure="yes")


def load():
    raw = (HERE/"appeal.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed appeal table")
    prior = [HERE.parent/f"{name}-study"/f"{name}.csv" for name in ("hearing","board","clinic","council")]
    return appeal_review.decode_rows(raw,*(p.read_bytes() for p in [*prior,HERE.parent/"room-study/posts.csv"]))


def explain(h, data, story):
    require(1 <= story <= len(data["cases"]), "no such story")
    i = story-1
    c, events = data["cases"][i], data["events"]
    print(c["id"], c["theme"], c["model"], "required word", c["word"])
    if not c["active"]:
        print("Outside the appeal. Earlier election", c["group"]+1, "version", c["base"])
        return
    print("Blind readings of one fixed question. Lead", c["lead"], "crew received", c["access"])
    for n,key in enumerate([c["base"], c["rounds"][0]["edit"]]):
        check = events[key]["check"]
        print(key, "word rule", check["passed"], "matches at start, inside and end",
              check["open"], check["middle"], check["close"], "forbidden", check["stale"])
        if n:
            r = c["rounds"][0]
            print("Change",r["target"],"protect",r["protect"],"changed spreads",check["changed"])
            print("Same manuscript and same initial reader input" if r["identical"] else "Manuscript changed")
        for slot in appeal.SLOTS:
            k = f"reading/{slot}{n}-{i}"
            row = h[k]
            f = row["facts"]
            print(" ",slot,f.get("grade",row["gaps"].get("yes")),f["status"],
                  "on crew ledger" if f["disclosed"] else "outside crew input",k,row["source"])
    if data["interrupted"]:
        print("The rereading batch never closed. No further worker debate or senior review.")


def outcome(h, data):
    events = data["events"]
    active = [(i,c,c["rounds"][0]) for i,c in enumerate(data["cases"]) if c["active"]]
    print(len(active),"stories in scope and",len(data["cases"])-len(active),"outside")
    for n in (0,1):
        w = h.watch_patterns(**QUESTION,where={"version":n})
        counts = w.pairwise(combinations(appeal.SLOTS,2))
        print("Version",n,counts["cases"],"excluded readings",counts["excluded"])
        for pair in counts["pairs"]:
            print(" ",pair["left"],pair["right"],"agree",pair["same"],"split",pair["changed"],
                  "unknown",pair["unresolved"])
        results = Counter()
        for i,c,r in active:
            for slot in appeal.SLOTS:
                row = h[f"reading/{slot}{n}-{i}"]
                f = row["facts"]
                results[f["reader"],f.get("grade",row["gaps"].get("yes"))] += 1
        print("Readings",dict(results))
    for arm in ("one","four"):
        group = [(i,c,r) for i,c,r in active if c["access"]==arm]
        checks = [events[r["edit"]]["check"] for _,c,r in group]
        print(arm,len(group),"authors",dict(Counter(c["model"] for i,c,r in group)))
        print("  unchanged",sum(r["identical"] for i,c,r in group),
              "median words",median(v["words"] for v in checks),
              "initial debate bytes",sum(events[f"{s}1-{i}"]["bytes"] for i,c,r in group
                                         for s in ("clash","guard","broker","rework")))
        print("  starting passes",sum(events[c["base"]]["check"]["passed"] for _,c,r in group))
        for field in ("passed","addressed","kept"):
            print(" ",field,dict(Counter(v[field] for v in checks)))
    flips = []
    for i,c,r in active:
        for s in appeal.SLOTS:
            a,b = r["before"][s],r["after"][s]
            if r["identical"] and "?" not in (a,b) and a!=b:
                flips.append((c["id"],s,a,b))
    print("Reversals on identical manuscripts",flips)


def discussion(h, drafts=None):
    returns = []
    for path in drafts or [HERE/"investigator.json", HERE/"independent.json"]:
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision, "wrong inventory")
        q = d["question"]
        require({k:v for k,v in q.items() if k!="where"}==QUESTION,"expected an appeal comparison")
        for k,v in q.get("where",{}).items():
            require((k in ("disclosed","passed") and type(v) is bool)
                    or (k=="version" and type(v) is int and v in (0,1))
                    or (k=="room" and type(v) is int and 1<=v<=10)
                    or (k=="attempts" and type(v) is int and 0<=v<=3)
                    or (k=="access" and v in ("one","four"))
                    or (k=="author" and v in ("Haiku","Luna")), "unknown appeal filter")
        returns.append(h.review(**d))
    return h.discuss(*returns,expected=[pin(r) for r in returns] if drafts else PINS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int,help="story number, 1 to 1000")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    for key,options in (("lead",appeal_policy.LEAD),("panel",appeal_policy.PANEL),("expand",appeal_policy.EXPAND)):
        parser.add_argument("--"+key,choices=options,default=options[0])
    args = parser.parse_args()
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    print("Interrupted during first reread. The planned second revision is unavailable.")
    if args.story is not None:
        explain(h,data,args.story)
    else:
        outcome(h,data)
    result = appeal_policy.compare(data,args.lead,args.panel,args.expand)
    print("Replay",result["selected"])
    if args.story is not None:
        for row in result["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    if args.story is None:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as stream:
            h.write(stream)
        for name,obj in (("discussion",reviews),("policies",result)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        appeal_review.write_page(args.out/"appeal.html",dict(data,discussion=reviews))


if __name__=="__main__":
    main()
