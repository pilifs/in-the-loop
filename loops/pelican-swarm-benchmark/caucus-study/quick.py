"""Open a dispute offline from just this file, caucus.csv and selection.json."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "f97801302651abb6d5f28264f10600814b53cc0837f5d4b8f52286061b3d246e"
INDEX = "83b183907de5fa052a93a7aeca59a863029905bff94172ae42351c2dbb581ceb"
START = 131
ARMS = ("closed","open")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("caucus.csv",SOURCE)


def selection(data):
    stories,earlier = {},{}
    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        grades = {k:t["grades"][k] for k in (t["base"],t["proposal"])}
        stories[c["id"]] = dict(grades=grades,**{k:t[k] for k in
                              ("base","proposal","old","original","objection","anchor")})
        for k in [*t["original"],t["open"][0]["memo"],
                  *(k for b in grades for k in grades[b]+t["repeat"][b])]:
            e = data["events"][k]
            earlier[k] = [e["line"],e["code"],e["attempts"],"A" if k in grades[t["base"]]+grades[t["proposal"]] else "C"]
    document = dict(revision=data["caucus"],source=SOURCE,stories=stories,earlier=earlier)
    return (json.dumps(document,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different source")
    rows = {r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}
    for k,(line,code,attempts,source) in index["earlier"].items():
        rows[k] = (line,dict(code=code,attempts=str(attempts),prior=source))
    return index,rows


def describe(rows,t,i):
    def panel(a,n):
        return [f"a{a}{s}{n}-{i}" for s in ("one","two","three")]

    old,new = t["base"],t["proposal"]
    grades = {k:t["grades"][k] for k in (old,new)}
    repeat = {old:panel("startagain",0),new:panel("offeragain",0)}
    paths = {}
    for a in ARMS:
        edit = f"a{a}edit1-{i}"
        grades[edit] = panel(a,1)
        repeat[edit] = panel(a+"again",1)
        votes = [f"a{a}{s}0-{i}" for s in ("left","right","chair")]
        keep = sum(rows[k][1]["code"]=="KEEP" for k in votes)>=2
        paths[a] = [dict(votes=votes,edit=new,base=old,last=old if keep else new,kept=keep),
                    dict(edit=edit)]
    ids = dict(zip(grades,rows[t["anchor"]][1]["identities"],strict=True))
    return grades,ids,paths,repeat


def majority(rows,keys):
    votes = [rows[k][1]["code"] for k in keys]
    return next((v for v in ("YES","NO") if votes.count(v)>=2),"?")


def differences(index,rows):
    for name,t in index["stories"].items():
        i = int(name.split("-")[1])-1
        _,ids,paths,_ = describe(rows,t,i)
        original = [rows[k][1]["code"] for k in t["original"]]
        first = [[rows[f"a{a}{s}0-{i}"][1]["code"] for s in ("scout","guard","judge")] for a in ARMS]
        initial = [v.count("KEEP")>=2 for v in first]
        last = [paths[a][0]["last"] for a in ARMS]
        repeated = any(rows[k][1]["attempts"]!="1" for a in ARMS for k in paths[a][0]["votes"])
        yield name,dict(original=original,first=first,initial=initial,
                        different=initial[0]!=initial[1],binding=last[0]!=last[1],
                        text=ids[last[0]]!=ids[last[1]],retried=repeated)


def overview(index,rows):
    records = list(differences(index,rows))
    print("Which votes changed? ·",len(records),"crews · same mediator memo")
    switches = [0]*5
    for _,r in records:
        for old,x,y in list(zip(r["original"],*r["first"]))[:2]:
            switches[4 if "?" in (old,x,y) else (old!=x)+2*(old!=y)] += 1
    print("Critic and defender compared separately against the original votes")
    for label,count in zip(("Neither path switched","Only Closed switched","Only Open switched",
                            "Both switched","Unclear"),switches):
        print(f" {count:3}  {label}")
    print("Which crews disagreed across paths?")
    for label,predicate in (
        ("Initial majority differed",lambda r:r["different"]),
        ("Initial majority differed with identical peer votes",lambda r:r["different"] and
            r["first"][0][:2]==r["first"][1][:2] and "?" not in r["first"][0][:2]),
        ("Still differed after cross-examination",lambda r:r["different"] and r["binding"]),
        ("Agreed at first but diverged after debate",lambda r:not r["different"] and r["binding"]),
        ("A binding vote needed a retry",lambda r:r["retried"]),
        ("Binding vote advanced different writing",lambda r:r["text"])):
        yes = [k[-4:] for k,r in records if predicate(r)]
        print(f" {len(yes):3}  {label}","· try "+" or ".join(yes[:2]) if yes else "")
    print("Add a story number to see the votes and source lines.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = START
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    name = f"story-{story:04}"
    print(name,"· Caucus",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for this comparison.")
        return
    i = story-1
    grades,ids,paths,repeat = describe(rows,t,i)
    def show(k):
        line,e = rows[k]
        if e.get("status")=="unobserved":
            return f"no attempt ({line})"
        if not e.get("status","ok").endswith("ok"):
            return f"{e['status']} ({line})"
        tag = e.get("prior","")
        return e["code"]+("*" if e["attempts"]!="1" else "")+f" ({tag}{line})"

    def panel(keys):
        return " / ".join(map(show,keys))

    def readings(k):
        return f"text {ids[k]} · "+panel(grades[k])+" → "+(panel(repeat[k]) or "no second panel")

    print("The original Marks peers saw a memo. Closed repeated their requests. Open added six reviews.")
    print("A = accord.csv · C = charter.csv · otherwise caucus.csv · * retry · same text number = identical prose")
    print("Incumbent",readings(t["base"]))
    print("Proposal ",readings(t["proposal"]))
    print("Marks memo",show(f"amarksmemo0-{i}"),"· votes",panel(t["original"]),"· chose",t["old"])
    for a,rounds in paths.items():
        initial = [f"a{a}{s}0-{i}" for s in ("scout","guard","judge")]
        print(a.title(),"· first votes · critic / defender / mediator",panel(initial))
        print("  Cross-examination on lines",*(rows[f"a{a}{s}0-{i}"][0] for s in ("challenge","answer")))
        r = rounds[0]
        print("  Binding votes",panel(r["votes"]),"·",
              "kept incumbent" if r["kept"] else "took proposal","· text",ids[r["last"]])
        print("  Proposed rewrite",readings(rounds[1]["edit"]))
        for slot in ("casekeep","casetake"):
            k = f"a{a}{slot}1-{i}"
            if rows[k][1]["status"].split("+")[-1]!="ok":
                print("  Missing argument",k,show(k))
    print("The joint review stopped before a vote on the proposals. Inspect 778 for the timeout.")
    print("Two votes can establish a majority even when a third reading is missing.")
    print("A different decision can happen even on matching inputs. The cause remains open.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
