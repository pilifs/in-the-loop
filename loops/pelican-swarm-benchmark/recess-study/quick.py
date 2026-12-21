"""When both workers said DONE, what happened when their decision was reopened?"""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = '9522c069e7e37e6488a35928f84bc9da9f7a0d0113cf5d41344984dd5029bea1'
INDEX = 'a57f244343bfdb2023b9a37252261732b33814d71a35137b78ba4a42cb211399'
START = 503
ARMS = ("marks","notes")
PEERS = ("critic","defender")
VOTERS = ("left","right","chair")
TIMES = ("early","late")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    """Pin the compact view and retain the earlier evidence needed to read one table."""
    def encode(value):
        return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

    cases = []
    events = data["events"]
    for c in data["cases"]:
        t = c["recess"]
        i = int(c["id"][-4:])-1
        prior = t["prior"]
        votes = [[events[prior[s]]["code"],events[prior[s]]["line"]] for s in (*VOTERS,*PEERS)]
        # JSON object order may be lost. Rebuild the order of the local text labels.
        drafts = [f"rivalsdraft{a}{peer}{n}0-{i}" for a in ("protect","change")
                  for peer in PEERS for n in (1,2)]
        edits = sorted(k for k in t["ids"] if k.startswith("areserveedit"))
        base, = set(t["ids"]).difference(drafts,edits,(r["edit"] for r in t["rounds"]))
        cases.append(dict(id=c["id"],room=c["room"],prior=prior,votes=votes,
                          origin=t["origin"],terminal=t["terminal"],shown=t["shown"],
                          order=t["order"],final=t["final"],books=[base,*drafts,*edits]))
    return encode(dict(revision=data["recess"],source=SOURCE,cases=cases,
                       compact_sha256=sha256(encode(data)).hexdigest()))+b"\n"


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("recess.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def timeline(c,rows):
    """Resolve the two ballot orders, the worker votes and the submission by slot."""
    i = int(c["id"][-4:])-1

    def code(k):
        return rows[k][1]["code"]

    def votes(n,roles):
        return [code(f"arecess{s}{n}-{i}") for s in roles]

    prior = c["prior"]
    books = [prior["base"],prior["edit"]]
    if sum(v=="KEEP" for v,_ in c["votes"][:3])<2:
        books.reverse()
    if books[0]!=prior["last"] or [v for v,_ in c["votes"][3:]]!=["DONE","DONE"]:
        raise ValueError("different early agreement")
    reads = {a:[f"recessread{a}{n}-{i}" for n in range(1,5)] for a in TIMES}
    endpoint = {a:[None if code(k)=="?" else code(k)==("2" if j<2 else "1")
                   for j,k in enumerate(keys)] for a,keys in reads.items()}
    audits = {a:{s:[f"recessaudit{a}{s}{n}-{i}" for n in (1,2)] for s in PEERS} for a in ARMS}
    opening = votes(0,VOTERS)
    start = here = books[0 if opening.count("KEEP")>=2 else 1]
    rounds = []
    for n in range(1,8):
        edit = f"arecessedit{n}-{i}"
        if edit not in rows:
            break
        base = here
        jury = votes(n,VOTERS)
        kept = jury.count("KEEP")>=2
        here = base if kept else edit
        rounds.append(dict(base=base,edit=edit,last=here,votes=jury,poll=votes(n,PEERS),kept=kept))
    pick = c["order"][int(code(c["final"])=="2")]
    labels = rows[c["final"]][1]["identities"]
    ids = dict(zip(c["books"]+[r["edit"] for r in rounds],(int(v,36) for v in labels),strict=True))
    return dict(start=start,rounds=rounds,opening=opening,books=books,reads=reads,audits=audits,
                endpoint=endpoint,ids=ids,last=here if pick=="end" else start,pick=pick,
                ruling=code(f"recessruling-{i}"))


def hits(values,minimum):
    yes = values.count(True)
    return yes>=minimum,yes+values.count(None)>=minimum


def summary(minimum=3):
    index,rows = load()
    crews = [(c,timeline(c,rows)) for c in index["cases"]]
    print(len(crews),"crews where both workers asked to stop before round four of Reserve")
    print("Each worker reconsidered the winning book twice with just the choices (Marks)")
    print("and twice with the reasons too (Notes). KEEP retains the winner.")
    for j,label in enumerate(("First replies","Repeats")):
        pairs = [(c["id"][-4:]+" "+peer,*(rows[t["audits"][a][peer][j]][1]["code"] for a in ARMS))
                 for c,t in crews for peer in PEERS]
        keep = [sum(p[i]=="KEEP" for p in pairs) for i in (1,2)]
        gaps = [sum(p[i]=="?" for p in pairs) for i in (1,2)]
        print(label,"·",len(pairs),"workers · Marks",keep[0],"KEEP,",gaps[0],"unclear · Notes",
              keep[1],"KEEP,",gaps[1],"unclear")
        net = keep[1]-keep[0]
        print("  Notes minus Marks ·",net-gaps[0],"to",net+gaps[1],"KEEP votes")
        if j==0:
            for x,y in (("KEEP","TAKE"),("TAKE","KEEP")):
                keys = [key for key,a,b in pairs if (a,b)==(x,y)]
                print(" ",x,"→",y,"·",len(keys),"switches ·",", ".join(keys) or "none")
    print("Anonymous ballots · endpoint chosen at least",minimum,"times in four against the opening book")
    print("Early uses the first joint stop. Late uses the end of Reserve. Identical texts count as slots.")
    selected = [(c,t) for c,t in crews if t["ids"][t["books"][0]]==t["ids"][c["origin"]]
                and t["ids"][c["terminal"]]!=t["ids"][c["origin"]]]
    for label,group in (("All",crews),("Same text early, different late",selected)):
        print(label,"·",len(group),"crews")
        limits = []
        for when in TIMES:
            ballots = [t["endpoint"][when] for _,t in group]
            counts = [hits(v,minimum) for v in ballots]
            low,high = sum(x for x,_ in counts),sum(y for _,y in counts)
            limits.append((low,high))
            print(" ",when,"·",low,"to",high,"crews ·",sum(v.count(None) for v in ballots),"unclear votes")
        (a,b),(x,y) = limits
        print("  Late minus early ·",x-b,"to",y-a,"crews")
    print("The blind ballots stayed outside the new debate.")
    print("Crews that revived the loser",sum(t["start"]==t["books"][1] for _,t in crews),"·",
          sum(len(t["rounds"]) for _,t in crews),"whole-book rewrites before supervisor review")


def quick(number=START,minimum=3):
    index,rows = load()
    name = f"story-{number:04}"
    c = next((c for c in index["cases"] if c["id"]==name),None)
    if c is None:
        raise SystemExit(f"Outside the early agreements. Try {START}.")
    t = timeline(c,rows)

    def book(k):
        return f"text {t['ids'][k]}"

    def turn(k):
        line,r = rows[k]
        return f"{r['code']} ({line})"

    print(name,"· room",c["room"],"· both asked to stop in Reserve round",c["prior"]["n"])
    print("Same text number means identical words and punctuation. ? means unclear.")
    print("Original votes · KEEP incumbent",book(c["prior"]["base"]),"or TAKE rewrite",book(c["prior"]["edit"]))
    print("Critic, defender, mediator, then two stop polls · reserve.csv lines")
    print(*(f"{v} ({line})" for v,line in c["votes"]),"→",book(t["books"][0]),"advanced")
    print("Fresh votes · KEEP winner",book(t["books"][0]),"or TAKE rejected",book(t["books"][1]))
    print("Marks shows just the five choices. Notes adds their reasons. Parentheses now give recess.csv lines.")
    for peer in PEERS:
        for a in ARMS:
            first,second = t["audits"][a][peer]
            print(peer,a,"· first",turn(first),"· repeat",turn(second))
    print("Blind ballot against the Reserve opening",book(c["origin"]),"· two readings in each order")
    print("Early compares the book at DONE. Late compares the book after all Reserve rounds.")
    print("E = endpoint · O = opening · first two show O then E, last two E then O")
    for a,end in zip(TIMES,(t["books"][0],c["terminal"])):
        values = t["endpoint"][a]
        result = {(True,True):"yes",(False,True):"unclear",(False,False):"no"}[hits(values,minimum)]
        print(a,book(end),"·",*({True:"E",False:"O",None:"?"}[v]+f" ({rows[k][0]})"
              for v,k in zip(values,t["reads"][a])),"· at least",minimum,"for E?",result)
    print("Identical books leave only a slot choice. These readings never entered the debate.")
    print("Only the first",c["shown"].title(),"replies entered the debate. The critic, defender and mediator voted")
    print(*(turn(f"arecess{s}0-{number-1}") for s in VOTERS),"→",book(t["start"]),"started the new revisions")
    print("Two KEEP votes retain the current book. One MORE continues round four into five, then two are needed.")
    print("Round seven is final. Each row ends with the critic's and defender's polls.")
    for n,r in enumerate(t["rounds"],1):
        print(n,"· offered",book(r["edit"]),f"({rows[r['edit']][0]})","·",*r["votes"],
              "→",book(r["last"]),"·",*r["poll"])
    print("Final blind ballot",turn(c["final"]),t["pick"],"· submitted",book(t["last"]),
          "· supervisor recommendation",turn(f"recessruling-{number-1}"))
    if rows[c["final"]][1]["code"]=="?":
        print("Unclear ballot. The first slot advanced.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("story",type=int,nargs="?",help=f"crew number, default {START}")
    group.add_argument("--summary",action="store_true",help="compare all returning crews")
    parser.add_argument("--minimum",type=int,choices=range(1,5),default=3,help="votes needed out of four")
    args = parser.parse_args()
    if args.summary:
        summary(args.minimum)
    else:
        quick(START if args.story is None else args.story,args.minimum)
