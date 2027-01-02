"""Tests."""
from collections import Counter
import json
import re
import time
from pathlib import Path

from .areas import ROOT, Said, load, tool
from ..libs import layout
from .run import CHANGE, LINES, NO, START, WRONG, Answer, Refused, command

RUNNER = "lib/tools/test_costs.py"
RUST_TEST_ROOTS = ("lib/src/", "lib/tests/", *(place + "/" for place in layout.places("engine")))


@command("test", group=True)
def test_commands():
    """Find test evidence, check guards or run quick tests. See test --help."""
    from .run import TABLE, listing

    entries = [item for name, item in TABLE.items() if name.startswith("test ")]
    return Answer(listing(entries), [item.use for item in entries])


def _attempts(parts):
    def describe(part):
        profile = part["profile"]
        tier = profile.get("TEST_COST", "?")
        if profile.get("JVMCONTRACT_TEST_TIER", tier) != tier:
            tier += " / JVM " + profile["JVMCONTRACT_TEST_TIER"]
        heard = " (observed " + ", ".join(part["observed"]) + ")" if part.get("observed") else ""
        return f"#{part['number']} {part['status']}{heard} [{tier}]"
    return ", ".join(map(describe, parts))


def _gaps(data, *sides):
    return [*(["check run order"] if data["chronology"] != "later" else []), *(f"{side} · {issue}" for side in sides for issue in data[side]["issues"])]


def _two_runs(data, before, after, changed):
    """What a reader needs to know about both runs of a comparison, with the number of CHANGED profiles."""
    order = "as given" if data["chronology"] == "later" else data["chronology"]
    lines = [f"Run order {order} · recorded trees {data['trees']} · changed profiles {changed}"]
    for side in (before, after):
        run = data[side]
        tree = run.get("tree") or "unknown"
        if run.get("endTree") != run.get("tree"):
            tree += " → " + (run.get("endTree") or "unknown")
        lines.append(f"{side}  {run['id']}  tree {tree}" + ("" if run.get("verified") else " (unverified)"))
    if unsupported := sorted(set(data[before]["unsupported"] + data[after]["unsupported"])):
        lines.append("Outside Python comparison  " + ", ".join(unsupported))
    return lines


@command("test failures")
def failures(original: "ORIGINAL", later: "LATER"):
    """Follow each first-attempt Python failure or error into a second saved run.

    Give two distinct run IDs, earlier first. Tests match by file and full name.
    Across a recorded folder move, the module name can change if the class and
    method identify one case in each file. If either run includes both paths,
    the files stay separate.

    The report compares recorded profiles. Use --full for every attempt and gap
    or --json for the structured comparison.
    Exit 1 flags incomplete or contradictory evidence or uncertain order. Exit 0 can
    include failed or absent tests. This starts nothing and clears no investigation."""
    try:
        data = load("build.checks.failed_again").compare(original, later)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    rows = data["failures"]
    totals = Counter(r["outcome"] for r in rows)
    gaps = _gaps(data, "original", "later")
    if "conflicting" in totals:
        gaps.append("conflicting attempts")
    counts = " · ".join(f"{n} {status}" for status, n in totals.items())
    lines = [f"Python failures and errors identified on attempt 1  {len(rows)} · evidence gaps {len(gaps)}",
             *_two_runs(data, "original", "later", sum(r["profiles"] == "different" for r in rows))]
    if counts:
        lines.append("Second run  " + counts)
    if rows:
        lines.append("Names and results alone cannot establish unchanged assertions, conditions or a repair.")
    lines.extend(gaps)

    for row in rows:
        lines.append(f"{row['target']}::{row['name']}  {_attempts(row['original'])} → {_attempts(row['later'])}")
    return Answer(lines, data, code=NO if gaps else 0)


@command("test added")
def added(first: "FIRST", second: "SECOND"):
    """Compare the Python tests that two saved runs exercised, also if everything passed.

    Give two distinct run IDs, earlier first. A test counts once per run if any attempt
    gave a result other than a skip. Tests match by file and full name.
    Across a recorded folder move, the module name can change if the class and
    method identify one case in each file. If either run includes both paths,
    the files stay separate.

    The report lists new failures in the second run, including those that passed
    on retry, then gaps. Missing, incomplete or contradictory evidence leaves the
    other run's test open and its failure marked as possibly new. Use --full to see
    tests exercised by both runs and skipped tests. This reads every Python attempt.
    Use test failures to follow known failures. Exit 1 flags gaps or uncertain order.
    This starts nothing and can't tell whether a review was worth it."""
    try:
        data = load("build.checks.failed_again").added(first, second)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    cases = data["cases"]
    by = Counter(c["by"] for c in cases)
    why = {"newly exercised": "new failure, only the second run exercised it", "passed before": "new failure, it passed in the first run",
           "unclear": "failure, maybe new"}
    fails = sorted((c for c in cases if c["failure"]), key=lambda c: [*why].index(c["failure"]))  # the certain ones first
    unclear = sum(c["failure"] == "unclear" for c in fails)
    gaps = _gaps(data, "first", "second")
    ran = {side: sum(c[side]["state"] == "ran" for c in cases) for side in ("first", "second")}
    lines = [f"Python tests exercised  first {ran['first']} · second {ran['second']} · both {by['both']}",
             f"Only the first {by['first']} · only the second {by['second']} · open {by['open']} · skipped or absent in both {by['neither']}",
             f"New failures {len(fails) - unclear} · maybe new {unclear} · evidence gaps {len(gaps)}",
             *_two_runs(data, "first", "second", sum(c["profiles"] == "different" for c in cases))]

    def shown(label, case):
        return f"{label}  {case['target']}::{case['name']}  {_attempts(case['first']['attempts'])} → {_attempts(case['second']['attempts'])}"

    def group(which, label):
        return [shown(label, c) for c in cases if c["by"] == which and not c["failure"]]

    fails, lost = [shown(why[c["failure"]], c) for c in fails], ["gap  " + gap for gap in gaps]
    # Both kinds have a place in the short answer, whatever the other one's length.
    lines += [*fails[:3], *lost[:3], *fails[3:], *lost[3:], *group("second", "only second"), *group("first", "only first"), *group("open", "open")]
    if by["first"] or by["second"]:
        lines.append("A name can't show that a test checked the same in both runs, or who found something.")
    return Answer(lines, data, details=(*group("both", "both"), *group("neither", "skipped or absent in both")), code=NO if gaps else 0)


@command("test escapes")
def escapes(query: "PATH|ID|VF|TEST" = None, *, changed=False, from_: "REV" = None, patterns=False,
            search: "TEXT" = None, needs_work=False, related: "WORDS|ID" = None):
    """Find prior defects, guard selectors and gaps for a change.

    Give a repository path, record ID, VF or exact selector. A path also shows deprecation
    advice before editing or adding a file. --changed uses the current diff or the series
    since --from REV. --search finds a symptom, path, invariant or lesson.
    Add --related "empty home runner" to a scope for up to three explained suggestions, for example
    test escapes --changed --related "empty home runner". A record ID or VF also works as the reference.
    This view shows the exact scope's follow-ups first and starts no replay. --full includes all records.
    --patterns flags two independent escapes with the same invariant and missed check.
    Additional sightings count separately. --full includes the records.
    --needs-work shows disputed or missing facts, unproved guards and outstanding
    confirmations. This read-only view never runs a replay, even for VF-150.
    These views do not test the guards. Asking for VF-150 also replays its first pin and controls.
    That check needs jsonschema and returns 1 if it differs or cannot run."""
    if related is not None and (patterns or search is not None or not (changed or query)):
        raise Refused("use --related with a path, ID, VF, selector or --changed [--from REV]", WRONG)
    if from_ and not changed or patterns and (changed or query or search or needs_work) or search and (changed or query):
        raise Refused("choose a lookup, --search, --changed [--from REV] or --patterns", WRONG)
    try:
        files = load("test_costs").changed_paths(ROOT, from_) if changed else None
        if related is not None:
            lines, data = load("build.checks.review_lessons").view(ROOT, query, files, related, load("factory.older.doc_links").anchors)
            if query and not changed and not data["records"] and query.startswith(("VF-", "esc-")) and data["complete"]:
                raise Refused("no such record or finding in the current register", WRONG)
        else:
            lines, data = load("build.checks.escapes").view(ROOT, query, files=files, grouped=patterns, search=search,
                                               needs_work=needs_work, anchors=load("factory.older.doc_links").anchors if needs_work else None)
    except (OSError, ValueError, SystemExit) as error:
        raise Refused(str(error)) from None
    if query and not changed and "::" not in query and not query.startswith(("VF-", "esc-", "replay:")):
        from ..libs import deprecation

        report = deprecation.explain(ROOT, query.removeprefix("./").rstrip("/"))
        if report["findings"] or not report["ok"]:
            lines = deprecation.lines(report) + lines
            data["deprecations"] = report
    if related is not None:
        return Answer(lines, data, details=(json.dumps(data, indent=2),), code=0 if data["complete"] else NO)
    if query and not changed and not data["records"] and query.startswith(("VF-", "esc-")):
        raise Refused(f"no escape record for {query}", WRONG)
    details = [json.dumps(r, indent=2, ensure_ascii=False) for r in data["records"]
               if not needs_work or r["id"] in data["needsWork"]]
    return Answer(lines, data, details=tuple(details), code=0 if data.get("status", "matched") == "matched" else NO)


@command("test strategy")
def strategy(query: "PATH|ID|VF|TEST" = None):
    """Show what replay and real tests cover, their tiers and remaining gaps.

    Look up a behavior by name, path or record, or give an exact test or replay selector.
    A tier says when a test runs. Tests without reviewed claims are unreviewed.
    Use --full for all claims or --json for the joined evidence. No guard runs here."""
    try:
        lines, data = load("build.checks.escapes").strategy(ROOT, query)
    except (OSError, ValueError) as exc:
        raise Refused(str(exc)) from None
    return Answer(lines, data, code=NO if data["issues"] else 0)


@command("test guards")
def guards(*, run: "RUN_ID", escape: "ID|VF" = None, guard: "SELECTOR" = (), rev: "REV" = None):
    """Check exact guard results in one private test run without running tests.

    By default check all active guards against the last jj snapshot. --rev selects a Git commit.
    Use --escape or --guard to narrow the obligations. A missing or incomplete match returns 1."""
    try:
        data = load("build.checks.guard_evidence").verify(ROOT, run, escape=escape, guard=guard, rev=rev)
    except (OSError, ValueError) as exc:
        return Answer([str(exc)], dict(run=run, guards=[], passed=False, problem=str(exc)), code=NO)
    lines = [f"{run}  {data['revision'][:12]}  {len(data['guards'])} guards"]
    for g in data["guards"]:
        proof = "demonstrated" if g["demonstrated"] else "not demonstrated"
        lines.append(f"  {g['execution']} · linked · {proof} · {g['escape']}  {g['identity']}")
    return Answer(lines, data, code=0 if data["passed"] else NO)


@command("test compare")
def compare(record: "ID", *others: "ID", run: "RUN_ID", rev: "REV"):
    """Compare current escape records with exact guard results in one saved run.

    Give one or more esc- IDs and a Git commit. --full shows every condition and selector.
    This read-only report returns 1 for a missing record, no guards or any missing match.
    A match alone leaves confirmation to the owner. No tests or replays run."""
    ids = (record, *others)
    if not all(map(load("build.checks.escapes").ID.fullmatch, ids)):
        raise Refused("give exact esc- record IDs", WRONG)
    try:
        data = load("build.checks.guard_evidence").compare(ROOT, ids, run, rev, load("factory.older.doc_links").anchors)
    except (OSError, ValueError) as exc:
        raise Refused(str(exc)) from None
    rows = data["records"]
    missing = [r["id"] for r in rows if r.get("missing")]
    pending = [r["id"] for r in rows if not r.get("missing") and r["followUp"]["needs"]]
    without = [r["id"] for r in rows if not r.get("missing") and not any(g["linked"] for g in r["guards"])]
    counts = Counter(g["execution"] for r in rows for g in r["guards"])
    matched = not data.get("problem") and not missing and not without and set(counts) == {"matched"}
    data.update(needsWork=pending, missing=missing, withoutGuards=without, executions=dict(counts), allMatched=matched)
    results = " · ".join(f"{n} {outcome}" for outcome, n in counts.items())
    lines = [f"Run {run}  revision {data.get('revision', rev)}",
             f"Current register  {len(pending)} need work · {len(missing)} missing · {len(without)} without linked guards",
             f"By record and selector  {results or 'no guards'} · confirmation stays with the owner"]
    if data.get("problem"):
        lines.append(f"  {data['problem']}")
    for row in rows:
        if row.get("missing"):
            lines.append(f"{row['id']}  missing record")
            continue
        needs = ", ".join(row["followUp"]["needs"]) or "no outstanding needs recorded"
        lines.append(f"{row['id']}  {needs} · {row.get('owner', 'Unassigned')}")
        for key, label in (("gap", "Gap"), ("settledBy", "Condition")):
            if key in row:
                lines.append(f"  {label}  {row[key]}")
        lines.extend(f"  {issue}" for issue in row["issues"])
        if not row["guards"]:
            lines.append("  No guard recorded")
        for g in row["guards"]:
            proof = "demonstrated" if g["demonstrated"] else "not demonstrated" if g["linked"] else "unlinked"
            selector = g["selector"]
            if g.get("kind") == "replay":
                selector += f" ({g['identity']})"
            problem = f" · {g['problem']}" if g.get("problem") else ""
            lines.append(f"  {g['execution']} · {proof} · {selector}{problem}")
        lines.append(f"  Next  {row['next']}")
    return Answer(lines, data, code=0 if matched else NO)


def _quick_request(info):
    if "quickRequest" not in info:
        return ""
    jobs = f" · Python worker limit {info['pythonJobs']}" if info.get("pythonJobs") else ""
    request = info["quickRequest"]
    if request is None:
        return " · quick policy unknown" + jobs
    policy = {"ordinary": "ordinary quick run", "quick-only": "--quick-only",
              "no-slow-exceptions": "--quick-only --no-slow-exceptions"}[request["policy"]]
    language = " --only " + request["only"] if request["only"] else ""
    filtered = " · Rust test filter supplied" if request["rustTestFilter"] else ""
    bases = request["bases"]
    comparison = " · comparison unknown" if bases is None else ""
    if bases:
        comparison = " · against " + ", ".join(bases)
    return f" · {policy}{language}{filtered}{comparison}{jobs}"


def _draw_summary(info):
    if "selectionGap" in info:
        return info["selectionGap"]
    if "drawGap" in info:
        return f"{info['drawCount']} recorded · {info['drawGap']}"
    return f"{info['drawCount']} drawn"


@command("test named")
def named(*tests: "FILE.py::Class.test", run: "RUN_ID", rev: "REV"):
    """See what one saved run shows about Python tests that you name.

    They need no regression record. Give a Git commit whose test files are the ones here. The answer tells a first
    pass, a pass on retry, a failure, a skip and an absent case or file apart. Everything else is unknown and says
    what is missing. Recorded quick choices and timings describe selection only. --json includes the tested tree,
    coverage, quick policy, scope digest, Python worker limit when recorded, and attempt references. Uncovered observations give no credit.
    Check drawGap for a missing order or a conflict with method choices. Exit 0 needs a first pass of every test.
    No log or other run is read, and nothing runs."""
    if not tests:
        raise Refused("name at least one test as FILE.py::Class.test", WRONG)
    try:
        data = load("build.checks.named_tests").read(ROOT, run, rev, tests)
    except (OSError, ValueError) as error:
        raise Refused(str(error)) from None
    rows = data["tests"]
    totals = " · ".join(f"{n} {evidence}" for evidence, n in Counter(r["evidence"] for r in rows).items())
    lines = [f"Run {run}  revision {data.get('revision', rev)}", f"Named tests  {totals}"]
    if data.get("problem"):
        lines.append(f"  {data['problem']}")
    info = data.get("invocation", {})
    if info:
        draw = _draw_summary(info)
        lines.append(f"  {info['scope'] or 'unknown scope'} · tested {info['testedTree'] or '?'} · {draw}" + _quick_request(info))
    for row in rows:
        lines.append(" · ".join(filter(None, (f"  {row['evidence']}", row.get("tier"), row["selector"], _attempts(row["attempts"]), row.get("problem")))))
        if parts := row.get("uncreditedAttempts"):
            lines.append("    Run only, no credit · " + _attempts(parts))
        for part in row["attempts"] + row.get("uncreditedAttempts", []):
            if part["status"] == "unavailable" and part.get("slot"):
                lines.append(f"    Missing or unreadable · attempt {part['number']} · {part['slot']}")
        choice = row["selection"]
        if choice["reason"] != info.get("selectionGap"):
            why = "" if choice["state"] == choice["reason"] else " · " + choice["reason"]
            timing = f" · minimum {choice['minimumSeconds']} s in {choice['samples']}" if choice.get("samples") else ""
            lines.append(f"    Selection {choice['state']}{why}{timing}")
            if "warning" in choice:
                lines.append("    " + choice["warning"])
    return Answer(lines, data, code=0 if all(r["evidence"] == "first pass" for r in rows) else NO)


def _references(parts):
    """Slot IDs identify structured attempts without carrying log names into the handoff."""
    return ", ".join(_attempts([p]) + (" " + p["slot"] if "slot" in p else "") for p in parts)


def _handoff_answer(data):
    args = ["python3", "factory", "test", "handoff", *(r["run"] for r in data["runs"]), "--rev", data["revision"]]
    for flag, key in (("--test", "selectors"), ("--escape", "escapes")):
        if data[key]:
            args.extend([flag, *data[key]])
    data["command"] = " ".join(args)
    lines = [data["command"], f"Requested tree {data['tree']} · separate runs · counts are observations only"]
    failures, claims, checks = [], [], []
    exceptions, details, totals, filters = [], [], [], []
    for number, row in enumerate(data["runs"], 1):
        label = f"[{number}]"
        run, info = row["run"], row["invocation"]
        if not info:
            lines.append(f"{label} {run} · {row['problem']} · scope, tree and selection unknown · no credit")
            continue
        draw = _draw_summary(info)
        coverage = "tree covered" if info["covered"] else "no credit"
        lines.append(f"{label} {run} · {info['scope'] or 'unknown scope'} · tested {info['testedTree'] or '?'} · "
                     f"{coverage} · recorded {info['result'] or 'result unknown'} · {draw}" + _quick_request(info))
        omitted = row["quickOmissions"]
        if omitted is None:
            lines[-1] += " · filter names unavailable"
            if row["filterGap"] != info.get("selectionGap"):
                lines[-1] += f" · {row['filterGap']}"
            if row["recordedOmissionCounts"] is not None:
                counts = ", ".join(f"{n} {kind}" for kind, n in row["recordedOmissionCounts"].items())
                lines[-1] += f" · recorded counts only ({counts})"
        else:
            counts = ", ".join(f"{len(names)} {kind}" for kind, names in omitted.items())
            lines[-1] += f" · filtered timing names ({counts}) · runtime membership unverified"
            if any(omitted.values()):
                lines[-1] += " · names with --full"
            for kind, names in omitted.items():
                filters.extend(f"{label} filtered · {kind} · {name}" for name in names)
        if row["selectedForRemeasurement"]:
            details.append(f"{label} draw · " + ", ".join(row["selectedForRemeasurement"]))
        elif info.get("drawCount") and "drawGap" not in info:
            lines[-1] += " · draw order unavailable"
        if row["problem"]:
            exceptions.append(f"{label} {row['problem']} · ending tree {info['endTree'] or '?'}")
        py = row["python"]
        if py is None:
            lines[-1] += " · Python evidence unavailable"
        else:
            if py["firstFailures"] or py["retried"] or py["skipped"]:
                first = "initial failure" if py["firstFailures"] == 1 else "initial failures"
                lines[-1] += f" · Python {py['firstFailures']} {first}, {py['retried']} retried, {py['skipped']} skipped"
            if py["issues"]:
                lines[-1] += f" · Python evidence gaps {len(py['issues'])}"
            if py["unsupported"]:
                lines[-1] += " · outside Python counts " + ", ".join(py["unsupported"])
            for gap in py["gaps"]:
                exceptions.append(f"{label} {gap['target'] or '?'} #{gap['number']} {gap['problem']} {gap['slot'] or '?'}")
            for case in py["exceptions"]:
                reason = "initial failure · " if case["firstFailure"] else ""
                into = failures if case["firstFailure"] else exceptions
                into.append(f"{label} {reason}{case['target'] or '?'}::{case['name'] or '?'} · {_references(case['attempts'])}")
            exceptions.extend(f"{label} {issue}" for issue in py["issues"])
            if py["passedInCleanAttempts"] or not py["issues"]:
                totals.append(f"{label} Python passes in clean first attempts  {py['passedInCleanAttempts']}")
        replay = row["replays"]
        state = replay.get("problem") or ("complete" if replay["complete"] else "incomplete")
        counts = ", ".join(f"{count} {key}" for key, count in replay["counts"].items())
        lines[-1] += f" · saved replays {state}" + (f" ({counts})" if counts else "")
        if state != "not recorded":
            lines[-1] += f" · history {replay['history']}"
        for item in replay["exceptions"]:
            exceptions.append(f"{label} replay #{item['position']} {item['component'] or '?'} {item['digest'] or '?'} · {item['status']}")
        saved = row["recordedGuards"]
        if saved is None:
            lines[-1] += " · guards not recorded"
        else:
            gaps = sum(g["status"] != "matched" for g in saved)
            lines[-1] += f" · recorded guard gaps {gaps}/{len(saved)}"
            if any(g["status"] in ("unknown", "ambiguous") for g in saved):
                lines[-1] += " · filtered guards uncertain"
            else:
                filtered = [g["selector"] for g in saved if g["status"] == "time filter" and ".py::" in g["selector"]]
                lines[-1] += f" · filtered Python guards {len(set(filtered))} distinct selectors, {len(filtered)} links"
            for g in saved:
                into = details if g["status"] == "matched" else exceptions
                into.append(f"{label} recorded guard #{g['position']} {g['escape'] or '?'} {g['selector'] or '?'} · {g['status']}")
        if row["records"]:
            gaps = sum(bool(r["problem"]) or any(g["execution"] != "matched" for g in r["guards"]) for r in row["records"])
            lines[-1] += f" · requested records with gaps {gaps}/{len(row['records'])}"
        for r in row["records"]:
            if r["problem"] or r["needs"]:
                reason = r["problem"] or "register needs · " + ", ".join(r["needs"])
                checks.append(f"{label} {r['id']} · {reason}")
            for g in r["guards"]:
                checks.append(f"{label} checked {r['id']} {g['selector'] or '?'} · {g['execution']}")
        if row["tests"]:
            other = sum(test["evidence"] != "first pass" for test in row["tests"])
            lines[-1] += f" · named without first pass {other}/{len(row['tests'])}"
        for test in row["tests"]:
            choice = test["selection"]
            why = " · " + choice["reason"] if choice["reason"] != choice["state"] else ""
            heard = _references(test["attempts"])
            if test.get("uncreditedAttempts"):
                heard = "run only, no credit · " + _references(test["uncreditedAttempts"])
            problem = " · " + test["problem"] if "problem" in test else ""
            claims.append(f"{label} {test['selector']} · {test['tier'] or 'unknown tier'} · {test['evidence']} · "
                          f"{heard or 'no attempt evidence'}{problem} · selection {choice['state']}{why}")
            if "warning" in choice:
                claims.append(f"{label} {test['selector']} · {choice['warning']}")
    # The CLI bounds lines, not characters. A single filter group can contain thousands of selectors.
    return Answer([*lines, *failures, *claims, *checks, *exceptions, *details, *totals], data, details=tuple(filters))


@command("test handoff")
def test_handoff(run: "RUN_ID", *more: "RUN_ID", rev: "REV", test: "FILE.py::Class.test" = (), escape: "ID" = ()):
    """Prepare a private test evidence section from one to six saved runs, without starting work.

    Give the exact revision and optionally up to 32 Python selectors or esc- IDs in total.
    Example: test handoff RUN_ID --rev COMMIT --test build/checks/test_named_tests.py::Named.test_equal_counts_never_tell_which_method_ran
    Each run stands alone. Repeated IDs count once. First failures precede requested tests and guards.
    Use --full for filtered names, draw, exceptions and slots or --json for quick inputs, scope digest and Python worker limit.
    A missing filter list or a conflict with method choices or attempts leaves only recorded counts and a gap.
    Check invocation.drawGap before relying on the draw order.
    Exit 0 means the report was produced. It does not imply a pass, a series check or permission."""
    try:
        data = load("build.checks.handoff_evidence").read(ROOT, (run, *more), rev, test, escape, load("factory.older.doc_links").anchors)
    except ValueError as error:
        raise Refused(str(error), WRONG) from None
    except LookupError:
        raise Refused("requested revision unavailable") from None
    return _handoff_answer(data)


def account(text: str) -> dict:
    """The runner's own account of a run, which it prints as data."""
    rows = text.splitlines()
    line = next((row for row in reversed(rows) if row.startswith("ITL test evidence ")), None)
    try:
        data = json.loads(line.partition("evidence ")[2]) if line else {}
    except (ValueError, RecursionError):
        return {}
    if not isinstance(data, dict):
        return {}
    if "selectedForRemeasurement" in data:
        # A failed fixture can print a nested run's output before the outer run finishes.
        started = next((row.removeprefix("ITL test run ") for row in rows if row.startswith("ITL test run ")), None)
        draw = data["selectedForRemeasurement"]
        if (not data.get("run") or started is not None and started != data["run"]
                or not isinstance(draw, list)
                or not all(isinstance(name, str) and name.isprintable() and ".py::" in name for name in draw)):
            del data["selectedForRemeasurement"]
    counts = data.get("quickOmissions")
    if ("selectedForRemeasurement" not in data or not isinstance(counts, dict)
            or any(type(n) is not int or n < 0 for n in counts.values())):
        data.pop("quickOmissions", None)
    return data


def saved_run(output, report):
    """Only a validated outer invocation ID belongs beside a successful test result."""
    run = report.get("run")
    first = next((s.removeprefix("ITL test run ") for s in output.splitlines() if s.startswith("ITL test run ")), run)
    if isinstance(run, str) and re.fullmatch("[0-9a-f]{32}", run) and run == first:
        return run


def guard_selection(records, reported):
    """Only report an observed result for the exact record and selector named in this check."""
    # Finished guard_evidence.selection rows only. A plan or arbitrary diagnostic proves nothing.
    statuses = ("matched", "mismatch", "retry-only", "timed out", "skipped", "incomplete", "ambiguous",
                "refused", "unavailable", "stale tree", "file not reached", "time filter", "other tier")
    seen = {}
    for item in reported if isinstance(reported, list) else ():
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("escape", "selector")):
            continue
        key = item["escape"], item["selector"]
        value = item.get("status")
        seen[key] = "ambiguous" if key in seen else value if value in statuses else "unavailable"
    return [dict(escape=r["id"], selector=g["selector"], status=seen.get((r["id"], g["selector"]), "unavailable"))
            for r in records for g in r.get("guards", [])]


def guard_notice(data):
    """An advisory for the verdict line, even when the following details will be cut short."""
    expected = data.get("expectedGuards")
    if not expected:
        return ""
    if "guardSelection" not in data:
        return f"Guard comparison missing · {expected} expected · execution unknown"
    counts = Counter(g["status"] for g in data["guardSelection"])
    results = ", ".join(f"{n} {status}" for status, n in counts.items())
    problem = data.get("guardProblem")
    return f"Guard comparison {problem} · {results}" if problem else f"Guards · {results}"


def handoff(files, since, output):
    """Reuse the quick check's file list and run receipt. An advisory can never fail a check."""
    lines, data = [], {}
    try:
        log = load("build.checks.escapes")
        ids = log.changed_ids(files)
        if ids:
            lines.append("Changed escape records  " + ", ".join(ids))
            data["changedIds"] = ids
        records = log.lookup(ROOT, files=files)
        report = account(output)
        expected = sum(len(r.get("guards", [])) for r in records)
        if expected:
            data["expectedGuards"] = expected
        if "guardSelection" in report:
            reported = report["guardSelection"]
            checks = guard_selection(records, reported)
            data["guardSelection"] = checks
            if expected:
                if reported == []:
                    data["guardProblem"] = "empty"
                elif not isinstance(reported, list) or any(not isinstance(row, dict) for row in reported):
                    data["guardProblem"] = "malformed"
                elif len(reported) != expected:
                    data["guardProblem"] = "incomplete"
            lines += [f"Guard {g['status']}  {g['escape']}  {g['selector']}" for g in checks if g["status"] != "matched"]
        if not records:
            return lines, data
        run = report.get("run")
        see = "python3 factory test escapes --changed" + (" --from " + since if since else "")
        health = log.health(ROOT, records)["guardHealth"]
        links = health.removesuffix(", execution not checked")
        lines += [f"Quick run  {run or 'no receipt'} · details with {see}", *log.summary(records, files, links)]
        return lines, dict(data, run=run, related=[r["id"] for r in records], guardHealth=health)
    except Exception:
        return [*lines, "Related lessons unavailable. Check llm-dlc/regressions/."], dict(data, guardHealth="not checked")


STOP_LINES = 4  # summary, guidance and two more rows


def _refusal(run: Said):
    """Keep a completed draw apart from the conflicts. Earlier stops have neither a draw nor a receipt."""
    lines = run.text.rstrip().splitlines() if run.code else []
    if any(line.startswith(("ITL test run ", "ITL test evidence ")) for line in lines):
        return [], None
    for i, line in enumerate(lines):
        if line.startswith("Quick tests stopped before launch"):
            stop = lines[i:i + 2]
            if " timing history · " in line:
                stop.extend(s for s in lines[i+2:] if s.startswith("  Timing gap · "))
            elif line.startswith("Quick tests stopped before launch · --quick-only · "):
                stop.extend(s for s in lines[i+2:] if s.startswith("  Quick-only detail · "))
                prefix = load("build.checks.quick_tests").REFUSED
                if len(lines) == i + len(stop) + 1 and lines[-1].startswith(prefix):
                    try:
                        return stop, load("build.checks.handoff_evidence").refusal(json.loads(lines[-1][len(prefix):]))
                    except (ValueError, RecursionError):
                        pass
            return stop, None
    return [], None


def quick_stop(run: Said) -> list[str]:
    stop, selection = _refusal(run)
    summary = stop[:STOP_LINES]
    if selection:
        total = sum(selection["omissionCounts"].values())
        summary.append(f"  Refused before launch · {selection['drawCount']} drawn · {total} filtered timing names")
    if len(stop) > STOP_LINES:
        if stop[STOP_LINES].startswith("  Timing gap · "):
            summary.append(f"  {len(stop)-STOP_LINES} more timing gaps in {run.log} · stopped before the draw")
        else:
            summary.append(f"  {len(stop)-STOP_LINES} more quick-only details in {run.log} · do not redraw")
    elif selection:
        summary.append(f"  Refused selection in {run.log} · do not redraw")
    return summary


def keep_refusal(run: Said, report: dict) -> tuple:
    stop, selection = _refusal(run)
    if stop:
        report["quickStop"] = stop
    details = stop[STOP_LINES:]
    if selection:
        report["refusedSelection"] = selection
        details.append(load("build.checks.quick_tests").REFUSED + json.dumps(selection))
    return tuple(details)


def show_draw(lines, data):
    """Keep a draw in the short answer even when a long failure list would push it out. A rerun can draw differently."""
    draw = data.get("selectedForRemeasurement")
    if draw is not None:
        detail = "Selected for remeasurement  " + (", ".join(draw) or "none")
        lines.insert(min(len(lines), LINES - 1) if draw else len(lines), detail)
    return lines


def diagnostic(run: Said) -> Said:
    """Keep console announcements and partial evidence out of a missing report's diagnostics."""
    notices = ("usually left out, now measured again:", "ITL test evidence ", "Selected for remeasurement ",
               "Quick filter · ", "Quick filter detail · ", "Filtered Python guards · ")
    text = "\n".join(row for row in run.text.splitlines()
                     if not row.lstrip().startswith(notices))
    return Said(run.code, text, run.log)


def said(run: Said, seconds: float, *, failures_first=False, with_draw=True) -> list[str]:
    rows, data = run.text.strip().splitlines(), account(run.text)
    unfinished = f"the tests did not run to their end (exit {run.code}, {seconds:.0f} s)"
    if not data:
        return quick_stop(run) or [unfinished, *diagnostic(run).end()]
    total = rows[-1].removeprefix("default tier: ") if rows[-1].startswith("default tier: ") else ""
    messages = diagnostic(run).text.splitlines()
    lines = [f"tests: {total.partition(';')[0]} ({seconds:.0f} s)" if total else unfinished]
    if total and "incomplete" in rows[-1]:
        lines.append(f"  {rows[-1]}")
    # A failing test can print a nested invocation. Only the outer report follows its final evidence.
    if "selectedForRemeasurement" in data:
        end = run.text.rpartition("\nITL test evidence ")[2].splitlines()[1:]
        lines.extend(row for row in end if row.startswith(("  Quick filter · ", "  Filtered Python guards · ")))
    # Earlier runners printed a single raw count before launch. Keep its original wording.
    before = run.text.partition("ITL test run ")[0].splitlines()
    legacy = [row for row in before if row.strip()[:1].isdigit() and " tests that take over " in row]
    if legacy:
        lines.extend([*legacy, "  Legacy timing count only · registrations and runtime membership unverified"])
    if any(data.get("quickOmissions", {}).values()):
        lines.append(f"  Filtered names · python3 factory test handoff {data['run']} --rev COMMIT --full")
    if saved := data.get("replaySummary"):
        counts = saved["counts"]
        detail = ", ".join(f"{n} {name}" for name, n in sorted(counts.items()))
        state = "" if saved["complete"] else " · incomplete"
        lines.append(f"saved cases  {detail or 'no evidence'}{state} · history {saved['history']}")
    suites = data.get("suites", [])
    if failures_first:
        suites = sorted(suites, key=lambda s: s["state"] != "failed/incomplete")
    for suite in suites:
        first = suite.get("firstFailure") or {}
        lines.append(f"  {'failed' if suite['state'] == 'failed/incomplete' else 'failed once, passed again'}: {suite['target']}")
        names = first.get("names") or []
        lines += [*(f"    {name}" for name in names[:3]), *([f"    and {len(names) - 3} more"] if len(names) > 3 else [])]
        if first.get("log"):
            lines.append(f"    log: ~/.local/state/in-the-loop/test-runs/{data['run']}/{first['log']}")
    differs = [row for row in messages if " differ" in row and "for a known reason" not in row]
    lines.extend(f"  {row[:300]}" for row in differs[:5])
    return show_draw(lines, data) if with_draw else lines


def quick_flags(quick_only, no_slow_exceptions, python_jobs, only):
    if no_slow_exceptions and not quick_only:
        raise Refused("--no-slow-exceptions requires --quick-only", WRONG)
    flags = []
    if quick_only:
        flags.append("--quick-only")
    if no_slow_exceptions:
        flags.append("--no-slow-exceptions")
    if python_jobs is not None:
        try:
            limit = int(str(python_jobs))
        except ValueError:
            limit = 0
        if limit <= 0:
            raise Refused("--python-jobs needs a positive integer", WRONG)
        flags.extend(("--python-jobs", str(limit)))
    if only is not None:
        if only != "python":
            raise Refused("Use --only python for a Python change check. See lib/README.md for Rust alone.", WRONG)
        flags.extend(("--only", only))
    return tuple(flags)


def requested_limits(lines, data, python_jobs, only):
    """Keep explicit limits visible even on refusal. A request cannot establish how many workers ran."""
    if only:
        lines[0] += " · Python only · check Rust separately"
        data["requestedOnly"] = only
    if python_jobs is not None:
        lines[0] += f" · requested Python worker limit {int(python_jobs)}"
        data["requestedPythonJobs"] = int(python_jobs)


@command("test run", START, replaces=["test_costs.py run --changed"])
def run_tests(*files: "FILE", from_: "REV" = None, slow=False, quick_only=False, no_slow_exceptions=False,
              python_jobs: "N" = None, only: "python" = None, case: "STRATEGY/ID" = None,
              strategy: "ID" = None, mode: "MODE" = None, dry_run=False):
    """Run quick tests for a change or files, or select a declared fixture pair.

    Use --case STRATEGY/ID or --strategy ID with --mode fixture, real or both. Preview with --dry-run.
    A focused run requires every selected method to execute. It covers no changed series or replays.
    The same quick-only limits apply. Only one named slower test is allowed once when directly applicable.

    The change is what isn't committed yet, or with --from REV everything since REV. --slow adds the tests that take
    longer and the whole recorded history. Only the user decides when those run. A named whole suite bypasses filtering.
    Quick runs stop before launch if lost timings or an uncertain edit could expand the selection.
    Use the same --python-jobs N at preview and launch to limit Python test workers.
    With a change or series, --only python leaves Rust checks separate. Keep any required replays.
    Use --full or --json on the original call for all affected timing names and discovery gaps.
    Quick-only assignments require preview and --quick-only to stop the whole request on a retained slow Python method
    or an uncertain conflict. Add --no-slow-exceptions to check even the three automatic suites. Rust timings are outside this check.
    After a refusal, the original log has the draw and filter counts if selection finished. Never redraw to recover them.
    Selections for remeasurement describe this run's draw. They do not show whether a case ran or passed.
    See lib/README.md for recovery."""
    if quick_only and slow:
        raise Refused("--quick-only and --slow cannot be combined", WRONG)
    if files and (from_ or slow or only is not None):
        raise Refused("name test files, or choose by the change with --from, --only python or --slow", WRONG)
    began = time.monotonic()
    which = files or ("--changed", *(["--from", from_] if from_ else []), *(["--slow"] if slow else []))
    focused = any(v is not None for v in (case, strategy, mode))
    if focused:
        if (files or from_ is not None or slow or only is not None or bool(case) == bool(strategy)
                or mode not in ("fixture", "real", "both")):
            raise Refused("Use --case STRATEGY/ID or --strategy ID with --mode fixture, real or both on its own.", WRONG)
        which = ("--case" if case else "--strategy", case or strategy, "--mode", mode)
    flags = quick_flags(quick_only, no_slow_exceptions, python_jobs, only)
    done = tool(RUNNER, "run", *which, *flags, *(["--dry-run"] if dry_run else []), slow=not dry_run)
    report = account(done.text)
    details = keep_refusal(done, report)
    if focused and "run" in report and report.get("fixtureSelection"):
        raw = done.text.splitlines()
        lines = list(load("build.checks.fixture_selection").describe(report["fixtureSelection"]))
        if tail := [row for row in raw if row.startswith("default tier: ")]:
            lines.insert(1, tail[-1])
        if done.code:
            # Keep a failing target visible even for a strategy with many cases.
            failures = [row for row in raw if row.startswith(("FAIL ", "FLAKY "))]
            lines[2:2] = failures[:1]
            lines.extend(failures[1:])
            kept = set(lines)
            details = (*details, *(row for row in raw
                                   if not row.startswith(("ITL test evidence ", "ITL test run ", "ITL fixture selection ", "ok   "))
                                   and row not in kept))
        lines.insert(0, f"{report.get('outcome') or 'failed'} · {done.log}")
    elif dry_run or focused:
        lines = []
        for row in done.text.splitlines():
            if row.startswith("ITL fixture selection "):
                if "run" not in report:
                    report["fixtureSelection"] = json.loads(row.removeprefix("ITL fixture selection "))
            elif not row.startswith(("ITL test evidence ", "ITL test run ", "ok   ")):
                lines.append(row)
        status = report.get("outcome") or ("Refused" if done.code else "Preview")
        if done.code and "run" not in report and lines:
            reason = report.get("quickStop", [lines[-1]])[0]
            status += " · " + reason
            lines = [line for line in lines if line != reason and line not in details]
        lines.insert(0, f"{status} · {done.log}")
    else:
        lines = said(done, time.monotonic() - began, failures_first=True)
    requested_limits(lines, report, python_jobs, only)
    if (not done.code or focused) and (run := saved_run(done.text, report)):
        lines[0] += f" · run {run}"
    return Answer(lines, {"exit": done.code, "log": str(done.log), **report}, code=NO if done.code else 0, details=details)


def can_hold_tests(file: str) -> bool:
    """Rust tests also live in source modules. The test register decides which ones actually have tests."""
    path = Path(file)
    return path.match("test_*.py") or (path.suffix == ".rs" and path.as_posix().startswith(RUST_TEST_ROOTS))


@command("test add", CHANGE, replaces=["test_costs.py estimate --reuse", "test_costs.py tag"])
def add(*files: "FILE"):
    """Enter new, renamed or changed tests in the register, with their cost.

    Give repository-relative paths to Python test files or Rust files containing tests in lib, engine or core/engine.
    The estimate reuses analysis of unchanged files in the working tree. Only the named files get tagged."""
    if wrong := [f for f in files if not can_hold_tests(f)] or not files:
        raise Refused(f"not a test file: {', '.join(wrong)}" if files else "give the test files", WRONG)
    estimated = tool(RUNNER, "estimate", "--reuse")
    tagged = tool(RUNNER, "tag", *files) if not estimated.code else estimated
    if tagged.code:
        why = "the estimate failed" if estimated.code else "the register was updated but tagging failed. Check the files before retrying"
        return Answer([why, *tagged.end()], {"exit": tagged.code, "log": str(tagged.log)}, code=NO)
    return Answer([f"registered: {', '.join(files)}", *(f"  {row}" for row in tagged.text.splitlines()[:10])], {"files": files}, next="change check")
