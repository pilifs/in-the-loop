"""Change the editorial rule over fixed replies. Stop before an unsupported election."""
from itertools import product

RULES = ("forward","reverse","same","agreement","bare","recall")


def tally(data, unchanged, changed, guard):
    events = data["events"]
    if unchanged not in RULES or changed not in RULES or type(guard) is not bool:
        raise ValueError("unknown editorial rule")
    for i,c in enumerate(data["cases"]):
        rule = unchanged if c["word"]==c["old"] else changed
        def vote(stage):
            e = events[f"{stage}-{i}"]
            return "?" if e["code"]=="?" else events[e["parents"][int(e["code"])-1]]["stage"]

        if rule=="agreement":
            # Require three votes for Recall, treating an unresolved vote as no agreement.
            pick = "recall" if all(vote(s)=="recall" for s in ("forward","reverse","same")) else "bare"
        elif rule in ("bare","recall"):
            pick = rule
        else:
            side = vote(rule)
            pick = "bare" if side=="?" else side
        def passes(stage):
            return events[f"{stage}-{i}"]["check"]["passed"]
        other = "recall" if pick=="bare" else "bare"
        protected = guard and not passes(pick) and passes(other)
        pick = other if protected else pick
        moved = c["pick"] != pick
        distinct = c["identities"][0]!=c["identities"][2]
        election = next(k for k in c["events"] if events[k]["stage"]=="shortlist")
        yield dict(story=c["id"],source=f"{pick}-{i}",recorded=f"{c['pick']}-{i}",
                   passed=passes(pick),protected=protected,moved=moved,text_changed=moved and distinct,
                   election=election)


def report(data, unchanged="forward", changed="forward", guard=False):
    def count(u,n,g,rows):
        affected = {r["election"] for r in rows if r["text_changed"]}
        return dict(unchanged=u,changed=n,guard=g,new_ballots=len(affected),
                    **{k:sum(r[k] for r in rows) for k in ("passed","protected","moved","text_changed")})
    rows = list(tally(data,unchanged,changed,guard))
    unsupported = {}
    for row in rows:
        if row["text_changed"]:
            unsupported.setdefault(row["election"],[]).append(row["story"])
    return dict(revision=data["revision"],selected=count(unchanged,changed,guard,rows),
                stories=rows,unsupported=unsupported,
                policies=[count(u,n,g,list(tally(data,u,n,g))) for u,n,g in product(RULES,RULES,(False,True))])
