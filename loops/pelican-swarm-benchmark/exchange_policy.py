"""Replay one crew at a time, holding its other inputs and ballot shuffles fixed."""
from itertools import product

VOTES = ("assigned", "echo", "opposite", "first", "repeat", "reverse", "again")
RULES = ("either", "both", "clear")
CAP = (2, 3, 4, 5)


def sources(step, vote):
    result = {}
    for speaker, assigned in step["used"].items():
        if vote == "assigned":
            slot = assigned
        elif vote == "echo":
            slot = {"first": "repeat", "reverse": "again"}[assigned]
        elif vote == "opposite":
            slot = {"first": "reverse", "reverse": "first"}[assigned]
        else:
            slot = vote
        result[speaker] = step["votes"][speaker][slot]
    return result


def replay(data, vote="assigned", rule="either", cap=4, disclose=False):
    """Change dispatch only, or also replace the pair shown at each consulted gate."""
    if (vote not in VOTES or rule not in RULES or type(cap) is not int
            or cap not in CAP or type(disclose) is not bool):
        raise ValueError("unknown exchange policy")
    stories, unsupported = [], {}
    events = data["events"]
    for i, c in enumerate(data["cases"]):
        if "exchange" not in c:
            continue
        x = c["exchange"]
        row = dict(story=c["id"], branch=x["branch"], observed=len(x["rounds"]), gates=[])
        stories.append(row)
        for step in x["rounds"]:
            n = row["rounds"] = step["n"]
            if n < 2:
                continue
            changed = False
            if n == cap:
                again = False
                row["limit"] = n
            else:
                selected = sources(step, vote)
                actual = sources(step, "assigned")
                codes = {s: events[k]["code"] for s, k in selected.items()}
                pair = list(codes.values())
                again = {"either": "MORE" in pair, "both": pair.count("MORE") == 2,
                         "clear": pair.count("DONE") < 2}[rule]
                changed = disclose and selected != actual
                row["gates"].append(dict(round=n, recorded=actual, selected=selected,
                                         codes=codes, observed=step["again"], again=again))
            if again:
                if step["again"] and not changed:
                    continue
                row.update(needs="debate", next=f"xobject{n+1}-{i}",
                           why="Different worker ledger" if changed else "No further recorded debate")
            elif step["again"]:
                # Even a repeated winner occupies its own slot in the anonymous ballot.
                row.update(needs="ballot", next=x["final"], why="Fewer entries on the final ballot")
            else:
                # The blind reader sees only manuscripts. The supervisor also sees the discussion.
                row.update(chosen=x["last"], passed=events[x["last"]]["check"]["passed"])
                if changed:
                    row.update(needs="supervisor", next=f"exchangegrill-{i}", why="Different worker ledger")
                else:
                    row["ruling"] = x["ruling"]
            if "next" in row:
                unsupported[row["next"]] = c["id"]
            break
    summary = dict(vote=vote, rule=rule, cap=cap, disclose=disclose,
                   supported_rounds=sum(s["rounds"] for s in stories),
                   new_debates=sum(s.get("needs") == "debate" for s in stories),
                   new_ballots=sum(s.get("needs") == "ballot" for s in stories),
                   new_supervisors=sum(s.get("needs") == "supervisor" for s in stories),
                   reusable=sum("ruling" in s for s in stories),
                   yes=sum(s.get("ruling") == "YES" for s in stories),
                   passed=sum(s.get("passed", False) for s in stories))
    return dict(revision=data["exchange"], stories=stories, unsupported=unsupported, selected=summary)


def compare(data, vote="assigned", rule="either", cap=4, disclose=False):
    result = replay(data, vote, rule, cap, disclose)
    result["policies"] = [replay(data, *settings, disclose)["selected"]
                          for settings in product(VOTES, RULES, CAP)]
    return result


def scenarios(data):
    """Precompute offline choices. Share identical per-story paths across policies."""
    paths, settings = {}, []
    for args in product(VOTES, RULES, CAP, (False, True)):
        output = replay(data, *args)
        route = {}
        for row in output["stories"]:
            gates = [(g["round"], g["selected"]["critic"], g["selected"]["defender"], g["again"])
                     for g in row["gates"]]
            fields = {k: row[k] for k in ("rounds", "needs", "next", "why", "limit") if k in row}
            key = tuple(fields.items()), tuple(gates)
            if key not in paths:
                paths[key] = (len(paths), dict(fields, gates=gates))
            route[row["story"]] = paths[key][0]
        settings.append(dict(output["selected"], route=route))
    return dict(paths=[path for _, path in paths.values()], settings=settings)
