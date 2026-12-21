"""Replay the appeal rule, preservation of passing texts and minimum finalist debate."""
from itertools import product

RULES = ("either", "miss", "fix", "both", "never")


def replay(data, reopen="either", preserve=False, minimum=2):
    """Stop each election or winning thread at its first unobserved reply.

    Every proposed reopening is a subset of the observed rule. Preserve
    changes the text supplied to the election only if a repair lost a pass.
    Even an identical text need not leave the later discussion unchanged.
    """
    if (reopen not in RULES or type(preserve) is not bool
            or type(minimum) is not int or minimum not in range(1,6)):
        raise ValueError("unknown debate policy")
    events, cases = data["events"], data["cases"]
    affected, stops, stories = {}, {}, []
    for i,c in enumerate(cases):
        old = c["chosen"]
        miss = not events[old]["check"]["passed"]
        fix = c["appeal"] == "FIX"
        use = {"either":miss or fix, "miss":miss, "fix":fix,
               "both":miss and fix, "never":False}[reopen]
        proposed = f"revise5-{i}" if use else old
        kept = preserve and use and not miss and not events[proposed]["check"]["passed"]
        if kept:
            proposed = old
        recorded = f"revise5-{i}" if c["reopened"] else old
        election = next(k for k in c["events"] if events[k]["stage"]=="advance")
        changed = proposed != recorded and not events[recorded]["check"]["identical"]
        if changed:
            affected.setdefault(election,[]).append(c["id"])
        stories.append(dict(story=c["id"], recorded=recorded, proposed=proposed, election=election,
                            reopen=use, saved=c["reopened"] and not use, preserved=kept, changed=changed,
                            passed=events[proposed]["check"]["passed"]))

    # Elections consume text only. The next worker sees the debate too.
    for i,(c,row) in enumerate(zip(cases,stories,strict=True)):
        if not c["selected"]:
            continue
        k = row["election"]
        if k in affected:
            stops[k] = dict(needs="election", stories=affected[k])
            continue
        if row["saved"]:
            stops[f"attack6-{i}"] = dict(needs="different history", stories=[c["id"]])
            continue
        for n in range(6,11):
            vote = f"settle{n}-{i}"
            if vote not in events:
                stops[f"attack{n}-{i}"] = dict(needs="another debate", stories=[c["id"]])
                break
            if n == 10 or (n-5 >= minimum and events[vote]["code"] != "AGAIN"):
                last = row["final"] = f"revise{n}-{i}"
                row["final_passed"] = events[last]["check"]["passed"]
                if last != c["last"]:
                    stops[f"inquire-{i}"] = dict(needs="supervisor question", stories=[c["id"]])
                break
    totals = dict(rule=reopen,preserve=preserve,minimum=minimum,
                  election_passes=sum(r["passed"] for r in stories),
                  known_finals=sum("final" in r for r in stories),
                  final_passes=sum(r.get("final_passed",False) for r in stories),
                  elections=len(affected), first_stops=len(stops),
                  **{k:sum(r[k] for r in stories) for k in ("reopen","saved","preserved","changed")})
    return dict(revision=data["revision"], selected=totals, unsupported=stops, stories=stories)


def compare(data, *args):
    result = replay(data, *args)
    result["policies"] = [replay(data,*params)["selected"]
                          for params in product(RULES,(False,True),range(1,6))]
    return result
