"""Audit the little reader, the private and shared routes and late arrivals."""
from statistics import median
from time import perf_counter

from review import questions, view
from quick import load, timeline
from itl_inference import Ledger, require


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["recess"],"different inventory")
    e = data["events"]
    require(all(not {"choice","reason","alternatives"} & item.keys() for item in e.values()),
            "private text fields")
    rounds = 0
    for c,case in zip(index["cases"],data["cases"],strict=True):
        t = case["recess"]
        require(c["id"]==case["id"] and c["prior"]==t["prior"],"different crew")
        old = c["prior"]
        small = timeline(c,rows)
        require(small["books"]==t["before"]["books"],"wrong checkpoint")
        require(small["opening"]==[e[k]["code"] for k in t["opening"][-3:]],"wrong opening vote")
        for f in ("start","last","pick","ruling","reads","audits","ids"):
            require(small[f]==t[f],"different "+f)
        for when,ballots in t["reads"].items():
            for k,v in zip(ballots,small["endpoint"][when],strict=True):
                require(h["recess/ballot/"+k]["facts"].get("endpoint")==v,"wrong order")
        sources = [old[f] for f in ("base","edit","left","right","chair","critic","defender")]
        for a,peers in t["audits"].items():
            for pair in peers.values():
                for k in pair:
                    require(e[k]["parents"]==sources and e[k]["same"]["initial"] and
                            e[k]["fields"]==["review"]*2+["review" if a=="notes" else "choice"]*5,
                            "unexpected history")
        log = small["books"].copy()
        for start,end in ((2,4),(4,6),(6,7),(7,9),(9,10)):
            if start==2:
                log += [pair[0] for pair in t["audits"][t["shown"]].values()]
            for k in t["opening"][start:end]:
                require(e[k]["parents"]==log,"unexpected reply")
            log.extend(t["opening"][start:end])
        for j,(r,s) in enumerate(zip(t["rounds"],small["rounds"],strict=True)):
            rounds += 1
            require(all(r[f]==s[f] for f in ("base","edit","last","kept")),"wrong advancement")
            inputs = e[r["ask"]]["parents"]
            require(inputs[:len(log)]==log and (not j or t["rounds"][j-1]["critic"] in inputs),
                    "lost opening or most recent debate")
            if j>1:
                require(t["rounds"][j-2]["critic"] not in inputs,"extra poll retained")
            require(e[r["edit"]]["parents"][-3:]==[r["pledge"],r["counter"],r["base"]] and
                    e[r["challenge"]]["parents"][-2:]==[r["casekeep"],r["casetake"]] and
                    e[r["answer"]]["parents"][-1]==r["challenge"] and
                    all(e[r[k]]["parents"][-1]==r["answer"] for k in ("left","right")),
                    "incomplete negotiation")
            require(h["recess/outcome/"+r["edit"]]["facts"]["submitted"]==t["last"],"wrong submission")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==108 and actual["selected"]["retained"]==len(data["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "different replay")
    print("Verified",len(data["cases"]),"agreements ·",rounds,"revisions ·",len(policies),"policies")


def incremental(h,data):
    late = "recess/ballot/recessreadlate1-887"
    q = view.BLIND
    stream = Ledger()
    watch = stream.watch_patterns(**q)
    times = []

    def compare(w):
        return w.threshold_match(q["arms"][:4],q["arms"][4:],minimum=3,bounds=True)

    def append(k):
        row = h[k]
        start = perf_counter()
        stream.add(k,row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = compare(watch)
        times.append((perf_counter()-start)*1e6)
        return answer

    for c in data["cases"]:
        for pair in c["recess"]["reads"].values():
            for k in pair:
                key = "recess/ballot/"+k
                if key!=late:
                    append(key)
    before = compare(watch)
    require(before==compare(stream.watch_patterns(**q)),"different partial answer")
    after = append(late)
    require(after==compare(stream.watch_patterns(**q)) and before["revision"]!=after["revision"]
            and before["matches"]["right"]["low"]+1==after["matches"]["right"]["low"],
            "different late answer")
    # Across different orders compare every case, not its position as a first example.
    original = h.watch_patterns(**q)
    full = compare(original)
    for field in ("cases","low","high","matches","excluded","unknown"):
        require(full[field]==after[field],"different result for "+field)
    for c in data["cases"]:
        a,b = [w.case(dict(story=c["id"])) for w in (watch,original)]
        if a is not None:
            a.pop("revision")
        if b is not None:
            b.pop("revision")
        require(a==b,"different case "+c["id"])
    print("Story order vs dispatch order · first examples",
          [(x["example"],y["example"]) for x,y in zip(after["cells"],full["cells"],strict=True)
           if x["example"]!=y["example"]])
    print("Withheld",late,before["revision"],before["low"],before["high"])
    print("Restored",after["revision"],after["low"],after["high"])
    print("Append and compare microseconds · median",round(median(times),2),
          "· p95",round(sorted(times)[len(times)*95//100],2))


if __name__=="__main__":
    from review import load as full
    h,data = full()
    compact(h,data)
    incremental(h,data)
