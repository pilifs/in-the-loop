"""Cross-check every compact count, evidence route and late change."""
from statistics import median
from time import perf_counter

from review import questions, view
from itl_inference import Ledger, encode, require
from quick import choices, load, report


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["recount"],"different revision")
    events = data["events"]
    sealed = set()
    for c,case in zip(index["cases"],data["cases"],strict=True):
        t = case["recount"]
        r = report(c,rows)
        require(c["id"]==case["id"] and t["count"]==r["count"],"different panel")
        for k,(line,code,name) in zip(t["before"]["reads"],choices(c),strict=True):
            require(events[k]["code"]==code and events[k]["line"]==line,"vote differs")
        require([name for _,_,name in choices(c)]==
                h["post/tallycard-"+str(int(c["id"][-4:])-1)]["facts"]["names"],"different card")
        for arm,keys in r["audits"].items():
            for k,exact in zip(keys,r[arm],strict=True):
                row = h["recount/report/"+k]
                require(row["facts"].get("exact")==exact and row["facts"]["handed"]==(k==r["memo"])
                        and row["source"].startswith(f"recount.csv:{rows[k][0]}#"),"different report")
                if k!=r["memo"]:
                    sealed.add(k)
        a,b,x,y,_,check,*votes = t["opening"]
        for seek,k in ((a,x),(b,y)):
            require(events[seek]["parents"]==[*t["before"]["books"],r["memo"]],"wrong memo")
            opened = events[seek]["code"]=="OPEN"
            require(events[k]["parents"]==[*events[seek]["parents"],seek,
                                            *(t["before"]["reads"] if opened else [])],"wrong lookup")
        require(check==r["again"] and set(t["before"]["reads"]).isdisjoint(events[check]["parents"]),
                "votes reached the recount directly")
        require(all(events[k]["code"]==rows[k][1]["code"] for k in case["events"]),"wrong choice")
    require(all(sealed.isdisjoint(e["parents"]+e["controls"]) for e in events.values()),"held report leaked")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==324 and actual["selected"]["retained"]==len(index["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "inconsistent replay")
    print("Reports and ballots checked ·",len(sealed),"held out ·",len(policies),"policies",actual["selected"])


def incremental(h,data):
    stream = Ledger()
    watch = stream.watch_patterns(**view.DESIGN)
    times = []

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        result = watch.crossed(view.FACTORS)
        times.append((perf_counter()-start)*1e6)
        return result

    def check(snapshot):
        require(snapshot==stream.watch_patterns(**view.DESIGN).crossed(view.FACTORS),
                "different full and incremental results")
        require(watch.answer()==stream.patterns(**view.DESIGN),"different complete cases")

    withheld = None
    for c in data["cases"]:
        for keys in c["recount"]["audits"].values():
            for k in keys:
                row = h["recount/report/"+k]
                if withheld is None and "count" in row["facts"]:
                    withheld = row
                else:
                    append(row)
    before = watch.crossed(view.FACTORS)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    def counts(x):
        return [r["edges"] for r in x["factors"]]
    require(counts(restored)==counts(h.watch_patterns(**view.DESIGN).crossed(view.FACTORS)),
            "different restored counts")
    duplicate = append(dict(withheld,id="another-report"))
    check(duplicate)
    require(encode(before)==frozen and counts(duplicate)==counts(before),"late report changed old result")
    for a,b in zip(counts(before),counts(restored),strict=True):
        require(a["unresolved"]==1+b["unresolved"],"unexpected number of affected comparisons")
    print("Withheld",withheld["id"],before["cases"],"restored",restored["cases"],
          "late duplicate",duplicate["cases"])
    print(len(times),"projection updates + summary µs median",round(median(times),2),
          "p95",round(sorted(times)[len(times)*95//100],2))


def routes(engine,data):
    triples,expected = [],[]
    events = data["events"]
    for c in data["cases"]:
        t = c["recount"]
        memo = "post/"+t["audits"][t["shown"]][0]
        a,b,x,y,_,check,*votes = t["opening"]
        left,right = [events[k]["code"]=="OPEN" for k in (a,b)]
        for key,opened in ((x,left),(y,right),(check,left or right)):
            for k in t["before"]["reads"]:
                triples.append(("post/"+k,memo,"prompt/"+key))
                expected.append(opened)
    omit = ["dispatch control"]
    actual = engine.bypass(triples,exclude_labels=omit)["comparisons"]
    require(all(r["through"] and r["bypass"]==opened for r,opened in zip(actual,expected,strict=True)),
            "different route through or around the shared report")
    print(len(actual),"vote and request pairs through the memo ·",sum(expected),"also around it")


if __name__=="__main__":
    from review import load as rebuild
    h,data = rebuild()
    compact(h,data)
    incremental(h,data)
