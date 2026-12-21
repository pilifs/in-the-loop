"""Check the checkout's project publisher against the finite decisions from a control review."""
from collections import defaultdict
import json

from . import ROOT, control_focus, control_source, controls, digest, encode, finite_calls, impact

SCHEMA = "factory-publisher-case/v1"
CASE = "llm-dlc/tools/loop_review/examples/publisher-case.json"
RULE = "llm-dlc/tools/finite_review.py"
INVENTORY = control_focus.INVENTORY
OBSERVATIONS = "5723f022a74ece05ac023e9650f9ec9998ad6eff44fbf058682a8ef9dc0e9088"
SUBSET = "628bd9fefdfc6d85975125463b5d800e5a885c8570171f4d83fe52a623ed73cf"
FOCUSED = "5728b23de9513063de96b9e9dd5dbd32cfb4060c86437cd098905e45063d9f73"
INPUTS = "dba18777ae908083d729198125c11979304e01bf17b778444968d3d4b6c69cb7"


def inventory(case, evidence=None):
    """Select the pinned subset from a verified inventory or one local Git batch."""
    paths = case["observations"]
    if case.get("revision") != impact.REVISION or digest(encode(paths)) != OBSERVATIONS:
        raise ValueError("publisher regression needs the reference observation list")
    reviews = [p.rsplit("/runs/", 1)[0] + "/review.json" for p in paths]
    if evidence is None:
        from . import capture

        tree = capture.LocalTree(ROOT, impact.REVISION)
        names = reviews + paths
        raw = tree.read_many(names)
        if tree.sha != impact.REVISION or raw.keys() != set(names):
            raise ValueError("incomplete pinned publisher evidence")
        reviews_at_pin = observations_at_pin = {name: data.decode() for name, data in raw.items()}
    else:
        reviews_at_pin, observations_at_pin = evidence["reviews"], evidence["observations"]
    return dict(schema=controls.INPUTS, revision=impact.REVISION,
                reviews={p: reviews_at_pin[p] for p in reviews},
                observations={p: observations_at_pin[p] for p in paths})


def freeze(data, report, choice, inputs):
    """Use the same case and question identities in the full inventory and the reduced test."""
    pin = FOCUSED if "focus" in report else INPUTS
    if digest(inputs) != pin or digest(encode(sorted(data["observations"]))) != OBSERVATIONS:
        raise ValueError("expected the original publisher calls and observation files")
    if "focus" in report and choice["unexpected"]:
        raise ValueError("the focused rule would reopen other questions")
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
    # Indices change in the reduced inventory. Carry the exact identity instead.
    extra = {}
    if "focus" in report:
        extra["focus"] = {k: report["focus"][k] for k in ("case", "id", "reviewSha256", "acceptAny")}
    return dict(schema=SCHEMA, revision=impact.REVISION, evidenceSha256=INVENTORY, inputsSha256=pin,
                observations=sorted(data["observations"]), require=choice["require"], allow=report["allow"],
                reopened=dict(reopened), primary=primary, **extra)


def _calls(case, data):
    calls = {}
    require = set() if "focus" in case else set(case["require"])
    if not require <= set(controls.NAMES):
        raise ValueError("unrecognized control requirement")
    report = controls.compare(data, SUBSET, require, set(case["allow"]), calls=calls)
    if "focus" in case:
        target = case["focus"]
        index, = [i for i, row in enumerate(report["rows"])
                  if (row["case"], row["id"]) == (target["case"], target["id"])]
        control_focus.focus(report, control_focus.plan(report, index))
    choice = report["choices"][report["selected"]]
    inputs, labels = control_focus.questions(data, report, calls)
    if encode(freeze(data, report, choice, inputs)) != encode(case):
        raise ValueError("checkout regression differs from the declared publisher changes")
    return report, choice, inputs, labels


def _decisions(qualify, report, choice, inputs, labels):
    """Use the same scoring as a signed exchange. Diagnostics are free to change."""
    reply = finite_calls.answer(json.loads(inputs), qualify)
    pin = digest(inputs)
    answers = control_source._answers(dict(reply, inputsSha256=pin), pin, len(labels))
    if answers is None:
        kind, detail = labels[reply["stopped"]]
        index = detail if kind == "history" else detail["index"]
        failure = reply["error"]
    else:
        implementation = {}
        # Check primary outcomes through the real caller below.
        if not control_focus.score(report, [], implementation, answers, labels):
            return
        if choice["mismatches"]:
            index, failure = choice["mismatches"][0], "historical decision differs"
        elif choice["branchMismatches"]:
            index = implementation["branches"][choice["branchMismatches"][0]]["index"]
            failure = "decision differs on separate worker evidence"
        elif missed := [p for p in implementation.get("probes", []) if not p["ok"]]:
            raise ValueError(f"publisher differs on generated combination {missed[0]['failed']}")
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


def replay(case, qualify, summarize, *, data=None):
    if data is None:
        data = inventory(case)
    report, choice, inputs, labels = _calls(case, data)
    _decisions(qualify, report, choice, inputs, labels)
    changes = _publication(data, case, report["rows"], summarize)
    return dict(require=case["require"], assessments=report["assessments"], calls=len(labels),
                questions=len(report["rows"]), finite=choice["changed"] + choice["preserved"],
                reopened=choice["changed"], primary=changes)
