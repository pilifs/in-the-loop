"""Vary crew stopping rules and candidate selection on recorded ballots alone."""
from itertools import product

CAP = (5,4,3)
EXTEND = ("either","both","clear")
RULE = ("shortlist","first","reverse","majority","unanimous")


def select(ballots, rule):
    """A tie or uncertain diagnostic leaves the three-way decision in place."""
    original = ballots["shortlist"]["pick"] or ballots["shortlist"]["order"][0]
    if rule=="shortlist":
        return original
    if rule in ("first","reverse"):
        return ballots[rule]["pick"] or original
    votes = [ballots[s]["pick"] for s in ("first","repeat","reverse","again")]
    for arm in ("open","hold"):
        if votes.count(arm)>=(3 if rule=="majority" else 4):
            return arm
    return original


def replay(data, cap=5, extend="either", rule="shortlist"):
    """Keep all five votes, changing only which candidate a supervisor receives."""
    if type(cap) is not int or cap not in CAP or extend not in EXTEND or rule not in RULE:
        raise ValueError("unknown forum policy")
    if data["interrupted"]:
        raise ValueError("needs a completed forum")
    stories, unsupported = [], {}
    for i,c in enumerate(data["cases"]):
        if "forum" not in c:
            continue
        f = c["forum"]
        row = dict(story=c["id"],actual=f["chosen"],versions={"base":f["base"]},rounds={})
        stories.append(row)
        changed = False
        for arm,rounds in f["branches"].items():
            for r in rounds:
                votes = (r["left"],r["right"])
                more = dict(either="MORE" in votes, both=votes==("MORE","MORE"),
                            clear=votes!=("DONE","DONE"))[extend]
                row["rounds"][arm] = r["n"]
                if r["n"]>=3 and (r["n"]==cap or not more):
                    row["versions"][arm] = r["edit"]
                    changed |= r["again"]
                    break
                if not r["again"]:
                    row["needs"] = "debate"
                    unsupported[f"{arm}press{r['n']+1}-{i}"] = c["id"]
        if "needs" in row:
            continue
        if changed:
            # Earlier complete manuscripts exist. No reader saw the
            # proposed lineup. All five independent ballots need replies.
            for vote in f["ballots"].values():
                unsupported[vote["id"]] = c["id"]
            row["needs"] = "ballots"
            continue
        choice = row["choice"] = select(f["ballots"],rule)
        row["passed"] = data["events"][row["versions"][choice]]["check"]["passed"]
        if choice != f["chosen"]:
            row["needs"] = "supervisor"
            unsupported[f"forumgrill-{i}"] = c["id"]
        else:
            row["ruling"] = f["ruling"]
    summary = dict(cap=cap,extend=extend,rule=rule,
                   observed_rounds=sum(sum(row["rounds"].values()) for row in stories),
                   new_debate_stories=sum(row.get("needs")=="debate" for row in stories),
                   new_ballot_sets=sum(row.get("needs")=="ballots" for row in stories),
                   new_supervisors=sum(row.get("needs")=="supervisor" for row in stories),
                   selected=sum("choice" in row for row in stories),
                   passed=sum(row.get("passed",False) for row in stories),
                   reusable=sum("ruling" in row for row in stories),
                   yes=sum(row.get("ruling")=="YES" for row in stories))
    return dict(revision=data["revision"],selected=summary,stories=stories,unsupported=unsupported)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*opts)["selected"] for opts in product(CAP,EXTEND,RULE)]
    return result
