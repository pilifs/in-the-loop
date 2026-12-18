"""Recheck the supplied references, shared exchange, late observations and replay."""
from statistics import median
from time import perf_counter

from review import questions, view
from itl_inference import Ledger, encode, require
from quick import PEERS, ballot, load, reports, requests, result


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["inquest"],"different revision")
    events = data["events"]
    sealed = set()
    for c,case in zip(index["cases"],data["cases"],strict=True):
        i = int(c["id"][-4:])-1
        t = case["inquest"]
        truth,opened = ballot(c),requests(c,rows)
        require(truth==t["truth"] and c["memo"][0]==t["memo"] and c["id"]==case["id"],"different story")
        a,b,author = t["prior"]
        log = [*c["books"],t["memo"],a,b,f"verifiedtotal-{i}"]
        require(events[author]["parents"]==log,"different starting reports")
        log.append(author)
        shared = []
        for arm,peer,n,k in reports(c):
            number = opened[peer]
            request = t["lookups"][peer]
            require(events[request]["parents"]==log,"information before lookup")
            expected = [*log,request]
            if number!="?":
                source = c["votes"][int(number)-1][0]
                expected.append(source)
                if arm=="named":
                    label = f"checked{peer}-{i}"
                    card = h["post/"+label]["facts"]
                    require(card["ballot"]==int(number) and card["checked_pick"]==
                            {"B":"Brief","F":"File","?":"unclear"}[truth[int(number)-1]],"wrong source name")
                    expected.append(label)
            e = events[k]
            require(e["parents"]==expected and e["controls"][-1]==request,"different lookup")
            if arm==c["shown"] and n==1:
                shared.append(k)
            else:
                sealed.add(k)
            row = h["inquest/reading/"+k]
            line,record = rows[k]
            require(row["source"].startswith(f"inquest.csv:{line}#") and
                    row["facts"]["handed"]==(k in shared),"wrong citation")
            state = result(truth,number,record["code"])
            require(row["facts"].get("exact")=={"correct":True,"wrong":False}.get(state),"different check")
        require(shared==t["opening"][:2],"wrong shared pair")
        log.extend([*(t["lookups"][p] for p in PEERS),*shared])
        for start,end in ((2,4),(4,6),(6,7),(7,9),(9,10)):
            keys = t["opening"][start:end]
            for k in keys:
                require(events[k]["parents"]==log,"wrong exchange")
            log.extend(keys)
        for n,r in enumerate(t["rounds"]):
            inputs = events[r["ask"]]["parents"]
            require(inputs[:len(log)]==log and (not n or t["rounds"][n-1]["critic"] in inputs),
                    "lost opening or last debate")
            if n>1:
                require(t["rounds"][n-2]["critic"] not in inputs,"extra poll retained")
        require(all(events[k]["code"]==rows[k][1]["code"] for k in case["events"]),"different choice")
    require(all(sealed.isdisjoint(e["parents"]+e["controls"]) for e in events.values()),"held report leaked")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==108 and actual["selected"]["retained"]==len(index["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "inconsistent replay")
    print("Verified lookups and debates ·",len(sealed),"held out ·",len(policies),"policies",actual["selected"])


def incremental(h,data):
    stream = Ledger()
    q = dict(view.DESIGN,measure="exact")
    watch = stream.watch_patterns(**q)
    times = []

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = watch.crossed(view.FACTORS,bounds=True)
        times.append((perf_counter()-start)*1e6)
        return answer

    def check(snapshot):
        require(snapshot==stream.watch_patterns(**q).crossed(view.FACTORS,bounds=True),
                "different incremental summary")
        require(watch.answer()==stream.patterns(**q),"different selections")

    withheld = None
    for c in data["cases"]:
        for peers in c["inquest"]["audits"].values():
            for keys in peers.values():
                for k in keys:
                    row = h["inquest/reading/"+k]
                    if withheld is None and "exact" in row["facts"]:
                        withheld = row
                    else:
                        append(row)
    before = watch.crossed(view.FACTORS,bounds=True)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    duplicate = append(dict(withheld,id="another-reading"))
    check(duplicate)
    full = h.watch_patterns(**q).crossed(view.FACTORS,bounds=True)
    for j,f in enumerate(full["factors"]):
        b = f["bounds"]
        def bounds(snapshot):
            return snapshot["factors"][j]["bounds"]
        for name in ("low","high","complete"):
            require(bounds(restored)[name]==b[name] and bounds(before)[name]==bounds(duplicate)[name],
                    "wrong classification")
        width = lambda s:bounds(s)["high"]-bounds(s)["low"]
        require(encode(before)==frozen and width(restored)+1==width(before),"wrong change in range")
    print("Withheld",withheld["id"],before["cases"],"restored",restored["cases"],
          "late duplicate",duplicate["cases"])
    print(len(times),"updates and summary µs median",round(median(times),2),
          "p95",round(sorted(times)[len(times)*95//100],2))


if __name__=="__main__":
    from review import load as rebuild
    h,data = rebuild()
    compact(h,data)
    incremental(h,data)
