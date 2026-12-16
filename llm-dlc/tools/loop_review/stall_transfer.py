"""Challenge a fixed stall rule on another dependency graph. Never reuse a job answer."""
from collections import Counter

from . import encode, path_graph, recheck


def origins(nodes, questions, changed, added):
    """Reachability from changed requests on earlier IDs, added IDs or both.

    Include changes below another change. Restoring the upstream input alone
    still leaves a different downstream request.
    """
    masks = {}

    def inputs(row):
        mask = 0
        for parent in row["needs"]:
            mask |= masks[parent]
        return mask

    for key in path_graph.order(nodes):
        mask = inputs(nodes[key])
        if key in changed:
            mask |= 2 if nodes[key]["id"] in added else 1
        masks[key] = mask
    groups = dict(oldOnly=[], newOnly=[], both=[])
    for index, q in enumerate(questions):
        mask = inputs(q)
        if mask:
            groups[("oldOnly", "newOnly", "both")[mask - 1]].append(index)
    return groups


def _questions(report):
    rows = {(q["case"], q["id"]): q for q in report["questions"]}
    if len(rows) != len(report["questions"]):
        raise ValueError("ambiguous question on a transfer path")
    return rows


def compare(plan, first, prior, history, report):
    """Keep both input inventories visible. Losing or rewriting evidence fails the check."""
    before = {f["id"]: f for f in first["jobs"]}
    after = {f["id"]: f for f in history["jobs"]}
    kinds = {k: recheck._change(before.get(k), after.get(k)) for k in sorted(before.keys() | after.keys())}
    added = after.keys() - before.keys()
    lost = [key for key, kind in kinds.items() if kind in ("absent", "replaced", "revised")]
    # Even a byte-identical collector record can lose a previously known
    # input when a readiness receipt or handoff disappears from the import.
    nodes = report["nodes"]
    lost_inputs = sorted(k for k, node in prior["nodes"].items() if
                         k not in nodes or (not node["gap"] and nodes[k]["gap"])
                         or set(node["needs"]).difference(nodes[k]["needs"]))
    old, new = _questions(prior), _questions(report)
    absent = [dict(case=k[0], id=k[1]) for k in sorted(old) if encode(old[k]) != encode(new.get(k))]
    added_questions = [index for index, key in enumerate(new) if key not in old]

    initial = prior["choices"][plan["strategy"]]
    carried = report["choices"]["carried"]
    changed = carried["changed"]
    groups = origins(report["nodes"], report["questions"], changed, added)
    if sorted(i for indices in groups.values() for i in indices) != [
            i for i, state in enumerate(carried["states"]) if state == "blocked"]:
        raise ValueError("transfer analysis disagrees with blocked questions")
    return dict(revision=prior["revision"], historySha256=prior["historySha256"],
                evidenceSha256=prior["evidenceSha256"], plan=plan, previous=initial["summary"],
                jobs=len(before), questions=len(old), added=sorted(added), counts=dict(Counter(kinds.values())),
                lost=lost, lostInputs=lost_inputs, lostQuestions=absent, newQuestions=added_questions,
                retained=len(set(changed).intersection(initial["changed"])),
                addedChanges=sorted(k for k in added if "job/" + k in changed),
                earlierMet=initial["goals"]["ok"],
                complete=not lost and not lost_inputs and not absent and history["sourceGaps"] <= first["sourceGaps"],
                **groups)


def describe(data):
    summary = data["previous"]
    print(f"Earlier rule at {data['revision'][:12]} · {data['jobs']:,} jobs · "
          f"{summary['jobs']['changed']:,} changed · {data['questions']:,} linked questions · "
          f"{summary['questions']['blocked']} blocked")
    print(f"Transferred rule · {data['retained']} earlier changed job IDs still changed · "
          f"{len(data['addedChanges'])} changes on {len(data['added'])} added jobs · "
          f"{len(data['newQuestions'])} additional linked questions")
    print(f"Questions blocked by changes on earlier IDs alone · {len(data['oldOnly'])} · "
          f"added IDs alone · {len(data['newOnly'])} · both · {len(data['both'])}")
    if not data["complete"]:
        print(f"Coverage regression · {len(data['lost'])} missing or revised jobs · "
              f"{len(data['lostInputs'])} decisions lost inputs · "
              f"{len(data['lostQuestions'])} lost or revised questions. Check the source inventories.")
    if not data["earlierMet"]:
        print("The earlier choice did not meet its original goals.")


def contained(original, narrower):
    """Include unobserved estimates in the scope check."""
    for purpose, (low, high) in narrower.items():
        bounds = original[purpose]
        if bounds is not None and not bounds[0] <= low <= high <= bounds[1]:
            raise ValueError("repair would widen the original estimate range")
