"""Review stricter control requirements against the finite decisions in published project reviews."""
import sys

from . import bundle, controls_v1, digest, encode, files, finite_calls, impact
from .controls_v1 import (GUARDS, INPUTS, NAMES, RECEIPT, SCHEMA, SIDES, arguments, describe, seal,
                          _capture, _choice, _dependents)
from .finite_calls import agrees as _agrees


def compare(data, sha, require, allowed, *, calls=None):
    """Reproduce the v1 report, then check all graded pairs before releasing it.

    readerSha256 names the original decision reader. Input admission can
    refuse a comparison but cannot amend that reader's decisions or pins.
    """
    pairs = {}
    report = controls_v1.compare(data, sha, require, allowed, calls=pairs)
    for (case, key), pair in pairs.items():
        try:
            finite_calls.admit(*pair)
        except ValueError as exc:
            raise ValueError(f"{case} · {key} · {exc}") from exc
    if calls is not None:
        calls.update(pairs)
    return report


def run(args, offline):
    require = set(args.require or ["stable"])
    if "none" in require:
        if len(require) != 1:
            raise ValueError("use --require none by itself")
        require.clear()
    revision = getattr(args, "rev", None)
    against = getattr(args, "against_git", False)
    importing = against or not args.evidence
    source, record = getattr(args, "source", None), getattr(args, "record", None)
    if bool(source) != bool(record) or source and args.witness:
        raise ValueError("run --source with --record or replay a --witness separately")
    if source and args.expect:
        raise ValueError("each recording has a fresh witness key, use --expect when replaying with --witness")
    if not importing and not source:
        sys.addaudithook(offline)
    if args.evidence:
        bundle.unhex(args.evidence[1])
        data, sha = files.read(*args.evidence)
        if revision and revision != data["revision"]:
            raise ValueError("project inventory belongs to another commit")
        if against and digest(encode(_capture(data["revision"]))) != sha:
            raise ValueError("project inventory differs from the pinned Git commit")
    else:
        data = _capture(revision or impact.REVISION)
        sha = digest(encode(data))
    if importing and not source:
        sys.addaudithook(offline)
    calls = {} if source or args.witness else None
    report = compare(data, sha, require, set(args.allow), calls=calls)
    failed = False
    if calls is not None:
        from . import control_source
        failed = control_source.review(report, data, calls, source, record, args.witness, offline)
    choice = report["choices"][report["selected"]]
    if args.expect is not None and choice["sha256"] != args.expect:
        raise ValueError("control comparison differs from the supplied digest")
    if args.draft_rule:
        from . import control_source
        files.put(args.draft_rule, control_source.draft(choice["require"]))
    if getattr(args, "save_evidence", None):
        files.save(args.save_evidence, data)
    if args.html:
        from . import controls_page
        files.put(args.html, controls_page.render(report, choice["sha256"]).encode())
    if args.json:
        sys.stdout.buffer.write(encode(report) + b"\n")
    else:
        describe(report, choice)
    return int(failed or args.check and bool(choice["unexpected"]))
