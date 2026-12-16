"""Check the checkout's project publisher against the finite decisions from a control review."""
from collections import defaultdict
import json

from . import ROOT, control_source, controls, digest, encode, finite_calls, impact

SCHEMA = "factory-publisher-case/v1"
CASE = "llm-dlc/tools/loop_review/examples/publisher-case.json"
RULE = "llm-dlc/tools/finite_review.py"
INVENTORY = "08f1138782b4b315db06b26614f91f79c1f420516e9543f46197bc021945bd8e"
OBSERVATIONS = "5723f022a74ece05ac023e9650f9ec9998ad6eff44fbf058682a8ef9dc0e9088"
SUBSET = "628bd9fefdfc6d85975125463b5d800e5a885c8570171f4d83fe52a623ed73cf"
INPUTS = "dba18777ae908083d729198125c11979304e01bf17b778444968d3d4b6c69cb7"


def inventory(case):
    """Read only the original public paths. Later assessments never expand this regression."""
    paths = case["observations"]
    if digest(encode(paths)) != OBSERVATIONS:
        raise ValueError("publisher regression needs the reference observation list")
    reviews = [p.rsplit("/runs/", 1)[0] + "/review.json" for p in paths]

    def read(names):
        return {name: (ROOT / name).read_bytes().decode() for name in names}

    return dict(schema=controls.INPUTS, revision=impact.REVISION, reviews=read(reviews), observations=read(paths))


def freeze(data, report, choice, inputs):
    """Use the same case and question identities in the full inventory and the reduced test."""
    if digest(inputs) != INPUTS or digest(encode(sorted(data["observations"]))) != OBSERVATIONS:
        raise ValueError("expected the original publisher calls and observation files")
    if choice["unexpected"] or "cascade" in choice["require"]:
        raise ValueError("a publisher patch needs direct checks with every changed role declared")
    rows = report["rows"]
    reopened = defaultdict(list)
    for i in sorted(map(int, choice["reopened"])):
        r = rows[i]
        reopened[r["case"]].append(r["id"])
    primary = {}
    for indices, before in control_source._primary(data, rows):
        after = control_source._outcome({"open" if str(i) in choice["reopened"] else rows[i]["verdict"] for i in indices})
        if after != before:
            primary[rows[indices[0]]["case"]] = after
    return dict(schema=SCHEMA, revision=impact.REVISION, evidenceSha256=INVENTORY, inputsSha256=INPUTS,
                observations=sorted(data["observations"]), require=choice["require"], allow=report["allow"],
                reopened=dict(reopened), primary=primary)


def _calls(case):
    data = inventory(case)
    calls = {}
    if not set(case["require"]) <= set(controls.NAMES):
        raise ValueError("unrecognized control requirement")
    report = controls.compare(data, SUBSET, set(case["require"]), set(case["allow"]), calls=calls)
    choice = report["choices"][report["selected"]]
    inputs, labels = control_source._questions(data, report["rows"], calls)
    if encode(freeze(data, report, choice, inputs)) != encode(case):
        raise ValueError("checkout regression differs from the declared publisher changes")
    return data, report, choice, inputs, labels


def _decisions(qualify, report, choice, inputs, labels):
    """Use the same scoring as a signed exchange. Diagnostics are free to change."""
    reply = finite_calls.answer(json.loads(inputs), qualify)
    answers = control_source._answers(dict(reply, inputsSha256=INPUTS), INPUTS, len(labels))
    if answers is None:
        kind, detail = labels[reply["stopped"]]
        index = detail if kind == "history" else detail["index"]
        failure = reply["error"]
    else:
        implementation = {}
        # Check primary outcomes through the real caller below.
        if not control_source._score(report, [], implementation, answers, labels):
            return
        if choice["mismatches"]:
            index, failure = choice["mismatches"][0], "historical decision differs"
        elif choice["branchMismatches"]:
            index = implementation["branches"][choice["branchMismatches"][0]]["index"]
            failure = "decision differs on separate worker evidence"
        else:
            first = (implementation["violations"] or choice["simulated"])[0]
            index, failure = first["index"], first["test"]
    row = report["rows"][index]
    raise ValueError(f"{row['case']} · {row['id']} · {failure}")


def _publication(data, case, rows, summarize):
    """Exercise the actual caller, including the questions it skips and its aggregate intent grade."""
    import review_findings
    import review_history

    later = {(r["case"], r["id"]) for r in rows if r["gap"] == "Outside the two finite grades"}
    differences = []
    for path, raw in sorted(data["reviews"].items()):
        name = path.removesuffix("/review.json")
        # Keep the original independent of any in-place edits by the caller or rule.
        doc, trial = json.loads(raw), json.loads(raw)
        result = summarize(trial, trial["routing"])
        if trial != doc:
            raise ValueError(f"{name} · the publisher mutated the original assessment")
        proposed = case["reopened"].get(name, [])
        for q, actual in zip(doc["qualifiedQuestions"], result["qualifiedQuestions"], strict=True):
            key = q["id"]
            if (name, key) in later:
                # Commons Codec #434 RT.5 receives a separate finite-domain qualification later.
                if actual["id"] != key or actual["verdict"] != "open":
                    raise ValueError(f"{name} · {key} must remain open before the later qualifier")
                continue
            expected = q
            if key in proposed:
                expected = dict(q, verdict="open", sides={s: {k: v for k, v in side.items() if k != "finiteVerdict"}
                                                         for s, side in q["sides"].items()})
            if encode(expected) != encode(actual):
                raise ValueError(f"{name} · {key} · qualified question differs from the reviewed change")
        primary = case["primary"].get(name, doc["primaryOutcome"])
        if result["primaryOutcome"] != primary:
            raise ValueError(f"{name} · expected primary outcome {primary}, got {result['primaryOutcome']}")
        after = dict(trial, **result)
        if review_findings.findings(doc) != review_findings.findings(after):
            raise ValueError(f"{name} · changing the control rule must preserve observed findings")
        if primary != doc["primaryOutcome"]:
            differences.append(dict(case=name, before=review_history.outcome(doc), after=review_history.outcome(after),
                                    original=review_findings.own_question(doc), proposed=review_findings.own_question(after)))
    return differences


def replay(case, qualify, summarize):
    data, report, choice, inputs, labels = _calls(case)
    _decisions(qualify, report, choice, inputs, labels)
    changes = _publication(data, case, report["rows"], summarize)
    return dict(require=case["require"], assessments=report["assessments"], calls=len(labels),
                questions=len(report["rows"]), finite=choice["changed"] + choice["preserved"],
                reopened=choice["changed"], primary=changes)
