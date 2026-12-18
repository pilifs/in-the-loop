"""Inspect writing disputes, compare interpretations and replay worker decisions offline."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import board
import board_policy
import board_review
from itl_inference import decode, encode, pin, require

SOURCE = "daf6d427abf5a4e212e5e4b26934bdb90cf8eeaf5a53148ecba1153c4f8d5533"
PINS = ['53bb53fac096ca96f096c94bdefa1c8092de456f670d912e6f18b4e7640d8cf2', '87c4cf8da9538f5d127a4e3c29357fd54329d7262356fd3fd70fae8e9c35442c']
QUESTION = dict(kind="retention",by=["story","round"],arm="arm",arms=list(board.EDITS),measure="kept")


def load():
    raw = (HERE/"board.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed board table")
    return board_review.decode_rows(raw, *((HERE.parent/f"{d}-study"/f"{f}.csv").read_bytes()
                                    for d,f in (("clinic","clinic"),("council","council"),("room","posts"))))


def explain(h,data,story):
    require(1<=story<=len(data["cases"]), "no such story")
    i = story-1
    c,e = data["cases"][i],data["events"]
    print(c["id"],c["theme"],c["model"],"required word",c["word"])
    print("Election",c["group"]+1,"starting manuscript",c["base"],
          "elected" if c["selected"] else "sampled rival" if c["active"] else "outside the sample")
    for row in c["rounds"]:
        n = row["n"]
        print("Round",n,"on",row["base"],"change",row["target"],"defend",row["protect"],
              "memo protects",row["memo"])
        for arm in board.EDITS:
            k = f"{arm}{n}-{i}"
            x = e[k]
            v = x["check"]
            print(f"  {k:13}", "kept",v["kept"],"target changed",v["addressed"],"pass",v["passed"],
                  "changed spreads",v["changed"],"attempts",x["attempts"])
            if not v["passed"]:
                print("    Spreads",v["beats"],"matches at start, inside and end",
                      v["open"],v["middle"],v["close"],"forbidden",v["stale"])
            print("   ",x["bytes"],"bytes initially, with",*x["parents"],h[k]["source"])
        print("Reader advanced",row["pick"],"critic",row["left"],"defender",row["right"])
    if c["active"]:
        print("Last version",c["last"],"reached chair",c["finalist"])
        if c["finalist"]:
            print("Question for",e[f"probe-{i}"]["code"],"chair advice",e[f"assessboard-{i}"]["code"])


def outcome(h,data):
    e = data["events"]
    print("Brief and Echo start with the same memo and manuscript. File adds both arguments.")
    print("The critic asks to change a spread. The defender asks to keep one.")
    print("Number of rounds across all stories",dict(sorted(Counter(len(c["rounds"]) for c in data["cases"]).items())))
    result = h.watch_patterns(**QUESTION).directions()
    for cell in result["directions"]:
        print("Kept in Brief, Echo and File",*cell["values"],cell["cases"])
    rounds = [(r,[e[f"{s}{r['n']}-{i}"] for s in board.EDITS])
              for i,c in enumerate(data["cases"]) for r in c["rounds"]]
    known = [(r,arms) for r,arms in rounds if all(a["check"][m] is not None for a in arms
                                                 for m in ("kept","addressed"))]
    print(len(rounds),"disputes,",len(known),"comparable on both demands across all three edits.")
    print("Group · cases · counts in Brief / Echo / File order")
    print("                          kept       target changed    both        no spread changed     pass")
    def show(label,rows):
        def tally(f):
            return "/".join(str(sum(f(arms[j]["check"]) for _,arms in rows)) for j in range(3))
        print(f"{label:16} {len(rows):4}",
              *(f"{tally(f):>14}" for f in (lambda x:x["kept"], lambda x:x["addressed"],
                      lambda x:x["kept"] and x["addressed"], lambda x:not x["changed"], lambda x:x["passed"])))
    for key,subset in (("all",known),("first",[(r,a) for r,a in known if r["n"]==1]),
                       ("no edit retry",[(r,a) for r,a in known if all(x["attempts"]==1 for x in a)])):
        show(key,subset)
        for same in (True,False):
            show("  conflict" if same else "  distinct",[(r,a) for r,a in subset
                                                         if (r["target"]==r["protect"])==same])
    distinct = [(r,arms) for r,arms in known if r["target"]!=r["protect"]]
    def both(a):
        return a["check"]["addressed"] and a["check"]["kept"]
    for n in range(1,6):
        group = [a for r,a in distinct if r["n"]==n]
        print("Different spreads, round",n,len(group),"met both",
              *[sum(both(a[j]) for a in group) for j in range(3)])
    print("Met both on just one side of the ballot, and which advanced",dict(Counter(
        ("brief" if both(a[0]) else "file",r["pick"]) for r,a in distinct if both(a[0])!=both(a[2]))))
    print("Edit triples with a retry",sum(any(x["attempts"]>1 for x in a) for _,a in rounds))
    print("Still requesting MORE at the limit",sum(r["n"]==5 and "MORE" in (r["left"],r["right"])
                                                 for r,_ in rounds))
    print("Total initial bytes",*[sum(a[j]["bytes"] for _,a in rounds) for j in range(3)])
    print("Votes by Brief/File identity",dict(Counter((r["identities"][0]==r["identities"][2],r["pick"])
                                                        for r,_ in rounds)))
    print("Chair and literal check",dict(Counter((e[f"assessboard-{i}"]["code"],e[c["last"]]["check"]["passed"])
                                         for i,c in enumerate(data["cases"]) if c["finalist"])))
    for j in (0,1):
        x = e[f"advice-{j}"]
        winner = e[x["parents"][int(x["code"])-1]] if x["code"]!="?" else None
        print(x["model"], (winner["story"],winner["id"],winner["check"]["passed"]) if winner else "unclear")


def discussion(h,drafts=None):
    paths = drafts or [HERE/"investigator.json",HERE/"independent.json"]
    returns = []
    for path in paths:
        draft = decode(path.read_bytes())
        require(draft["revision"]==h.revision,"draft inventory differs")
        q = draft["question"]
        where = q.get("where",{})
        require(isinstance(where,dict) and {k:v for k,v in q.items() if k!="where"}==QUESTION,
                "expected a board comparison")
        for k,v in where.items():
            require((k in ("selected","relayed","conflict") and type(v) is bool)
                    or (k in ("room","round") and type(v) is int and 1<=v<=(10 if k=="room" else 5))
                    or (k=="model" and v in ("Haiku","Luna")), "unknown board filter")
        returns.append(h.review(**draft))
    return h.discuss(*returns,expected=[pin(r) for r in returns] if drafts else PINS)


def annotated(data,reviews):
    accounts = []
    for r in reviews["reviews"]:
        answer = r["answer"]
        counts = {k:len(answer[k]) for k in ("same","changed","unresolved")}
        fields = ("reviewer","sha256","cites","interpretation","challenge","experiment")
        accounts.append(dict(counts=counts,where=answer["question"]["where"],**{k:r[k] for k in fields}))
    return board_review.page(dict(data,accounts=accounts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="new directory for the offline page and checked answers")
    parser.add_argument("--story",type=int,help="story number, 1 to 1000")
    parser.add_argument("--prefer",choices=board_policy.PREFER,default="reader")
    parser.add_argument("--extend",choices=board_policy.EXTEND,default="either")
    parser.add_argument("--cap",type=int,choices=range(2,6),default=5)
    parser.add_argument("--drafts",type=Path,nargs=2,metavar=("LEFT","RIGHT"))
    args = parser.parse_args()
    h,data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is None:
        outcome(h,data)
    else:
        explain(h,data,args.story)
    result = board_policy.compare(data,args.prefer,args.extend,args.cap)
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
        for name,raw in (("board.html",annotated(data,reviews)), ("discussion.json",encode(reviews)),
                         ("policies.json",encode(result))):
            (args.out/name).write_bytes(raw)


if __name__=="__main__":
    main()
