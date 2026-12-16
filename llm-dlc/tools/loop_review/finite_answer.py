"""Ask the registered publisher draft about one new, verified worker packet."""
import json
from pathlib import Path

from . import control_focus, control_source, digest, encode, finite_calls, jvm_comparison, jvm_replay, optional_audit


def _calls(branch, packet):
    """Reconstruct fresh graded claims and controls, never substitute the original grades."""
    if branch["replay"]["status"] != "checked":
        raise ValueError("a publisher answer needs a checked finite branch")
    published = json.loads(packet["published"])
    registered = {q["id"]: q for q in published["qualifiedQuestions"]}
    questions = [(q["index"], registered[q["id"]]) for q in branch["replay"]["questions"]]
    fresh = jvm_comparison._execution(packet["after"], packet["fact"], published)
    reader = optional_audit if any(q["evidenceClass"] == "optional contract audit" for _, q in questions) else jvm_replay
    claims = reader._registration(published, questions, fresh.meta["deployment"])
    graded = reader._grade(claims, fresh, published["environmentAdmission"], baseline=False)
    groups, labels = [], []
    for i, q in questions:
        pair = graded[q["id"]], graded[q["control"]]
        groups.append((pair, True))
        labels.append(("branch", dict(index=i)))
        labels.extend(("invariant", dict(index=i, test=name))
                      for name, _ in finite_calls.omissions(q["id"] == q["control"]))
    return finite_calls.inputs(groups), labels


def review(publisher, rows, branch, packet, supplied, record):
    """Bind a separate exchange to both earlier decisions, even when another pick has identical readings."""
    source = control_focus.draft(publisher["focus"])
    if digest(source) != publisher["sourceSha256"]:
        raise ValueError("branch answers require the locally generated draft matching the signed publisher")
    inputs, labels = _calls(branch, packet)
    sha = digest(inputs)
    registration = digest(encode(["factory-branch-answer/v1", publisher["comparisonSha256"],
                                  publisher["journalSha256"], branch["replaySha256"], sha]))
    report = dict(selected=0, choices=[dict(sha256=registration)], rows=rows)
    if record:
        # Execute only this reader's generated source, never a received program.
        path, pin = control_source._record(record, source.decode(), report, inputs, sha, len(labels))
        supplied = Path(path).read_bytes(), pin
    raw, pin = supplied
    meta, replies = control_source._verify(report, raw, pin, sha, labels)
    if meta["sourceSha256"] != publisher["sourceSha256"]:
        raise ValueError("different publisher program on the branch")
    baseline = {q["index"]: q for q in branch["replay"]["questions"]}
    required = set(publisher["focus"]["acceptAny"])
    decisions = []
    for (kind, detail), answer in zip(labels, replies, strict=True):
        i = detail["index"]
        if kind == "invariant":
            if answer["verdict"] != "open" or answer["sides"]:
                raise ValueError(f"publisher accepted incomplete evidence for {i} · {detail['test']}")
            continue
        q = baseline[i]
        rejected = required.issubset(rows[i]["failures"])
        sides = {s: v["finiteVerdict"] for s, v in q["sides"].items() if "finiteVerdict" in v}
        expected = ("open", {}) if rejected else (q["verdict"], sides)
        if (answer["verdict"], answer["sides"]) != expected:
            raise ValueError(f"branch publisher disagrees with the checked control rule for {i}")
        decisions.append(dict(index=i, **answer))
    return dict(registrationSha256=registration, decisions=decisions, invariants=len(labels)-len(decisions),
                **{k: meta[k] for k in ("witness", "journalSha256", "sourceSha256", "inputsSha256", "answersSha256")})
