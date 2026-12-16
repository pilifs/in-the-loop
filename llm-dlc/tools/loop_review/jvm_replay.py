"""Resume the finite assessment on a new worker response, keeping the old history intact."""
import sys
from typing import NamedTuple

from . import finite_v1 as finite_review

from . import digest, encode, engine, files, impact

SCHEMA = "factory-finite-replay/v1"
SIDES = ("parent", "fix")


class Execution(NamedTuple):
    values: dict
    meta: dict
    raw: dict
    observations: dict


class Unsupported(Exception):
    """The readings can still be compared, but this reader cannot qualify them."""


def _inputs(packet, graph, published, questions, choice):
    """Require an unaffected setup and a single direct measurement. Never resume a session."""
    gate = published["environmentAdmission"]
    if (published["state"] != "reported" or gate["blocked"] or gate["roleStops"]
            or sorted(gate["eligible"]) != sorted(q["id"] for _, q in questions)
            or set(gate["prepared"]) != {"observation"}):
        raise Unsupported("Need admission for the full registration on one prepared observation task")
    prepared = gate["prepared"]["observation"]
    tasks = [t for t in published["setup"]["tasks"] if t["task"] == prepared["requested"]["task"]]
    if len(tasks) != 1:
        raise Unsupported("No unique registered observation task")
    task, = tasks
    setup = "job/" + task["job"]
    measure = "job/" + packet["original"]
    if (prepared["receiptKey"] != packet["input"]["key"]
            or prepared["resolved"]["treeSha256"] != published["setup"]["jdk"]["treeSha256"]
            or prepared["revisions"] != published["revisions"] or task["level"] != "tests-run"
            or task["jobStatus"] != "passed" or task["receipt"] != f"verification/readiness/receipts/{prepared['receiptKey']}.json"
            or graph["nodes"][setup]["receiptSha256"] != prepared["jobReceiptSha256"]):
        raise ValueError("the registered setup differs from the prepared observation input")
    for i, _ in questions:
        if i is None:
            continue
        q = graph["questions"][i]
        if (choice["states"][i] != "blocked" or set(q["needs"]) != {setup, measure}
                or setup in choice["blocked"] or setup in choice["unknown"]):
            raise Unsupported("Another input or publication step remains outside the finite replay")
        if any(graph["nodes"]["job/" + w["job"]]["receiptSha256"] != w["receiptSha256"] for w in q["workers"]):
            raise ValueError("the question names another worker receipt")
    return setup


def _registration(published, questions, deployment):
    claims = {c["id"]: c for c in published["claims"]}
    subjects = {s["id"]: s["subject"] for s in published["routing"]["rows"]}
    for _, q in questions:
        claim = claims[q["id"]]
        if (claim.get("paired") or "preparedClasses" in claim or q["formal"] or q["pairedFormal"]
                or q["pairedReceipt"] or q["firstOperation"] or q["population"] != "new"
                or q["role"].lower() not in ("intent", "preservation", "control")
                or set(q.get("expected") or {}) != set(SIDES)):
            raise Unsupported("Only finite public calls with two predictions and no further qualifiers are supported")
        if (any(encode(claim.get(k)) != encode(q.get(k)) for k in
                ("role", "statement", "domain", "basis", "falsifier", "control", "expected"))
                or subjects[claim["subjectId"]] != q["subject"] or claim.get("deployment", deployment) != deployment
                or (q["subject"], q["evidenceClass"]) not in (("shipped-runtime", "finite original JVM"),
                                                             ("shipped-resource", "packaged resource check"))):
            raise ValueError("question differs from the published registration or deployment")
    return claims


def _agrees(expected, actual):
    # The exact string and substring forms of public_comparison.agrees.
    if set(actual) not in ({"return"}, {"throws"}) or not isinstance(next(iter(actual.values())), str):
        raise Unsupported("Need a string return or a thrown type without additional effects")
    if set(expected) == {"contains"}:
        parts = expected["contains"]
        if isinstance(parts, list) and parts and all(isinstance(p, str) and p for p in parts):
            return "return" in actual and all(p in actual["return"] for p in parts)
    elif set(expected) in ({"return"}, {"throws"}) and isinstance(next(iter(expected.values())), str):
        return actual == expected
    raise Unsupported("Unsupported prediction for this public comparison")


def _grade(claims, execution, gate, *, baseline):
    """Rebuild both sides from the trial outcomes. Worker predictions are cross-checks only."""
    values, meta, raw, obs = execution
    if "roleAdmission" in raw and encode(raw["roleAdmission"]) != encode(gate):
        raise ValueError("execution does not match the published environment admission")
    deployment = obs["deployments"][meta["deployment"]]
    if (set(deployment) != {"callerClasses", "observations"}
            or set(raw) - {"schema", "url", "revisions", "job", "planSha256", "handoffSha256", "rows",
                           "roleAdmission", "classpath", "observations", "jdk"}
            or any(set(r) != {"claim", "side", "kind", "outcome"} for r in raw["rows"])):
        raise Unsupported("Additional caller bindings or execution conditions need separate checks")
    rows = {k: dict(c, sides={}) for k, c in claims.items()}
    for (ident, side), trial in values.items():
        if set(trial) - {"id", "side", "outcome", "prediction", "exceptionContext"}:
            raise Unsupported("Additional trial evidence needs separate checks")
        claim = rows[ident]
        actual = trial["outcome"]
        matched = _agrees(claim["expected"][side], actual)
        if trial["prediction"] != ("matched" if matched else "refuted"):
            raise ValueError(f"{ident} on {side} has a worker prediction inconsistent with the registered expectation")
        if "exceptionContext" in trial and trial["exceptionContext"] != {"types": [actual.get("throws")]}:
            raise Unsupported("A different exception chain needs independent attribution")
        row = dict(claim=ident, side=side, kind="finite original JVM", observation=actual,
                   conclusion="matched" if matched else "unexpected difference",
                   receipt=f"runs/{raw['job']}/observations.json")
        if "deployment" in claim:
            row["deployment"] = meta["deployment"]
        if "exceptionContext" in trial:
            if "throws" not in actual:
                raise ValueError("unexpected exception evidence on a return")
            row["exceptionContext"] = trial["exceptionContext"]
        if baseline and encode(row) != encode(claims[ident]["sides"][side]):
            raise ValueError(f"{ident} on {side} differs from the published finite assessment")
        claim["sides"][side] = row
    return rows


def _decide(claims):
    return {k: finite_review.qualify(c, claims.get(c["control"]), _agrees) for k, c in claims.items()}


def _baseline(questions, claims):
    decisions = _decide(claims)
    for _, q in questions:
        ident = q["id"]
        decision = decisions[ident]
        if decision.verdict != q["verdict"] or set(q["sides"]) != set(SIDES):
            raise ValueError(f"cannot reproduce the published verdict for {ident}")
        for side, row in claims[ident]["sides"].items():
            grade = dict(outcome=row["conclusion"], observed=row["observation"], receipt=row["receipt"])
            if side in decision.sides:
                grade["finiteVerdict"] = decision.sides[side]
            if encode(grade) != encode(q["sides"][side]):
                raise ValueError(f"cannot reproduce the published grade for {ident} on {side}")


def _omissions(claims, decisions):
    """Remove each fresh reading in isolation. Never fill the gap from the original."""
    for ident, c in claims.items():
        for side in SIDES:
            partial = dict(c, sides={s: r for s, r in c["sides"].items() if s != side})
            trial = _decide({**claims, ident: partial})
            opened = [k for k, d in trial.items() if d.verdict == "open" and decisions[k].verdict != "open"]
            yield dict(id=ident, side=side, opened=sorted(opened))


def _assess(questions, claims):
    decisions = _decide(claims)
    results = []
    for i, q in questions:
        k = q["id"]
        decision = decisions[k]
        sides = {s: dict(expectedText=encode(q["expected"][s]).decode(), grade=r["conclusion"])
                 for s, r in claims[k]["sides"].items()}
        for s, verdict in decision.sides.items():
            sides[s]["finiteVerdict"] = verdict
        results.append(dict(id=k, index=i, role=q["role"], domain=q["domain"], control=q["control"],
                            before=q["verdict"], verdict=decision.verdict, reason=decision.reason, sides=sides))
    return results, list(_omissions(claims, decisions))


def replay(packet, graph, row, published, questions, original, fresh, context):
    """The branch's request and response feed a new finite decision, never the historical effect."""
    choice = graph["choices"][graph["selected"]]
    counts = choice["summary"]["questions"]
    fact = packet["fact"]
    if "pickSha256" in packet:
        request = engine.request(fact, float(fact["timeout"]))
    else:
        steps = [[s["index"], float(s["timeout"])] for s in fact["steps"]]
        request = impact._request(fact, fact["timeout"], steps)
    result = dict(schema=SCHEMA, status="withheld", reason=None, ruleSha256=files.source_digest(finite_review),
                  adapterSha256=files.source_digest(sys.modules[__name__]), packetSha256=digest(encode(packet)),
                  candidateRequest=row["candidateRequest"], freshRequest=request, originalJob=row["id"],
                  freshJob=fact["id"], receiptSha256=packet["receiptSha256"], baselineChecked=False,
                  questions=[], omissions=[], linked=[], remainingBlocked=counts["blocked"], unknown=counts["unknown"],
                  otherChangedJobs=choice["summary"]["jobs"]["changed"] - 1)
    try:
        result["setup"] = _inputs(packet, graph, published, questions, choice)
        claims = _registration(published, questions, original.meta["deployment"])
        gate = published["environmentAdmission"]
        _baseline(questions, _grade(claims, original, gate, baseline=True))
        result["baselineChecked"] = True
        if context:
            raise Unsupported("Different JVM inputs · " + ", ".join(context))
        if ("roleAdmission" in original.raw) != ("roleAdmission" in fresh.raw):
            raise Unsupported("Environment admission evidence changed between the two runs")
        graded = _grade(claims, fresh, gate, baseline=False)
        for key, trial in fresh.values.items():
            prior = original.values[key]
            if "throws" in trial["outcome"] and trial.get("exceptionContext") != prior.get("exceptionContext"):
                raise Unsupported("A changed exception context needs independent attribution")
        results, omissions = _assess(questions, graded)
        linked = sorted(q["index"] for q in results if q["index"] is not None and q["verdict"] != "open")
        result.update(status="checked", questions=results, omissions=omissions, linked=linked,
                      remainingBlocked=counts["blocked"] - len(linked))
    except Unsupported as exc:
        result["reason"] = str(exc)
    return result
