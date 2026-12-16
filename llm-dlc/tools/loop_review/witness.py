"""Read a signed, bounded series of local runner exchanges without loading candidate code."""
import json

from . import bundle, digest, encode, implementation

CHALLENGE = "factory-runner-challenge/v1"
FRAME = "factory-runner-witness/v1"
MAX_ATTEMPTS = 6


def challenge(report, evidence):
    return dict(schema=CHALLENGE, reviewSha256=digest(encode(report)),
                manifestSha256=evidence["manifestSha256"] if evidence else None,
                questions=implementation.questions(report))


def check_candidate(candidate):
    if set(candidate) != {"programSha256", "code"} or set(candidate["code"]) != {"choices", "rules"}:
        raise ValueError("unexpected candidate fields")
    for sha in (candidate["programSha256"], *candidate["code"].values()):
        bundle._hex(sha)


def _verify(raw, fingerprint, schema=FRAME):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    prior = None
    for index, line in enumerate(raw.splitlines(keepends=True)):
        record = json.loads(line)
        if set(record) != {"body", "signature"} or encode(record) + b"\n" != line:
            raise ValueError("incomplete or noncanonical witness record")
        body = record["body"]
        key = bundle._hex(body["witness"])
        if digest(key) != fingerprint:
            raise ValueError("witness fingerprint differs from the supplied pin")
        try:
            Ed25519PublicKey.from_public_bytes(key).verify(bundle._hex(record["signature"], 128), encode(body))
        except InvalidSignature:
            raise ValueError("invalid witness signature") from None
        if (set(body) != {"schema", "witness", "previous", "sequence", "unixNs", "event"}
                or body["schema"] != schema or body["previous"] != prior
                or type(body["sequence"]) is not int or body["sequence"] != index
                or type(body["unixNs"]) is not int or body["unixNs"] < 0):
            raise ValueError("broken witness sequence or previous digest")
        # Canonical equality above already checked these exact bytes, including the LF.
        prior = digest(line[:-1])
        yield body["unixNs"], body["event"]


def _close(event, candidate, questions):
    status, code, answers = event["status"], event["exit"], event["answers"]
    if set(event) != {"status", "exit", "answers", "elapsedNs"} or (
            type(event["elapsedNs"]) is not int or event["elapsedNs"] < 0
            or (code is not None and type(code) is not int)):
        raise ValueError("invalid witness completion")
    if status == "returned" and code == 0:
        implementation.validate(questions, answers)
        if answers["code"] != candidate["code"]:
            raise ValueError("answer code differs from the witnessed program")
    elif answers is not None or not ((status == "timeout" and code is None)
                                     or (status in ("missing", "invalid") and code == 0)
                                     or (status == "failed" and code != 0)):
        raise ValueError("inconsistent witness response")


def inspect(raw, request, pin, *, previous=None):
    """A signed prefix can show a launch without a completion. Never turn it into a pass."""
    if not pin:
        raise ValueError("supply the witness key fingerprint with --expect-witness")
    frames = _verify(raw, pin)
    registered, plan = next(frames, (None, {}))
    if previous and plan.get("challengeSha256") != digest(encode(request)):
        request = previous()
    if (set(plan) != {"challengeSha256", "candidates"} or plan["challengeSha256"] != digest(encode(request))
            or not isinstance(plan["candidates"], list) or not 1 <= len(plan["candidates"]) <= MAX_ATTEMPTS):
        raise ValueError("expected a registration for this exact review and challenge")
    attempts, responses = [], {}
    for number, candidate in enumerate(plan["candidates"], 1):
        check_candidate(candidate)
        attempt = dict(candidate, number=number, status="unstarted")
        attempts.append(attempt)
        started, event = next(frames, (None, None))
        if started is None:
            continue
        if encode(event) != encode(dict(start=number, programSha256=candidate["programSha256"])):
            raise ValueError("witness start differs from the registered order")
        attempt.update(started=started, status="unconfirmed")
        finished, event = next(frames, (None, None))
        if finished is None:
            continue
        _close(event, candidate, request["questions"])
        attempt.update(finished=finished, status=event["status"], exit=event["exit"], elapsedNs=event["elapsedNs"])
        if event["status"] == "returned":
            responses[number] = event["answers"]
            attempt["answersSha256"] = digest(encode(event["answers"]))
    if next(frames, None) is not None:
        raise ValueError("witness event outside the registered range")
    summary = dict(schema=FRAME, fingerprint=pin, registered=registered, challengeSha256=plan["challengeSha256"],
                   transcriptSha256=digest(raw), complete="finished" in attempts[-1], attempts=attempts)
    return summary, responses


def check(report, evidence, args):
    request = challenge(report, evidence)
    summary, responses = inspect(args.witness.read_bytes(), request, args.expect_witness,
                                 previous=lambda: dict(request, questions=implementation.questions(report, legacy=True)))
    choices = summary["attempts"]
    if args.attempt is not None and not 1 <= args.attempt <= len(choices):
        raise ValueError("attempt outside the registered range")
    if args.expect_program is not None and not args.attempt and len(choices) != 1:
        raise ValueError("select --attempt when pinning one program among several")
    selected = args.attempt if args.attempt is not None else next(iter(responses), 1)
    summary["selected"] = selected
    if args.expect_program is not None and choices[selected - 1]["programSha256"] != args.expect_program:
        raise ValueError("program differs from the supplied pin")
    displayed = None
    for attempt in choices:
        number = attempt["number"]
        if number not in responses:
            continue
        comparison = implementation.compare(report, responses[number])
        counts = comparison["summary"]
        attempt.update(differences=counts["differences"], controls=len(comparison["controls"]),
                       unasked=counts["unasked"], unaskedControls=counts["unaskedControls"],
                       violations=counts["violations"], matched=counts["matched"], unknown=counts["unknown"])
        comparison.update(locallyComputed=False, witnessed=True)
        if number == selected:
            displayed = comparison
        else:
            attempt["comparison"] = comparison
    if args.check_runner:
        local = implementation.answer(implementation.recorded_questions(report, responses.get(selected)))
        if encode(local) != encode(responses.get(selected)):
            raise ValueError("local runner did not reproduce the selected witnessed answers")
        displayed["locallyComputed"] = True
    checked = [a for a in choices if args.attempt is None or args.attempt == a["number"]]
    summary["missingInputs"] = any(a.get("unasked") or a.get("unaskedControls") for a in checked)
    summary["ok"] = summary["complete"] and not (args.check and summary["missingInputs"]) and all(
        a["status"] == "returned" and not (a["differences"] or a["controls"] or a["violations"]) for a in checked)
    summary["scope"] = "selected" if args.attempt else "all"
    return summary, displayed


def describe(summary):
    print("Local execution witness ·", summary["fingerprint"])
    print("Registered attempts ·", len(summary["attempts"]), "·",
          "complete" if summary["complete"] else "incomplete", "· checking", summary["scope"])
    for a in summary["attempts"]:
        shown = " · selected" if a["number"] == summary["selected"] else ""
        detail = (f" · {a['differences']} historical and {a['controls']} generated differences"
                  f" · {a['violations']} violations · {a['unasked']} jobs missing exact inputs" if "differences" in a else "")
        print(f"  {a['number']} · {a['programSha256']} · {a['status']}{detail}{shown}")
    print("This key reports local subprocess exchanges only. Other cohorts may exist.")
