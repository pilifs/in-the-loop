"""Check the compact reader and distinguish the direct, derived and missing inputs."""
from statistics import median
from time import perf_counter

from review import questions, view
from itl_inference import Ledger, encode, require
from quick import ballot, load, reports, result


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["witness"],"different revision")
    events = data["events"]
    sealed = set()
    for c,case in zip(index["cases"],data["cases"],strict=True):
        i = int(c["id"][-4:])-1
        t = case["witness"]
        truth = ballot(c)
        names,number = f"tallycard-{i}",f"verifiedtotal-{i}"
        require(truth==t["truth"] and c["memo"][0]==t["memo"] and c["id"]==case["id"],"different story")
        expected = truth.count("B") if "?" not in truth else None
        require(h["post/"+number]["facts"].get("count")==t["count"]==expected,"wrong total")
        direct = [*c["books"],t["memo"]]
        shared = []
        for a,peer,n,k in reports(c):
            e = events[k]
            require(e["parents"]==[*direct,*t["before"]["reads"],names]+([number] if a=="early" else []),
                    "different input")
            if a==c["shown"] and n==1:
                shared.append(k)
            else:
                sealed.add(k)
            require(t["audits"][a][peer][n-1]==k and
                    h["witness/report/"+k]["facts"]["handed"]==(k in shared),"wrong shared report")
        a,b,author,x,y,check,*votes = t["opening"]
        require([a,b]==shared,"wrong reports")
        log = direct+shared+[number]
        for k in (author,x,y,check,*votes):
            require(events[k]["parents"]==log,"wrong conversation")
            if k==author:
                log.append(author)
            if k==y:
                log.extend([x,y])
            if k==check:
                log.append(check)
            if k==votes[1]:
                log.extend(votes[:2])
        for k in [*(k for *_,k in reports(c)),x,y,check]:
            row = h["witness/report/"+k]
            line,record = rows[k]
            state = result(truth,record["code"])
            require(row["source"].startswith(f"witness.csv:{line}#"),"wrong citation")
            for field,label in (("exact","exact"),("swap","substitution")):
                expected = None if state=="unclear" else state==label
                require(row["facts"].get(field)==expected,"wrong report state")
        require(all(events[k]["code"]==rows[k][1]["code"] for k in case["events"]),"different choice")
    require(all(sealed.isdisjoint(e["parents"]+e["controls"]) for e in events.values()),"held report leaked")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==108 and actual["selected"]["retained"]==len(index["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "inconsistent replay")
    print("Reports and ballots checked ·",len(sealed),"held out ·",len(policies),"policies",actual["selected"])


def incremental(h,data):
    stream = Ledger()
    q = dict(kind="witness-report",by=["story","peer","copy"],arm="timing",
             where=dict(step="initial"),left="late",right="early",measure="swap")
    watch = stream.watch_pairs(**q)
    times = []

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = watch.bounds(True)
        times.append((perf_counter()-start)*1e6)
        return answer

    def check(snapshot):
        require(snapshot==stream.watch_pairs(**q).bounds(True),"different full and incremental bounds")
        require(watch.answer()==stream.pairs(**q),"different pairs")

    withheld = None
    for c in data["cases"]:
        for peers in c["witness"]["audits"].values():
            for keys in peers.values():
                for k in keys:
                    row = h["witness/report/"+k]
                    if withheld is None and "swap" in row["facts"]:
                        withheld = row
                    else:
                        append(row)
    before = watch.bounds(True)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    duplicate = append(dict(withheld,id="another-report"))
    check(duplicate)
    full = h.watch_pairs(**q).bounds(True)
    for field in ("low","high","complete","cases"):
        require(restored[field]==full[field] and before[field]==duplicate[field],"wrong classification")
    width = lambda x:x["high"]-x["low"]
    require(encode(before)==frozen and width(restored)+1==width(before),"late report changed old result")
    print("Withheld",withheld["id"],before["cases"],"restored",restored["cases"],
          "late duplicate",duplicate["cases"])
    print(len(times),"projection updates + summary µs median",round(median(times),2),
          "p95",round(sorted(times)[len(times)*95//100],2))


def routes(engine,data):
    triples,expected = [],[]
    for c in data["cases"]:
        t = c["witness"]
        ref = "post/verifiedtotal-"+str(int(c["id"][-4:])-1)
        turns = [(k,arm=="early") for arm,peers in t["audits"].items() for pair in peers.values() for k in pair]
        for key,shown in turns+[(k,True) for k in t["opening"][2:]]:
            for k in t["before"]["reads"]:
                triples.append(("post/"+k,ref,"prompt/"+key))
                expected.append(shown)
    actual = engine.bypass(triples,exclude_labels=["dispatch control"])["comparisons"]
    require(all(r["bypass"] and r["through"]==shown for r,shown in zip(actual,expected,strict=True)),
            "different route through or around the verified total")
    print(len(actual),"vote and request pairs bypass the total ·",sum(expected),"also through it")


if __name__=="__main__":
    from review import load as rebuild
    h,data = rebuild()
    compact(h,data)
    incremental(h,data)
