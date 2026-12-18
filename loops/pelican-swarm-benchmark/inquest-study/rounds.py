"""Did the same two peers who asked to stop later request another round?"""
from collections import Counter
from quick import load, PEERS


def study(index,rows):
    counts,stops,votes = Counter(),Counter(),Counter()
    early = []
    mediation = Counter()
    for c in index["cases"]:
        story,final = c["id"],c["final"]
        i = int(story[-4:])-1
        shape = rows[final][1]["identities"]

        def code(k):
            return rows[k][1]["code"]

        def turn(s,n):
            return code(f"ainquest{s}{n}-{i}")

        def veto(n):
            choices = [turn(s,n) for s in ("left","right","chair")]
            state = "unclear" if "?" in choices else "split" if len(set(choices))>1 else "unanimous"
            votes["rewrite" if n else "opening",state] += 1
            if n and state=="split":
                role = ("breaks peer tie" if choices[0]!=choices[1] else "dissents from both")
                mediation[n,role,choices[2]] += 1
            return choices.count("KEEP")>=2

        start = current = shape[0 if veto(0) else 1]
        first = None
        later = 0
        rounds = len(shape)-2
        for n,proposal in enumerate(shape[2:],1):
            keep = veto(n)
            changed = current!=proposal
            counts["vetoed" if keep else "advanced","different" if changed else "identical"] += 1
            if not keep:
                current = proposal
                if first and changed:
                    later += 1
            peers = [turn(p,n) for p in PEERS]
            counts[n,peers.count("MORE")] += 1
            if n<4 and first is None and peers==["DONE","DONE"]:
                first = n,current
            if n==4:
                fifth = "MORE" in peers
        submitted = current if c["order"][int(code(final)=="2")]=="end" else start
        ruling = code(f"inquestruling-{i}")
        if first:
            n,at_stop = first
            early.append((story,n,fifth,later,submitted!=at_stop,ruling))
        stops[rounds] += 1
        counts["supervisor",ruling] += 1
        counts["last differs from start"] += current!=start
        counts["submission differs from start"] += submitted!=start
    print("Both asked to stop before round four ·",len(early),"crews")
    print("Story · first joint stop · asked for fifth · later changes advanced · submitted text differs from stop · supervisor")
    for row in early:
        print(*row)
    print("Later requested another round",sum(e[2] for e in early))
    print("Different submission",sum(e[4] for e in early))
    print("An earlier ballot needs a new observation.")
    print("Rounds completed",dict(sorted(stops.items())))
    for end in sorted({4,max(stops)}):
        print(f"Through round {end} · mediator votes on split decisions")
        for role in ("breaks peer tie","dissents from both"):
            print(role,*[f"{vote} {sum(mediation[n,role,vote] for n in range(1,end+1))}"
                         for vote in ("KEEP","TAKE")])
    for label,n in [*votes.items(),*counts.items()]:
        print(" · ".join(map(str,label)) if isinstance(label,tuple) else label,n)


if __name__=="__main__":
    study(*load())
