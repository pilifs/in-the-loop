"""Where would another worker question matter before the new vote binds?

Scope by the old decision first. Count when the mediator decided a split
against their own memo. Compare readings on both available books, including
the rejected one. Neither a recusal nor another answer is simulated here.
"""
from collections import Counter
from pathlib import Path
import sys


def majority(h, keys):
    ballots = [h["charter/grade/"+k]["facts"] for k in keys]
    if len(ballots)!=3 or len({v["reader"] for v in ballots})!=3:
        raise ValueError("expected three different seats")
    votes = [v.get("yes") for v in ballots]
    return next((v for v in (True,False) if votes.count(v)>=2),None)


def preference(readings):
    if None in readings:
        return "unresolved"
    if readings[0]==readings[1]:
        return "tie"
    return "KEEP" if readings[0] else "TAKE"


def pelican(h, data, question):
    print("Pelican", h.revision)
    print("Original comparison and hidden rereading · a YES majority on just one book")
    outcomes, tie_breaks = Counter(), Counter()
    cases, conflicts = Counter(), Counter()
    for c in data["cases"]:
        if "charter" not in c:
            continue
        t = c["charter"]
        old = "KEEP" if t["old"]==t["base"] else "TAKE"
        cases[old] += 1
        books = [t["base"], t["proposal"]]
        ratings = [[majority(h, t[group][k]) for k in books] for group in ("grades","repeat")]
        first, second = map(preference, ratings)
        copy = t["identities"][0]==t["identities"][1]
        outcomes[copy,first,second] += 1
        for a in ("marks","notes"):
            r = t[a][0]
            memo,left,right,chair = [h["post/"+r[s]]["facts"]["code"] for s in ("memo","left","right","chair")]
            winner = "KEEP" if (left,right,chair).count("KEEP")>=2 else "TAKE"
            chosen = books.index(r["last"])
            if winner != ("TAKE" if chosen else "KEEP"):
                raise ValueError("choice differs from recorded majority")
            fields = h[f"charter/reopen/{a}/{c['id']}"]["facts"]
            if [fields.get(k) for k in ("majority","repeat")] != [votes[chosen] for votes in ratings]:
                raise ValueError("reading belongs to another submission")
            if "?" in (memo,left,right,chair):
                label = "unclear"
            elif left==right:
                label = "peers agreed"
            elif memo==chair:
                label = "split, chair followed memo"
            else:
                label = "split, chair reversed memo"
            tie_breaks[old,a,label] += 1
            if label!="unclear" and memo!=winner:
                conflicts[old,a,label] += 1
            if c["id"] in ("story-0718","story-0848","story-0086","story-0901","story-0927"):
                print(c["id"],a,"old",old,"· memo and three votes",memo,left,right,chair,
                      "· chose",winner,"· only YES",first,second,"· same text",copy)
    print("Prior decisions",dict(cases))
    print("Same text, original, repeated",dict(sorted(outcomes.items())))
    print("Prior decision, arm, result",dict(sorted(tie_breaks.items())))
    print("Crew chose against memo",dict(sorted(conflicts.items())))
    print("Prior TAKE only · both rereadings in Marks, Notes order")
    focus = dict(question,where=dict(step="reopen",prior_keep=False),measure="repeat")
    result = h.watch_patterns(**focus).sensitivity(["majority","same_text"])
    print("Cases",result["cases"],"other readings excluded",result["excluded"],"unknown",result["unknown"])
    for row in result["cells"]:
        again, before, same = row["values"]
        print(row["cases"],"repeat",again,"original",before,"same text",same[0],row["example"]["story"])


def pool():
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool",h.revision)
    watch = h.watch_patterns(kind="reading",by=["lookup"],arm="arm",
                             arms=["selected","repeat","status"],measure="parent")
    counts = Counter()
    for cell in watch.sensitivity(["seen","attached"])["cells"]:
        recommendation, finding, attached = cell["values"]
        if None in recommendation+finding+attached:
            counts["incomplete"] += cell["cases"]
            continue
        # Ask which field moved relative to BOTH unchanged readings.
        if recommendation[0]!=recommendation[1] or finding[0]!=finding[1]:
            label = "unchanged requests already differed in response"
        else:
            label = ("status added" if attached[2] else "same request",
                     "recommendation changed" if recommendation[0]!=recommendation[2] else "same recommendation",
                     "finding changed" if finding[0]!=finding[2] else "same finding")
        counts[label] += cell["cases"]
        print(cell["example"]["lookup"],cell["cases"],label,recommendation,finding)
    print("Planned lookups",sum(counts.values()),dict(counts))


if __name__=="__main__":
    from review import load, QUESTION
    pelican(*load(),QUESTION)
    pool()
