"""Open any manuscript using just Python, accord.csv and selection.json."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "89805aa6340f546d5ab132bb9b5b5f089adf9a4ff6e0cf79166e80cebddd7ea4"
INDEX = "fa7f2fe213f06de8f557930be0899f034959e6772766026abf79428e26df259f"
START = 88


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("accord.csv",SOURCE)


def selection(data):
    stories = {}
    for c in data["cases"]:
        if "accord" not in c:
            continue
        t = c["accord"]
        first = t["vote"][0]["edit"]
        stories[c["id"]] = dict(base=t["base"],proposal=first,line=data["events"][first]["line"],
                                 objection=t["objection"],opened=t["opened"],final=t["final"],order=t["order"])
    return (json.dumps(dict(revision=data["accord"],source=SOURCE,stories=stories),indent=1,sort_keys=True)+"\n").encode()


def load():
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different source")
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def describe(rows,t,i):
    def code(k):
        return rows[k][1]["code"]

    def panel(a,n):
        return [f"a{a}{s}{n}-{i}" for s in ("one","two","three")]

    base,proposal = t["base"],t["proposal"]
    books = {base:panel("base",0),proposal:panel("shared",1)}
    paths = {}
    for a in ("adopt","vote"):
        current = base
        path = paths[a] = []
        for n in range(1,4):
            branch = "shared" if n==1 else a
            edit = proposal if n==1 else f"a{a}edit{n}-{i}"
            if n>1:
                if edit not in rows:
                    break
                books[edit] = panel(a,n)
            votes = [f"a{branch}{s}{n}-{i}" for s in ("left","right","chair")]
            keep = a=="vote" and sum(code(k)=="KEEP" for k in votes)>=2
            current = current if keep else edit
            path.append(dict(votes=votes,edit=edit,last=current,kept=keep,
                             polls=[f"a{a}{s}{n}-{i}" for s in ("critic","defender")]))
    ids = dict(zip(books,rows[t["final"]][1]["identities"],strict=True))
    return books,ids,paths,{a:panel(a,0) for a in paths}


def majority(rows,keys):
    votes = [rows[k][1]["code"] for k in keys]
    return next((v for v in ("YES","NO") if votes.count(v)>=2),"?")


def compare(rows,i):
    """Walk in dispatch order. Report only within-pair equality released by the checker."""
    found = set()
    for n in (1,2,3):
        stages = ("critic","defender")
        if n>1:
            stages = ("ask","defend","terms","edit","casekeep","casetake","left","right","chair",*stages)
        for s in stages:
            keys = [f"a{a}{s}{n}-{i}" for a in ("adopt","vote")]
            if any(k not in rows for k in keys):
                if any(k in rows for k in keys):
                    print("Round",n,"· only one path continued. No comparison available.")
                return
            (l,x),(r,y) = (rows[k] for k in keys)
            initial,selected,choice,reason = (b=="1" for b in x["paired"])
            if selected and not choice:
                why = "Different choices on identical successful inputs"
            elif selected and not reason:
                why = "Same choice, different retained reasons on identical inputs"
            elif not selected:
                why = "A retry changed one input" if initial else "Initial inputs differed"
            else:
                continue
            if why not in found:
                found.add(why)
                label = "" if x["code"]=="-" else f" · {x['code']} / {y['code']}"
                print(f" {why} · round {n} {s}{label} · lines {l} and {r}")
    if not found:
        print(" No differences in the compared worker inputs, choices and retained reasons.")


def quick(story):
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    index,rows = load()
    name = f"story-{story:04}"
    print(name,"· Accord",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for this comparison.")
        return
    i = story-1
    books,ids,paths,repeats = describe(rows,t,i)
    final = t["final"]
    pick = t["order"][int(rows[final][1]["code"].replace("?","1"))-1]

    def show(k):
        line,e = rows[k]
        return e["code"]+("*" if e["attempts"]!="1" else "")+f" ({line})"

    def panel(votes):
        return " / ".join(map(show,votes))

    print("Should the crew keep its draft? Adopt must accept each proposal. Vote may reject it.")
    print("Original",t["base"],"· objection",t["objection"],"· opened earlier reviews",t["opened"])
    print("Shared proposal",t["proposal"],"· petition.csv line",t["line"])
    print("Numbers in parentheses give accord.csv lines. * indicates a retry.")
    print("A text number identifies identical prose within this story. Three seats judge the same objection.")
    print("First examples in each category, Adopt then Vote")
    compare(rows,i)
    print("Text 1 · original",panel(books[t["base"]]))
    for a,path in paths.items():
        print(a.title())
        for n,r in enumerate(path,1):
            edit,last = r["edit"],r["last"]
            print(" Round",n,"· proposal",ids[edit],"· critic / defender / mediator",panel(r["votes"]))
            print("   Proposal readings",panel(books[edit]))
            print("  ", "Kept" if r["kept"] else "Took proposal", "· advanced text",ids[last],
                  "· original majority",majority(rows,books[last]),"· debate again?",panel(r["polls"]))
        print(" Endpoint reread",panel(repeats[a]))
        for seat,(x,y) in enumerate(zip(books[last],repeats[a]),1):
            votes = {rows[k][1]["code"] for k in (x,y)}
            if votes=={"YES","NO"}:
                print("  Seat",seat,"reversed on text",ids[last],"·",show(x),"→",show(y))
    print("Ballot order",*t["order"],"· pick",show(final),pick,"· supervisor",show(f"accordruling-{i}"))
    print("Readers saw only the objection and anonymous text with the assignment. The crew saw no new grades.")
    print("The same initial reader input can receive different answers. Provider state and delivery are unknown.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=START)
    quick(parser.parse_args().story)
