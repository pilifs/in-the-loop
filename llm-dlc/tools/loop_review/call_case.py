"""Ask the trusted local runner one question from a conflicting receipt."""
import sys

from . import bundle, encode, engine, files, implementation

SCHEMA = "factory-rule-call/v1"


def freeze(result, row):
    if not row or row["state"] != "conflict" or not row["checks"]:
        raise ValueError("choose a job with a conflicting budget, step limit or warning")
    check = row["checks"][-1]
    if "call" not in check or ("reviewAnswer" not in check and implementation.agrees(
            check["call"][0], check["expected"], check["observed"])):
        raise ValueError("the discrepancy is outside the normalized rule calls")
    fact = row["evidence"]
    receipt, = [s["sha256"] for s in fact["sources"] if s["path"].endswith("/result.json")]
    return dict(schema=SCHEMA, job=row["id"], check=check, receiptSha256=receipt,
                runnerCommit=fact["runnerCommit"], runnerDigest=fact["runnerDigest"],
                **{k: result[k] for k in ("revision", "reviewSha256", "attempt", "programSha256", "collectionSha256")})


def replay(case):
    if case["schema"] != SCHEMA:
        raise ValueError("expected a reviewed rule call")
    check = case["check"]
    call = check["call"]
    kind = call[0]
    questions = dict(schema=implementation.QUESTIONS, kind="warning" if kind == "warning" else "budget",
                     steps=[call[1:]] if kind == "step" else [], calls=[] if kind == "step" else [call])
    expected = check["expected"]
    if not (type(expected) is bool if kind == "warning" else engine.number(expected)):
        raise ValueError("invalid expected decision")
    reply = implementation.answer(questions)
    implementation.validate(questions, reply)
    actual, = reply["calls"] + reply["steps"]
    matched = implementation.agrees(kind, expected, actual)
    if "reviewAnswer" in check:
        matched = matched and encode(check["reviewAnswer"]) == encode(actual)
    return dict(matched=matched, actual=actual, code=reply["code"])


def run(args, offline):
    from . import control_cases

    bundle._hex(args.expect)
    case, _ = files.read(args.case, args.expect)
    if getattr(args, "source", None):
        return control_cases.check(case, args.source)
    if case["schema"] == control_cases.SCHEMA:
        raise ValueError("use the checkout's check-call --source with a trusted local finite_review.py")
    sys.addaudithook(offline)
    result = replay(case)
    print("Pinned regression ·", case["job"], "·", encode(case["check"]["call"]).decode())
    print("Observed", case["check"]["observed"], "· expected", case["check"]["expected"], "· local", result["actual"])
    if "reviewAnswer" in case["check"]:
        print("Previously witnessed answer ·", case["check"]["reviewAnswer"])
    print("Local rules ·", encode(result["code"]).decode())
    return int(not result["matched"])
