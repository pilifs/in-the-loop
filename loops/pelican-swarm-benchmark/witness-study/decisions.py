"""Compare the same worker's opening and revised claims, votes and final choices."""
from collections import Counter
from quick import ballot, load, reports, result


def examine(index,rows):
    def code(k):
        return rows[k][1]["code"]

    totals,changes,cycles = Counter(),Counter(),Counter()
    early = []
    for c in index["cases"]:
        i = int(c["id"][-4:])-1
        truth = ballot(c)
        initial = []
        for a,role,n,k in reports(c):
            if n==1 and a==c["shown"]:
                initial.append(code(k))
            if n==1:
                other = code(k.replace(role+"1-",role+"2-"))
                totals[a,"repeat","unclear" if "?" in (other,code(k)) else
                       "same" if code(k)==other else "different"] += 1
        if initial[0]==initial[1]!="?":
            totals["shared peers agree",result(truth,initial[0])] += 1
        for x,s in zip(initial,("challenge","respond"),strict=True):
            y = code(f"awitness{s}0-{i}")
            changes[result(truth,x),result(truth,y)] += 1
        mediator = code(f"awitnesscheck0-{i}")
        state = result(truth,mediator)
        totals["mediator",c["shown"],state] += 1
        if mediator!="?" and mediator in initial:
            totals["mediator matches a shared peer",state] += 1
        def keep(n):
            votes = [code(f"awitness{s}{n}-{i}") for s in ("left","right","chair")]
            totals["start" if not n else "revision","unclear" if "?" in votes else
                   "split" if len(set(votes))>1 else "unanimous"] += 1
            return votes.count("KEEP")>=2

        start_brief = keep(0)
        count = truth.count("B")
        if "?" not in truth and count!=4:
            totals["less popular start" if start_brief!=(count>4) else "majority start",state] += 1
        final = c["final"]
        shape = rows[final][1]["identities"]
        start = last = shape[0 if start_brief else 1]
        cycles[len(shape)-2] += 1
        first_stop = None
        later_changes = 0
        for n,proposal in enumerate(shape[2:],1):
            vetoed = keep(n)
            changed = last!=proposal
            if not vetoed:
                last = proposal
            polls = [code(f"awitness{s}{n}-{i}") for s in ("critic","defender")]
            if first_stop is not None:
                later_changes += int(changed and not vetoed)
            if n<4 and first_stop is None and polls==["DONE","DONE"]:
                first_stop = (n,last)
            if n==4:
                fifth = "MORE" in polls
            totals["veto" if vetoed else "advance","different" if changed else "same"] += 1
            totals["poll",n,polls.count("MORE")] += 1
        end = c["order"][int(code(final)=="2")]=="end"
        if first_stop is not None:
            n,text = first_stop
            early.append((c["id"],n,fifth,later_changes,(last if end else start)!=text,code(f"witnessruling-{i}")))
        totals["changed before ballot"] += int(last!=start)
        totals["changed after ballot"] += int(end and last!=start)
        totals["supervisor",code(f"witnessruling-{i}")] += 1
    print("Both asked to stop before round four ·",len(early),"crews")
    print("Story · first joint stop · asked for fifth · later changes advanced · submitted text differs from stop · supervisor")
    for row in early:
        print(*row)
    print("These are observed later events. An earlier ballot would need new evidence.")
    print("Shared peer → same peer after author challenge")
    for (a,b),n in sorted(changes.items()):
        print(a,"→",b,n)
    print("Rounds completed",dict(sorted(cycles.items())))
    for label,n in totals.items():
        print(" · ".join(map(str,label)) if isinstance(label,tuple) else label,n)


if __name__=="__main__":
    examine(*load())
