"""Compare the compact timeline with the public ledger and replay late observations."""
from statistics import median
from time import perf_counter

from review import questions, view
from quick import ARMS, bounds, load, match, timeline
from itl_inference import Ledger, require


def compact(h,data):
    index,rows = load()
    require(index["revision"]==h.revision==data["reserve"],"different inventory")
    events = data["events"]
    require(all(not {"choice","reason","alternatives"} & e.keys() for e in events.values()),
            "private text fields")
    count = opened = 0
    lo = hi = 0
    for c,case in zip(index["cases"],data["cases"],strict=True):
        t = case["reserve"]
        require(c["id"]==case["id"] and c["prior"]==t["prior"],"different crew")
        small = timeline(c,rows)
        for k in ("original","branches","start","pick","last","ruling"):
            require(small[k]==t[k],"different "+k)
        require(small["old"]==t["control"]["start"],"different earlier result")
        prior = [t["prior"][k] for k in view.PREVIOUS]
        if t["prior"]["target"]!=t["prior"]["protect"] and "?" not in (t["prior"]["target"],t["prior"]["protect"]):
            a,b = bounds(c,small["branches"])
            lo += a
            hi += b
        for k in c["drafts"]:
            facts = h["reserve/draft/"+k]["facts"]
            require(facts.get("both")==match(c,k),"different prior demands")
            for a in ARMS:
                b = t["branches"][a]
                require(facts[a]==(k in b["books"]) and facts[a+"_winner"]==(k==b["start"]),
                        "different nominations")
        for a in ARMS:
            b = t["branches"][a]
            private = []
            for peer,inv in b["invites"].items():
                r,k = inv["request"],inv["decision"]
                require(events[r]["parents"]==prior+t["original"],"unexpected invitation")
                private.append(r)
                if k:
                    require(events[k]["parents"]==prior+t["original"]+[r,inv["offer"]],
                            "wrong private choice")
                    private.append(k)
                    opened += 1
            log = prior+b["books"]
            for start,end in ((2,4),(4,6),(6,7),(7,9),(9,10)):
                for k in b["opening"][start:end]:
                    require(events[k]["parents"]==log and set(private)<=set(events[k]["controls"]),
                            "private text or dispatch mismatch")
                    require(events[k]["code"]==rows[k][1]["code"],"different public vote")
                log.extend(b["opening"][start:end])
            for k in b["reads"]:
                e = events[k]
                require(len(e["parents"])==2 and e["parents"][-1]==b["start"] and
                        e["fields"][-1]=="choice" and e["same"]["initial"],"wrong blind reading")
        log = prior+t["opening"]
        for j,(r,s) in enumerate(zip(t["rounds"],small["rounds"],strict=True)):
            count += 1
            require(all(r[f]==s[f] for f in ("base","edit","last","kept")),"wrong advancement")
            inputs = events[r["ask"]]["parents"]
            require(inputs[:len(log)]==log and (not j or t["rounds"][j-1]["critic"] in inputs),
                    "lost opening or most recent debate")
            if j>1:
                require(t["rounds"][j-2]["critic"] not in inputs,"extra poll retained")
            require(events[r["edit"]]["parents"][-3:]==[r["pledge"],r["counter"],r["base"]] and
                    events[r["challenge"]]["parents"][-2:]==[r["casekeep"],r["casetake"]] and
                    events[r["answer"]]["parents"][-1]==r["challenge"] and
                    all(events[r[k]]["parents"][-1]==r["answer"] for k in ("left","right")),
                    "incomplete negotiation")
            require(h["reserve/outcome/"+r["edit"]]["facts"]["submitted"]==t["last"],"wrong submission")
    r = h.watch_patterns(**dict(view.DESIGN,where=dict(conflict=False))).selected_match("repeat","swap",bounds=True)
    require((lo,hi)==(r["low"],r["high"]),"different bounds")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==144 and actual["selected"]["retained"]==len(data["cases"])
            and all(p["retained"]+sum(p["stopped"].values())==p["crews"] for p in policies),
            "different replay")
    print("Verified",opened,"private openings ·",count,"revisions ·",len(policies),"policies")


def incremental(h,data):
    late = "reserve/draft/rivalsdraftchangedefender20-422"
    q = dict(view.DESIGN,where=dict(conflict=False))
    stream = Ledger()
    watch = stream.watch_patterns(**q)
    times = []

    def compare(w):
        return w.selected_match("plain","repeat",bounds=True)

    def append(k):
        row = h[k]
        start = perf_counter()
        stream.add(k,row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        answer = compare(watch)
        times.append((perf_counter()-start)*1e6)
        return answer

    for c in data["cases"]:
        for role in c["reserve"]["audits"].values():
            for pair in role.values():
                for k in pair:
                    key = "reserve/draft/"+k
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
