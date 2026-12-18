"""Which change usually switched the vote? Needs just duet.csv and selection.json."""
from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "2db77fa818edfe8ae23a938b7d1244764ba014258837a1641f7f8aaadb9caeb1"
INDEX = "7122c53b981f37c1afde0a48c22eff3cc01aaa4c09ff735c4db28b819d35c8bd"
AXES = {"question":4,"order":2,"repeat":1}


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    for c in data["cases"]:
        if "duet" in c:
            t = c["duet"]
            cases.append(dict(id=c["id"],room=c["room"],before=t["before"]["books"],
                              after=t["after"]["books"],order=t["order"],final=t["final"]))
    document = dict(revision=data["duet"],source=SOURCE,cases=cases)
    return (json.dumps(document,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("duet.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def books(case,rows):
    i = int(case["id"][-4:])-1
    shape = rows[case["final"]][1]["identities"]
    edits = [f"aduetedit{j}-{i}" for j in range(1,len(shape)-1)]
    return dict(zip([*case["before"],*edits],shape,strict=True)),edits


def panel(case,rows,when):
    i = int(case["id"][-4:])-1
    names = ("Brief","File") if when=="before" else ("Start","End")
    for j in range(8):
        line,r = rows[f"duet{when}{j+1}-{i}"]
        code = r["code"]
        pick = "?" if code=="?" else (names[::-1] if j&2 else names)[int(code)-1]
        yield pick,line,code


def switches(picks):
    for axis,bit in AXES.items():
        counts = Counter()
        for i,left in enumerate(picks):
            if i&bit:
                continue
            right = picks[i+bit]
            counts["unresolved" if "?" in (left,right) else "same" if left==right else "changed"] += 1
        yield axis,counts


def overview(index,rows):
    print("One reader, two drafts, two questions. Which change switched the vote?")
    for when in ("before","after"):
        counts = {axis:Counter() for axis in AXES}
        n = stable = 0
        for case in index["cases"]:
            ids,_ = books(case,rows)
            a,b = case[when]
            if ids[a]==ids[b]:
                continue
            n += 1
            picks = [r[0] for r in panel(case,rows,when)]
            for axis,totals in switches(picks):
                counts[axis].update(totals)
            stable += "?" not in picks and len(set(picks[:4]))==len(set(picks[4:]))==1 and picks[0]!=picks[-1]
        print(when.title(),"debate ·",n,"different pairs ·",len(index["cases"])-n,"identical pairs set aside")
        for axis,group in counts.items():
            print(" ",axis,group["changed"],"switches in",group["same"]+group["changed"],
                  "comparisons ·",group["unresolved"],"unknown")
        print(" ",stable,"always picked one draft for retelling and the other for rereading.")
    print("Four comparisons per story per change. A new pair was judged after the debate.\n")


def quick(story=None):
    index,rows = load()
    if story is None:
        overview(index,rows)
        story = 530
    if not 1<=story<=1000:
        raise ValueError("supply a story number from 1 to 1000")
    case = next((c for c in index["cases"] if c["id"]==f"story-{story:04}"),None)
    if not case:
        print("Outside the 54 crews that continued from Crossing.")
        return
    print(case["id"],"· room",case["room"],"· duet.csv lines in parentheses")
    print("Names follow the manuscript through both orders. # is the position the reader picked.")
    i = story-1
    ids,edits = books(case,rows)

    def vote(k):
        line,row = rows[k]
        return f"{row['code']} ({line})"

    for when in ("before","after"):
        a,b = case[when]
        print(when.title(),f"· texts {ids[a]} and {ids[b]}", "· identical writing" if ids[a]==ids[b] else "")
        answers = list(panel(case,rows,when))
        for j in range(8):
            k = f"duet{when}{j+1}-{i}"
            if rows[k][1]["attempts"]!="1":
                print("  Retried at line",rows[k][0],"· the successful input includes a retry instruction.")
        for j in range(4):
            cells = [f"{v} #{p} ({line})" for v,line,p in answers[j::4]]
            print(" ","Reversed" if j>=2 else "Original","copy",1+j%2,"· retell",cells[0],"· reread",cells[1])
        if when=="before":
            print("Opening votes",*(vote(f"aduet{s}0-{i}") for s in ("left","right","chair")))
            current = case["after"][0]
            print("Start · text",ids[current])
            for n,k in enumerate(edits,1):
                votes = [f"aduet{s}{n}-{i}" for s in ("left","right","chair")]
                if sum(rows[v][1]["code"]=="KEEP" for v in votes)<2:
                    current = k
                print(" Round",n,"· reopen reader evidence",vote(f"aduetlookup{n}-{i}"),
                      "· proposal",ids[k],"·",*map(vote,votes),"→ text",ids[current])
                print("  Peers",vote(f"aduetcritic{n}-{i}"),vote(f"aduetdefender{n}-{i}"))
            if current!=case["after"][1]:
                raise ValueError("different final manuscript")
    print("Separate ballot",case["order"],vote(case["final"]),"· supervisor",vote(f"duetruling-{i}"))
    print("Supervisors saw the closing debate. The second set of eight votes stayed private to the study.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?")
    quick(parser.parse_args().story)
