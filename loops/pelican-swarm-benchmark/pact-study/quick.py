"""Inspect one negotiation from two small public files. Standard library only."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "3fcb63b5384ba7b6edd8382b3eec6fff48299892b569b553e0104c54c14244de"
INDEX = "a13555e754afd3d7b7a9fc513d1233fd63dcb33bb173d939261dba381fd33ad9"
PEERS = ("critic","defender")
ARMS = ("plain","card")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    for c in data["cases"]:
        t = c.get("pact")
        if t:
            prior = t["prior"]
            check = data["events"][prior["edit"]]["check"]
            cases.append(dict(id=c["id"],room=c["room"],shown=t["shown"],prior=prior,
                              original_line=data["events"][prior["edit"]]["line"],
                              identical=check["identical"],changed=check["changed"],
                              order=t["order"],final=t["final"]))
    doc = dict(revision=data["pact"],source=SOURCE,cases=cases)
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("pact.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def reports(c):
    i = int(c["id"][-4:])-1
    for arm in ARMS:
        for role in PEERS:
            for n in (1,2):
                yield arm,role,n,f"pactaudit{arm}{role}{n}-{i}"


def timeline(c,rows):
    """Derive the votes and the selected versions from the public ballot in ledger order."""
    i = int(c["id"][-4:])-1
    final = rows[c["final"]][1]
    labels = final["scenes"].split("+")
    texts = final["identities"]

    def turn(key,n):
        return rows[f"apact{key}{n}-{i}"][1]["code"]

    def votes(n):
        return tuple(turn(key,n) for key in ("left","right","chair"))

    start = here = int(votes(0).count("KEEP")<2)
    rounds = []
    for n in range(1,len(labels)-1):
        old = here
        vote = votes(n)
        veto = vote.count("KEEP")>=2
        if not veto:
            here = n+1
        rounds.append(dict(n=n,base=old,edit=n+1,last=here,veto=veto,votes=vote,
                           same=texts[n+1]==texts[old],poll=tuple(turn(p,n) for p in PEERS),
                           change=turn("ask",n),protect=turn("defend",n),
                           pledge=turn("pledge",n),counter=turn("counter",n)))
    pick = c["order"][int(final["code"]=="2")]
    submitted = here if pick=="end" else start

    def outcome(r,field):
        """Compare each version with the incumbent immediately before this round."""
        position = r[field]
        before = labels[r["base"]]
        result = []
        for slot in (r["edit"],r["last"],here,submitted):
            after = labels[slot]
            if position=="?" or "-" in (before,after):
                result.append("?")
            else:
                j = int(position)-1
                result.append("=" if before[j]==after[j] else "x")
        return "".join(result)

    for r in rounds:
        r["defender"] = outcome(r,"protect")
        r["critic"] = outcome(r,"change")
    return dict(start=start,opening=votes(0),rounds=rounds,pick=pick,submitted=submitted,
                different=texts[start]!=texts[submitted],ruling=rows[f"pactruling-{i}"][1]["code"])


def quick(number=461):
    index,rows = load()
    name = f"story-{number:04}"
    c = next((c for c in index["cases"] if c["id"]==name),None)
    if c is None:
        raise SystemExit("Outside the 54 returning crews. Try 461.")
    print(name,"· Room",c["room"],"· inquest.csv line",c["original_line"])
    print("Change spread",c["prior"]["target"],"· Protect",c["prior"]["protect"])
    print("Different words at",c["changed"] if c["changed"] is not None else "unknown positions")
    print("Identical manuscripts" if c["identical"] else "Distinct manuscripts")
    print("First and repeat votes · * entered the debate · line numbers in pact.csv")
    for arm in ARMS:
        for peer in PEERS:
            pair = [rows[k] for a,p,n,k in reports(c) if (a,p)==(arm,peer)]
            same = pair[0][1]["paired"][1]=="1"
            print(f"{arm:5} {peer:8}",*[f"{r['code']}{'*' if arm==c['shown'] and not j else ''} ({line})"
                  for j,(line,r) in enumerate(pair)],"· same client input" if same else "· retry changed input")
    t = timeline(c,rows)
    print("After debate",*t["opening"],"· starting from",("incumbent","proposal")[t["start"]])
    print("Compare each demand at proposal, vote, last round and submission with that round's incumbent.")
    print("= same words at this position · x different words · ? unavailable")
    for r in t["rounds"]:
        print(r["n"],"· protect",r["protect"],r["pledge"],r["defender"],"· change",r["change"],
              r["counter"],r["critic"],"·",*r["votes"],"·",*r["poll"])
    print("Blind ballot",t["pick"],"·", "new text" if t["different"] else "starting text",
          "· supervisor recommendation",t["ruling"])
    print("Word matches cannot establish meaning or influence.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=461)
    quick(parser.parse_args().story)
