"""What an observer can conclude from selected facts at two independent cuts."""
from factory.rules import pairs, review_continuity

WATCH = [pairs, review_continuity]


def history():
    # The desk keeps no history of its own. Today's bindings cannot recreate
    # yesterday's ownership. Only reviewed stand-ins have both inputs so far.
    return iter(())


def answer(given):
    events = tuple(pairs.Fact(**event) for event in given["events"])
    bindings = tuple(pairs.Binding(**binding) for binding in given["bindings"])
    work = pairs.Journal("demo", "work", events[-1].seq, events, bindings)
    results = tuple(pairs.Inclusion(**result) for result in given["results"])
    writer = pairs.Writer("line", "writer", results, replaced_bases=tuple(given.get("replaced", ())))
    view = pairs.evaluate(work, writer, given.get("now", 0), landing_hold=given.get("hold", False))
    if given.get("continuity"):
        return dict(rounds=[review_continuity.summary(row, view["observedAt"]) for row in view["rounds"]],
                    checks=[[r["reason"], r["priority"]] for r in view["comingUp"]["rows"]])
    if given.get("short"):
        summary = view["comingUp"]
        return dict(hidden=summary["hidden"], rows=[
            [row["reason"], [item["round"] for item in row["members"]]] for row in summary["rows"]])
    return [dict(coverage=r["review"]["state"], integration=r["integration"]["state"], ready=r["ready"],
                 actions=[[a["owner"], a["reason"]] for a in r["actions"]],
                 batches=[len(batch["items"]) for seat in r["seats"] for batch in seat["returns"]])
            for r in view["rounds"]]
