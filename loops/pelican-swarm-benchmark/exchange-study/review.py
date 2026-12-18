"""Find disagreements on repeated requests. Reopen a story without invoking any models."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import exchange_policy as policy
import exchange_review as view
from exchange_review import QUESTION, GRADES
from itl_inference import decode, encode, pin, require

from quick import table, quick, selection, read, INDEX

PINS = ['6f8dc5bbea57e64df8f9201f12c456fe5269071e2c8e28f5019479eb49e36e66', '0652dede51cbfc077a2642489a9d9e206f72b7fb3d74245fa8fd4ea0672a5a9f']


def load():
    h,data = view.decode_rows(table(),*view.tables())
    require(selection(data)==read("selection.json",INDEX),"different dispatch index")
    return h,data


def explain(h,data,c):
    events = data["events"]
    print(c["id"],c["theme"],"required word",c["word"])
    if "exchange" not in c:
        print("Outside the selected crews.")
        return
    x = c["exchange"]
    print(x["branch"],x["lookup"],x["request"],x["opened"])
    for r in x["rounds"]:
        print("Round",r["n"],"· change",r["target"],"· protect",r["protect"])
        for s,k in r["versions"].items():
            grade = r["grades"][s]
            check = events[k]["check"]
            print(" ",s,k,"· literal pass",check["passed"],"· grade",events[grade]["code"],
                  "· changed spreads",check.get("changed") if s!="base" else "standing text",
                  "·",h["grade/"+grade]["source"])
        print(" Selected",r["pick"],"among",r["order"],"· identities (base, author, defender)",r["identities"])
        for speaker,group in r["votes"].items():
            print(" ",speaker,"· initial order twice then reversed twice")
            for v,k in group.items():
                e = events[k]
                print("  ",k,e["code"],e["status"],"entered ledger" if r["used"][speaker]==v else "withheld",
                      h["vote/"+k]["source"])
    print("Final ballot",x["final"],events[x["final"]]["parents"],"chose",x["last"],"ruling",x["ruling"])


def accounting(events,crews):
    """Within each option order, compare two successful first attempts."""
    pairs = Counter()
    examples = {}
    for x in crews:
        for r in x["rounds"]:
            for votes in r["votes"].values():
                for a,b in (("first","repeat"),("reverse","again")):
                    first,second = (events[votes[v]] for v in (a,b))
                    if max(first["attempts"],second["attempts"])>1:
                        pairs["retried"] += 1
                        continue
                    if "?" in (first["code"],second["code"]):
                        pairs["unclear"] += 1
                        continue
                    left,right = first["metrics"][0],second["metrics"][0]
                    if any(name not in row for name in ("input","cached") for row in (left,right)):
                        pairs["missing counts"] += 1
                        continue
                    total = [row["input"]+row["cached"] for row in (left,right)]
                    key = ("equal total" if total[0]==total[1] else "different total",
                           "equal code" if first["code"]==second["code"] else "different code")
                    pairs[key] += 1
                    examples.setdefault(key,(first["id"],second["id"],total))
    print("Repeated votes · reported input plus cached tokens",dict(pairs))
    for key,record in examples.items():
        print(" ",key,*record)


def counts(h,data):
    events = data["events"]
    crews = [c["exchange"] for c in data["cases"] if "exchange" in c]
    print(len(crews),"of",len(data["cases"]),"manuscripts · archive",dict(Counter(x["request"] for x in crews)))
    for n in range(1,5):
        rows = [r for x in crews for r in x["rounds"] if r["n"]==n]
        print("Round",n,len(rows),"crews · continued",sum(r["again"] for r in rows),
              "· identities",dict(Counter(r["identities"] for r in rows)))
        print(" Ballot winner and separate grade",dict(Counter(
            (r["pick"],events[r["grades"][r["pick"]]]["code"]) for r in rows)))
        print(" Winners graded NO alongside a YES",sum(events[r["grades"][r["pick"]]]["code"]=="NO"
              and any(events[k]["code"]=="YES" for k in r["grades"].values()) for r in rows))
    accounting(events,crews)
    print("Rulings",dict(Counter(x["ruling"] for x in crews)))
    for q in (QUESTION,GRADES):
        for where in ({},{"clean":True}):
            w = h.watch_patterns(**q,where=where)
            print(q["kind"],q["arms"],where,w.summary()["cases"],w.summary()["excluded"],"observations outside")
            for row in w.joint_agreements("prepared")["joint"]:
                print(" Answers",row["pattern"],"successful inputs",row["other"],row["cases"],row["example"])


def discussion(h,drafts):
    raw = []
    for path in drafts or (HERE/"investigator.json",HERE/"independent.json"):
        d = decode(path.read_bytes())
        require(d["revision"]==h.revision,"different draft inventory")
        q = d["question"]
        require({k:v for k,v in q.items() if k!="where"}==QUESTION,"expected a vote comparison")
        for k,v in q.get("where",{}).items():
            require((k in ("clean","used") and type(v) is bool)
                    or (k=="branch" and v in ("hold","open")) or (k=="speaker" and v in view.recall.SPEAKERS)
                    or (k=="round" and type(v) is int and 1<=v<=4)
                    or (k=="room" and type(v) is int and 1<=v<=10),"unknown vote filter")
        raw.append(h.review(**d))
    return h.discuss(*raw,expected=[pin(b) for b in raw] if drafts else PINS)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--quick",type=int,metavar="STORY",help="inspect one story using the pinned top table")
    parser.add_argument("--story",type=int)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    parser.add_argument("--vote",choices=policy.VOTES,default="assigned")
    parser.add_argument("--rule",choices=policy.RULES,default="either")
    parser.add_argument("--cap",type=int,choices=policy.CAP,default=4)
    parser.add_argument("--disclose",action="store_true")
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
        explain(h,data,data["cases"][args.story-1])
    else:
        counts(h,data)
    replay = policy.compare(data,args.vote,args.rule,args.cap,args.disclose)
    print("Replay",replay["selected"])
    if args.story:
        for row in replay["stories"]:
            if row["story"]==data["cases"][args.story-1]["id"]:
                print(row)
    reviews = discussion(h,args.drafts)
    if not args.story:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        with (args.out/"history.jsonl").open("xb") as f:
            h.write(f)
        for name,obj in (("discussion",reviews),("policies",replay)):
            (args.out/(name+".json")).write_bytes(encode(obj))
        view.write_page(args.out/"exchange.html",dict(data,discussion=reviews,startStory=args.story or 472,
                                                       scenarios=policy.scenarios(data)))


if __name__=="__main__":
    main()
