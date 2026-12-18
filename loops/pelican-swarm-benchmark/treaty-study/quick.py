"""Check two worker paths using only Python, treaty.csv and selection.json."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "e130ab8d3faabd113d329234a91c9e6578d0c00ce30536bc905d2d6403074818"
INDEX = "9f2743791a321019d77544dcbae1650dbae029c8e28c531bff8c47b5f577d3aa"
START = 697


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("treaty.csv",SOURCE)


def selection(data):
    rows = {}
    for c in data["cases"]:
        if "treaty" not in c:
            continue
        t = c["treaty"]
        e = data["events"][t["advice"]]
        rows[c["id"]] = {k:t[k] for k in ("base","objection","advice","requested","final","pick","last")}
        rows[c["id"]].update(grade=e["code"],line=e["line"],attempts=e["attempts"])
    return (json.dumps(dict(revision=data["treaty"],source=SOURCE,stories=rows),indent=1,sort_keys=True)+"\n").encode()


def quick(story):
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different source")
    name = f"story-{story:04}"
    print(name,"· Treaty",index["revision"])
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
        return " / ".join(show(f"t{a}{s}{n}-{i}") for s in ("grade","echo"))

    print("An outside reader tested",t["base"],"against",t["objection"])
    print("Earlier verdict",t["grade"]+("*" if t["attempts"]>1 else ""),"·",t["advice"],"· exchange.csv line",t["line"])
    print("New readings of the same text",tests("base",0))
    print("Numbers in parentheses refer to treaty.csv lines. * indicates a retry.")
    print("Equal text numbers mean identical manuscripts in this story.")
    shape = iter(rows[t["final"]][1]["identities"])
    print("Starting text",next(shape),"· earlier worker request for more debate",t["requested"])
    for a in ("plain","shared"):
        print("With the earlier verdict and reason" if a=="shared" else "Without the earlier verdict and reason")
        for n in range(1,4):
            def key(stage):
                return f"t{a}{stage}{n}-{i}"
            if key("edit") not in rows:
                break
            line,edit = rows[key("edit")]
            changes = edit["changes"]
            changed = "unknown" if changes=="-" else [j for j,b in enumerate(changes,1) if b=="1"]
            print(" Round",n,"· change",show(key("ask")),"· protect",show(key("defend")),
                  "· text",next(shape),f"({line})","· changed spreads",changed)
            print("   Hidden readings",tests(a,n),"· critic",show(key("critic")),"· defender",show(key("defender")))
    print("Blind choice",show(t["final"]),t["pick"],t["last"],"· supervisor",show(f"treatyruling-{i}"))
    print("Both paths used the same objection. A YES is a reader's judgment. It can change on a repeat.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=START)
    quick(parser.parse_args().story)
