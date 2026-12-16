"""Replay a documented contract on the finite inventory, including exact file effects."""
import sys

from . import bundle, digest, encode, engine, files, finite_v1, jvm_replay
from .jvm_replay import SIDES, Unsupported


def _outcome(outcome):
    """Only the worker's recorded file hashes are available. Never open paths from the response."""
    if set(outcome) not in ({"return"}, {"return", "files"}) or not isinstance(outcome["return"], str):
        raise Unsupported("Need a string return and, optionally, exact file digests")
    if "files" in outcome:
        effects = outcome["files"]
        if not isinstance(effects, dict) or not effects or not all(effects):
            raise ValueError("invalid file effects for a contract audit")
        for pin in effects.values():
            bundle._hex(pin)
    return encode(outcome)


def _registration(published, questions, deployment):
    claims = {c["id"]: c for c in published["claims"]}
    subjects = {s["id"]: s for s in published["routing"]["rows"]}
    for _, q in questions:
        claim = claims[q["id"]]
        subject = subjects[claim["subjectId"]]
        if (q["evidenceClass"] != "optional contract audit" or q["subject"] != "documentation"
                or subject["subject"] != q["subject"] or subject["relation"] != "contract-audit"
                or q["adverseBehavior"] != "not asserted" or q["population"] != "new"
                or q["role"] not in ("Intent", "Variation", "Control")
                or claim.get("paired") or "preparedClasses" in claim or q["formal"] or q["pairedFormal"]
                or q["pairedReceipt"] or q["firstOperation"] or claim["requiresRoles"] != ["observation"]
                or set(q.get("expected") or {}) != set(SIDES)):
            raise Unsupported("Need a standalone documented contract audit on both revisions")
        if (any(encode(claim.get(k)) != encode(q.get(k)) for k in
                ("role", "statement", "domain", "basis", "falsifier", "control", "expected"))
                or claim.get("deployment", deployment) != deployment):
            raise ValueError("contract differs from the published registration or deployment")
    return claims


def _grade(claims, execution, gate, *, baseline):
    values, meta, raw, obs = execution
    if encode(raw["roleAdmission"]) != encode(gate):
        raise ValueError("execution does not match the published environment admission")
    if (set(obs["deployments"][meta["deployment"]]) != {"callerClasses", "observations"}
            or set(raw) != {"schema", "url", "revisions", "job", "planSha256", "handoffSha256", "rows",
                            "roleAdmission", "classpath", "observations", "jdk"}
            or any(set(r) != {"claim", "side", "kind", "outcome"} for r in raw["rows"])):
        raise Unsupported("Additional caller bindings or execution conditions need separate checks")
    graded = {k: dict(c, sides={}) for k, c in claims.items()}
    for (key, side), trial in values.items():
        if set(trial) != {"id", "side", "outcome", "prediction"}:
            raise Unsupported("Additional trial evidence needs separate checks")
        claim = graded[key]
        actual = trial["outcome"]
        matched = _outcome(claim["expected"][side]) == _outcome(actual)
        if trial["prediction"] != ("matched" if matched else "refuted"):
            raise ValueError(f"{key} on {side} has an inconsistent return or file prediction")
        grade = dict(claim=key, side=side, kind="finite original JVM", observation=actual,
                     conclusion="matched" if matched else "unexpected difference",
                     receipt=f"runs/{raw['job']}/observations.json")
        if "deployment" in claim:
            grade["deployment"] = meta["deployment"]
        if baseline and encode(grade) != encode(claims[key]["sides"][side]):
            raise ValueError(f"{key} on {side} differs from the published contract audit")
        claim["sides"][side] = grade
    return graded


def replay(packet, graph, row, published, questions, original, fresh, context):
    """Reuse the finite qualifier. A changed file effect alone cannot establish a return counterexample."""
    choice = graph["choices"][graph["selected"]]
    counts = choice["summary"]["questions"]
    fact = packet["fact"]
    result = dict(schema="factory-contract-replay/v1", status="withheld", reason=None,
                  ruleSha256=files.source_digest(finite_v1), adapterSha256=files.source_digest(sys.modules[__name__]),
                  jvmSha256=files.source_digest(jvm_replay), packetSha256=digest(encode(packet)),
                  candidateRequest=row["candidateRequest"], freshRequest=engine.request(fact, float(fact["timeout"])),
                  originalJob=row["id"], freshJob=fact["id"], receiptSha256=packet["receiptSha256"],
                  baselineChecked=False, questions=[], omissions=[], linked=[], remainingBlocked=counts["blocked"],
                  unknown=counts["unknown"], otherChangedJobs=choice["summary"]["jobs"]["changed"] - 1)
    try:
        result["setup"] = jvm_replay._inputs(packet, graph, published, questions, choice)
        claims = _registration(published, questions, original.meta["deployment"])
        gate = published["environmentAdmission"]
        jvm_replay._baseline(questions, _grade(claims, original, gate, baseline=True))
        result["baselineChecked"] = True
        if context:
            raise Unsupported("Different JVM inputs · " + ", ".join(context))
        graded = _grade(claims, fresh, gate, baseline=False)
        results, omissions = jvm_replay._assess(questions, graded)
        linked = sorted(q["index"] for q in results if q["verdict"] != "open")
        result.update(status="checked", questions=results, omissions=omissions, linked=linked,
                      remainingBlocked=counts["blocked"] - len(linked))
    except Unsupported as exc:
        result["reason"] = str(exc)
    return result
