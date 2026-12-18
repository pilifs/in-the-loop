"""What happened to the original requests after the two rivals were selected?"""
from collections import Counter
from quick import demands, load, reports, timeline


def outcome(c,rows,t):
    """Evaluate the same two positions throughout, even after a new bargain."""
    books = [c["prior"]["base"],*(k for _,_,_,k in reports(c)),*(r["edit"] for r in t["rounds"])]
    labels = dict(zip(books,rows[c["final"]][1]["scenes"].split("+"),strict=True))
    original = labels[books[0]]
    x,y = c["prior"]["target"],c["prior"]["protect"]

    def mark(k):
        if "-" in (original,labels[k]) or "?" in (x,y):
            return "?"
        a,b = int(x)-1,int(y)-1
        moved = labels[k][a]!=original[a]
        kept = labels[k][b]==original[b]
        if x==y:
            return "C" if moved else "P"
        return "B" if moved and kept else "C" if moved else "P" if kept else "-"

    def any_match(keys):
        replies = [demands(c,rows[k][1]) for k in keys]
        if any(all(pair) for pair in replies):
            return "yes"
        return "?" if any(None in pair for pair in replies) else "no"

    return dict(shared=any_match(t["shared"]),reserve=any_match(t["withheld"]),
                start=mark(t["start"]),submitted=mark(t["submitted"]),
                proposals="".join(mark(r["edit"]) for r in t["rounds"]),
                winners="".join(mark(r["last"]) for r in t["rounds"]))


def study(index,rows):
    totals,steps,paths = Counter(),Counter(),Counter()
    print("C change only · P protection only · B both · - neither · ? unknown")
    print("Story / shared match / sealed match / starting book / proposals / winners / submission")
    for c in index["cases"]:
        t = timeline(c,rows)
        result = outcome(c,rows,t)
        n = len(t["rounds"])
        totals["rounds",n] += 1
        totals["winning worker","critic" if t["start"]==t["shared"][0] else "defender"] += 1
        totals["submitted",t["pick"],"different" if t["different"] else "starting text"] += 1
        totals["recommendation",t["ruling"]] += 1
        totals["opening split",set(t["opening"][:2])=={"KEEP","TAKE"}] += 1
        for r in t["rounds"]:
            steps["rewrites"] += 1
            steps["veto"] += r["veto"]
            steps["changed text accepted"] += not r["veto"] and not r["same"]
            steps["same text accepted"] += not r["veto"] and r["same"]
            steps["peers split"] += set(r["votes"][:2])=={"KEEP","TAKE"}
            steps["mediator kept after split"] += set(r["votes"][:2])=={"KEEP","TAKE"} and r["veto"]
            steps["both want more"] += r["poll"]==("MORE","MORE")
            steps["same position held and insisted"] += (r["protect"]==r["change"]!="?" and
                                                          (r["pledge"],r["counter"])==("HOLD","INSIST"))
        if n==7:
            totals["at cap",*t["rounds"][-1]["poll"]] += 1
        early = any(r["poll"]==("DONE","DONE") for r in t["rounds"][:3])
        if early:
            totals["early joint stop",] += 1
            totals["still requested fifth",] += n>4
        x,y = c["prior"]["target"],c["prior"]["protect"]
        group = "same spread" if x==y else "different spreads"
        paths[group,result["start"],result["winners"][-1],result["submitted"]] += 1
        if x!=y and (result["shared"],result["reserve"])==("no","yes"):
            print(c["id"],*(result[k] for k in ("shared","reserve","start","proposals","winners","submitted")))
    print("All rounds",dict(steps))
    for key,n in sorted(totals.items()):
        print(*key,n)
    print("Original requests · opening winner → last round winner → blind submission")
    for key,n in sorted(paths.items()):
        print(*key,n)


if __name__=="__main__":
    study(*load())
