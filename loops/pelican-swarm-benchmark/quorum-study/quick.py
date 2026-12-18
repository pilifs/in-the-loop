"""Why did this vote change? Run with just quorum.csv and selection.json beside this file."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "aa1c537b845079a15c0de1342fb054179611f1d2b4a9bb9267ccfa5707455dff"
INDEX = "bb354b5c3542b78f9b6ebb33acf985190a53d1d3a6ccfb28a6e1586000f9805a"
START = 21
ARMS = ("solo","reply")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("quorum.csv",SOURCE)


def selection(data):
    stories = {}
    for c in data["cases"]:
        if "quorum" not in c:
            continue
        t = c["quorum"]
        stories[c["id"]] = {k:t[k] for k in ("base","proposal","order","final")}
    document = dict(revision=data["quorum"],source=SOURCE,stories=stories)
    return (json.dumps(document,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def code(rows,k):
    return rows[k][1]["code"]


def majority(rows,keys):
    votes = [code(rows,k) for k in keys]
    return next((v for v in ("YES","NO") if votes.count(v)>=2),"?")


def describe(rows,t,i):
    def panel(a,n):
        return [f"a{a}{s}{n}-{i}" for s in ("one","two","three")]

    old,new = t["base"],t["proposal"]
    grades = {old:panel("first",0),new:panel("second",0)}
    paths = {}
    for a in ARMS:
        paths[a] = []
        last = old
        for n in range(3):
            votes = [f"a{a}{s}{n}-{i}" for s in ("left","right","chair")]
            if votes[0] not in rows:
                break
            edit = new if not n else f"a{a}edit{n}-{i}"
            if n:
                grades[edit] = panel(a,n)
            keep = sum(code(rows,k)=="KEEP" for k in votes)>=2
            base,last = last,last if keep else edit
            paths[a].append(dict(votes=votes,base=base,edit=edit,last=last,kept=keep))
    ids = dict(zip(grades,rows[t["final"]][1]["identities"],strict=True))
    return grades,ids,paths


def differences(index,rows):
    for story,t in index["stories"].items():
        i = int(story[-4:])-1
        _,ids,paths = describe(rows,t,i)
        lead,x,y,z = [code(rows,f"{s}-{i}") for s in
                      ("quorumlead","asoloscout0","quorumecho","areplyscout0")]
        last = [[paths[a][n]["last"] for a in ARMS] for n in (0,-1)]
        yield story,dict(lead=lead,solo=x,echo=y,reply=z,unclear="?" in (lead,x,y,z),
                         same=ids[t["base"]]==ids[t["proposal"]],binding=last[0][0]!=last[0][1],
                         text=[ids[a]!=ids[b] for a,b in last])


def overview(index,rows):
    records = list(differences(index,rows))
    print("Does seeing the critic's position change the defender's vote?")
    print("Solo and Echo share an initial request. Reply adds the critic's vote and reason.")
    for title,scope in (("All",records),("Different texts",[(s,r) for s,r in records if not r["same"]]),
                        ("Identical texts",[(s,r) for s,r in records if r["same"]])):
        sample = [r for _,r in scope if not r["unclear"]]
        print(title,"·",len(sample),"clear of",len(scope),"· agreed with the critic",
              *(a.title()+" "+str(sum(r[a]==r["lead"] for r in sample)) for a in ("solo","echo","reply")))
    for label,predicate in (
        ("Solo and Echo disagree on the same request",lambda r:not r["unclear"] and r["solo"]!=r["echo"]),
        ("Only Reply disagrees with the critic",lambda r:not r["unclear"] and r["solo"]==r["echo"]==r["lead"]!=r["reply"]),
        ("Only Reply agrees with the critic",lambda r:not r["unclear"] and r["solo"]==r["echo"]!=r["lead"]==r["reply"]),
        ("Binding choices differ after debate",lambda r:r["binding"]),
        ("Binding choices advance different text",lambda r:r["text"][0]),
        ("Final submissions differ",lambda r:r["text"][1])):
        yes = [k[-4:] for k,r in records if predicate(r)]
        print(f" {len(yes):3}  {label}","· try "+" or ".join(yes[:2]) if yes else "")
    print("Agreement measures a vote. It cannot tell us whether an argument helped.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = START
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    name = f"story-{story:04}"
    print(name,"· Quorum",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for this comparison.")
        return
    i = story-1
    grades,ids,paths = describe(rows,t,i)

    def show(k):
        line,e = rows[k]
        return e["code"]+("*" if e["attempts"]!="1" else "")+f" ({line})"

    def panel(keys):
        return " / ".join(map(show,keys))

    def book(k):
        return f"text {ids[k]} · "+panel(grades[k])

    print("Numbers in parentheses are quorum.csv lines · * retry · equal text numbers mean identical prose")
    print("KEEP",t["base"],book(t["base"]))
    print("TAKE",t["proposal"],book(t["proposal"]))
    print("Critic",show(f"quorumlead-{i}"),"· defender Solo, Echo, Reply",
          panel([f"{s}-{i}" for s in ("asoloscout0","quorumecho","areplyscout0")]))
    for a,rounds in paths.items():
        print(a.title(),"· cross-examination on lines",*(rows[f"a{a}{s}0-{i}"][0] for s in ("challenge","answer")))
        for j,r in enumerate(rounds):
            if j:
                print("  Rewrite",j,book(r["edit"]))
            print("  Critic, defender, mediator",panel(r["votes"]),"→ text",ids[r["last"]])
    k = t["final"]
    choice = code(rows,k)
    print("Blind ballot",t["order"],show(k),"→",t["order"][0 if choice=="?" else int(choice)-1],
          "· supervisor",show(f"quorumruling-{i}"))
    print("Readers judged whether a child could retell the ending. Workers did not receive those votes.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
