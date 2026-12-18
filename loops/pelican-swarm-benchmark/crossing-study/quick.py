"""Did the losing draft come back? Run with just crossing.csv and selection.json beside this file."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "c6f2292136314e236d236c837aa0bfbb02ac0ec95cbce02f71006ae27e5ead3d"
INDEX = "a1698fa6d2db641e6f34075d82e27e6036a5b97c01a69a23f9d83c1f9eded92a"
START = 901
ARMS = ("brief","file")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("crossing.csv",SOURCE)


def selection(data):
    stories = {}
    for c in data["cases"]:
        if "quorum" not in c:
            continue
        t = c.get("crossing")
        votes = {a:[data["events"][c["quorum"][a][-1][s]]["code"] for s in ("critic","defender")]
                 for a in ("solo","reply")}
        item = stories[c["id"]] = dict(polls=votes)
        if t:
            item.update({k:t[k] for k in ("base","rejected","order","final","path")})
    document = dict(revision=data["crossing"],source=SOURCE,stories=stories)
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

    old,lost = t["base"],t["rejected"]
    echo = f"adoubleedit1-{i}"
    grades = {old:panel("home",0),echo:panel("double",1)}
    paths = {}
    for a in ARMS:
        paths[a] = []
        last = old
        for n in range(1,4):
            edit = f"a{a}edit{n}-{i}"
            if edit not in rows:
                break
            votes = [f"a{a}{s}{n}-{i}" for s in ("left","right","chair")]
            grades[edit] = panel(a,n)
            keep = sum(code(rows,k)=="KEEP" for k in votes)>=2
            last = last if keep else edit
            paths[a].append(dict(votes=votes,edit=edit,last=last,kept=keep))

    ballot = rows[t["final"]][1]
    keys = [old,lost,*list(grades)[1:]]
    ids = dict(zip(keys,ballot["identities"],strict=True))
    scenes = dict(zip(keys,ballot["scenes"].split("+"),strict=True))
    counts = dict(zip(keys,map(int,ballot["phrases"].split("+")),strict=True))

    def positions(k):
        sequence = [scenes[h] for h in (old,lost,k)]
        if "-" in sequence:
            return None
        return [j for j,(x,y,z) in enumerate(zip(*sequence,strict=True),1) if x!=y==z]

    return grades,ids,paths,counts,{k:positions(k) for k in keys}


def overview(index,rows):
    records = []
    for story,t in index["stories"].items():
        if "path" not in t:
            continue
        i = int(story[-4:])-1
        grades,ids,paths,counts,positions = describe(rows,t,i)
        records.append((story,positions,counts,[paths["brief"][0]["edit"],f"adoubleedit1-{i}",
                                                paths["file"][0]["edit"]],
                        [paths[a][-1]["last"] for a in ARMS]))
    print("Did the author bring back a spread from the losing version?")
    print(len(records),"crews continued from",len(index["stories"]),"· both peers had asked for another round")
    print("Brief and Echo started with identical inputs. File also saw the old drafts, arguments and votes.")
    for label,slots,n in (("First proposals",("Brief","Echo","File"),3),
                          ("After the debate",("Brief","File"),4)):
        print(label)
        for j,a in enumerate(slots):
            values = [r[1][r[n][j]] for r in records]
            print(" ",a,"· match",sum(map(bool,values)),"· no match",values.count([]),
                  "· cannot compare",values.count(None))
        for want in (False,True):
            sample = [r[0][-4:] for r in records if r[1][r[n][-1]] is not None and bool(r[1][r[n][-1]])==want
                      and all(r[1][k] is not None and bool(r[1][k])!=want for k in r[n][:-1])]
            print(" ","File alone matched" if want else "Only File lacked a match",len(sample),"·",*sample[:4])
    print("Matches use the same words at the same position. They cannot tell us why.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = START
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    name = f"story-{story:04}"
    print(name,"· Crossing",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for Quorum.")
        return
    print("Last Quorum polls",t["polls"])
    if "path" not in t:
        print("Neither path had two requests for more debate at the cap.")
        return
    i = story-1
    grades,ids,paths,counts,positions = describe(rows,t,i)

    def show(k):
        line,e = rows[k]
        return e["code"]+("*" if e["attempts"]!="1" else "")+f" ({line})"

    def book(k):
        p = positions[k]
        label = "unavailable" if p is None else ", ".join(map(str,p)) or "none"
        return f"text {ids[k]} · matching spreads {label} · phrases {counts[k]} · readers {majority(rows,grades[k])}"

    print("Continued",t["path"],"· incumbent",t["base"],"· rejected",t["rejected"])
    print("Numbers in parentheses are crossing.csv lines · * retry · equal text numbers mean identical prose")
    print("Phrases are three-word sequences in the rejected version absent from shared handoff fields.")
    print("Starting version",book(t["base"]))
    for a,k in (("Brief",paths["brief"][0]["edit"]),("Echo",f"adoubleedit1-{i}"),("File",paths["file"][0]["edit"])):
        line,e = rows[k]
        print(a,"·",e["bytes"],f"bytes ({line}) ·",book(k))
    for a,path in paths.items():
        for n,r in enumerate(path,1):
            print(a.title(),n,"· proposed",book(r["edit"]))
            print("  Critic, defender, mediator",*map(show,r["votes"]),"→ text",ids[r["last"]])
    k = t["final"]
    choice = code(rows,k)
    print("Blind ballot",t["order"],show(k),"→",t["order"][0 if choice=="?" else int(choice)-1],
          "· supervisor",show(f"crossingruling-{i}"))
    print("The reader majorities were hidden. They judge whether a child could retell how the ending was earned.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
