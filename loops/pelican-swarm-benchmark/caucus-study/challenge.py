"""Does a change in what one peer votes identify a change worth examining?

Compare the old and repeated peer votes, the preliminary majority and the
subsequent binding vote. Recut the cases by an outside criterion using
only the two original submissions. Compare two fields in Pool separately.
"""
from collections import Counter
from pathlib import Path
import sys


def changed_only_on_third(values):
    first,repeat,third = values
    return None if None in values else first==repeat!=third


def objection(h,t):
    """Prefer one book only when each reading distinguishes the books the same way."""
    def majority(keys):
        votes = [h["caucus/grade/"+k]["facts"].get("yes") for k in keys]
        return next((v for v in (True,False) if votes.count(v)>=2),None)

    pairs = [tuple(majority(t[group][book]) for book in (t["base"],t["proposal"]))
             for group in ("grades","repeat")]
    if any(None in pair for pair in pairs):
        return "incomplete"
    if pairs[0]!=pairs[1] or pairs[0][0]==pairs[0][1]:
        return "no stable preference"
    return "KEEP" if pairs[0][0] else "TAKE"


def guaranteed(votes):
    """Count only explicit two-vote support when checking an incomplete majority."""
    return next((v for v in ("KEEP","TAKE") if votes.count(v)>=2),None)


def retry_check(h,data):
    """Hide selected votes that needed a retry, then hide dependent mediator votes too."""
    scopes = {name:Counter() for name in ("recorded","no binding retries in crew","hide retried votes",
                                        "also hide dependent votes")}
    retry_paths,failures = Counter(),Counter()
    examples = {}
    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        old = "KEEP" if t["old"]==t["base"] else "TAKE"
        retried,observed,held,dependent = [],[],[],[]
        for arm in ("closed","open"):
            r = t[arm][0]
            observed.append("KEEP" if r["kept"] else "TAKE")
            remaining = []
            for stage in ("left","right","chair"):
                key = r[stage]
                vote = h["post/"+key]["facts"]
                remaining.append(vote["code"] if vote["attempts"]==1 else None)
                if vote["attempts"]==1:
                    continue
                retried.append((arm,stage))
                runs = [h[f"caucus/{key}/{n}"] for n in range(1,vote["attempts"]+1)]
                for first,second in zip(runs,runs[1:]):
                    f,g = first["facts"],second["facts"]
                    if (f["selected"] or g["bytes"]<=f["bytes"] or
                        not any(rel=="retry" and prev==first["id"] for rel,prev,*_ in second["links"])):
                        raise ValueError("missing failed input or corrective suffix")
                    failures[arm,stage,f["state"],g["bytes"]-f["bytes"]] += 1
                if not runs[-1]["facts"]["selected"]:
                    raise ValueError("missing selected reply")
            held.append(guaranteed(remaining))
            # Withholding a peer reply also removes an input to the third vote.
            if None in remaining[:2]:
                if data["events"][r["chair"]]["parents"][-2:]!=[r["left"],r["right"]]:
                    raise ValueError("expected the two peer handoffs")
                remaining[2] = None
            dependent.append(guaranteed(remaining))
        if bool(retried)!=t["retried"]:
            raise ValueError("different retry group")
        for name,results in (("recorded",observed),("no binding retries in crew",observed),
                             ("hide retried votes",held),("also hide dependent votes",dependent)):
            if retried and name=="no binding retries in crew":
                continue
            scopes[name]["unresolved" if None in results else tuple(v!=old for v in results)] += 1
        if retried:
            group = (tuple(retried),None in held,None in dependent)
            retry_paths[group] += 1
            examples.setdefault(group,c["id"])
    print("Binding failures by branch, role, state and added bytes",dict(failures))
    for group,count in retry_paths.items():
        roles,unclear,downstream = group
        print(count,"crews retried",roles,"unresolved hiding retries",unclear,
              "also hiding dependent votes",downstream,"example",examples[group])
    print("Binding reversals from Marks in Closed, Open order · majority arithmetic only")
    for name,counts in scopes.items():
        print(name,sum(counts.values()),dict(counts))
    print("Even a settled majority cannot supply the missing reply to the next worker.")


def pelican(h,data,question,switches):
    print("Pelican",h.revision)
    retry_check(h,data)
    votes = h.watch_patterns(**switches).agreements()
    print("Marks, Closed and Open by story and role",votes["agreements"],votes["cases"])
    focus = dict(question,where=dict(step="reopen",turncoat=True))
    narrow = h.watch_patterns(**focus).sensitivity(["critic_changed","defender_changed","reversed"])
    print("Earlier split decided against memo",narrow["cases"],
          "excluded observations",narrow["excluded"],"unknown",narrow["unknown"])
    for cell in narrow["cells"]:
        print(cell["cases"],dict(zip(narrow["measures"],cell["values"])),cell["example"]["story"])

    overlap,paths,hard = Counter(),Counter(),Counter()
    changed_peers = set()
    changed_majorities = set()
    def code(k):
        v = h["post/"+k]["facts"]["code"]
        return v if v in ("KEEP","TAKE") else None

    for c in data["cases"]:
        if "caucus" not in c:
            continue
        t = c["caucus"]
        rounds = [t[a][0] for a in ("closed","open")]
        trios = [tuple(map(code,t["original"]))]
        trios.extend(tuple(code(r[s]) for s in ("scout","guard","judge")) for r in rounds)
        if any(None in trio for trio in trios):
            overlap["unclear"] += 1
            continue
        peers = list(zip(*trios))[:2]
        switched = any(map(changed_only_on_third,peers))
        advisory = tuple("KEEP" if trio.count("KEEP")>=2 else "TAKE" for trio in trios)
        majority = changed_only_on_third(advisory)
        binding = tuple("KEEP" if r["kept"] else "TAKE" for r in rounds)
        outside = objection(h,t)
        overlap[switched,majority] += 1
        if switched:
            changed_peers.add(c["id"])
        if majority:
            changed_majorities.add(c["id"])
        if advisory[1]!=advisory[2]:
            # Same codes can hide different retained reasons. Compare the actual
            # prepared request reported for the next mediator, including retries.
            same_votes = trios[1][:2]==trios[2][:2]
            same_reasons = all(h["paired/"+rounds[1][s]]["facts"]["reason"]==1
                               for s in ("scout","guard"))
            pair = h["paired/"+rounds[1]["judge"]]["facts"]
            paths[same_votes,same_reasons,pair["initial"]==1,pair["input"]==1,binding[0]!=binding[1]] += 1
        if outside in ("KEEP","TAKE"):
            hard[tuple(v==outside for v in advisory),tuple(v==outside for v in binding)] += 1
        if outside!="no stable preference" or majority:
            print(c["id"],"original split against memo",t["turncoat"],"Open alone changed a peer",switched,
                  "advisory",*advisory,"binding",*binding,"two readings",outside,
                  "identical opening text",t["identities"][0]==t["identities"][1])
    print("Open alone changed any peer, Open alone changed majority",dict(overlap))
    print("Open-only switches by story",len(changed_peers),"peer,",len(changed_majorities),
          "majority, intersection",sorted(changed_peers & changed_majorities))
    print("Different advisory majorities in Closed and Open · matching peer votes, matching reasons,"
          " matching mediator inputs on initial and selected attempts, different binding majorities",dict(paths))
    print("YES twice versus NO twice · advisory matches (Marks, Closed, Open),"
          " binding matches (Closed, Open)",dict(hard))


def pool():
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool",h.revision)
    watch = h.watch_patterns(kind="reading",by=["lookup"],arm="arm",
                             arms=["selected","repeat","status"],measure="parent")
    overlap = Counter()
    for cell in watch.sensitivity(["seen","attached"])["cells"]:
        recommendation,finding,attached = cell["values"]
        if None in finding+recommendation+attached:
            overlap["incomplete"] += cell["cases"]
            continue
        key = attached[2],changed_only_on_third(finding),changed_only_on_third(recommendation)
        overlap[key] += cell["cases"]
        if key[0]:
            print(cell["example"]["lookup"],cell["cases"],"finding",*finding,"recommendation",*recommendation)
    print("Status added, third alone changed finding, third alone changed recommendation",dict(overlap))


if __name__=="__main__":
    from review import load, QUESTION, view
    pelican(*load(),QUESTION,view.SWITCHES)
    pool()
