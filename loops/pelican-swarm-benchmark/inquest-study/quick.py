"""Look up one crew without loading the full history or requiring a model."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "cb149398c839cc2f4f8e274d4b155395ee8f834745e56020f17c2e47d6f03b66"
INDEX = "9a636be10338661ce128f53f7ff5a736ceeca369f3788a2b6639afdd1227313c"
PEERS = ("critic","defender")
ARMS = ("raw","named")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    for c in data["cases"]:
        if "inquest" not in c:
            continue
        t = c["inquest"]
        def cite(k):
            e = data["events"][k]
            return [k,e["line"],e["code"]]
        cases.append(dict(id=c["id"],room=c["room"],books=t["before"]["books"],shown=t["shown"],
                          votes=list(map(cite,t["before"]["reads"])),order=t["order"],final=t["final"],
                          same=[data["events"][k]["same"]["input"] for k in t["before"]["reads"][::2]],
                          memo=cite(t["memo"]),prior=list(map(cite,t["prior"]))))
    doc = dict(revision=data["inquest"],source=SOURCE,cases=cases)
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("inquest.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def ballot(c):
    return "".join("?" if code=="?" else "B" if code==brief else "F"
                   for (_,_,code),brief in zip(c["votes"],"11221122",strict=True))


def requests(c,rows):
    i = int(c["id"][-4:])-1
    return {peer:rows[f"ainquestseek{peer}0-{i}"][1]["code"] for peer in PEERS}


def reports(c):
    i = int(c["id"][-4:])-1
    for arm in ARMS:
        for role in PEERS:
            for n in (1,2):
                yield arm,role,n,f"inquestaudit{arm}{role}{n}-{i}"


def result(truth,position,reply):
    if position=="?":
        return "no ballot"
    label = truth[int(position)-1]
    if label=="?" or reply not in ("BRIEF","FILE"):
        return "unclear"
    return "correct" if label==reply[0] else "wrong"


def overview(index,rows):
    print("Which votes would the peers check?")
    reached = sum(len(set(requests(c,rows).values())-{"?"}) for c in index["cases"])
    print(reached,"of",len(index["cases"])*8,"distinct ballots opened")
    for arm in ARMS:
        counts = Counter(result(ballot(c),requests(c,rows)[peer],rows[k][1]["code"])
                         for c in index["cases"] for a,peer,_,k in reports(c) if a==arm)
        print(arm,*[f"{counts[k]} {k}" for k in ("correct","wrong","unclear","no ballot")],sep=" · ")
    print("Raw includes the original vote, reason and order. Named adds its checked manuscript name.")
    print("Each peer saw only their requested ballot. The crew heard one answer from each.\n")


def contrast(c,number,opened):
    """Inspect a pair of original votes and the limits of a later lookup."""
    j = number-1
    other = j^1
    print("Same successful client input" if c["same"][j//2] else "Different successful client inputs")
    for n in (j,other):
        k,line,slot = c["votes"][n]
        label = {"B":"Brief","F":"File","?":"unclear"}[ballot(c)[n]]
        workers = [role for role,pos in opened.items() if pos==str(n+1)]
        print(f"Vote {n+1} · {label} · slot {slot} · duet.csv line {line} · {k}")
        if workers:
            print(" Opened by",", ".join(workers))
        else:
            print(" Neither worker requested this vote. A new lookup needs a fresh answer.")
    print("The recorded client input cannot settle the reason for a different response.")


def quick(story=None,number=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = 86
    if not 1<=story<=1000:
        raise ValueError("supply a story number from 1 to 1000")
    c = next((c for c in index["cases"] if c["id"]==f"story-{story:04}"),None)
    if not c:
        print("Outside the crews that continued from Witness.")
        return
    i = story-1
    truth = ballot(c)
    opened = requests(c,rows)
    print(c["id"],"· room",c["room"],"· B for Brief, F for File · first four retell, last four reread")
    if number is not None:
        contrast(c,number,opened)
        return
    print("The two workers had the following reports when they chose what to check.")
    print("Ballot  Slot  Reader  Critic  Defender  Opened by           duet.csv")
    for j,(_,line,slot) in enumerate(c["votes"],1):
        a,b = ("?" if r[2]=="?" else r[2][j-1] for r in c["prior"][:2])
        names = ", ".join(p for p,v in opened.items() if str(j)==v) or "—"
        print(f"{j:>4}   {slot:>4}   {truth[j-1]:>4}    {a:>4}    {b:>6}     {names:19} {line}")
    print("Shared reports and author answer on witness.csv lines",*[r[1] for r in c["prior"]])
    print("Parentheses below refer to inquest.csv lines. UNKNOWN is an abstention.")
    def code(k):
        return rows[k][1]["code"]
    def vote(k):
        return f"{code(k)} ({rows[k][0]})"
    for role,number in opened.items():
        print(role,"requested",vote(f"ainquestseek{role}0-{i}"))
        for arm,peer,n,k in reports(c):
            if role==peer:
                shared = "→ shared" if n==1 and arm==c["shown"] else ""
                print(" ",arm,n,vote(k),result(truth,number,code(k)),shared)
    print("Peer challenges, replies and author bargain",*[rows[f"ainquest{s}0-{i}"][0] for s in
              ("askcritic","askdefender","replycritic","replydefender","bargain")])
    def decision(n):
        keys = [f"ainquest{s}{n}-{i}" for s in ("left","right","chair")]
        return sum(code(k)=="KEEP" for k in keys)>=2," ".join(map(vote,keys))
    final = c["final"]
    shape = rows[final][1]["identities"]
    keep,votes = decision(0)
    start = current = shape[0 if keep else 1]
    print("Start from","Brief" if keep else "File","· text",start,"·",votes)
    for n,proposal in enumerate(shape[2:],1):
        keep,votes = decision(n)
        if not keep:
            current = proposal
        print(" Round",n,"· offered text",proposal,"·",votes,"→ text",current)
        print("  Peers",vote(f"ainquestcritic{n}-{i}"),vote(f"ainquestdefender{n}-{i}"))
    picked = c["order"][1 if code(final)=="2" else 0]
    print("Ballot",c["order"],vote(final),"→",picked,"· text",start if picked=="start" else current,
          "· supervisor",vote(f"inquestruling-{i}"))
    print("Text numbers mark identical writing within this story.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    parser.add_argument("--vote",type=int,choices=range(1,9),help="inspect a vote beside its repeat")
    args = parser.parse_args()
    quick(args.story,args.vote)
