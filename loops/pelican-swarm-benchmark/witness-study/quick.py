"""Inspect a worker exchange from the portable Witness table in the standard library."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "18bf997a57bfeb8ac0f8d836a77df76a7e0041396438973406fde60fdf53c353"
INDEX = "394281a6c2dff30e8aa9f505957d7f9d737107bed1a1d17494a44111eebe240e"
PEERS = ("critic","defender")
ARMS = ("early","late")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    for c in data["cases"]:
        if "witness" not in c:
            continue
        t = c["witness"]
        panel = [data["events"][k] for k in t["before"]["reads"]]
        memo = data["events"][t["memo"]]
        cases.append(dict(id=c["id"],room=c["room"],books=t["before"]["books"],shown=t["shown"],
                          votes=[[e["line"],e["code"]] for e in panel],order=t["order"],final=t["final"],
                          memo=[t["memo"],memo["line"],memo["code"]]))
    doc = dict(revision=data["witness"],source=SOURCE,cases=cases)
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("witness.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def ballot(c):
    return "".join("?" if code=="?" else "B" if code==brief else "F"
                   for (_,code),brief in zip(c["votes"],"11221122",strict=True))


def reports(c):
    i = int(c["id"][-4:])-1
    for arm in ARMS:
        for role in PEERS:
            for n in (1,2):
                yield arm,role,n,f"witnessaudit{arm}{role}{n}-{i}"


def result(truth,labels):
    if "?" in truth or labels=="?":
        return "unclear"
    if truth==labels:
        return "exact"
    return "substitution" if truth.count("B")==labels.count("B") else "different count"


def overview(index,rows):
    print("Did the same votes support both counts?")
    for arm in ARMS:
        states = Counter(result(ballot(c),rows[k][1]["code"])
                         for c in index["cases"] for a,_,_,k in reports(c) if a==arm)
        print("Checked total",arm,"·",sum(states.values()),"reports ·",
              " · ".join(f"{states[s]} {s}" for s in ("exact","substitution","different count","unclear")))
    print("A substitution preserves the total and changes which ballots support it.")
    print("Only the first copy of each peer in one display reached the author.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = 390
    if not 1<=story<=1000:
        raise ValueError("supply a story number from 1 to 1000")
    c = next((c for c in index["cases"] if c["id"]==f"story-{story:04}"),None)
    if not c:
        print("Outside the crews that continued from Crossing.")
        return
    i = story-1
    truth = ballot(c)
    print(c["id"],"· room",c["room"],"· B for Brief, F for File · first four retell, last four reread")
    print("Duet ballot lines",*(line for line,_ in c["votes"]))
    print("Positions chosen","".join(v for _,v in c["votes"]),"· Brief was in position 11221122")
    print("Reader choices  ",truth,"· Brief votes",truth.count("B") if "?" not in truth else "unclear")
    print("Memo counted",c["memo"][2],"· recount.csv line",c["memo"][1])
    print("Shared display",c["shown"],"· numbers in parentheses refer to witness.csv")
    def code(k):
        return rows[k][1]["code"]
    def vote(k):
        return f"{code(k)} ({rows[k][0]})"
    def show(k,title):
        state = result(truth,code(k))
        changes = [] if state in ("exact","unclear") else [
            j for j,(x,y) in enumerate(zip(truth,code(k),strict=True),1) if x!=y]
        print(f"{title:24}",vote(k),"·",state,"· check ballots" if changes else "",*changes)
    for arm,peer,n,k in reports(c):
        shared = " shared" if arm==c["shown"] and n==1 else ""
        show(k,f"{arm} {peer} {n}{shared}")
    print("Author answered at line",rows[f"awitnessanswer0-{i}"][0],"· checked total supplied from here on")
    for role,s in zip((*PEERS,"mediator"),("challenge","respond","check"),strict=True):
        show(f"awitness{s}0-{i}",role+" after challenge")
    def decision(n):
        keys = [f"awitness{s}{n}-{i}" for s in ("left","right","chair")]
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
        print("  Peers",vote(f"awitnesscritic{n}-{i}"),vote(f"awitnessdefender{n}-{i}"))
    picked = c["order"][1 if code(final)=="2" else 0]
    print("Ballot",c["order"],vote(final),"→",picked,"· text",start if picked=="start" else current,
          "· supervisor",vote(f"witnessruling-{i}"))
    print("Text numbers mark identical writing within this story. They are not scores.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
