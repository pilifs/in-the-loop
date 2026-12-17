"""Find earlier stall thresholds that separate recorded passes from failed jobs."""
from bisect import bisect_left
from collections import Counter
from functools import cache
import json
from pathlib import Path
import re

from . import PORTABLE, digest, encode, engine, files, progress, recheck, rules, timing, window_example

START, END = 1000, 4000
SCHEMA = "factory-stall-window/v1"


def policy(tick, allowed):
    if type(tick) is not int or not START <= tick <= END:
        raise ValueError("select a multiplier in thousandths from 1000 through 4000")
    keep = [] if "all" in allowed else sorted(set(engine.PURPOSES) - set(allowed))
    return dict(engine.DEFAULT, multiplier=tick / 1000, allow=allowed, keep=keep)


def cohort(start, *, stalls=False):
    """Independent source reader for the portable app and comparison tests."""
    summary = start["summary"]
    lower, upper = START, END
    hits = []
    targets = 0
    closed, restored = Counter(), Counter()
    missing_clocks = missing_windows = 0

    @cache
    def first_excluded(estimate, ceiling, override, seconds, end=None, stall=None):
        # Only a step that changes can constrain a boundary. Ask the frozen
        # rules at actual grid points to preserve equality and float rounding.
        def threshold(tick):
            limit = rules.job_limit(estimate, {}, ceiling, multiplier=tick / 1000)
            return limit if override is None else rules.step_limit(limit, {"timeout": override})

        def out_of_scope(tick):
            limit = threshold(tick)
            return limit >= seconds or (end is not None and not progress.room(limit, end, stall))

        tick = START + bisect_left(range(START, END + 1), True, key=out_of_scope)
        if not START < tick <= END:
            raise ValueError("expected a strict change at 1× and recovery by 4×")
        # Cache only the position. Equal numbers can have distinct
        # JSON types in the original receipts.
        return tick

    for position, row in enumerate(start["rows"]):
        if not row["open"]:
            continue
        fact = row["evidence"]
        if fact["explicit"] is not None or row["after"]["timeout"] >= fact["timeout"]:
            raise ValueError("expected an earlier threshold without a job override")
        args = fact["estimate"], fact["ceiling"]
        closed[first_excluded(*args, None, fact["timeout"])] += 1
        steps = []
        for i, (step, recorded) in enumerate(zip(row["steps"], fact["steps"], strict=True)):
            if step["after"] == step["before"]:
                continue
            cap = recorded["explicit"]
            restored[first_excluded(*args, cap, step["before"])] += 1
            if stalls:
                end = progress.clock(recorded, fact["ceiling"])
                stall = fact.get("stall")
                missing_clocks += end is None
                missing_windows += not engine.number(stall)
                if end is None or not engine.number(stall) or not progress.room(step["after"], end, stall):
                    continue
                excluded = first_excluded(*args, cap, step["before"], end, stall)
            elif step["crossed"]:
                excluded = first_excluded(*args, cap, step["wall"])
            else:
                continue
            steps.append((i, excluded - 1))
        if steps:
            until = max(last for _, last in steps)
            if fact["status"] == "passed":
                lower = max(lower, until + 1)
            if fact["status"] == "failed":
                upper = min(upper, until)
                targets += 1
            hits.append((position, steps))

    pending, changed = summary["open"], summary["changedSteps"]
    events = []
    for tick in sorted({START, *closed, *restored}):
        pending -= closed[tick]
        changed -= restored[tick]
        events.append(dict(tick=tick, open=pending, changedSteps=changed))
    if pending or changed:
        raise ValueError("incomplete return to the recorded thresholds")
    return _render(start, stalls, dict(hits=hits, events=events, lower=lower, upper=upper, targets=targets,
                                       missingClocks=missing_clocks, missingWindows=missing_windows))


def _render(start, stalls, result):
    """Attach original evidence and audit both sides of each reported boundary."""
    summary = start["summary"]
    events = result["events"]
    if (events[0]["tick"] != START or any(events[0][k] != summary[k] or events[-1][k]
                                         for k in ("open", "changedSteps"))):
        raise ValueError("window counts differ from baseline")
    jobs = []
    for position, hits in result["hits"]:
        row = start["rows"][position]
        fact = row["evidence"]
        steps = []
        for i, until in hits:
            change, recorded = row["steps"][i], fact["steps"][i]
            cap = recorded["explicit"]

            # The v1 report commits to JSON number representations, even
            # when an integer and float describe the same threshold.
            def threshold(tick):
                limit = rules.job_limit(fact["estimate"], {}, fact["ceiling"], multiplier=tick / 1000)
                return rules.step_limit(limit, {"timeout": cap})

            last, following = threshold(until), threshold(until + 1)
            extra = {}
            if stalls:
                end = progress.clock(recorded, fact["ceiling"])
                stall = fact["stall"]
                boundary = (last < change["before"] and progress.room(last, end, stall)
                            and (following >= change["before"] or not progress.room(following, end, stall)))
                extra = dict(estimate=fact["estimate"], ceiling=fact["ceiling"], explicit=cap,
                             end=end, stall=stall, lastPoll=(recorded.get("journal") or {}).get("lastPoll"))
            else:
                boundary = last < change["wall"] <= min(change["before"], following)
            if not START <= until < END or not boundary:
                raise ValueError("threshold boundary differs from the recorded step")
            steps.append(dict(index=change["index"], before=change["before"], wall=change["wall"],
                              until=until, atStart=change["after"], atLast=last, atNext=following, **extra))
        jobs.append(dict(id=row["id"], purpose=row["purpose"], status=fact["status"],
                         until=max(s["until"] for s in steps), steps=steps))
    coverage = {k: summary[k] for k in ("total", "assessed", "unknown", "gaps", "violations",
                                        "sourceGaps", "missingStepTimes")}
    if stalls:
        coverage.update(criterion="stall", missingClocks=result["missingClocks"], missingWindows=result["missingWindows"])
    return dict(revision=start["revision"], historySha256=start["historySha256"], **coverage,
                lower=result["lower"], upper=result["upper"], targets=result["targets"], jobs=jobs, events=events)


def boundaries(reader, start, stalls):
    """Index the 1× comparison on the reader that produced it."""
    if reader.index is None:
        return cohort(start, stalls=stalls)
    targets = [i for i, r in enumerate(start["rows"]) if r["evidence"].get("status") == "failed"]
    protect = timing.trial(start["policy"], reader.positions)[1]
    result = reader.index.query({"Window": [[START, END, 1000], protect, targets]})
    return _render(start, stalls, result)


def _study(original, allowed, stalls):
    reader = timing.Review(*original, progress=stalls)
    start = files.complete(reader.history, reader.review(policy(START, allowed)))
    group = boundaries(reader, start, stalls)
    return reader, start, group


def binding(first, allowed):
    shape = dict(schema=SCHEMA, allowed=allowed, first=first,
                 engineSha256=files.source_digest(engine), rulesSha256=files.source_digest(rules.time_v1))
    if first.get("criterion") == "stall":
        shape.update(criterion="stall", progressSha256=files.source_digest(progress))
    return dict(schema="factory-stall-choice/v1", windowSha256=digest(encode(shape)))


def preview(group, tick):
    event = next(item for item in reversed(group["events"]) if item["tick"] <= tick)
    counts = Counter(j["status"] for j in group["jobs"] if tick <= j["until"])
    return dict(open=event["open"], changedSteps=event["changedSteps"],
                passes=counts["passed"], failures=counts["failed"])


def validate(group, report, tick):
    """Check the compact index against a complete comparison on the chosen rule."""
    summary = report["summary"]
    selected = []
    counts = Counter()
    for row in report["rows"]:
        fact = row["evidence"]
        found = False
        for i, step in enumerate(row["steps"]):
            if group.get("criterion") == "stall":
                end = progress.clock(fact["steps"][i], fact["ceiling"])
                stall = fact.get("stall")
                include = (step["after"] < step["before"] and end is not None and engine.number(stall)
                           and progress.room(step["after"], end, stall))
            else:
                include = step["crossed"]
            if include:
                selected.append((row["id"], step["index"]))
                found = True
        if found:
            counts[fact["status"]] += 1
    projected = [(job["id"], step["index"]) for job in group["jobs"] for step in job["steps"] if tick <= step["until"]]
    shown = preview(group, tick)
    if (selected != projected or any(shown[k] != summary[k] for k in ("open", "changedSteps"))
            or counts["passed"] != shown["passes"] or counts["failed"] != shown["failures"]
            or summary["assessed"] != group["assessed"] or summary["unexpected"]):
        raise ValueError("window projection differs from full replay")


def continuity(start, current):
    """Do not silently lose a constraint if an old receipt goes missing or changes."""
    before = {row["id"]: row for row in start["rows"]}
    after = {row["id"]: row for row in current["rows"]}
    added = after.keys() - before.keys()
    changes = recheck.changes((r["evidence"] for r in start["rows"]), (r["evidence"] for r in current["rows"]))
    disrupted = []
    for key, row in before.items():
        if changes[key] == "absent" or (row["outcome"] != "unknown" and changes[key] not in ("identical", "references")):
            disrupted.append(key)
    return dict(added=len(added), addedAssessed=sum(after[k]["outcome"] != "unknown" for k in added),
                disrupted=disrupted)


def arguments(parser):
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("history", type=Path, nargs="?", help="original capture of time decisions")
    source.add_argument("--example", action="store_true", help="use the two December histories in this reader")
    parser.set_defaults(against_git=False)
    if not PORTABLE:
        parser.add_argument("--against-git", action="store_true", help="rebuild the example from the local Git trees")
    parser.add_argument("--progress", action="store_true", help="require room for a stall window on the recorded step clock")
    parser.add_argument("--draft-preview", type=Path, help="write observer settings for this choice without installing them")
    parser.add_argument("--draft-rule", type=Path, help="draft runner_time.py for a choice that fits every history")
    parser.add_argument("--later", type=Path, help="check the same choice on a second capture")
    parser.add_argument("--allow", choices=(*engine.PURPOSES, "all"), action="append",
                        help="restrict the change to this purpose (repeatable, default all)")
    pick = parser.add_mutually_exclusive_group()
    pick.add_argument("--multiplier", help="select 1 through 4 in increments of .001 (default first lower bound)")
    pick.add_argument("--choice", type=Path, help="reproduce a choice from the browser")
    parser.add_argument("--save", type=Path, help="save the selected review on the first history")
    parser.add_argument("--save-later", type=Path, help="save the same policy on the second history")
    parser.add_argument("--html", type=Path, help="compare all choices interactively offline")
    parser.add_argument("--expect", help="require this SHA-256 of the comparison including any later history")
    parser.add_argument("--json", action="store_true", help="show the constraints, selected rule and evidence")
    parser.add_argument("--check", action="store_true", help="require the choice to fit each observed window")


def select(first, token, choice, multiplier):
    if choice is not None:
        tick = choice["tick"]
        if (type(tick) is not int or not START <= tick <= END
                or encode(choice) != encode(dict(token, tick=tick, preview=preview(first, tick)))):
            raise ValueError("choice differs from the first window or its preview")
        return tick
    if multiplier is not None:
        if not re.fullmatch(r"[1-4](?:\.[0-9]{1,3})?", multiplier):
            raise ValueError("choose a multiplier from 1 to 4 with up to three decimal places")
        return round(float(multiplier) * 1000)
    return first["lower"]


def describe(group, tick, label):
    low, high = group["lower"], group["upper"]
    span = f"{low/1000:.3f}× through {high/1000:.3f}×" if low <= high else "no compatible multiplier"
    print(f"{label} · {group['revision']} · {span}")
    print(f"  {group['assessed']:,}/{group['total']:,} assessed · {group['unknown']:,} unknown · "
          f"{group['missingStepTimes']} missing step times · {group['sourceGaps']} source gaps · "
          f"{group['violations']} baseline violations")
    if group.get("criterion") == "stall":
        print(f"  {group['missingClocks']} missing clocks · {group['missingWindows']} missing stall windows at 1×")
    for status, edge in (("passed", low - 1), ("failed", high)):
        for job in group["jobs"]:
            if job["status"] == status and job["until"] == edge:
                step = next(s for s in job["steps"] if s["until"] == edge)
                clock = (f"{step['end']:.12g}s upper bound · {step['stall']:g}s window"
                         if "end" in step else f"{step['wall']}s elapsed")
                print(f"  {status} · {job['id']} step {step['index']} · {clock} · "
                      f"threshold {step['atLast']:.12g}s at {edge/1000:.3f}× → "
                      f"{step['atNext']:.12g}s at {(edge+1)/1000:.3f}×")
                break
    p = preview(group, tick)
    if group.get("criterion") == "stall":
        observation = f"With room for a stall · passes {p['passes']} · failures {p['failures']}/{group['targets']}"
    else:
        observation = (f"{p['passes']} passing jobs newly over a threshold · "
                       f"{p['failures']}/{group['targets']} failed crossings retained")
    print(f"  At {tick/1000:.3f}× · {observation} · {p['changedSteps']:,} changed steps · "
          f"{p['open']:,} worker outcomes open")


def inputs(args, offline):
    import sys

    if args.against_git and not args.example:
        raise ValueError("--against-git on window requires --example")
    if args.example and args.later:
        raise ValueError("the example already includes both histories")
    if not args.example and args.save_later and not args.later:
        raise ValueError("--save-later requires --later")
    if args.against_git:
        first, later = window_example.originals()
        sys.addaudithook(offline)
        print("Rebuilt the example from both original Git trees.", file=sys.stderr)
        return first, later, None
    sys.addaudithook(offline)
    if args.example:
        if args.save or args.save_later:
            raise ValueError("saving full receipts requires a checkout with --against-git or the original captures")
        return window_example.unpack()
    return files.load(args.history), files.load(args.later) if args.later else None, None


def compare(original, later, names, *, allowed, example, choice=None, multiplier=None, stalls=False):
    """Choose from the first cohort before looking for new constraints in the second."""
    reader, start, group = _study(original, allowed, stalls)
    first = window_example.identify(group, names) if names else group
    token = binding(first, allowed)
    tick = select(first, token, choice, multiplier)
    chosen = policy(tick, allowed)
    report = files.complete(reader.history, reader.review(chosen)) if tick != START else start
    validate(group, report, tick)
    followup = None
    data = dict(schema=SCHEMA, first=first, later=None, selection=token, tick=tick, allowed=allowed)
    if stalls:
        data.update(criterion="stall", progressSha256=files.source_digest(progress))
    if later:
        reader, current, group = _study(later, allowed, stalls)
        followup = files.complete(reader.history, reader.review(chosen)) if tick != START else current
        validate(group, followup, tick)
        second = window_example.identify(group, names) if names else group
        data.update(later=second, transfer=continuity(start, current))

    # The sample can justify a window and an edit. Only original contexts
    # can supply full receipts with the worker request for every occurrence.
    if example:
        data.update(exampleSha256=window_example.PIN, policy=chosen)
    else:
        data["review"] = files.receipt(report)
        if later:
            data["followup"] = files.receipt(followup)

    return data, report, followup


def run(args, offline):
    allowed = sorted(set(args.allow or ["all"]))
    if "all" in allowed and len(allowed) > 1:
        raise ValueError("specify all or individual purposes")
    original, later, names = inputs(args, offline)
    choice = json.loads(args.choice.read_bytes()) if args.choice else None
    if args.choice and not isinstance(choice, dict):
        raise ValueError("expected a window proposal")
    data, report, followup = compare(original, later, names, allowed=allowed, example=args.example,
                                     choice=choice, multiplier=args.multiplier, stalls=args.progress)
    tick = data["tick"]
    groups = [group for group in (data["first"], data["later"]) if group]
    sha = digest(encode(data))
    if args.expect is not None and sha != args.expect:
        raise ValueError("comparison differs from the supplied pin")
    if args.json:
        print(encode(data).decode())
    else:
        if args.example:
            print("December timing example · SHA-256", window_example.PIN)
        print("Stall checks · 1–4× by 0.001 · 300s floor · change " + ", ".join(allowed))
        for group, label in zip(groups, ("First", "Later")):
            describe(group, tick, label)
        if transfer := data.get("transfer"):
            disrupted = transfer["disrupted"]
            print(f"  Additions · {transfer['addedAssessed']:,}/{transfer['added']:,} assessed · "
                  f"{len(disrupted):,} missing jobs or altered observations")
            if disrupted:
                print("First missing or altered job ·", disrupted[0])
        if args.progress:
            print("Only a bound on recorded clocks. Use verify --progress to check any matching preview observations.")
        else:
            print("Only recorded step crossings count. Stopping, future outcomes and cost remain unknown.")
        print("Comparison SHA-256", sha)
    if args.html:
        from . import window_page
        files.put(args.html, window_page.render(data).encode())
    if args.save:
        files.put(args.save, encode(files.receipt(report) if args.example else data["review"]) + b"\n")
    if args.save_later:
        files.put(args.save_later, encode(files.receipt(followup) if args.example else data["followup"]) + b"\n")
    outside = any(not g["assessed"] or not g["lower"] <= tick <= g["upper"] for g in groups)
    disrupted = data.get("transfer", {}).get("disrupted")
    invalid = any(g["violations"] for g in groups)
    if args.draft_preview:
        if disrupted or invalid:
            raise ValueError("observer settings need intact histories without baseline violations")
        files.put(args.draft_preview, progress.settings(followup or report, comparison=sha))
    if args.draft_rule:
        from . import implementation

        if outside or disrupted or invalid:
            raise ValueError("a draft needs a compatible choice with no disruptions or baseline violations")
        files.put(args.draft_rule, implementation.draft(followup if later else report))
    return int(invalid or (args.check and (outside or bool(disrupted))))
