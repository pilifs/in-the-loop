"""How often did reopening a ballot coincide with correcting a mistake?"""
from collections import Counter
from quick import load, report


def examine(index,rows):
    def code(k):
        return rows[k][1]["code"]
    totals = Counter()
    outcomes = Counter()
    errors = Counter()
    probes = Counter()
    rounds = Counter()
    for c in index["cases"]:
        i = int(c["id"][-4:])-1
        r = report(c,rows)
        count = r["count"]
        for a in ("raw","named"):
            u,v = map(code,r["audits"][a])
            if "?" not in (u,v):
                totals[a,"different copies"] += int(u!=v)
            if count is not None:
                for value in (u,v):
                    if value!="?":
                        errors[a,abs(int(value)-count)] += 1
        outcomes[c["shown"],r["issued"],r["checked"]] += 1
        for j in (1,2):
            value = code(f"arecountcount{j}0-{i}")
            status = "unclear" if count is None or value=="?" else "exact" if int(value)==count else "miss"
            probes[code(f"arecountseek{j}0-{i}"),status] += 1
        pair = [code(f"arecountcount{j}0-{i}") for j in (1,2)]
        if pair[0]==pair[1] and pair[0]!="?" and count is not None:
            totals["peers agreed","exact" if int(pair[0])==count else "miss"] += 1
        def keep(n):
            return sum(code(f"arecount{s}{n}-{i}")=="KEEP" for s in ("left","right","chair"))>=2
        if count is not None and count!=4:
            totals["less popular start" if keep(0)!=(count>4) else "majority start",r["checked"]] += 1
        _,row = rows[c["final"]]
        shape = row["identities"]
        start = latest = shape[0 if keep(0) else 1]
        rounds[len(shape)-2] += 1
        for j,edit in enumerate(shape[2:],1):
            vetoed = keep(j)
            totals["veto" if vetoed else "advance","same" if latest==edit else "different"] += 1
            if not vetoed:
                latest = edit
            if j==len(shape)-2:
                requested = sum(code(f"arecount{s}{j}-{i}")=="MORE" for s in ("critic","defender"))
                totals["requests at last poll",j,requested] += 1
        end = c["order"][int(row["code"]=="2")]=="end"
        totals["changed before ballot"] += int(latest!=start)
        totals["changed after ballot"] += int(end and latest!=start)
        totals["recommend",code(f"recountruling-{i}")] += 1
    print("Issued → recount · True is exact, False a miss and None unclear")
    for group,n in outcomes.items():
        print(*group,"·",n)
    print("Absolute error in votes",dict(sorted(errors.items())))
    print("Peer retrieval and count",dict(probes))
    print("Rounds completed",dict(sorted(rounds.items())))
    for label,n in totals.items():
        print(label,n)


if __name__=="__main__":
    examine(*load())
