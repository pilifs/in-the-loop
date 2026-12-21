"""Open one crew's decisions in a text-only copy. Only Python and two local tables required."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "23d9bcb4ebf031dfb900a93da1996b861fa63ec95b0e461b06d19c1bba403396"
INDEX = "3fbb39e6274e75d43c77f0bb7ffe74defd8f9e9b7557812317534e15355de35b"
VIEWS = ("first","repeat","reverse","again")


def read(name,expected):
    raw = (HERE/name).read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError(f"Changed {name}")
    return raw


def table():
    return read("exchange.csv",SOURCE)


def selection(data):
    stories = {}
    for c in data["cases"]:
        x = c.get("exchange")
        if not x:
            continue
        steps = [[r["pick"],r["used"]["critic"],r["used"]["defender"]] for r in x["rounds"]]
        stories[c["id"]] = [x["branch"],x["request"],steps,x["final"],x["last"]]
    return (json.dumps(dict(source=SOURCE,revision=data["exchange"],stories=stories),sort_keys=True,indent=1)+"\n").encode()


def quick(story):
    raw = io.StringIO(table().decode("ascii"))
    raw.readline()
    i = story-1
    record = json.loads(read("selection.json",INDEX))
    if record["source"]!=SOURCE:
        raise ValueError("Different source")
    name = f"story-{story:04}"
    print(name,"· exchange.csv",SOURCE)
    if name not in record["stories"]:
        print("Outside the selected crews.")
        return
    arm,request,steps,final,last = record["stories"][name]
    rows = {r["id"]:(j,r) for j,r in enumerate(csv.DictReader(raw),3)
            if r["id"].endswith(f"-{i}") or r["id"]==final}

    def show(k):
        line,r = rows[k]
        return r["code"]+("*" if r["attempts"]!="1" else "")+f" (line {line})"

    print(arm.title(),"· archive",request,"·",len(steps),"worker rounds")
    print("Each worker voted twice with MORE listed first and twice with DONE first.")
    print("Columns show conditions, independent of arrival order. * marks an extra instruction on retry.")
    for n,(pick,critic,defender) in enumerate(steps,1):
        suffix = f"{n}-{i}"
        shape = rows["xread"+suffix][1]["identities"]
        print("Round",n,"· base, author, defender · text identities",*shape,"· pick",pick)
        print("  Outside grades",*(show("xgrade"+s+suffix) for s in ("base","author","rival")))
        assigned,swapped = [],[]
        for who,used in (("critic",critic),("defender",defender)):
            keys = {v:f"x{v}{who}{suffix}" for v in VIEWS}
            print(" ",who.title(),*(show(k) for k in keys.values()))
            assigned.append(rows[keys[used]][1]["code"])
            swapped.append(rows[keys["reverse" if used=="first" else "first"]][1]["code"])
        reason = "second round required" if n==1 else "round limit" if n==4 else (
            "one MORE suffices" if "MORE" in assigned else "neither requested MORE")
        print("  Entered ledger",*assigned,"·","continue" if n<len(steps) else "stop","·",reason)
        if 2<=n<4 and ("MORE" in assigned)!=("MORE" in swapped):
            print("  Swapping the two orders here gives",*swapped,
                  "· needs a new debate" if "MORE" in swapped else "· needs a new final ballot")
    print("Final ballot",show(final),"chose",last,"· supervisor",show(f"exchangeruling-{i}"))


if __name__=="__main__":
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("story",type=int,nargs="?",default=472)
    quick(parser.parse_args().story)
