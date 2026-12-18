"""Cross-check the compact reader, the shared exchange and incremental answers."""
from statistics import median
from time import perf_counter

from review import questions, view
from itl_inference import Ledger, encode, require
from quick import demands, load, reports, timeline


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["rivals"],"different revision")
    events = data["events"]
    sealed = set()
    for c,case in zip(index["cases"],data["cases"],strict=True):
        i = int(c["id"][-4:])-1
        t = case["rivals"]
        require(c["id"]==case["id"] and c["prior"]==t["prior"],"different start")
        log = [t["prior"][k] for k in view.PREVIOUS]
        counts = timeline(c,rows)
        shared = counts["shared"]
        for arm,peer,n,k in reports(c):
            line,record = rows[k]
            if k not in shared:
                sealed.add(k)
            require(events[k]["parents"]==log,"unexpected evidence")
            row = h["rivals/draft/"+k]
            facts = row["facts"]
            require(row["source"].startswith(f"rivals.csv:{line}#") and facts["handed"]==(k in shared)
                    and (facts.get("addressed"),facts.get("kept"))==demands(c,record),
                    "wrong comparison")
        require(shared==t["opening"][:2] and counts["start"]==t["start"],"wrong drafts shared")
        reuse = h["rivals/reuse/"+c["id"]]["facts"]
        require(reuse.get("positions")==counts["positions"] and reuse.get("earlier")==counts["earlier"]
                and all(reuse.get(k)==v for k,v in counts["withheld"].items()),"wrong recurrence")
        log.extend(shared)
        for start,end in ((2,4),(4,6),(6,7),(7,9),(9,10)):
            keys = t["opening"][start:end]
            for k in keys:
                require(events[k]["parents"]==log,"wrong exchange")
            log.extend(keys)
        require(t["pick"]==counts["pick"] and t["ruling"]==counts["ruling"],"wrong submission")
        for n,(r,reading) in enumerate(zip(t["rounds"],counts["rounds"],strict=True)):
            inputs = events[r["ask"]]["parents"]
            require(inputs[:len(log)]==log and (not n or t["rounds"][n-1]["critic"] in inputs),
                    "lost opening or last debate")
            if n>1:
                require(t["rounds"][n-2]["critic"] not in inputs,"extra poll retained")
            require(events[r["pledge"]]["parents"][-1]==r["terms"] and
                    events[r["counter"]]["parents"][-1]==r["pledge"] and
                    events[r["edit"]]["parents"][-3:]==[r["pledge"],r["counter"],r["base"]],
                    "wrong concession order")
            require(events[r["challenge"]]["parents"][-2:]==[r["casekeep"],r["casetake"]]
                    and events[r["answer"]]["parents"][-1]==r["challenge"] and
                    all(events[r[k]]["parents"][-1]==r["answer"] for k in ("left","right")),
                    "missing cross-examination")
            facts = h["rivals/outcome/"+r["edit"]]["facts"]
            require(facts["veto"]==reading["veto"] and facts["submitted"]==t["last"],"different advancement")
            for peer in ("critic","defender"):
                for step,code in zip(("proposed","advanced","terminal","submitted"),reading[peer],strict=True):
                    expected = None if code=="?" else code==("x" if peer=="critic" else "=")
                    require(facts.get(peer+"_"+step)==expected,"different position result")
        require(all(events[k]["code"]==rows[k][1]["code"] for k in case["events"]),"different choice")
    require(all(sealed.isdisjoint(e["parents"]+e["controls"]) for e in events.values()),"held draft leaked")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==108 and actual["selected"]["retained"]==len(index["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "inconsistent replay")
    print("Verified debates ·",len(sealed),"held out ·",len(policies),"policies",actual["selected"])


def incremental(h,data):
    stream = Ledger()
    # In 0172 the only full match was the critic's first Protect draft.
    query = dict(view.DESIGN,measure="both",where=dict(shown="change",conflict=False))
    watch = stream.watch_patterns(**query)
    times = []

    def compare(w):
        return w.any_match(["change/critic/first","protect/defender/first"],view.DESIGN["arms"],bounds=True)

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = compare(watch)
        times.append((perf_counter()-start)*1e6)
        return answer

    def check(snapshot):
        require(snapshot==compare(stream.watch_patterns(**query)),"different incremental summary")
        require(watch.answer()==stream.patterns(**query),"different selections")

    withheld = None
    for c in data["cases"]:
        for peers in c["rivals"]["audits"].values():
            for keys in peers.values():
                for k in keys:
                    row = h["rivals/draft/"+k]
                    if k=="rivalsdraftprotectcritic10-171":
                        withheld = row
                    else:
                        append(row)
    before = compare(watch)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    duplicate = append(dict(withheld,id="another-reading"))
    check(duplicate)
    full = compare(h.watch_patterns(**query))
    for field in ("low","high","matches"):
        require(restored[field]==full[field] and before[field]==duplicate[field],"wrong classification")
    require(encode(before)==frozen and before["high"]==restored["high"] and
            before["low"]+1==restored["low"],"wrong change in range")
    print("Withheld",withheld["id"],"· restored · late duplicate",
          [(r["low"],r["high"]) for r in (before,restored,duplicate)])
    print(len(times),"updates and summary µs median",round(median(times),2),
          "p95",round(sorted(times)[len(times)*95//100],2))


if __name__=="__main__":
    from review import load as rebuild
    h,data = rebuild()
    compact(h,data)
    incremental(h,data)
