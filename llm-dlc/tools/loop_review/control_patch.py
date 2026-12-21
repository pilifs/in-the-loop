"""Replay the checkout publisher or draft its rule and regression from a witnessed review."""
import json
from pathlib import Path
import sys

from . import ROOT, bundle, control_focus, control_source, controls, digest, encode, files, impact, review_patch
from . import publisher_history as history

BASE_CASE = "ecfc00aae010f90ede35ebafb3aadde30d2594accf43b3b29710a90c60b8d737"


def arguments(parser):
    parser.add_argument("--witness", nargs=2, metavar=("FILE", "FINGERPRINT"),
                        help="check the registered source edit against the full December inventory")
    parser.add_argument("--expect", help="independently supplied comparison digest for the registered selection")
    parser.add_argument("--focus", type=Path, help="one-question proposal registered in the exchange")
    parser.add_argument("--allow", action="append", default=[], metavar="ROLE", help="original declaration (repeatable)")
    parser.add_argument("--evidence", nargs=2, metavar=("FILE", "SHA256"), help="use the pinned inventory instead of Git")
    parser.add_argument("--out", type=Path, help="write a new patch for inspection instead of testing the checkout")


def _review(args):
    if args.evidence:
        data, sha = files.read(*args.evidence)
        if sha != history.INVENTORY:
            raise ValueError("publisher regression needs the complete reference inventory")
    else:
        data = controls._capture(impact.REVISION)
    calls = {}
    report = controls.compare(data, history.INVENTORY, set(), set(args.allow), calls=calls)
    if args.focus:
        control_focus.focus(report, bundle.read(args.focus))
    rows = report["rows"]
    inputs, labels = control_focus.questions(data, report, calls)
    path, pin = args.witness
    meta, answers = control_source._verify(report, Path(path).read_bytes(), pin, digest(inputs), labels)
    report["selected"] = meta["registered"]
    failed = control_focus.score(report, list(control_source._primary(data, rows)), meta, answers, labels)
    choice = report["choices"][meta["registered"]]
    if choice["sha256"] != args.expect:
        raise ValueError("expected the digest of the originally registered comparison")
    if failed:
        raise ValueError("publisher edit failed the registered proposal or a separate check")
    case = history.freeze(data, report, choice, inputs)
    # Incoming code is data. Even another edit with the same verdicts must be reviewed separately.
    source = control_focus.draft(report["focus"]) if args.focus else control_source.draft(choice["require"])
    if digest(source) != meta["sourceSha256"]:
        raise ValueError("the signed source differs from the locally generated rule")
    expected = {history.RULE: source, history.CASE: review_patch._case_bytes(case)}
    return expected, inputs, meta, choice, data


def _draft(path, before, expected, inputs, meta, choice, evidence):
    from . import exchange

    if before[history.RULE] != control_source.BASE or digest(before[history.CASE]) != BASE_CASE:
        raise ValueError("start from the original finite rule and publisher regression")
    if digest(encode(history.inventory(json.loads(before[history.CASE]), evidence))) != history.SUBSET:
        raise ValueError("the checkout publisher evidence differs from the reference")
    if not choice["require"]:
        raise ValueError("the original publisher needs no patch")
    program = control_source._program(expected[history.RULE].decode())
    status, _, reply = exchange.observe(program, inputs)
    if status != "returned" or not reply.endswith(b"\n") or digest(reply[:-1]) != meta["answersSha256"]:
        raise ValueError("the local rule did not reproduce the exact signed answers")
    header = (f"Publisher comparison SHA-256 {choice['sha256']}\n"
              f"Local witness {meta['witness']}\nExchange SHA-256 {meta['journalSha256']}\n"
              f"Control requirements {', '.join(choice['require'])}\n"
              f"Regression case SHA-256 {digest(expected[history.CASE])}\n\n")
    patch = header.encode() + review_patch._changes(before, expected)
    files.put(path, patch)
    print(f"Reproduced all signed answers · {choice['preserved']} preserved · {choice['changed']} intended · "
          f"{choice['unknown']} outside scope")
    print("Patch for inspection · SHA-256", digest(patch))
    print("No checkout files changed.")


def run(args, offline):
    if not args.witness and (args.out or args.evidence or args.expect or args.allow or args.focus):
        raise ValueError("use --witness FILE FINGERPRINT and --expect SHA256 for a signed review")
    if args.witness and not args.expect:
        raise ValueError("supply the registered comparison digest with --expect")
    before = {path: (ROOT / path).read_bytes() for path in (history.RULE, history.CASE)}
    evidence = None
    if args.witness:
        expected, inputs, meta, choice, evidence = _review(args)
        if args.out:
            _draft(args.out, before, expected, inputs, meta, choice, evidence)
            return 0
        if before != expected:
            raise ValueError("the local rule or its regression differs from the reviewed patch")
        print("Matched registered comparison", choice["sha256"])

    case = json.loads(before[history.CASE])
    data = history.inventory(case, evidence)
    sys.addaudithook(offline)
    import finite_review
    from project_review import project_assessment

    result = history.replay(case, finite_review.qualify, project_assessment.live_summary, data=data)
    print(f"Checkout publisher · {', '.join(result['require']) or 'original rule'} · {result['calls']:,} calls matched")
    print(f"{result['finite']} reviewed decisions · {result['reopened']} reopened · "
          f"{result['questions']} questions in {result['assessments']} assessments before later qualification")
    print(f"Changed primary outcomes · {len(result['primary'])} · observed findings preserved")
    for change in result["primary"]:
        print(change["case"], "·", change["before"], "→", change["after"])
        print(" ", change["original"], "→", change["proposed"])
    return 0
