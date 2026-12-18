"""Which reserve drafts reached debate? Read one crew or count all crews offline."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = '07aeb06264b582907f5821df4832577f435b09fa571e6c545b02e4d2da2d7f7a'
INDEX = '366db30174b9fc04e06ec59829ec0515f7389b858fb21f20935d28ad6786da5b'
START = 86
ARMS = ("plain","repeat","swap")
PEERS = ("critic","defender")
VOTERS = ("left","right","chair")
OPENING = ("askcritic","askdefender","replycritic","replydefender","bargain",*VOTERS)


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    """Pin the compact projection. Retain the older evidence the small reader needs."""
    def encode(value):
        return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

    cases = []
    events = data["events"]
    for c in data["cases"]:
        t = c["reserve"]
        prior = t["prior"]
        keys = [k for role in t["audits"].values() for pair in role.values() for k in pair]
        drafts = {k:dict(line=events[k]["line"],changed=events[k]["check"]["changed"]) for k in keys}
        votes = [[events[k]["code"],events[k]["line"]] for k in t["control"]["opening"][-3:]]
        cases.append(dict(id=c["id"],room=c["room"],prior=prior,priority=t["priority"],
                          requests=[events[prior[k]].get("line","?") for k in ("ask","defend")],
                          drafts=drafts,votes=votes,shown=t["shown"],order=t["order"],final=t["final"]))
    return encode(dict(revision=data["reserve"],source=SOURCE,cases=cases,
                       compact_sha256=sha256(encode(data)).hexdigest()))+b"\n"


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("reserve.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def timeline(c,rows):
    """Reconstruct invitations, nominations, debate votes and the final blind selection."""
    i = int(c["id"][-4:])-1

    def draft(arm,peer):
        priority = c["priority"]  # The defender began with the opposite priority.
        if (peer=="defender")!=(arm=="swap"):
            priority = "change" if priority=="protect" else "protect"
        return f"rivalsdraft{priority}{peer}{2 if arm=='repeat' else 1}0-{i}"

    def code(k):
        return rows[k][1]["code"]

    original = [draft("plain",p) for p in PEERS]
    branches = {}
    for arm in ARMS:
        def key(step):
            return f"areserve{arm}{step}0-{i}"

        books = original.copy()
        invites = {}
        if arm!="plain":
            for j,peer in enumerate(PEERS):
                offer,request = draft(arm,peer),key("request"+peer)
                decision = key("choose"+peer) if code(request)=="OPEN" else None
                invites[peer] = dict(offer=offer,request=request,decision=decision)
                if decision and code(decision)=="TAKE":
                    books[j] = offer
        opening = books+[key(s) for s in OPENING]
        start = books[0] if sum(code(k)=="KEEP" for k in opening[-3:])>=2 else books[1]
        branches[arm] = dict(books=books,invites=invites,opening=opening,start=start,
                             reads=[key("one"),key("two")])

    start = here = branches[c["shown"]]["start"]
    rounds = []
    for n in range(1,8):
        edit = f"areserveedit{n}-{i}"
        if edit not in rows:
            break
        base = here
        votes = [f"areserve{s}{n}-{i}" for s in VOTERS]
        kept = sum(code(k)=="KEEP" for k in votes)>=2
        here = base if kept else edit
        poll = [f"areserve{s}{n}-{i}" for s in PEERS]
        rounds.append(dict(base=base,edit=edit,last=here,votes=votes,poll=poll,kept=kept))
    pick = c["order"][int(code(c["final"])=="2")]
    old = original[0] if sum(v=="KEEP" for v,_ in c["votes"])>=2 else original[1]
    return dict(original=original,old=old,branches=branches,start=start,rounds=rounds,pick=pick,
                last=here if pick=="end" else start,ruling=code(f"reserveruling-{i}"))


def match(c,k):
    """Compare the two original requests to this draft by spread position."""
    change,keep = c["prior"]["target"],c["prior"]["protect"]
    changed = c["drafts"][k]["changed"]
    if changed is None or "?" in (change,keep):
        return None
    return int(change) in changed and int(keep) not in changed


def bounds(c,branches):
    """Each unaligned draft gets a single value, even when nominated twice."""
    outcomes = {k:match(c,k) for arm in ("repeat","swap") for k in branches[arm]["books"]}
    unknown = [k for k,v in outcomes.items() if v is None]
    differences = []
    for bits in product((False,True),repeat=len(unknown)):
        outcomes.update(zip(unknown,bits))
        repeat,swap = [any(outcomes[k] for k in branches[a]["books"]) for a in ("repeat","swap")]
        differences.append(swap-repeat)
    return min(differences),max(differences)


def summary():
    index,rows = load()
    histories = [timeline(c,rows) for c in index["cases"]]
    crews = [(c,t["branches"]) for c,t in zip(index["cases"],histories)]
    switches = sum(t["old"]!=t["branches"]["plain"]["start"] for t in histories)
    print(len(crews),"crews ·",switches,"changed winning slots with the original pair in Plain")
    print("Repeat offers a second attempt at the same priority. Swap offers the other priority.")
    for arm in ("repeat","swap"):
        invites = [q for _,b in crews for q in b[arm]["invites"].values()]
        requests = [rows[q["request"]][1]["code"] for q in invites]
        decisions = [rows[q["decision"]][1]["code"] for q in invites if q["decision"]]
        winners = sum(q["offer"]==b[arm]["start"] for _,b in crews for q in b[arm]["invites"].values())
        print(arm,"·",len(invites),"offered ·",requests.count("OPEN"),"opened ·",
              decisions.count("TAKE"),"nominated ·",winners,"won ·",
              requests.count("?")+decisions.count("?"),"unclear replies")

    selected = [(c,b) for c,b in crews if "?" not in (c["prior"]["target"],c["prior"]["protect"])
                and c["prior"]["target"]!=c["prior"]["protect"]]
    print(len(selected),"crews named two different spreads ·",len(crews)-len(selected),"outside this comparison")
    print("A match changes words on one spread and preserves the other, ignoring case and punctuation.")
    print("How often did the debated pair include a draft meeting both requests?")
    for arm in ARMS:
        pairs = [[match(c,k) for k in b[arm]["books"]] for c,b in selected]
        print(arm,"·",sum(True in p for p in pairs),"yes ·",sum(p==[False,False] for p in pairs),
              "no ·",sum(True not in p and None in p for p in pairs),"unknown")
    ranges = [bounds(c,b) for c,b in selected]
    print("Swap minus repeat ·",sum(lo for lo,_ in ranges),"to",sum(hi for _,hi in ranges),"crews")
    for change in (1,-1):
        ids = [c["id"][-4:] for (c,_),r in zip(selected,ranges) if r==(change,change)]
        label = "Swap matched and repeat missed" if change==1 else "Repeat matched and swap missed"
        print(label,"·",", ".join(ids) or "none confirmed")


def why(c,rows,left="plain",right="swap"):
    """Compare measured projections at the same step. Preserve simultaneous speakers."""
    t = timeline(c,rows)
    x,y = [t["branches"][a] for a in (left,right)]
    first,second = ARMS.index(left),ARMS.index(right)
    print(c["id"],left,"vs",right,"· same original assignment within this run")
    for j,peer in enumerate(PEERS):
        a,b = [branch["books"][j] for branch in (x,y)]
        print(peer,"·","same nomination" if a==b else "different nomination",
              "· rivals.csv lines",c["drafts"][a]["line"],c["drafts"][b]["line"])
    print("Step · initial request / successful request / answer / shared reason · reserve.csv lines")
    labels = rows[c["final"]][1]["comparisons"].split("+")
    for step,mask,u,v in zip(OPENING,labels[:8],x["opening"][2:],y["opening"][2:],strict=True):
        delta = ["same" if mask[i+first]==mask[i+second] else "changed" for i in (0,3,6,9)]
        print(step,"·"," / ".join(delta),"·",rows[u][0],rows[v][0])
    print("Both challenges run together. Both replies use the challenges. Both votes precede the mediator.")
    print("Reasons compare up to 700 characters. Equal client inputs leave provider state unknown.")
    for a,b in ((left,x),(right,y)):
        votes = [rows[k][1]["code"] for k in b["opening"][-3:]]
        print(a,*votes,"→",PEERS[b["books"].index(b["start"])],"· rivals.csv line",c["drafts"][b["start"]]["line"])
    print("This comparison establishes where the records first differ. A reason for the change remains open.")


def quick(number=START,compare=None):
    index,rows = load()
    name = f"story-{number:04}"
    c = next((c for c in index["cases"] if c["id"]==name),None)
    if c is None:
        raise SystemExit(f"Outside the returning crews. Try {START}.")
    if compare:
        return why(c,rows,*compare)
    t = timeline(c,rows)

    def turn(k):
        line,row = rows[k]
        return f"{row['code']} ({line})"

    def book(k):
        if k not in c["drafts"]:
            return f"rewrite ({rows[k][0]})"
        label = {True:"both",False:"miss",None:"?"}[match(c,k)]
        return f"R{c['drafts'][k]['line']} {label}"

    print(name,"· room",c["room"],"· change spread",c["prior"]["target"],"and protect",
          c["prior"]["protect"],"· pact.csv lines",*c["requests"])
    print("R = rivals.csv line · parentheses give reserve.csv lines · ? means unavailable or unclear")
    print("both = met both requests by word position · miss = missed at least one")
    print("Plain uses original drafts. Repeat offers another try. Swap offers the other priority.")
    for peer,k in zip(PEERS,t["original"]):
        print(peer,"· priority","protect" if "protect" in k else "change","·",book(k))
    print("After OPEN, TAKE replaces the original. Otherwise the original stays.")
    print("Opening votes · critic, defender, mediator · two KEEP votes select the critic, else defender")
    print("The assignment credit limit changed between sessions. All three new debates share one limit.")
    print("Earlier Rivals debate ·",*(f"{v} R{n}" for v,n in c["votes"]),"→",book(t["old"]))
    for arm,b in t["branches"].items():
        print(arm.upper(),"· debated pair · critic",book(b["books"][0]),"· defender",book(b["books"][1]))
        for peer,q in b["invites"].items():
            print(" ",peer,"offered",book(q["offer"]),"·",turn(q["request"]),"·",
                  turn(q["decision"]) if q["decision"] else "no decision requested")
        print("  Votes",*map(turn,b["opening"][-3:]),"→",book(b["start"]))
        print("  Could a child retell how the rider earned the ending? One blind reader twice ·",*map(turn,b["reads"]))
    print("Only",c["shown"],"continued · two KEEP votes retain the incumbent, else the rewrite advances")
    print("Polls · critic, defender · one MORE continues after round 4, two after 5 or 6. Round 7 is final.")
    for n,r in enumerate(t["rounds"],1):
        print(n,"·",book(r["edit"]),"·",*map(turn,r["votes"]),"→",book(r["last"]),"·",*map(turn,r["poll"]))
    print("Blind ballot",turn(c["final"]),t["pick"],"· submitted",book(t["last"]),
          "· supervisor",turn(f"reserveruling-{number-1}"))
    if rows[c["final"]][1]["code"]=="?":
        print("Unclear ballot. Used the first slot.")
    print("Word comparisons ignore case and punctuation. They cannot measure story quality.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("story",type=int,nargs="?",help=f"crew number, default {START}")
    group.add_argument("--summary",action="store_true",help="count all crews")
    parser.add_argument("--why",nargs=2,choices=ARMS,help="compare two recorded debates step by step")
    args = parser.parse_args()
    if args.why and (args.summary or args.why[0]==args.why[1]):
        parser.error("compare two different debates on one story")
    if args.summary:
        summary()
    else:
        quick(START if args.story is None else args.story,args.why)
