"""Check two worker paths using only Python, petition.csv and selection.json."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "84a0ae7eebf43a90b2ddd2dad0176aaa4a070ba32737fa1b91abf7f0ec93f245"
INDEX = "22552696deccec1e56dc9d2f721c5a6011548c56cdf6d7fcaa662942790e8239"
START = 680


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("petition.csv",SOURCE)


def selection(data):
    rows = {}
    for c in data["cases"]:
        if "petition" not in c:
            continue
        t = c["petition"]
        e = data["events"]
        rows[c["id"]] = {k:t[k] for k in ("base","objection","requested","final","pick","last")}
        rows[c["id"]]["earlier"] = [[k,e[k]["code"],e[k]["line"],e[k]["attempts"]] for k in t["advice"]]
    return (json.dumps(dict(revision=data["petition"],source=SOURCE,stories=rows),indent=1,sort_keys=True)+"\n").encode()


def explain(rows,t,i):
    """Find an example of conflicting answers on the same text in this story."""
    slots = ("one","two","three")
    first = {}
    groups = {"base":[0]}
    for a in ("sealed","choice"):
        groups[a] = [n for n in range(1,4) if f"j{a}edit{n}-{i}" in rows]
    edits = [(a,n) for a in groups for n in groups[a]]
    ids = dict(zip(edits,rows[t["final"]][1]["identities"],strict=True))
    examples = {}
    for (a,n),text in ids.items():
        for slot in slots:
            line,r = rows[f"j{a}{slot}{n}-{i}"]
            if r["code"]=="?":
                continue
            for key,label in [((text,slot),"Same reader seat"),((text,None),"Same manuscript")]:
                before = first.setdefault(key,(line,r["code"]))
                if before[1]!=r["code"]:
                    examples.setdefault(label,(text,before[0],line))
    second = [ids[a,2] for a in ("sealed","choice")]
    print("Round two compared", "identical manuscripts." if second[0]==second[1] else "different manuscripts.")
    for label,(text,left,right) in examples.items():
        print(label,"· opposite answers on text",text,"· compare lines",left,"and",right)
    print("The first grading prompts matched for the same text. Delivery and model state are unknown.")


def quick(story):
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different source")
    name = f"story-{story:04}"
    print(name,"· Petition",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for this comparison.")
        return
    i = story-1
    rows = {r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)
            if r["id"].endswith(f"-{i}") or r["id"]==t["final"]}

    def show(k):
        line,r = rows[k]
        return r["code"]+("*" if r["attempts"]!="1" else "")+f" ({line})"

    def tests(a,n):
        return " / ".join(show(f"j{a}{s}{n}-{i}") for s in ("one","two","three"))

    print("Starting text",t["base"],"· objection",t["objection"],"· workers still wanted debate",t["requested"])
    for k,code,line,attempts in t["earlier"]:
        print("On file",code+("*" if attempts>1 else ""),"·",k,"· treaty.csv line",line)
    print("Numbers in parentheses refer to petition.csv lines. * indicates a retry.")
    print("Same text number means identical manuscript in this story.")
    print("Three new readings of text 1",tests("base",0))
    for role in ("critic","defender","author"):
        print(role,show(f"petition{role}-{i}"))
    opened = rows[f"petitionauthor-{i}"][1]["code"]=="OPEN"
    print("Only Choice received both earlier readings." if opened else
          "Neither received the earlier readings. Both opening requests matched.")
    explain(rows,t,i)
    shape = iter(rows[t["final"]][1]["identities"][1:])
    for a in ("sealed","choice"):
        print(a.title())
        for n in range(1,4):
            def key(stage):
                return f"j{a}{stage}{n}-{i}"
            if key("edit") not in rows:
                break
            line,edit = rows[key("edit")]
            changes = edit["changes"]
            changed = "unknown" if changes=="-" else [j for j,b in enumerate(changes,1) if b=="1"]
            print(" Round",n,"· change",show(key("ask")),"· protect",show(key("defend")),
                  "· text",next(shape),f"({line})","· changed spreads",changed)
            print("   Hidden readings",tests(a,n),"· critic",show(key("critic")),"· defender",show(key("defender")))
    print("Blind choice",show(t["final"]),t["pick"],t["last"],"· supervisor",show(f"petitionruling-{i}"))
    print("Both paths used the same objection. A YES is a reader's judgment. It can change on a repeat.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=START)
    quick(parser.parse_args().story)
