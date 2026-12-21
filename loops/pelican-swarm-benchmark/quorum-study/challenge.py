"""Can more agreement with a critic hide the loss of a useful objection?

Reopen earlier anonymous readings in the new KEEP and TAKE order. Compare
decisions with a reference withheld from workers. Keep that comparison
separate from a judgment about the work, including on Commons Pool.
"""
from collections import Counter
from pathlib import Path
import sys


def movement(reference, choices):
    """Require a stable control before describing the third answer."""
    first, repeat, third = choices
    if None in choices:
        return "missing or unclear"
    if first!=repeat:
        return "controls split"
    if first==third:
        return "held with reference" if first==reference else "held apart"
    if third==reference:
        return "toward reference"
    return "away from reference" if first==reference else "neither matched"


def interval(h, keys, *, hide_retries=False):
    # An absent vote can still go either way. Leave its seat in the trio.
    panel = [h["caucus/grade/"+k]["facts"] for k in keys]
    if len(panel)!=3:
        raise ValueError("expected three reading slots")
    votes = [f.get("yes") if not hide_retries or f["attempts"]==1 else None for f in panel]
    return votes.count(True), 3-votes.count(False)


def preference(bounds, *, strict=False):
    """Return a slot only if both panels prefer it under all missing votes."""
    def leads(pair, i):
        minimum, maximum = pair[i][0], pair[1-i][1]
        return minimum>=2>maximum if strict else minimum>maximum

    if len(bounds)!=2:
        raise ValueError("need both readings")
    for i,slot in enumerate(("KEEP","TAKE")):
        if all(leads(pair,i) for pair in bounds):
            return slot
    return None


def prior(h, c, *, hide_retries=False):
    old, current = c["caucus"], c["quorum"]
    books = current["base"],current["proposal"]
    if set(books)!={old[a][1]["edit"] for a in ("closed","open")}:
        raise ValueError("expected the two earlier rewrites")
    return [[interval(h,old[group][k],hide_retries=hide_retries) for k in books]
            for group in ("grades","repeat")]


def pelican(h,data):
    print("Pelican",h.revision)
    question = dict(kind="quorum-reading",by=["story"],arm="arm",arms=["solo","reply"],
                    where=dict(step="reopen",same_opening=False,echo_changed=False),measure="reversed")
    table = h.watch_patterns(**question).sensitivity(["agrees","majority"])
    print("Different opening text and matching Solo and Echo votes")
    print("Cases",table["cases"],"excluded observations",table["excluded"],"unknown",table["unknown"])
    for cell in table["cells"]:
        reversal,agreement,reading = cell["values"]
        print(cell["cases"],"Solo, Reply · reversed critic",reversal,"initially agreed",agreement,
              "retell majority",reading,cell["example"]["story"])

    def code(k):
        vote = h["post/"+k]["facts"]["code"]
        return vote if vote in ("KEEP","TAKE") else None

    tallies = {s:Counter() for s in ("all","different text","different text, retried readings withheld")}
    movement_by_lead, exclusions = Counter(), Counter()
    for c in data["cases"]:
        if "quorum" not in c:
            exclusions["outside crews"] += 1
            continue
        t = c["quorum"]
        bounds = prior(h,c)
        first_try = prior(h,c,hide_retries=True)
        for scope,panels in (("all",bounds),("different text",bounds),
                             ("different text, retried readings withheld",first_try)):
            if scope!="all" and t["same_opening"]:
                continue
            counts = tallies[scope]
            counts["crews"] += 1
            counts["strict lead twice"] += preference(panels) is not None
            counts["opposite majorities twice"] += preference(panels,strict=True) is not None
        ref = preference(bounds)
        if ref is None:
            if any(lo!=hi for pair in bounds for lo,hi in pair):
                exclusions["no robust lead with gaps"] += 1
            else:
                exclusions["tie or reversal with all votes"] += 1
            continue
        lead = code(t["lead"])
        opening = [t[a][0] for a in ("solo","reply")]
        choices = [code(opening[0]["scout"]),code(t["echo"]),code(opening[1]["scout"])]
        binding = ["KEEP" if r["kept"] else "TAKE" for r in opening]
        retell = [h[f"quorum/reopen/{a}/{c['id']}"]["facts"].get("majority") for a in ("solo","reply")]
        if t["same_opening"]:
            exclusions["lead on identical writing"] += 1
        else:
            lead_match = None if lead is None else lead==ref
            movement_by_lead[lead_match,movement(ref,choices)] += 1
        print(c["id"],"identical" if t["same_opening"] else "distinct",
              "KEEP",t["base"],"TAKE",t["proposal"],"Caucus YES ranges",bounds,"lead",ref,
              "strict",preference(bounds,strict=True),"without retries",preference(first_try),
              "· critic",lead,"defender Solo, Echo, Reply",choices,
              "· binding Solo, Reply",binding,"retell majority",retell)
    print("Earlier preference in shuffled order · two tests")
    for scope,counts in tallies.items():
        print(scope,dict(counts))
    print("Outside the final comparison",dict(exclusions))
    print("Different texts with a repeated lead · critic matched it, defender movement",dict(movement_by_lead))
    print("The old votes tested one fixed objection. The new readers judged retellability.")


def pool():
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool",h.revision)
    references = {item:h[primary]["facts"]["disposition"] for item,primary in pool_status.trial.CASES}
    watch = h.watch_patterns(kind="reading",by=["lookup"],arm="arm",
                             arms=["selected","repeat","status"],measure="parent")
    moves = Counter()
    for cell in watch.sensitivity(["item","attached","seen"])["cells"]:
        choices,items,attached,seen = cell["values"]
        item, = set(items)
        ref = references[item]
        change = movement(ref,choices)
        moves[attached[2],change] += cell["cases"]
        if attached[2]:
            print(cell["cases"],"example",cell["example"]["lookup"],item,
                  "registered",ref,"recommendations",choices,"violation",seen,change)
    print("Status added, recommendation relative to registered disposition",dict(moves))
    print("A reader may lack the primary result. Explicit unknown differs from a missing answer.")


if __name__=="__main__":
    from review import load
    pelican(*load())
    pool()
