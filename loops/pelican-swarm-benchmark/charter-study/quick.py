"""Open a dispute offline from just this file, charter.csv and selection.json."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "04a01fa451bdd29fbecb8623beb9cbcec50a5b6b936c0638f4a03c2ee12cb512"
INDEX = "9ec7fffa1009177b18b5916e455cc8e31d1da78455c887d5178ccae8887a96ea"
START = 86
ARMS = ("marks","notes")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def table():
    return read("charter.csv",SOURCE)


def selection(data):
    stories,earlier = {},{}
    for c in data["cases"]:
        if "charter" not in c:
            continue
        t = c["charter"]
        grades = {k:t["grades"][k] for k in (t["base"],t["proposal"])}
        stories[c["id"]] = dict(grades=grades,**{k:t[k] for k in
                              ("base","proposal","old","original","objection","final","order")})
        for k in t["original"]+grades[t["base"]]+grades[t["proposal"]]:
            e = data["events"][k]
            earlier[k] = [e["line"],e["code"],e["attempts"]]
    document = dict(revision=data["charter"],source=SOURCE,stories=stories,earlier=earlier)
    return (json.dumps(document,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different source")
    rows = {r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}
    for k,(line,code,attempts) in index["earlier"].items():
        rows[k] = (line,dict(code=code,attempts=str(attempts),prior=True))
    return index,rows


def describe(rows,t,i):
    def panel(a,n):
        return [f"a{a}{s}{n}-{i}" for s in ("one","two","three")]

    old,new = t["base"],t["proposal"]
    grades = {k:t["grades"][k] for k in (old,new)}
    repeat = {old:panel("startagain",0),new:panel("offeragain",0)}
    paths = {}
    for a in ARMS:
        current = old
        path = paths[a] = []
        for n in range(3):
            edit = f"a{a}edit{n}-{i}" if n else new
            if n:
                if edit not in rows:
                    break
                grades[edit] = panel(a,n)
                repeat[edit] = panel(a+"again",n)
            votes = [f"a{a}{s}{n}-{i}" for s in ("left","right","chair")]
            keep = sum(rows[k][1]["code"]=="KEEP" for k in votes)>=2
            base = current
            current = base if keep else edit
            path.append(dict(votes=votes,edit=edit,base=base,last=current,kept=keep,
                             polls=[f"a{a}{s}{n}-{i}" for s in ("critic","defender")] if n else []))
    ids = dict(zip(grades,rows[t["final"]][1]["identities"],strict=True))
    return grades,ids,paths,repeat


def majority(rows,keys):
    votes = [rows[k][1]["code"] for k in keys]
    return next((v for v in ("YES","NO") if votes.count(v)>=2),"?")


def differences(index,rows):
    """Separate different advice, opposite choices, actual changes of text and drift."""
    for name,t in index["stories"].items():
        i = int(name.split("-")[1])-1
        books,ids,paths,repeat = describe(rows,t,i)
        advice = [rows[f"a{a}memo0-{i}"][1]["code"] for a in ARMS]
        x,y = (paths[a][0]["last"] for a in ARMS)
        verdicts = [majority(rows,panel) for k in (t["base"],t["proposal"])
                    for panel in (books[k],repeat[k])]
        yield name,dict(advice=None if "?" in advice else advice[0]!=advice[1],
                        submission=x!=y,text=ids[x]!=ids[y],
                        changed=None if "?" in verdicts else verdicts[::2]!=verdicts[1::2])


def overview(index,rows):
    records = list(differences(index,rows))
    print("Which stories need a closer look? ·",len(records),"crews · newly reopened vote")
    for field,label in (("advice","Mediators recommended different drafts"),
                        ("submission","Crews chose different submissions"),
                        ("text","Crews chose different words"),
                        ("changed","A majority changed on rereading at least one opening submission")):
        yes = [k[-4:] for k,r in records if r[field]]
        missing = sum(r[field] is None for _,r in records)
        print(f" {len(yes):3}  {label}",f"· unresolved {missing}" if missing else "",
              "· try "+" or ".join(yes[:2]) if yes else "")
    print("Both the advice and the decision differed in",
          sum(bool(r["advice"]) and r["submission"] for _,r in records),"stories.")
    print("Try a story number to see the votes and the sources.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = START
    if not 1<=story<=1000:
        raise ValueError("supply a story from 1 to 1000")
    name = f"story-{story:04}"
    print(name,"· Charter",index["revision"])
    t = index["stories"].get(name)
    if not t:
        print("Outside the 100 crews selected for this comparison.")
        return
    i = story-1
    grades,ids,paths,repeat = describe(rows,t,i)
    final = t["final"]
    pick = t["order"][int(rows[final][1]["code"].replace("?","1"))-1]

    def show(k):
        line,e = rows[k]
        tag = "A" if e.get("prior") else ""
        return e["code"]+("*" if e["attempts"]!="1" else "")+f" ({tag}{line})"

    def panel(keys):
        return " / ".join(map(show,keys))

    def readings(k):
        return f"text {ids[k]} · "+panel(grades[k])+" → "+panel(repeat[k])

    print("Did the crew change its vote when the mediator could read the reasons?")
    print("A = accord.csv line · otherwise charter.csv line · * retry · same text number means identical prose")
    print("Incumbent",readings(t["base"]))
    print("Proposal ",readings(t["proposal"]))
    print("Earlier votes",panel(t["original"]),"· chose",t["old"])
    for a,rounds in paths.items():
        memo = f"a{a}memo0-{i}"
        row = rows[memo][1]
        print(a.title(),"· mediator got six verdicts"+(" with reasons" if a=="notes" else ""),
              "·",row["bytes"],"bytes · recommended",show(memo))
        print("  Peers received the memo · matches with the six reasons in three-word phrases",
              len(row["overlap"].split("+"))-1)
        for n,r in enumerate(rounds):
            if n:
                print("  Rewrite",n,"·",readings(r["edit"]))
            print("  Critic / defender / mediator",panel(r["votes"]),"·",
                  "kept incumbent" if r["kept"] else "took proposal","· text",ids[r["last"]])
            if n:
                print("  Another debate?",panel(r["polls"]))
            else:
                print("  Reversed the earlier choice" if t["old"]!=r["last"] else "  Same submission advanced")
        k = rounds[-1]["last"]
        print("  Final submission",k,"· majority",majority(rows,grades[k]),"→",majority(rows,repeat[k]))
    print("Blind ballot",*t["order"],"· chose",show(final),pick,"· supervisor",show(f"charterruling-{i}"))
    print("Only the original six judgments went to the mediator. Hidden readings include rejected drafts.")
    print("A different decision can happen even on matching inputs. The cause remains open.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
