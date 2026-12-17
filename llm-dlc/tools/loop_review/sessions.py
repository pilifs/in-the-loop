"""Read-only session review, with an optional pinned or fully rechecked restart."""
from copy import deepcopy
import sys

from . import digest, downstream, encode, files, native, session_case, session_replay as engine


def _row(item, policy, decision):
    hand = item["handover"]
    row = dict(sequence=item["sequence"], outcome="unknown", proposed=None, blockedBy=None, via=None, reason=None)
    if isinstance(decision, dict):
        first, via = decision["Dependent"]
        row.update(outcome="dependent", blockedBy=first, via=via,
                   reason="Earlier work on this session or brief needs a fresh observation")
    elif hand is None:
        row["reason"] = "No handover recorded"
    elif item.get("override"):
        row["reason"] = "The dispatcher may override this handover"
    elif decision == "Changed":
        proposed = engine.action(hand, policy["threshold"])
        if proposed == hand["did"]:
            return None
        allowed = policy["allow"]
        row.update(outcome="intended" if "all" in allowed or item["phase"] in allowed else "unexpected",
                   proposed=proposed, reason="The proposed handover changes the context of this start")
    else:
        if engine.selected(item, policy) and engine.action(hand, policy["threshold"]) != hand["did"]:
            return None
        row.update(outcome="preserved", proposed=hand["did"])
        if hand["compactedSince"]:
            row["reason"] = "Already compacted after the last model call"
        elif hand["setting"] == "off":
            row["reason"] = "Handover disabled"
        elif hand["contextTokens"] is None:
            row["reason"] = "No measurement available, so the watcher takes no action"
        elif item["phase"] is None:
            row["reason"] = "No phase label, outside the proposed rule"
    return row


def replay(history, policy, through, checkpoint=None):
    return _replays(history, [policy], through, checkpoint)[0]


def _replays(history, policies, through, checkpoint=None):
    """Verify the baseline once for a comparison and all its alternative thresholds."""
    if checkpoint is not None and len(policies) != 1:
        raise ValueError("a restart requires a single policy")
    if not native.library():
        return [session_case.replay(history, p, through, checkpoint) for p in policies]
    if type(through) is not int or not 0 < through <= len(history["eventSha256"]):
        raise ValueError("choose a position in the journal")
    for policy in policies:
        engine.check_policy(policy, history["starts"], through)
    if not policies:
        return []
    code = session_case.version(history, through)
    pos, state = session_case.restore(history, checkpoint, policies[0], through)
    starts = [s for s in history["starts"] if pos < s["sequence"] <= through]
    if (any((p["threshold"] or 0).bit_length() > 64 for p in policies)
            or any(((s["handover"] or {}).get("contextTokens") or 0).bit_length() > 64 for s in starts)):
        return [session_case.replay(history, p, through, checkpoint) for p in policies]
    prefix = engine.prefix(history, through)
    for item in starts:
        engine.baseline(item)
    saved, steps, names = _project(starts, policies, state["blocked"])
    snapshots = []
    bounds = [p["threshold"] for p in policies]
    branches = native.query({"Causal": [pos, through, saved, steps, bounds]})
    for policy, (decisions, tail) in zip(policies, branches, strict=True):
        rows = []
        for item, decision in zip(starts, decisions, strict=True):
            # Check the live rule at each admissible proposal, in order.
            # A disagreement invalidates the suffix before we read it.
            row = _row(item, policy, decision)
            if row is None:
                snapshots.append(session_case.replay(history, policy, through, checkpoint))
                break
            rows.append(row)
        else:
            if tail["through"] != through:
                raise ValueError("incomplete session replay")
            result = dict(blocked={names[int(key)]: value for key, value in tail["blocked"].items()},
                          decisions=state["decisions"] + rows)
            snapshots.append(dict(schema=engine.SNAPSHOT, through=through, prefixSha256=prefix, code=code,
                                  policy=policy, state=result, stateSha256=digest(encode(result))))
    return snapshots


def _project(starts, policies, blocked):
    """The same ordered context reads, writes and comparisons for one fork or an entire range."""
    ids = {}

    def slot(name):
        return ids.setdefault(name, len(ids))

    saved = [(slot(key), cause) for key, cause in blocked.items()]
    # Only the threshold varies across a sweep. The original branch has
    # no bound and never activates an edit, whatever its phase label.
    active = [p for p in policies if p["threshold"] is not None]
    if len({(p["phase"], p["at"]) for p in active}) > 1:
        raise ValueError("compare thresholds over one phase and position")
    steps = []
    for item in starts:
        hand, fork = item["handover"], item.get("forkOf")
        writes = [slot("brief/" + item["brief"]), slot("session/" + item["session"])]
        reads = [slot("session/" + fork)] if fork else []
        # A proving session may fork B after deciding to leave A. A change
        # could continue A. Only the actual fork parent B is read-only.
        if hand and hand["session"] not in (item["session"], fork):
            writes.append(slot("session/" + hand["session"]))
        test = "Same"
        if active and engine.selected(item, active[0]):
            if item.get("override"):
                test = "Changed"
            elif hand and hand["setting"] != "off" and not hand["compactedSince"] and hand["contextTokens"] is not None:
                test = {"AtLeast": [hand["contextTokens"], hand["did"] != "nothing"]}
        steps.append([item["sequence"], reads, writes, test])
    return saved, steps, list(ids)


_STARTS = (*engine.OUTCOMES, "withheld")


def _weights(item, policy, links):
    """Attach independent measures to the three possible engine outcomes."""
    known = item["handover"] is not None and not item.get("override")
    allowed = "all" in policy["allow"] or item["phase"] in policy["allow"]
    jobs = links["groups"].get(str(item["sequence"]), ()) if links else ()

    def score(result):
        if result != "dependent" and not known:
            result = "unknown"
        start = [int(result == k) for k in engine.OUTCOMES] + [int(known and result == "dependent")]
        if jobs:
            _, counts = downstream.measures(jobs, result)
            linked = [counts[k] for k in downstream.MEASURES]
        else:
            linked = [0] * len(downstream.MEASURES)
        return result in ("intended", "unexpected"), start + linked

    return score("preserved"), score("intended" if allowed else "unexpected"), score("dependent")


def _summary(report):
    result = dict(summary=report["summary"])
    if "jobs" in report:
        result["jobs"] = {k: v for k, v in report["jobs"].items() if type(v) is int}
    return result


def _pin(survey, expected):
    pin = digest(encode(survey))
    if expected is not None and pin != expected:
        raise ValueError("session ranges differ from the supplied pin")
    return pin


def _check_selection(survey, report):
    bound = report["policy"]["threshold"]
    for band in survey["ranges"]:
        if band["low"] <= bound <= band["high"]:
            if encode(band) != encode(dict(low=band["low"], high=band["high"], **_summary(report))):
                raise ValueError("threshold range differs from complete replay")
            return
    raise ValueError("selected threshold outside the comparison")


def _reference(history, sha, policy, end, links):
    snapshot = session_case.replay(history, policy, end)
    return _report(history, sha, snapshot, links, None)


def _scalar_ranges(starts, policy, low, high, full):
    # Only a measured, selectable start can introduce a boundary. Replay
    # independently at each one and compare full states, including causes.
    cuts = {low}
    for item in starts:
        hand = item["handover"]
        if hand and engine.selected(item, policy) and not item.get("override") and not hand["compactedSince"]:
            count = hand["contextTokens"]
            if count is not None and low <= count < high:
                cuts.add(count + 1)
    result, previous = [], None
    for n in sorted(cuts):
        report = full(n)
        if report["stateSha256"] != previous:
            if result:
                result[-1]["high"] = n - 1
            result.append(dict(low=n, high=high, **_summary(report)))
            previous = report["stateSha256"]
    return result


def _check_rule(starts, policy, low, high):
    """Check the watcher's predicates on both sides of every relevant measurement.

    These are rule compatibility tests on the baseline inputs. Only the
    causal replay determines where a candidate can use those measurements.
    """
    for item in starts:
        hand = item["handover"]
        if not hand or item.get("override") or not engine.selected(item, policy):
            continue
        value = hand["contextTokens"]
        acts = value is not None and not hand["compactedSince"] and hand["setting"] != "off"
        action = "new-session" if hand["setting"] == "new" else "compact-first"
        probes = {low, high}
        if acts and low <= value < high:
            probes.update((value, value + 1))
        for bound in probes:
            expected = action if acts and value >= bound else "nothing"
            if engine.action(hand, bound) != expected:
                raise ValueError(f"handover at event {item['sequence']} differs from the inclusive threshold rule")


def _survey(steps, weights, low, high):
    # Only ordering matters. For a count outside the native width, rank
    # the exact boundaries and lift the answers back to Python integers.
    tests = [test["AtLeast"] for _, _, _, test in steps if isinstance(test, dict)]
    if high.bit_length() <= 64 and all(n.bit_length() <= 64 for n, _ in tests):
        return native.query({"CausalRanges": [low, high, steps, weights]})
    edges = sorted({low - 1, high, *(n for n, _ in tests if low <= n < high)})
    rank = {edge: i for i, edge in enumerate(edges)}
    for test in tests:
        test[0] = rank[min(high, max(low - 1, test[0]))]
    rows = native.query({"CausalRanges": [1, len(edges) - 1, steps, weights]})
    return ((edges[a - 1] + 1, edges[b], earliest, totals) for a, b, earliest, totals in rows)


def _ranges(history, sha, policy, low, high, end, links, gaps, audit):
    if (type(low) is not int or type(high) is not int or not 1000 <= low <= high
            or type(end) is not int or not 0 < end <= len(history["eventSha256"])):
        raise ValueError("choose an inclusive threshold interval from 1000 and a valid journal position")
    policy = dict(policy, threshold=low)
    engine.check_policy(policy, history["starts"], end)
    starts = [item for item in history["starts"] if item["sequence"] <= end]

    def full(bound):
        return _reference(history, sha, dict(policy, threshold=bound), end, links)

    # Reproduce every baseline, including ones masked on all proposed
    # branches. Use the independent low endpoint for coverage and pins.
    first = full(low)
    result = dict(schema="factory-session-ranges/v1", historySha256=sha, revision=history["revision"],
                  through=end, code=first["code"], phase=policy["phase"], at=policy["at"], allow=policy["allow"])
    if links:
        result["jobs"] = dict(historySha256=links["historySha256"], reportSha256=links["reportSha256"], sourceGaps=gaps)

    _check_rule(starts, policy, low, high)

    def scalar():
        return _scalar_ranges(starts, policy, low, high, lambda n: first if n == low else full(n))

    if not native.library():
        result["ranges"] = scalar()
        return result

    _, steps, _ = _project(starts, [policy], {})
    weights = [_weights(s, policy, links) for s in starts]
    rows = _survey(steps, weights, low, high)
    base, bands = _summary(first), []
    for a, b, earliest, totals in rows:
        summary = dict(base["summary"], first=earliest)
        summary.update(zip(_STARTS, totals[:len(_STARTS)], strict=True))
        band = dict(low=a, high=b, summary=summary)
        if links:
            jobs = dict(base["jobs"])
            jobs.update(zip(downstream.MEASURES, totals[len(_STARTS):], strict=True))
            band["jobs"] = jobs
        bands.append(band)
    result["ranges"] = bands
    _check_selection(result, first)
    if low != high:
        _check_selection(result, full(high))
    if audit and encode(bands) != encode(scalar()):
        raise ValueError("threshold ranges differ from independent replay")
    return result


def _prepare(history, low, high, *, phase="review", at=1, allow=(), through=None, jobs=None, audit=False):
    session_case.validate(history)
    end = len(history["eventSha256"]) if through is None else through
    links, gaps = downstream.read_with_gaps(jobs, history) if jobs is not None else (None, None)
    policy = dict(phase=phase, at=at, allow=list(allow))
    return _ranges(history, digest(encode(history)), policy, low, high, end, links, gaps, audit), links


class Forks:
    """Keep a checked threshold survey and its linked observations for repeated selections."""

    def __init__(self, history, low, high, **options):
        self._history = deepcopy(history)
        self._survey, self._links = _prepare(self._history, low, high, **options)
        self._pin = _pin(self._survey, None)

    @property
    def sha256(self):
        return self._pin

    def ranges(self):
        return deepcopy(self._survey)

    def select(self, threshold, *, expect_ranges=None):
        """Reproduce the full decision trace without rereading a mutable attachment."""
        if expect_ranges is not None and expect_ranges != self.sha256:
            raise ValueError("session ranges differ from the supplied pin")
        survey = self._survey
        if type(threshold) is not int or not survey["ranges"][0]["low"] <= threshold <= survey["ranges"][-1]["high"]:
            raise ValueError("selected threshold outside the comparison")
        policy = dict(threshold=threshold, phase=survey["phase"], at=survey["at"], allow=survey["allow"])
        snapshot = replay(self._history, policy, survey["through"])
        report = _report(self._history, survey["historySha256"], snapshot, self._links, survey)
        return deepcopy(report)


def ranges(history, low, high, **options):
    """Compare every threshold once. For repeated selections retain a Forks instance."""
    return _prepare(history, low, high, **options)[0]


def _report(history, sha, snapshot, links, survey):
    report = engine.report(history, sha, snapshot)
    if links:
        report["jobs"] = downstream.assess(links, report)
    if survey:
        _check_selection(survey, report)
    return report


def _passes(band):
    jobs = band.get("jobs", {})
    return not (band["summary"]["unexpected"] or jobs.get("unexpected") or jobs.get("lost"))


def _describe_ranges(survey, pin):
    bands = survey["ranges"]
    summary = bands[0]["summary"]
    print(f"{len(bands):,} threshold ranges · {summary['matched']} handovers reproduced · "
          f"{summary['total']} starts through event {survey['through']}")
    if "jobs" in survey:
        j = bands[0]["jobs"]
        print(f"Jobs · {j['linked']}/{j['total']:,} linked · {j['unlinked']:,} unlinked · {j['repeated']} ambiguous · "
              f"{j['preparation']} preparation · {j['later']} later · {survey['jobs']['sourceGaps']} source gaps")
    for band in bands:
        s = band["summary"]
        extra = ""
        if j := band.get("jobs"):
            extra = (f" · jobs {j['assessed']} assessed, {j['blocked']} blocked, {j['unassessed']} unassessed"
                     f" · blocked passes {j['openPasses']} · lost time changes {j['lost']}")
        print(f"{band['low']:,}–{band['high']:,} · first {s['first'] or '—'} · {s['preserved']} preserved · "
              f"{s['intended']} intended · {s['unexpected']} unexpected · {s['dependent']} dependent · "
              f"{s['unknown']} unknown{extra}")
    earliest = next((b["low"] for b in bands if _passes(b)), None)
    print("Lowest threshold passing --check", "none" if earliest is None else earliest)
    print("Ranges SHA-256", pin)


def describe(report, sha):
    summary = report["summary"]
    print(f"Journal through event {report['through']:,} at {report['revision']}")
    print(f"{summary['total']} starts · {summary['matched']} handovers reproduced "
          f"({summary['measured']} measured, {summary['compacted']} already compacted) · "
          f"{summary['missing']} starts without a handover")
    print(f"{summary['unlabelled']} handovers have no phase label and stay outside the proposal.")
    print(" · ".join(f"{summary[k]} {k}" for k in engine.OUTCOMES))
    first = summary["first"]
    if first:
        row = next(r for r in report["rows"] if r["sequence"] == first)
        print(f"First change at event {first} · {row['run']} · {row['handover']['did']} → {row['proposed']}")
        print(f"{summary['withheld']} later handovers depend on changed inputs.")
    if "jobs" in report:
        downstream.describe(report["jobs"])
    print("No session contents read or agent actions taken.")
    print("State SHA-256", report["stateSha256"])
    print("Report SHA-256", sha)


def _examples(report, base, links):
    """Legacy examples for a single report with no interval requested."""
    current = report["policy"]
    hands = [row["handover"] for row in report["rows"] if row["handover"] and not row["handover"]["compactedSince"]
             and not row.get("override") and engine.selected(row, base)]
    if not hands:
        return set()
    values = {400000, 450000, 550000}
    for action, edge in (("nothing", max), ("compact-first", min), ("new-session", min)):
        counts = [h["contextTokens"] for h in hands if h["did"] == action and h["contextTokens"] is not None]
        if counts and edge(counts) >= 1000:
            values.update((edge(counts), edge(counts) + 1))
    if current["phase"] in ("domain", "all") and (first := report["summary"]["first"]):
        changed = next(r for r in report["rows"] if r["sequence"] == first)
        count = changed["handover"]["contextTokens"]
        values.update((count, count + 1))
    if links:
        # Offer both sides of the first linked time change, even if its
        # measurement is inadmissible on the currently displayed branch.
        for row in report["rows"]:
            linked = links["groups"].get(str(row["sequence"]), ())
            count = (row["handover"] or {}).get("contextTokens")
            if (count is not None and count >= 1000 and not row["handover"]["compactedSince"] and engine.selected(row, base)
                    and any(j["outcome"] in ("intended", "unexpected") for j in linked)):
                values.update((count, count + 1))
                break
    return values


def alternatives(history, sha, report, links=None, survey=None):
    """Keep complete traces around the selection and summarize all other intervals."""
    current = report["policy"]
    base = current if current["threshold"] else dict(engine.BASE, threshold=400000, allow=["review"])
    if survey:
        bands = survey["ranges"]
        chosen = next(b for b in bands if b["low"] <= current["threshold"] <= b["high"])
        values = {chosen["low"], chosen["high"]}
        if chosen["low"] > bands[0]["low"]:
            values.add(chosen["low"] - 1)
        if chosen["high"] < bands[-1]["high"]:
            values.add(chosen["high"] + 1)
        if first := next((b["low"] for b in bands if _passes(b)), None):
            values.add(first)
    else:
        values = _examples(report, base, links)
        if not values:
            return []
    variants = []
    candidates = [engine.BASE, *(dict(base, threshold=n) for n in sorted(values))]
    for snapshot in _replays(history, [p for p in candidates if p != current], report["through"]):
        policy = snapshot["policy"]
        other = _report(history, sha, snapshot, links, survey if policy["threshold"] else None)
        changes = [d for r, d in zip(report["rows"], snapshot["state"]["decisions"], strict=True)
                   if any(r[k] != v for k, v in d.items())]
        variants.append(dict(policy=policy, changes=changes, summary=other["summary"],
                             stateSha256=other["stateSha256"], reportSha256=digest(encode(other)),
                             case=session_case.freeze(other, snapshot)))
        if links:
            variants[-1]["jobs"] = other["jobs"]
    return variants


def run(args, offline):
    revision, save = getattr(args, "rev", None), getattr(args, "save", None)
    if bool(revision) == bool(args.history) or (save and not revision):
        raise ValueError("supply a history or --rev with optional --save")
    if revision:
        from .session_capture import capture
        history = capture(revision)
        sha = digest(encode(history))
    sys.addaudithook(offline)
    if not revision:
        history, sha = files.read(args.history)
    session_case.validate(history)
    if args.resume and not (args.pin or args.audit):
        raise ValueError("a restart needs a trusted snapshot --pin or --audit from the beginning")
    if not args.resume and args.pin is not None:
        raise ValueError("--pin requires --resume")
    if not (args.resume or args.ranges) and args.audit:
        raise ValueError("--audit requires --resume or --ranges")
    saved = files.read(args.resume, args.pin)[0] if args.resume else None
    policy = dict(threshold=args.threshold, phase=args.phase or "review", at=1 if args.at is None else args.at,
                  allow=[args.allow] if args.allow else [])
    end = len(history["eventSha256"]) if args.through is None else args.through
    links, gaps = downstream.read_with_gaps(args.jobs, history) if args.jobs else (None, None)
    survey = None
    if args.ranges:
        if args.resume:
            raise ValueError("--ranges needs the full history without --resume")
        low, high = args.ranges
        if args.threshold is None and (args.save_case or args.html or args.snapshot or args.expect is not None):
            raise ValueError("select a --threshold to save or verify a complete session report")
        if args.threshold is not None and not low <= args.threshold <= high:
            raise ValueError("selected threshold outside the comparison")
        survey = _ranges(history, sha, policy, low, high, end, links, gaps, args.audit)
        if args.audit:
            print("Checked every candidate boundary by full replay.", file=sys.stderr)
        pin = _pin(survey, args.expect_ranges)
        if args.threshold is None:
            if save:
                print("History SHA-256", files.save(save, history), file=sys.stderr)
            if args.json:
                print(encode(survey).decode())
            else:
                _describe_ranges(survey, pin)
            return int(args.check and not all(map(_passes, survey["ranges"])))
    elif args.expect_ranges is not None:
        raise ValueError("--expect-ranges requires --ranges")
    elif args.threshold is None:
        if args.phase or args.at is not None or args.allow:
            raise ValueError("a change needs --threshold")
        if saved:
            policy = saved["policy"]
    snapshot = replay(history, policy, end, saved)
    if args.audit and args.resume:
        if encode(saved) != encode(session_case.replay(history, saved["policy"], saved["through"])):
            raise ValueError("snapshot differs from full replay at its recorded position")
        if encode(snapshot) != encode(session_case.replay(history, policy, end)):
            raise ValueError("restored decisions or state differ from full replay")
        print("Restart matched a full replay.", file=sys.stderr)
    report = _report(history, sha, snapshot, links, survey)
    report_sha = digest(encode(report))
    if args.expect and args.expect != report_sha:
        raise ValueError("session report differs from the supplied pin")
    if args.save_case or args.html:
        case = session_case.freeze(report, snapshot)
    if args.save_case:
        files.put(args.save_case, encode(case) + b"\n")
        print("Case SHA-256", digest(encode(case)), file=sys.stderr)
    if args.html:
        from . import session_page
        variants = alternatives(history, sha, report, links, survey)
        page = session_page.render(report, report_sha, case, variants, survey=survey)
        files.put(args.html, page.encode())
    if save:
        print("History SHA-256", files.save(save, history), file=sys.stderr)
    if args.snapshot:
        print("Snapshot SHA-256", files.save(args.snapshot, snapshot), file=sys.stderr)
    if args.json:
        print(encode(report).decode())
    else:
        describe(report, report_sha)
    return int(args.check and not _passes(report))
