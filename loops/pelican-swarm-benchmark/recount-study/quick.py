"""Inspect a challenged handoff using a compact index and the Recount table."""
from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "5fa41a1160b67e294e025aff8ba9f756116681efd270dcea9ec2c6fdfd56063e"
INDEX = "1d1d0252931a61d65f27556c13741d0452b5ec913ec2e1de6aad6b2be74186c0"


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    for c in data["cases"]:
        if "recount" not in c:
            continue
        t = c["recount"]
        panel = [data["events"][k] for k in t["before"]["reads"]]
        cases.append(dict(id=c["id"],room=c["room"],books=t["before"]["books"],shown=t["shown"],
                          votes=[[e["line"],e["code"]] for e in panel],order=t["order"],final=t["final"]))
    doc = dict(revision=data["recount"],source=SOURCE,cases=cases)
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("recount.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def choices(c):
    for (line,code),brief in zip(c["votes"],"11221122",strict=True):
        yield line,code,"?" if code=="?" else "Brief" if code==brief else "File"


def report(c,rows):
    i = int(c["id"][-4:])-1
    names = [name for _,_,name in choices(c)]
    count = None if "?" in names else names.count("Brief")
    def exact(k):
        code = rows[k][1]["code"]
        return None if count is None or code=="?" else int(code)==count
    audits = {a:[f"recountaudit{a}{j}-{i}" for j in (1,2)] for a in ("raw","named")}
    memo = audits[c["shown"]][0]
    again = f"arecountcheck0-{i}"
    return dict(count=count,audits=audits,memo=memo,again=again,issued=exact(memo),checked=exact(again),
                **{a:[exact(k) for k in keys] for a,keys in audits.items()})


def overview(index,rows):
    totals = {a:Counter() for a in ("raw","named")}
    transition = Counter()
    for c in index["cases"]:
        r = report(c,rows)
        for a in totals:
            totals[a].update(r[a])
        transition[r["issued"],r["checked"]] += 1
    print(len(index["cases"]),"crews · each mediator counted the same eight votes twice per display.")
    for a,caption in (("raw","Original ballots"),("named","With manuscript names")):
        m = totals[a]
        print(caption,"·",m[True],"correct ·",m[False],"wrong ·",m[None],"unclear")
    for label,start in (("correct",True),("wrong",False),("unclear",None)):
        if any(k==start for k,_ in transition):
            print("Initially",label,"→ after debate",transition[start,True],"correct ·",
                  transition[start,False],"wrong ·",transition[start,None],"unclear")
    print("Only the first scheduled report in the assigned display entered the debate.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = 699
    if not 1<=story<=1000:
        raise ValueError("supply a story number from 1 to 1000")
    c = next((c for c in index["cases"] if c["id"]==f"story-{story:04}"),None)
    if not c:
        print("Outside the crews that continued from Crossing.")
        return
    r = report(c,rows)
    i = story-1
    print(c["id"],"· room",c["room"],"· how many votes did Brief get?")
    for j,(line,code,name) in enumerate(choices(c)):
        print(" Retell" if j<4 else " Reread","·","File first " if j&2 else "Brief first",
              "· picked",code,"→",name,"· duet.csv line",line)
    print("Brief total",r["count"] if r["count"] is not None else "unknown","· recount.csv lines in parentheses")
    def code(k):
        return rows[k][1]["code"]
    def vote(k):
        return f"{code(k)} ({rows[k][0]})"
    for a,keys in r["audits"].items():
        print(" Original" if a=="raw" else " Named",*map(vote,keys),
              "· first report shared" if r["memo"] in keys else "· held out")
    for j,peer in enumerate(("Critic","Defender"),1):
        print(peer,vote(f"arecountseek{j}0-{i}"),"· count",vote(f"arecountcount{j}0-{i}"))
    print("Mediator after debate",vote(r["again"]))
    shape = rows[c["final"]][1]["identities"]
    if shape[0]==shape[1]:
        print("Identical writing. These votes distinguish positions.")
    def decision(n):
        keys = [f"arecount{s}{n}-{i}" for s in ("left","right","chair")]
        return sum(code(k)=="KEEP" for k in keys)>=2," ".join(map(vote,keys))
    keep,votes = decision(0)
    start = current = shape[0 if keep else 1]
    print("Start from","Brief" if keep else "File","· text",start,"·",votes)
    for n,proposal in enumerate(shape[2:],1):
        keep,votes = decision(n)
        if not keep:
            current = proposal
        print(" Round",n,"· offered text",proposal,"·",votes,"→ text",current)
        print("  Peers",vote(f"arecountcritic{n}-{i}"),vote(f"arecountdefender{n}-{i}"))
    final = c["final"]
    picked = c["order"][1 if code(final)=="2" else 0]
    print("Ballot",c["order"],vote(final),"→",picked,"· text",start if picked=="start" else current,
          "· supervisor",vote(f"recountruling-{i}"))
    print("Text numbers mark identical writing within this story. They are not scores.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
