"""Reproduce a signed source review without executing code from the proposal."""
from dataclasses import dataclass
import difflib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from . import answer_v1, bundle, contrast, digest, encode, files, finite_calls, impact, implementation, native, rules, witness

FRAME = "factory-source-review/v1"
NAMES = {"choices": "runner_time.py", "rules": "timeout_policy.py"}
KINDS = ("budget", "step", "warning")

# This pin identifies exact program bytes for generated edits. A custom
# candidate instead goes through impact.check_scope and keeps its own ID.
CHECKED_RULES = "b74ee688aed1dd2da4ece9ca69b331b2c09196444472db9494b21dca7b0c7982"

# The original runner_time.py at the introduction of the purpose argument.
BASE = '''"""The runner's time decisions by purpose. Only the caller can dispatch work or read a clock."""


def budget(rules, purpose, estimate, explicit, ceiling):
    resources = {} if explicit is None else {"timeout": explicit}
    return rules.job_limit(estimate, resources, ceiling)


def warning(rules, purpose, ratio):
    return rules.warn(ratio)
'''


def _source(module):
    # A v1 candidate embeds the actual policy, never the local replay adapter.
    if module is rules:
        module = rules.time_v1
    elif module is finite_calls:
        module = finite_calls.v1
    return module.__loader__.get_data(module.__file__)


def default_rules(source):
    """Accept only a trusted local baseline when generating executable code."""
    return digest(source) == CHECKED_RULES or source == _source(rules)


def local_rules():
    from . import ROOT

    raw = (ROOT / "jobs" / NAMES["rules"]).read_bytes()
    if not default_rules(raw):
        raise ValueError("generated edits require an unmodified timeout policy baseline")
    return raw


def build(sources):
    """Reconstruct the exact three-member program as bytes only, even in the portable reader."""
    if set(sources) != set(NAMES) or any(not isinstance(s, str) for s in sources.values()):
        raise ValueError("expected both time rule sources")
    raw = {key: s.encode("utf-8") for key, s in sources.items()}
    # Parse the text without invoking codecs named by a supplied encoding cookie.
    impact.check_scope(sources["rules"])
    out = io.BytesIO()
    members = {"__main__.py": _source(answer_v1), **{name: raw[k] for k, name in NAMES.items()}}
    with ZipFile(out, "w") as archive:
        for name, data in members.items():
            info = ZipInfo(name)
            info.create_system = 3
            archive.writestr(info, data)
    program = out.getvalue()
    return dict(sources=sources, programSha256=digest(program)), program


def diff(path, before, after):
    """Exact LF boundaries, including a missing final newline, for display and patch generation."""
    def lines(raw):
        return [line.decode() for line in io.BytesIO(raw)]

    for line in difflib.unified_diff(lines(before), lines(after), "a/" + path, "b/" + path):
        yield line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"


def _attempt(number, candidate):
    sources = candidate["sources"]
    before = dict(choices=BASE.encode(), rules=_source(rules))
    changes = []
    for key, name in NAMES.items():
        changes.extend(diff("jobs/" + name, before[key], sources[key].encode()))
    return dict(number=number, programSha256=candidate["programSha256"], status="unstarted", rounds=[],
                code={k: digest(v.encode()) for k, v in sources.items()}, diff="".join(changes))


class MissingFrame(Exception):
    """A signed prefix ended before the next whole event."""


class NoResponse(Exception):
    """The signed completion reports an unsuccessful process."""


def _compare(compare, attempt, program, respond, reproduce, protocol, notify, trace, replay):
    """The writer and reader take the same path through the three conditional requests."""
    number = attempt["number"]

    def ask(q):
        n = len(attempt["rounds"])
        sha = digest(encode(q))
        protocol.start(number, n + 1, sha, program=attempt["programSha256"], kind=KINDS[n])
        attempt.update(status="unconfirmed")
        row = dict(kind=KINDS[n], questionsSha256=sha, inputs=len(q["calls"]) + len(q["steps"]), status="unconfirmed")
        attempt["rounds"].append(row)
        if trace is not None:
            trace.start(number, row, q)
        notify()
        event = respond(program, attempt, q)
        protocol.finish(event, attempt, q)
        row.update(status=event["status"], exit=event["exit"], elapsedNs=event["elapsedNs"])
        if event["status"] != "returned":
            attempt.update(status=event["status"])
            notify()
            raise NoResponse
        if "Confirm" in protocol.state:
            attempt["status"] = "awaiting report"
        else:
            upcoming = protocol.state["Ready"]["round"]
            attempt["status"] = f"awaiting {KINDS[upcoming - 1]} round"
        answer = event["answers"]
        if trace is not None:
            trace.finish(number, row, answer)
        row["answersSha256"] = digest(encode(answer))
        if reproduce:
            local = implementation.answer(q)
            if local["code"] != answer["code"]:
                raise ValueError("the trusted reader's own time sources differ from the selected edit")
            if encode(local) != encode(answer):
                raise ValueError(f"local runner did not reproduce the witnessed {KINDS[n]} response")
        notify()
        return answer

    from . import scope_review
    if replay is not None and compare is replay.comparison:
        report, sha, paths_pin = replay.project(attempt, ask)
        raw = None
    else:
        paths_pin = None
        if isinstance(compare, scope_review.Comparison):
            report, raw, paths_pin = compare.encoded(ask)
        else:
            report, _ = compare(ask)
            raw = encode(report)
        sha = digest(raw)
    protocol.report(number, sha)
    if trace is not None and replay is None:
        trace.reports[sha] = report, paths_pin
    s, i = report["summary"], report["impact"]
    attempt.update(status="returned", reportSha256=sha, drift=i["drift"], controls=len(i["controls"]),
                   violations=s["violations"], unexpected=s["unexpected"], changed=s["intended"] + s["unexpected"],
                   open=s["open"])
    if pair := report.get("combination"):
        attempt.update(lostWarnings=sum(r["state"] != "preserved" for r in pair["interactions"]),
                       restored=len(pair["restored"]), remaining=pair["budgetChanges"] - len(pair["restored"]))
    if extra := report.get("repair"):
        attempt.update({key: extra[key] for key in ("fixed", "preserved", "failed")})
    if paths := report.get("paths"):
        attempt.update(scope_review.outcome(paths, pin=paths_pin))
    notify()
    return report, raw


def _single(plan, signed=None):
    """Reuse only a declaration already reproduced on this exact import in this verification."""
    if set(plan) != {"package", "intent", "candidates"}:
        raise ValueError("unexpected proposal registration")
    package = plan["package"]
    history = package["history"]
    intent, receipt = plan["intent"], package["body"]["review"]
    inputs = history, receipt["historySha256"], intent, history["inbox"]
    if signed is not None and encode(intent) == encode(receipt):
        compare = impact.bind_policy(*inputs, signed["policy"])
    else:
        compare = impact.prepare(*inputs)
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= witness.MAX_ATTEMPTS:
        raise ValueError(f"register between one and {witness.MAX_ATTEMPTS} candidates")
    return [(candidate, compare) for candidate in candidates]


def evaluate(plan, publish, respond, selected=None, reproduce=False, views=None):
    return attempts(_single(plan), publish, respond, selected, reproduce, views)


def attempts(cases, publish, respond, selected=None, reproduce=False, views=None, *,
             progress=None, stream=None, expect=None):
    summary, displayed, _ = _attempts(cases, publish, respond, selected, reproduce, views,
                                      progress=progress, stream=stream, expect=expect)
    return summary, displayed


def _attempts(cases, publish, respond, selected, reproduce, views, *,
              progress, stream, expect, keep_bytes=False, traces=None, replay=None):
    if selected is not None and (type(selected) is not int or not 1 <= selected <= len(cases)):
        raise ValueError("attempt outside the registered range")
    if reproduce and selected is None and len(cases) > 1:
        raise ValueError("choose --attempt when reproducing one of several candidates")
    attempts, programs, displayed, viewing = [], [], None, selected
    encoded = None
    for number, (candidate, _) in enumerate(cases, 1):
        rebuilt, program = build(candidate["sources"])
        if rebuilt != candidate:
            raise ValueError("candidate archive does not match its source and the version 1 adapter")
        attempts.append(_attempt(number, candidate))
        programs.append(program)
    # In a live exchange the protocol owns publication of all three
    # record types. A replay instead reads each authenticated link.
    protocol = witness.Exchange(len(cases), len(KINDS), report=True, stream=stream, publish=publish, expect=expect)

    def notify():
        if progress is not None:
            progress(protocol.state, protocol.pending, attempts)

    notify()
    for attempt, program, (_, compare) in zip(attempts, programs, cases, strict=True):
        number = attempt["number"]
        try:
            report, raw = _compare(compare, attempt, program, respond, reproduce and selected in (None, number),
                                   protocol, notify, traces, replay)
        except MissingFrame:
            break
        except NoResponse:
            continue
        else:
            if views is not None:
                views[number] = report
            if number == selected or selected is None and displayed is None:
                displayed = report
                viewing = number
                if keep_bytes:
                    encoded = raw
            del raw
    checked = [attempts[selected - 1]] if selected else attempts
    passed = all(a["status"] == "returned" and not (a["drift"] or a["controls"] or a["violations"]
                                                   or a["unexpected"] or a.get("failed") or a.get("lostWarnings")
                                                   or a.get("remaining") == 0 or a.get("outsideQuestions")
                                                   or a.get("missedQuestions") or a.get("protectedPassesLost")
                                                   or a.get("missedWindows"))
                 for a in checked)
    summary = dict(attempts=attempts, complete=protocol.complete, matched=passed, ok=protocol.complete and passed,
                   scope=selected or "all", selected=viewing, reproduced=bool(reproduce and displayed))
    return summary, displayed, encoded


@dataclass(frozen=True)
class Inspection:
    """The validated registration and its reports. Only summary["ok"] indicates a passing selection."""
    summary: dict
    report: dict | None
    evidence: dict
    plan: dict
    cases: list
    # Retain only the selected report's original commitment input, on request.
    report_bytes: bytes | None = None
    # Only for paired replay. Each batch has a signed start. An absent
    # reply covers both pending and failed calls, distinguished in summary.
    traces: contrast.Capture | None = None


def inspect(raw, **options):
    result = verify(raw, **options)
    return result.summary, result.report, result.evidence


def verify(raw, *, expected=None, fingerprint=None, publisher=None, openings=(), selected=None, reproduce=False,
           views=None, single=False, page_sha=None, scope=None, keep_bytes=False, trace=False):
    raw = witness.snapshot(raw)
    sha = digest(raw)
    if expected is not None and sha != expected:
        raise ValueError("source review differs from supplied digest")
    if fingerprint is None and expected is None:
        raise ValueError("supply the review file SHA-256 or the witness fingerprint")
    if fingerprint is not None:
        bundle._hex(fingerprint)
    source = witness.open_frames(raw, fingerprint)
    review = _replay(source, publisher, openings, selected, reproduce, views, single, page_sha, scope,
                     keep_bytes=keep_bytes, trace=trace)
    review.summary.update(transcriptSha256=sha, pinned=fingerprint is not None, filePinned=expected is not None)
    return review


def _replay(source, publisher, openings, selected, reproduce, views, single, page_sha, scope, progress=None,
            *, keep_bytes=False, trace=False, shared=None, replay=None):
    schema, key, frames = source
    from . import combination, repair, scope_review
    kinds = {repair.FRAME: "repair", combination.FRAME: "combined", scope_review.FRAME: "scoped"}
    if schema != FRAME and (single or schema not in kinds):
        raise ValueError("expected a single source review")
    if (page_sha is not None or scope is not None) and schema != scope_review.FRAME:
        raise ValueError("page and scope pins require a question review")

    def take():
        try:
            return next(frames)[1]
        except StopIteration:
            raise MissingFrame from None

    def confirm(expected):
        if encode(take()) != encode(expected):
            raise ValueError("signed request or report differs from the reconstructed review")

    if schema == scope_review.FRAME:
        if publisher is not None or openings:
            raise ValueError("the private page contains an unsigned history without openings")
        plan, cases, evidence = scope_review.start(frames, page_sha, scope, shared=shared)
    else:
        plan = take()
        if schema == FRAME:
            signed, evidence = bundle.inspect(plan["package"], openings, publisher)
            cases = _single(plan, signed)
        elif schema == repair.FRAME:
            cases, evidence = repair.prepare(plan, publisher=publisher, openings=openings)
        else:
            cases, evidence = combination.prepare(plan["parents"], publisher=publisher, openings=openings,
                                                   policy=plan.get("rules"))
            if encode(plan) != encode(combination.registration(plan["parents"], cases)):
                raise ValueError("combined registration differs from the derived programs")
    traces = contrast.Capture(len(cases)) if trace else None
    summary, displayed, encoded = _attempts(cases, None, lambda *_: take(), selected, reproduce, views,
                                            progress=progress, stream=frames, expect=confirm, keep_bytes=keep_bytes,
                                            traces=traces, replay=replay)
    if schema != FRAME:
        summary[kinds[schema]] = True
    if next(frames, None) is not None:
        raise ValueError("unexpected frame after the registered attempts")
    summary["fingerprint"] = key
    return Inspection(summary, displayed, evidence, plan, cases, encoded, traces)


def comparisons(raw, expected, attempt):
    """Open a private baseline. The returned function accepts (journal or reference, pin, attempt)."""
    bundle.unhex(expected)
    if type(attempt) is not int:
        raise ValueError("select an explicit attempt")
    return _comparisons(verify(raw, expected=expected, selected=attempt, trace=True))


def _comparisons(parent, scope=None):
    replay = contrast.Replay(parent) if parent.summary.get("scoped") and native.library() else None
    count = 0

    def compare_peer(data, expected, attempt, *, audit=False):
        nonlocal count
        result = _peer(parent, data, expected, attempt, replay, scope=scope,
                       audit=audit or (count + 1) % 32 == 0)
        count += 1
        # Detach the reply. A caller can edit even the nested round
        # summaries without mutating the parent or a later comparison.
        return json.loads(encode(result))

    return compare_peer


def _peer(parent, raw, expected, number, replay=None, *, scope=None, audit=False):
    """Check a second journal against a private, fully replayed parent."""
    from . import review_reference, scope_review, series

    if type(number) is not int or number < 1 or type(parent.summary["scope"]) is not int:
        raise ValueError("select an explicit attempt on each side")
    bundle.unhex(expected)
    if type(raw) is not bytes or len(raw) > series.LIMIT:
        raise ValueError("comparison expects up to 64 MiB of immutable bytes")
    shared = None
    if parent.summary.get("scoped"):
        shared = parent.cases[0][1]
        if raw.startswith(b'{"registration":'):
            raw = review_reference.restore_peer(raw, parent.plan["page"], shared, expected)
    if len(raw) > series.LIMIT or digest(raw) != expected:
        raise ValueError("comparison journal exceeds 64 MiB or differs from its supplied digest")
    source = (witness.open_peer(raw, scope_review.FRAME, shared.payload)
              if shared is not None else witness.open_frames(raw))
    if (source[0] == scope_review.FRAME) != (shared is not None):
        raise ValueError("different review contexts")
    other = _replay(source, None, (), number, False, None, False, None, scope,
                    trace=True, shared=shared, replay=replay)
    other.summary["transcriptSha256"] = expected
    result = contrast.compare(parent, other)
    if audit and shared is not None:
        full = verify(raw, expected=expected, selected=number, scope=scope, trace=True)
        if encode(result) != encode(contrast.compare(parent, full)):
            raise RuntimeError("incremental comparison differs from independent replay")
    return result


def follow(stream, emit, *, fingerprint, expected=None, prefix=None, selected=None, publisher=None,
           openings=(), reproduce=False, page_sha=None, scope=None, save_series=None, committed=None):
    """Emit a provisional projection after each checked record. Only EOF can close the review."""
    import hashlib

    if not fingerprint:
        raise ValueError("supply --expect-witness to follow a signed review")
    bundle._hex(fingerprint)
    if expected is not None:
        bundle._hex(expected)
    if prefix is not None:
        bundle._hex(prefix[1])
    writer = None
    if save_series is not None:
        from . import series
        writer = series.Writer()
    transcript = hashlib.sha256()
    head = transcript.hexdigest()
    size = count = 0
    pending = None
    resuming = prefix is not None

    def lines(source):
        nonlocal size, count, head
        limit = 64 << 20
        while raw := source.readline(limit + 1):
            raw = witness.snapshot(raw)
            if len(raw) > limit or not raw.endswith(b"\n"):
                raise ValueError("incomplete witness record or line over 64 MiB")
            if writer is None:
                transcript.update(raw)
                head = transcript.hexdigest()
            else:
                head = writer.add(raw, append=True)
            size += len(raw)
            count += 1
            yield raw[:-1]

    def records():
        nonlocal resuming
        if prefix is not None:
            yield from lines(prefix[0])
            if count == 0 or head != prefix[1]:
                raise ValueError("signed prefix differs from the supplied digest")
            resuming = False
            emit(pending)
        yield from lines(stream)

    def progress(state, outstanding, attempts):
        nonlocal pending
        # Only bounded counters, program identities and commitments leave
        # this process. Even an echoed diff can contain private source.
        fields = ("number", "programSha256", "status", "reportSha256", "drift", "controls", "violations",
                  "unexpected", "changed", "open", "lostWarnings", "restored", "remaining", "fixed", "preserved",
                  "failed", "intendedQuestions", "missedQuestions", "outsideQuestions", "blockedQuestions",
                  "unknownQuestions", "pathsSha256", "protectedPassesLost", "missedWindows")
        items = []
        for attempt in attempts:
            item = {k: attempt[k] for k in fields if k in attempt}
            if attempt["rounds"]:
                latest = attempt["rounds"][-1]
                keys = ("kind", "questionsSha256", "inputs", "status", "exit", "elapsedNs", "answersSha256")
                item["latest"] = {k: latest[k] for k in keys if k in latest}
            items.append(item)
        if state == "Complete":
            upcoming = dict(kind="eof")
        else:
            phase, data = next(iter(state.items()))
            upcoming = dict(kind={"Ready": "start", "Pending": "answer", "Confirm": "report"}[phase],
                            attempt=data["attempt"])
            if "round" in data:
                upcoming["round"] = KINDS[data["round"] - 1]
        pending = dict(schema="factory-review-progress/v1", fingerprint=fingerprint, records=count, bytes=size,
                       transcriptSha256=head, attempts=items, next=upcoming, final=False)
        if outstanding is not None:
            record, offset, ordinal, subject = outstanding
            pending["pendingRequest"] = dict(recordSha256=record, sequence=offset, ordinal=ordinal,
                                             questionsSha256=subject)
        if not resuming:
            emit(pending)

    source = witness.open_lines(records(), fingerprint, committed=committed)
    review = _replay(source, publisher, openings, selected, reproduce, None, False, page_sha, scope, progress)
    sha = head
    if expected is not None and sha != expected:
        raise ValueError("source review differs from supplied digest")
    summary = review.summary
    summary.update(transcriptSha256=sha, pinned=True, filePinned=expected is not None)
    result = {k: summary[k] for k in ("complete", "matched", "ok", "selected", "scope", "reproduced", "filePinned")}
    if writer is not None:
        # A verified prefix can be incomplete. Never publish a series on
        # malformed input, a failed signature or a wrong final pin.
        saved = writer.save(save_series)
        result["seriesSha256"] = saved["sha256"]
    emit(dict(pending, final=True, next=None if result["complete"] else pending["next"], **result))
    return review


def reconcile(copies, fingerprint, *, transport=None, expected=None, selected=None,
              publisher=None, openings=(), page_sha=None, scope=None):
    """Compare loose signed copies or one pinned series. Never return a partial comparison."""
    from . import series

    if fingerprint is None:
        raise ValueError("supply --expect-witness to compare signed copies")
    bundle.unhex(fingerprint)
    if expected is not None:
        bundle.unhex(expected)
    if selected is not None and (type(selected) is not int or selected < 1):
        raise ValueError("expected a positive attempt number")
    openings = tuple(openings)
    paths = {}
    ends = {}

    def replay(i, raw, pin):
        if len(paths) >= 32:
            raise ValueError("more than 32 distinct maximal review histories")
        rows, links = [], []
        follow(io.BytesIO(raw), rows.append, fingerprint=fingerprint, expected=pin,
               selected=selected, publisher=publisher, openings=openings, page_sha=page_sha, scope=scope,
               committed=lambda record, event: links.append((record, event)))
        ends[i] = rows.pop()  # EOF, never an additional signed record
        paths[i] = rows
        for row, (record, event) in zip(rows, links, strict=True):
            row["recordSha256"] = record
            if event is not None:
                row["eventSha256"] = event
        return [(row["bytes"], row["transcriptSha256"]) for row in rows]

    tree = series.histories(copies, replay, transport=transport)
    return _report_copies(tree, paths, ends, fingerprint, transport, selected, expected)


def _report_copies(tree, paths, ends, fingerprint, transport, selected, expected):
    points = []
    for node in tree["points"]:
        i, n = node["copy"], node["records"]
        row = paths[i][n - 1]
        point = {key: row[key] for key in ("bytes", "records", "transcriptSha256", "next", "pendingRequest",
                                           "recordSha256", "eventSha256") if key in row}
        parent = node["parent"]
        point.update(member=i + 1, parent=None if parent is None else points[parent]["transcriptSha256"])
        if parent is not None:
            attempt = points[parent]["next"]["attempt"]
            observation = row["attempts"][attempt - 1]
            point.update(attempt=attempt, status=observation["status"])
            if "latest" in observation:
                point["latest"] = observation["latest"]
        points.append(point)
    tips = []
    for pos in tree["tips"]:
        point = points[pos]
        end = ends[point["member"] - 1]
        tips.append(dict(member=point["member"], **{k: end[k] for k in (
            "transcriptSha256", "records", "complete", "matched", "attempts", "selected")}))
    if expected is not None and not any(t["transcriptSha256"] == expected for t in tips):
        raise ValueError("expected journal digest is not a maximal copy")
    forks = [dict(after=points[p]["transcriptSha256"], records=points[p]["records"],
                  successors=[points[i]["transcriptSha256"] for i in children],
                  sameEvent=len({points[i]["eventSha256"] for i in children}) == 1)
             for p, children in tree["forks"]]
    return dict(schema="factory-review-copies/v1", fingerprint=fingerprint, seriesSha256=transport,
                scope=selected or "all", expected=expected, consistent=not forks,
                ok=not forks and tips[0]["complete"] and tips[0]["matched"],
                members=[points[i]["transcriptSha256"] for i in tree["copies"]],
                positions=points, tips=tips, forks=forks)


def _stream(args, offline):
    from contextlib import ExitStack

    selection_in_series = getattr(args, "series", None)
    if not args.follow and (args.resume or selection_in_series or args.check_runner
                            or getattr(args, "save_series", None)):
        raise ValueError("reconciliation accepts only original journals and offline checks")
    if selection_in_series and not args.resume:
        raise ValueError("with --follow use --series to select a --resume prefix")
    if (args.basis or args.basis_page or getattr(args, "from_git", False)
            or args.save_reference or args.save_page
            or args.save_journal or args.save_basis or args.branch or args.expect_replay or args.html or args.json
            or args.forks or args.map or args.pick or args.expect_pick):
        raise ValueError("streaming and reconciliation read signed records and emit JSON only")
    sys.addaudithook(offline)
    selection = bundle.read(args.scope) if args.scope else None
    if args.scope and not isinstance(selection, dict):
        raise ValueError("expected a question selection")
    options = dict(fingerprint=args.expect_witness, expected=args.expect, selected=args.attempt,
                   publisher=args.publisher, page_sha=args.expect_page, scope=selection,
                   openings=[bundle.read(p) for p in args.open or []])
    if not args.follow:
        from . import series
        if args.reconcile_series:
            path, pin = args.reconcile_series
            result = reconcile(series.read(path), transport=pin, **options)
        else:
            result = reconcile((series.read(p) for p in args.reconcile), **options)
        print(encode(result).decode())
        return int(not result["ok"])
    with ExitStack() as stack:
        prefix = None
        if args.resume:
            path, pin = args.resume
            if selection_in_series:
                from . import series
                prefix = io.BytesIO(series.member(path, selection_in_series, pin)), pin
            else:
                prefix = stack.enter_context(open(path, "rb")), pin
        review = follow(sys.stdin.buffer, lambda row: print(encode(row).decode(), flush=True),
                        prefix=prefix, reproduce=args.check_runner, save_series=getattr(args, "save_series", None),
                        **options)
    return int(not review.summary["ok"])


def arguments(parser):
    from . import review_reference
    review_reference.arguments(parser)
    parser.add_argument("--compare", nargs=3, metavar=("FILE", "SHA256", "ATTEMPT"),
                        help="compare --attempt to a second signed review on this baseline, optionally with --json")
    parser.add_argument("--resume", nargs=2, metavar=("PREFIX", "SHA256"),
                        help="with --follow, recheck this signed prefix before reading new records on stdin")
    parser.add_argument("--expect", help="pin the SHA-256 of the complete signed journal")
    parser.add_argument("--expect-witness", help="pin the local witness key (required without --expect)")
    parser.add_argument("--expect-page", help="require this original private question page SHA-256")
    parser.add_argument("--scope", type=Path, help="require this exact question selection on both sides of a comparison")
    parser.add_argument("--branch", nargs=2, metavar=("FILE", "SHA256"),
                        help="attach a separately checked prepared test to this question review")
    parser.add_argument("--expect-replay", help="require this SHA-256 of the separate finite JVM decision")
    parser.add_argument("--publisher", help="require this import publisher (warning import for a combined review)")
    parser.add_argument("--attempt", type=int, help="check one registered edit (default: require all to match)")
    parser.add_argument("--open", type=Path, action="append", help="verify an opening (warning import for combined reviews)")
    parser.add_argument("--check-runner", action="store_true", help="also ask this trusted reader's own runner functions")
    parser.add_argument("--html", type=Path, help="write the selected edit and its consequences")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="print the selected report, all attempts and evidence")
    output.add_argument("--forks", action="store_true", help="try question targets on this verified history over JSON lines")
    search = parser.add_mutually_exclusive_group()
    search.add_argument("--map", type=Path, help="compare budget groupings for every assessment and linked question offline")
    search.add_argument("--pick", type=Path, help="recompute a budget selection and replay its full consequences")
    parser.add_argument("--expect-pick", help="require this SHA-256 of the complete dependency report for --pick")


def describe_attempt(a):
    if a["status"] != "returned":
        return f"{a['status']} after {len(a['rounds'])} starts"
    interaction = (f" · unsupported warning changes {a['lostWarnings']:,} · budgets restored {a['restored']:,}"
                   if "lostWarnings" in a else "")
    if a.get("remaining") == 0:
        interaction += " · NO budget changes retained"
    if "fixed" in a:
        interaction += (f" · later receipts {a['fixed']} fixed · {a['preserved']} preserved · "
                        f"{a['failed']} failed or open")
    if "pathsSha256" in a:
        interaction += (f" · questions {a['intendedQuestions']} intended · {a['outsideQuestions']} outside scope"
                        f" · {a['missedQuestions']} missed · {a['unknownQuestions']} unknown")
    if "protectedPassesLost" in a:
        interaction += f" · {a['protectedPassesLost']} exposed passes · {a['missedWindows']} missed windows"
    return (f"{a['changed']:,} changed · {a['open']:,} open · {a['drift']:,} mismatches · "
            f"{a['controls']} failed controls · {a['unexpected']:,} unexpected · {a['violations']:,} violations{interaction}")


def run(args, offline):
    from . import review_reference
    if args.compare and (args.follow or args.reconcile or args.reconcile_series or args.check_runner
                         or args.html or args.forks or args.map or args.pick or args.branch or args.expect_replay
                         or args.save_basis or args.save_journal or args.save_page or args.save_reference):
        raise ValueError("--compare accepts two signed reviews and optional --json")
    if args.follow or args.reconcile or args.reconcile_series:
        return _stream(args, offline)
    if getattr(args, "save_series", None):
        raise ValueError("--save-series requires --follow")
    if args.resume:
        raise ValueError("--resume requires --follow")
    if ((args.expect_pick is not None and not args.pick) or args.forks and (args.map or args.pick)
            or args.map and args.html):
        raise ValueError("choose --forks, --map, or --pick [--expect-pick SHA256] [--html FILE]")
    if args.expect_replay is not None and (args.map or not (args.branch or args.example and not args.pick)):
        raise ValueError("--expect-replay requires an attached JVM comparison")
    importing = not (args.basis or args.basis_page) and (args.example or getattr(args, "from_git", False))
    if not importing:
        sys.addaudithook(offline)
    raw = review_reference.read(args)
    if importing:
        sys.addaudithook(offline)
    if args.compare and (args.attempt is None or args.expect is None):
        raise ValueError("use --expect and --attempt on the first review with --compare")
    views = {} if args.html and not args.pick else None
    selection = bundle.read(args.scope) if args.scope else None
    if args.scope and not isinstance(selection, dict):
        raise ValueError("expected a question selection")
    review = verify(raw, expected=args.expect, fingerprint=args.expect_witness,
                    publisher=args.publisher, selected=args.attempt, reproduce=args.check_runner,
                    page_sha=args.expect_page, scope=selection,
                    openings=[bundle.read(p) for p in args.open or []], views=views,
                    keep_bytes=args.json and not args.compare,
                    trace=bool(args.compare or args.forks and args.attempt is not None))
    summary, report, evidence = review.summary, review.report, review.evidence
    branch = comparison = None
    if args.example or (args.branch and not args.pick):
        from . import prepared_test
        packet, pin = review_reference.branch(args)
        if digest(encode(packet)) != pin:
            raise ValueError("noncanonical worker observation")
        comparison = prepared_test.verify(packet, prepared_test.Target(review),
                                          expected_replay=None if args.pick else args.expect_replay)
        branch = dict(packet=packet, sha256=pin)
        if comparison is not None:
            branch["comparison"] = comparison
    if args.forks and not review.summary.get("scoped"):
        raise ValueError("forking question targets requires a signed question review")
    branch_failed = bool(branch and prepared_test.failed(packet, comparison))
    failed = not summary["ok"] or branch_failed
    compare_peer = _comparisons(review, selection) if review.traces is not None else None
    if args.compare:
        from . import series
        if branch_failed:
            raise ValueError("the example worker observation failed its checks")
        path, expected, attempt = args.compare
        result = compare_peer(series.read(path), expected, int(attempt))
        if args.json:
            print(encode(result).decode())
        else:
            contrast.describe(result)
        return int(not result["ok"])
    if args.map or args.pick:
        from . import precision
        mismatch = precision.run(args, review)
        review_reference.save(args, raw, review)
        return int(failed or mismatch)
    review_reference.save(args, raw, review)
    if args.html and report:
        if summary.get("scoped"):
            from . import scope_review_page
            html = scope_review_page.render(summary, views, evidence, branch=branch)
        else:
            from . import page
            html = page.render(report, evidence, proposal=summary, views=views)
        files.put(args.html, html.encode())
    elif args.html:
        print("No complete report to render for this selection.", file=sys.stderr)
    if args.forks:
        from . import scope_forks
        scope_forks.serve(review, branch, sys.stdin.buffer, sys.stdout.buffer, compare_peer=compare_peer)
    elif args.json:
        data = dict(proposal=summary, report=report, evidence=evidence)
        if branch:
            data["branch"] = branch
        parts = files.object_parts(data, report=review.report_bytes or b"null")
        sys.stdout.buffer.writelines([*parts, b"\n"])
    else:
        if summary.get("scoped"):
            print("Original page · unsigned history · SHA-256", evidence["pageSha256"])
            print("Question scope SHA-256", evidence["scopeSha256"])
        else:
            label = "Warning import" if summary.get("combined") else "Signed import"
            print(label, "·", evidence["publisher"], "·", "pinned" if evidence["pinned"] else "unpinned")
        print("Local witness ·", summary["fingerprint"], "·", "pinned" if summary["pinned"] else "unpinned")
        state = "complete" if summary["complete"] else "INCOMPLETE"
        print("Source review ·", summary["transcriptSha256"], "·", state + (" · file digest matched" if summary["filePinned"] else ""))
        scope = f"attempt {args.attempt}" if args.attempt else "all attempts"
        print("Checking", scope, "· local process observations only · other registrations may exist")
        for a in summary["attempts"]:
            print(f"  {a['number']} · {a['programSha256'][:12]} · {describe_attempt(a)}")
        if summary["matched"] and not summary["complete"]:
            print("Selected calls matched. The incomplete registration prevents acceptance.")
        if report:
            selected = summary["selected"]
            print(f"Viewing attempt {selected} · report SHA-256", summary["attempts"][selected-1]["reportSha256"])
            impact._describe(report, replay=True, witnessed=True)
            if summary.get("scoped"):
                from . import paths
                paths.describe(report["paths"], summary["attempts"][selected-1]["pathsSha256"])
            if "combination" in report:
                from . import combination
                combination.describe(report)
            if "repair" in report:
                from . import repair
                repair.describe(report["repair"])
            if summary["reproduced"]:
                print("All three answers reproduced by the local runner functions.")
        if branch:
            prepared_test.describe(packet, source=False, comparison=comparison)
    return int(failed)
