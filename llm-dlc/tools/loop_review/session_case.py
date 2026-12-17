"""Carry a recorded handover comparison to a checkout of different watcher code."""
import re
import sys

from . import bundle, digest, encode, files, session_replay as engine


CASE = "factory-session-case/v1"


def validate(history):
    """Check later watcher records that retain the count preceding compaction.

    The v1 rule ignores a count after compaction. Its original validator
    expected the field to be empty. Project just that validation view, keeping
    the original inputs for replay, measurement counts and every commitment.
    """
    starts = []
    for item in history["starts"]:
        hand = item["handover"]
        if type(item.get("override", False)) is not bool:
            raise ValueError(f"invalid dispatcher override at event {item['sequence']}")
        if item.get("forkOf") and (item["forkOf"] == item["session"] or hand and item.get("override") is not True):
            raise ValueError(f"invalid session fork at event {item['sequence']}")
        if hand and hand.get("compactedSince") is True and hand.get("contextTokens") is not None:
            count = hand["contextTokens"]
            if type(count) is not int or count < 0:
                raise ValueError(f"invalid handover at event {item['sequence']}")
            item = dict(item, handover=dict(hand, contextTokens=None))
        starts.append(item)
    engine.validate(dict(history, starts=starts))


def separate_prior(item):
    """A proving session can start from a different parent's fork after handover."""
    hand, fork = item["handover"], item.get("forkOf")
    return bool(fork and hand and hand["session"] not in (fork, item["session"]))


def bind_code(history, through, code, adapter):
    if any(separate_prior(s) for s in history["starts"] if s["sequence"] <= through):
        # A previous reader did not propagate uncertainty to this third
        # context. Its snapshots cannot authorize skipping such an event.
        return dict(code, engine=digest(encode(["session-context/v2", code["engine"], adapter()])))
    return code


def version(history, through):
    return bind_code(history, through, engine.version(), lambda: files.source_digest(sys.modules[__name__]))


def restore(history, checkpoint, policy, through):
    if checkpoint is None:
        return 0, dict(blocked={}, decisions=[])
    pos = checkpoint["through"]
    if type(pos) is not int or not 0 < pos <= through:
        raise ValueError("invalid session snapshot position")
    _, state = engine.restore(history, checkpoint, policy, through, version(history, pos))
    positions = {s["sequence"] for s in history["starts"] if s["sequence"] <= pos}
    for cause in state["blocked"].values():
        if (not isinstance(cause, list) or len(cause) != 2
                or any(type(n) is not int or n not in positions for n in cause) or cause[0] > cause[1]):
            raise ValueError("invalid session snapshot cause")
    return pos, state


def replay(history, policy, through, checkpoint=None):
    """Reference for the complete prefix, including a distinct prior session."""
    if type(through) is not int or not 0 < through <= len(history["eventSha256"]):
        raise ValueError("choose a position in the journal")
    if checkpoint is None and not any(separate_prior(s) for s in history["starts"] if s["sequence"] <= through):
        return engine.replay(history, policy, through, checkpoint)
    engine.check_policy(policy, history["starts"], through)
    pos, state = restore(history, checkpoint, policy, through)
    starts = [s for s in history["starts"] if pos < s["sequence"] <= through]
    for item in starts:
        engine.baseline(item)
    for item in starts:
        engine.transition(state, item, policy)
        if separate_prior(item):
            cause = state["blocked"].get("session/" + item["session"])
            if cause:
                state["blocked"]["session/" + item["handover"]["session"]] = cause
    return dict(schema=engine.SNAPSHOT, through=through, prefixSha256=engine.prefix(history, through),
                code=version(history, through), policy=policy, state=state, stateSha256=digest(encode(state)))


def observations(report):
    # The input pin already commits to each historical decision. Only the exceptions
    # need individual expectations. Rebuild preserved and missing decisions on demand.
    return [dict(sequence=r["sequence"], proposed=r["proposed"], outcome=r["outcome"],
                 blockedBy=r["blockedBy"], via=r["via"]) for r in report["rows"]
            if r["outcome"] not in ("unknown", "preserved")]


def freeze(report, snapshot):
    """Keep a short source reference and a behavioral expectation independent of a code hash."""
    return dict(schema=CASE, revision=report["revision"], through=report["through"],
                prefixSha256=snapshot["prefixSha256"], policy=report["policy"],
                code=report["code"], summary=report["summary"], stateSha256=report["stateSha256"],
                observations=observations(report))


def compare(case, history):
    through = case["through"]
    if (case["schema"] != CASE or type(through) is not int or not 0 < through <= len(history["eventSha256"])
            or case["prefixSha256"] != engine.prefix(history, through)):
        raise ValueError("historical session inputs differ or the journal is too short")
    validate(history)
    if (set(case["policy"]) != set(engine.BASE) or set(case["code"]) != {"engine", "rule"}
            or any(not engine.SHA.fullmatch(sha) for sha in case["code"].values())):
        raise ValueError("unknown session policy or code version")
    snapshot = replay(history, case["policy"], through)
    report = engine.report(history, digest(encode(history)), snapshot)
    expected = {row["sequence"]: row for row in case["observations"]}
    differences = []
    for row in report["rows"]:
        pos = row["sequence"]
        h = row["handover"]
        if pos in expected:
            old = expected.pop(pos)
        else:
            did = h["did"] if h and not row.get("override") else None
            old = dict(sequence=pos, proposed=did, outcome="preserved" if did else "unknown",
                       blockedBy=None, via=None)
        actual = {k: row[k] for k in ("sequence", "proposed", "outcome", "blockedBy", "via")}
        if encode(old) != encode(actual):
            differences.append(dict(sequence=pos, run=row["run"], before=old, after=actual, locator=row["locator"]))
    if expected:
        raise ValueError("case names starts outside the selected history")
    checked = freeze(report, snapshot)
    # The case supplies the original code and revision. Recompute all other
    # fields, including the complete dependency state and unassessed counts.
    checked.update(revision=case["revision"], code=case["code"])
    return dict(schema="factory-session-check/v1", caseSha256=digest(encode(case)), through=through,
                origin=case["revision"], originalCode=case["code"], testedCode=report["code"],
                stateSha256=report["stateSha256"], summary=report["summary"], differences=differences,
                matched=encode(case) == encode(checked) and not differences)


def run(args, offline):
    from . import session_worker
    case = bundle.read(args.case)
    if args.expect is not None and digest(encode(case)) != args.expect:
        raise ValueError("regression case differs from the supplied pin")
    if case["schema"] != CASE or not re.fullmatch("[0-9a-f]{40}", case["revision"]):
        raise ValueError("unsupported session case")
    collect, save = getattr(args, "collect", None), getattr(args, "save_worker", None)
    if (save and not collect) or (args.expect_worker is not None and not (collect or args.worker)) or (collect and args.history):
        raise ValueError("use --collect without --history to rebuild worker evidence before saving or comparing")
    packet = bundle.read(args.worker) if args.worker else None
    if args.worker and not isinstance(packet, dict):
        raise ValueError("expected a worker observation")
    if collect:
        rebuilt, history = session_worker.collect(case, *collect)
        if packet is not None and encode(rebuilt) != encode(packet):
            raise ValueError("worker observation differs from the collected job")
        packet = rebuilt
    sys.addaudithook(offline)
    if not collect:
        if args.history:
            history = files.read(args.history)[0]
        else:
            from .session_capture import checkout
            history = checkout(case["revision"], case["through"])
    result = compare(case, history)
    if packet is not None:
        pin = session_worker.verify(packet, result, args.expect_worker)
        result = dict(result, worker=dict(observation=packet, sha256=pin, checkedAgainstGit=bool(collect),
                                         pinned=bool(args.expect_worker), responseReproduced=True))
        if save:
            files.put(save, encode(packet) + b"\n")
    if args.json:
        print(encode(result).decode())
    else:
        summary = result["summary"]
        print(f"Checked {summary['total']} starts through event {result['through']} · "
              f"{summary['matched']} recorded handovers · {len(result['differences'])} changed decisions")
        if result["originalCode"] != result["testedCode"]:
            print("The reader or handover rule changed since the case was recorded.")
        if result["differences"]:
            first = result["differences"][0]
            print(f"First difference at event {first['sequence']} · {first['run']}")
            for label in ("before", "after"):
                row = first[label]
                print(f"  {label} · {row['outcome']} · {row['proposed'] or 'no proposal'}")
            print("Source", first["locator"])
        print("State SHA-256", result["stateSha256"])
        print("Case matched." if result["matched"] else "Case differs. Check the recorded expectations and the new state.")
        if packet is not None:
            basis = "checked against Git" if collect else "pinned import" if args.expect_worker else "unverified import"
            print(f"Worker report · {packet['attempt']} · {basis} · 1 test executed · no skips · network disabled")
            print(f"Reproduced the response from the journal · SHA-256 {packet['responseSha256']}")
            print("Worker identity and physical execution remain unauthenticated.")
            print("Observation SHA-256", pin)
    return int(not result["matched"])
