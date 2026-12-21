"""Compare eight full drafts and follow the two workers debated. Standard library only."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import csv
import io
import json

HERE = Path(__file__).resolve().parent
SOURCE = "4ced785e1d63d6d49cd234878e04c4de1720acc5e91ba26a01d05c55af0f8dd9"
INDEX = "244af264e2af4d6c843b94751dcc0e5fe984c1f3f0c54143aef585a2c6d3f251"
PEERS = ("critic","defender")
ARMS = ("protect","change")
START = 461


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Changed "+name)
    return raw


def selection(data):
    cases = []
    events = data["events"]
    for c in data["cases"]:
        t = c.get("rivals")
        if t:
            prior = t["prior"]
            cases.append(dict(id=c["id"],room=c["room"],shown=t["shown"],prior=prior,
                              original_line=events[prior["base"]]["line"],
                              requests=[events[prior[k]]["line"] for k in ("ask","defend")],
                              pledge=events[prior["pledge"]]["code"],counter=events[prior["counter"]]["code"],
                              order=t["order"],final=t["final"]))
    doc = dict(revision=data["rivals"],source=SOURCE,cases=cases)
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def load():
    index = json.loads(read("selection.json",INDEX))
    if index["source"]!=SOURCE:
        raise ValueError("different study")
    raw = io.StringIO(read("rivals.csv",SOURCE).decode("ascii"))
    raw.readline()
    return index,{r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)}


def reports(c):
    i = int(c["id"][-4:])-1
    for arm in ARMS:
        for role in PEERS:
            for n in (1,2):
                yield arm,role,n,f"rivalsdraft{arm}{role}{n}0-{i}"


def demands(c,row):
    """The first asks for different words, the second asks for the same words."""
    mask = row["changes"]

    def met(field,bit):
        pos = c["prior"][field]
        return None if pos=="?" or mask=="-" else mask[int(pos)-1]==bit

    return met("target","1"),met("protect","0")


def timeline(c,rows):
    """Rebuild the selected pair, votes and blind submission from the ledger."""
    i = int(c["id"][-4:])-1
    final = rows[c["final"]][1]
    chosen = {}
    books = [c["prior"]["base"]]
    for arm,peer,n,k in reports(c):
        books.append(k)
        if n==1 and (arm==c["shown"])==(peer=="critic"):
            chosen[peer] = k
    shared = [chosen[peer] for peer in PEERS]
    sealed = [k for k in books[1:] if k not in shared]
    count = len(final["identities"])-len(books)
    edits = [f"arivalsedit{n}-{i}" for n in range(1,count+1)]
    labels = dict(zip(books+edits,final["scenes"].split("+"),strict=True))
    texts = dict(zip(books+edits,final["identities"],strict=True))

    def turn(key,n):
        return rows[f"arivals{key}{n}-{i}"][1]["code"]

    def votes(n):
        return tuple(turn(key,n) for key in ("left","right","chair"))

    start,rejected = shared if votes(0).count("KEEP")>=2 else shared[::-1]
    here = start
    rounds = []
    for n,edit in enumerate(edits,1):
        old = here
        vote = votes(n)
        veto = vote.count("KEEP")>=2
        if not veto:
            here = edit
        rounds.append(dict(n=n,base=old,edit=edit,last=here,veto=veto,votes=vote,
                           same=texts[edit]==texts[old],poll=tuple(turn(p,n) for p in PEERS),
                           change=turn("ask",n),protect=turn("defend",n),
                           pledge=turn("pledge",n),counter=turn("counter",n)))
    pick = c["order"][int(final["code"]=="2")]
    submitted = here if pick=="end" else start

    def outcome(r,field):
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

    win,lose,last = (labels[k] for k in (start,rejected,submitted))
    positions = None if "-" in (win,lose,last) else [
        j for j,(x,y,z) in enumerate(zip(win,lose,last,strict=True),1) if x!=y==z]

    def matches(k):
        if positions is None or labels[k]=="-":
            return None
        return [j for j in positions if labels[k][j-1]==last[j-1]]

    return dict(shared=shared,start=start,rejected=rejected,opening=votes(0),rounds=rounds,
                pick=pick,submitted=submitted,different=texts[start]!=texts[submitted],
                positions=positions,earlier=matches(books[0]),withheld={k:matches(k) for k in sealed},
                ruling=rows[f"rivalsruling-{i}"][1]["code"])


def quick(number=START):
    index,rows = load()
    name = f"story-{number:04}"
    c = next((c for c in index["cases"] if c["id"]==name),None)
    if c is None:
        raise SystemExit(f"Outside the returning crews. Try {START}.")
    t = timeline(c,rows)
    print(name,"· room",c["room"],"· requests on pact.csv lines",*c["requests"])
    print("Change spread",c["prior"]["target"],c["counter"],"· protect",c["prior"]["protect"],c["pledge"])
    print("Words changed at the critic’s spread? / Words intact at the defender’s spread?")
    print("* entered debate · numbers in parentheses are lines in rivals.csv")
    print("Writer   Priority First draft         Repeat draft")

    def describe(k):
        line,row = rows[k]
        marks = " / ".join({True:"yes",False:"no",None:"?"}[x] for x in demands(c,row))
        return f"{marks}{'*' if k in t['shared'] else ''} ({line})"

    for peer in PEERS:
        for arm in ARMS:
            x,y = [k for a,p,n,k in reports(c) if (a,p)==(arm,peer)]
            same = rows[x][1]["paired"][1]=="1"
            print(f"{peer:8} {arm:7} {describe(x):19} {describe(y):19}",
                  "same client input" if same else "retry changed input")
    print("Votes in order · critic, defender, mediator · polls by the two peers")
    print("Opening",*t["opening"],"· KEEP critic, TAKE defender · winner on line",rows[t["start"]][0])
    print("Each row compares the proposal, vote winner, last revision and submission to that round's incumbent.")
    print("= same words · x different words · ? unavailable · KEEP incumbent, TAKE rewrite")
    for r in t["rounds"]:
        print(r["n"],"· protect",r["protect"],r["pledge"],r["defender"],"· change",r["change"],
              r["counter"],r["critic"],"·",*r["votes"],"·",*r["poll"])
    print("Blind ballot",t["pick"],"·","different text" if t["different"] else "starting text",
          "· submitted line",rows[t["submitted"]][0],
          "· supervisor recommendation",t["ruling"])
    if rows[c["final"]][1]["code"]=="?":
        print("Unclear ballot. Used the first slot.")
    print("Where did the submission match the losing rival and differ from the winner?")
    if t["positions"] is None:
        print("Could not align the three drafts.")
    elif not t["positions"]:
        print("No matching spreads.")
    else:
        def show(spots):
            return "unknown" if spots is None else ", ".join(map(str,spots)) or "none"

        print("Spreads",show(t["positions"]),"· losing rival on line",rows[t["rejected"]][0])
        print("Also in the incumbent",show(t["earlier"]))
        for k,spots in t["withheld"].items():
            print("Also in withheld line",rows[k][0],"·",show(spots))
    print("Word matches ignore case and punctuation. They cannot establish meaning or influence.")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=START)
    quick(parser.parse_args().story)
