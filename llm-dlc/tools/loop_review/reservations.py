"""One verified occupancy projection for many local resource proposals.

The v1 readers define import, source checks and historical report formats.
Keep unsupported decisions in position, including source mismatches. The
engine sees numeric observations and two independent labels per decision.
"""
from collections import Counter
from copy import deepcopy
import math
import sys

from . import admission, capacity, capacity_fork, digest, encode, files, native, occupancy, workers

MAX = (1 << 64) - 1
TOLERANCE = 1e-9
UNKNOWN_SLOT = "overlap alone cannot establish an available slot"
UNKNOWN_CAPACITY = "reservations incomplete under a tighter limit"


def _limits(workers=None, cpus=None, memoryGiB=None):
    if (workers is not None and type(workers) is not int
            or any(x is not None and not capacity._positive(x) for x in (workers, cpus, memoryGiB))):
        raise ValueError("supply positive finite resource ceilings")
    size = int(memoryGiB * capacity.GiB) if memoryGiB else None
    if size == 0:
        raise ValueError("memory ceiling is below one byte")
    return workers or MAX, cpus or sys.float_info.max, size or MAX


def _supported(values):
    count, rate, size = values
    return count <= MAX and size <= MAX and (type(rate) is float or rate <= 2**53)


def _ceilings(policy):
    return {field: policy[field] for _, field, _ in capacity_fork.FIELDS}


def _covered_policy(policy, peaks, pair):
    """Keep unmodified v1 numbers in their original JSON types."""
    cap = pair["proposal"]
    raised = cap["slots"], cap["rate"], cap["size"]
    limits = _limits(**_ceilings(policy))
    proposal, reasons = policy.copy(), []
    for before, after, witness, (resource, field, scale) in zip(
            limits, raised, peaks, capacity_fork.FIELDS, strict=True):
        if after == before:
            continue
        proposal[field] = after if resource == "workers" else after / scale
        reasons.append(witness)
    if raised != _limits(**_ceilings(proposal)) or (proposal, reasons) != capacity_fork.relax(policy, peaks):
        raise ValueError("returned ceilings differ from observed demand")
    return proposal, reasons


def simulated(history, inputs, allow, *, slots_only=False):
    """Synthetic schedules use exact, representable costs and a valid baseline."""
    data = dict(history=history, inputs=inputs, schema=admission.HISTORY)
    study = Review(data, "simulation", allow, slots_only=slots_only)
    if native.library() and not study.table:
        raise ValueError("generated schedule did not compile to a resource index")
    return study


def _bounded(original, caps):
    # Preserve JSON numeric types on equal ceilings, including int vs float.
    workers, cpus, size = caps
    return dict(workers=min(original["workers"], workers), cpus=min(original["cpus"], cpus),
                memoryBytes=min(original["memoryBytes"], size))


class Review:
    """A fixed history, evidence requirement and intent. Only the ceilings vary.

    Keep the imported document read-only for the lifetime of this index.
    Results from report and sweep can be edited independently.
    """

    def __init__(self, data, sha, allow, *, require_source=False, slots_only=False):
        if slots_only and require_source:
            raise ValueError("worker-only reports carry no version check")
        self.data, self.sha, self.allow = data, sha, tuple(sorted(set(allow)))
        data = occupancy.reconcile(data, require_source)
        self._inputs = data
        self.slots_only = slots_only
        self.source_gaps = data["history"]["sourceGaps"]
        plan = (self.allow, TOLERANCE) if native.library() else None
        self.table, self._context, self.peer_rates = occupancy.prepare(
            data, sha, require_source, slots_only, compile_for=plan)
        self._scalar = None if self.table else self._context
        self.ties = self._context["ties"]
        if self.table:
            self.base = self._baseline()
        elif slots_only:
            maximum = max(r.get("original", 1) for r in self._context["rows"])
            self.base = occupancy.slots(self._context, maximum, list(self.allow))
        else:
            self.base = capacity.compare(self._context, self.policy())
        self._coverage(self.base)
        self.rows = self.base["rows"]
        self.positions = {r["id"]: i for i, r in enumerate(self.rows)}

    def _baseline(self):
        """Render the accepted native baseline. Every eligible row already fit."""
        context = self._context
        rows = context["rows"]
        bases, sources, gaps = Counter(), Counter(), Counter()
        maximum = 1
        for row in rows:
            if self.slots_only:
                if row["basis"]:
                    row["proposed"] = row["original"]
                    maximum = max(maximum, row["original"])
            else:
                row["proposed"] = row["original"]
                if row["source"]:
                    sources[row["source"]] += 1
            bases[row["basis"]] += 1
            if row["basis"]:
                row.update(outcome="preserved", reason="worker-count gate still admits" if self.slots_only
                           else "local limits unchanged")
            else:
                gaps[row["reason"]] += 1
        summary = dict(total=len(rows), changed=0, first=None, preserved=len(rows) - bases[None],
                       unknown=bases[None], intended=0, unexpected=0, violations=0, passes=0,
                       exact=bases["claim"], bounded=bases["overlap"], gaps=dict(gaps),
                       minimum=0, minimumPasses=0, extraUnexpected=0)
        common = dict(revision=context["revision"], historySha256=self.sha, rows=rows, summary=summary, ties=[])
        if self.slots_only:
            return dict(common, schema="factory-worker-review/v1", limit=maximum, allow=list(self.allow),
                        rulesSha256=files.source_digest(workers.slots), readerSha256=files.source_digest(workers))
        summary.update(requests=bases["request"], requireSource=context["requireSource"], matched=sources["matched"],
                       sources=dict(sources), byGate=dict.fromkeys(capacity.GATES, 0), multiple=0)
        return dict(common, schema="factory-capacity-review/v1", policy=self.policy(),
                    rulesSha256=files.source_digest(capacity.gate), slotsSha256=files.source_digest(capacity.slots),
                    occupancySha256=files.source_digest(workers), readerSha256=files.source_digest(capacity))

    def _coverage(self, report):
        if self.source_gaps:
            report["summary"]["sourceGaps"] = self.source_gaps
            report["subsetSha256"] = files.source_digest(occupancy)
        return report

    def policy(self, workers=None, cpus=None, memoryGiB=None):
        if self.slots_only and (workers is None or cpus is not None or memoryGiB is not None):
            raise ValueError("worker comparison needs only a worker ceiling")
        return dict(workers=workers, cpus=cpus, memoryGiB=memoryGiB, allow=list(self.allow))

    def _summary(self, counts):
        changed, passes, outside = counts["changed"]
        extra, extra_passes, extra_outside = counts["extra"]
        first = counts["first"]
        initial = self.base["summary"]
        gaps = initial["gaps"].copy()
        if missing := counts["unknown"] - initial["unknown"]:
            gaps[UNKNOWN_SLOT if self.slots_only else UNKNOWN_CAPACITY] = missing
        summary = dict(initial, first=None if first is None else self.rows[first]["id"],
                       changed=changed, passes=passes, intended=changed - outside, unexpected=outside,
                       preserved=counts["preserved"], unknown=counts["unknown"], gaps=gaps,
                       minimum=changed + extra, minimumPasses=passes + extra_passes, extraUnexpected=extra_outside)
        if not self.slots_only:
            summary.update(sources=initial["sources"].copy(),
                           byGate=dict(zip(capacity.GATES, counts["gates"], strict=True)), multiple=counts["multiple"])
        return summary

    def _materialize(self, policy, caps, result):
        summary = self._summary(result["summary"])
        rows = []
        for row, mask in zip(self.rows, result["decisions"], strict=True):
            if not row.get("original"):
                rows.append(row)
                continue
            r = row.copy()
            rows.append(r)
            r["proposed"] = min(row["original"], caps[0]) if self.slots_only else _bounded(row["original"], caps)
            if not row["basis"] or row["violations"]:
                continue
            if mask == 8:
                if not self.slots_only and r["original"] != r["proposed"]:
                    r["reason"] = "local capacity check still admits"
            elif not mask:
                r.update(outcome="unknown", reason=UNKNOWN_SLOT if self.slots_only else UNKNOWN_CAPACITY)
            else:
                allowed = "all" in self.allow or r["purpose"] in self.allow
                r.update(outcome="intended" if allowed else "unexpected",
                         reason="no slot under the proposed ceiling" if self.slots_only else "exceeds proposed capacity")
                if not self.slots_only:
                    r["exceeded"] = [k for bit, k in enumerate(capacity.GATES) if mask & (1 << bit)]
        ties = []
        for i, (extra, passes, outside) in result["ties"]:
            tie = dict(self.ties[i], extra=extra, passes=passes, unexpected=outside)
            if not self.slots_only:
                tie["proposed"] = rows[self.positions[tie["members"][0]]]["proposed"]
            ties.append(tie)
        edit = dict(limit=policy["workers"]) if self.slots_only else dict(policy=policy)
        return dict(self.base, **edit, rows=rows, summary=summary, ties=ties)

    def _adjustments(self, policy):
        """Detect exactly where rounding before subtraction changes feasible whole rates."""
        if self.slots_only:
            return {}
        adjustments = {}
        for i, peer in enumerate(self.peer_rates):
            if not peer:
                continue
            key = self.ties[i]["members"][0]
            original = self.rows[self.positions[key]]["original"]["cpus"]
            rate = min(original, policy["cpus"] or original)
            whole = math.floor(rate + TOLERANCE)
            if whole != peer + math.floor((rate - peer) + TOLERANCE):
                adjustments[key] = whole
        return adjustments

    def _reference(self, policy):
        return self._coverage(self._compare(policy))

    def _reference_context(self):
        # Independently rebuild the occupancy, charges and gates even for
        # partial histories, retaining quarantined jobs at their positions.
        if self._scalar is None:
            require = self._context["requireSource"]
            _, self._scalar, _ = occupancy.prepare(self._inputs, self.sha, require, self.slots_only)
        return self._scalar

    def _compare(self, policy):
        context = self._reference_context()
        if self.slots_only:
            return occupancy.slots(context, policy["workers"], list(self.allow))
        adjustments = self._adjustments(policy)
        if not adjustments:
            return capacity.compare(context, policy)
        # Keep individual comparisons at full precision. For tied starts
        # the scalar packing rule takes only whole peer and member rates.
        report = capacity.compare(dict(context, ties=[]), policy)
        rows = {r["id"]: r for r in report["rows"]}

        def allowed(row):
            return "all" in self.allow or row["purpose"] in self.allow

        for group in context["ties"]:
            key = group["members"][0]
            limit = rows[key]["proposed"]
            members = {k: rows[k] for k in group["members"]}
            if key in adjustments:
                members[key] = dict(rows[key], proposed=dict(limit, cpus=adjustments[key]))
            if tie := capacity._tie(context, members, group, allowed):
                report["ties"].append(dict(tie, proposed=limit))
        ties = report["ties"]
        s = report["summary"]
        s.update(minimum=s["changed"] + sum(t["extra"] for t in ties),
                 minimumPasses=s["passes"] + sum(t["passes"] for t in ties),
                 extraUnexpected=sum(t["unexpected"] for t in ties))
        return report

    def report(self, **options):
        return deepcopy(self.view(**options))

    def view(self, *, workers=None, cpus=None, memoryGiB=None, audit=False):
        """Borrow a read-only report for encoding or rendering."""
        policy = self.policy(workers, cpus, memoryGiB)
        caps = _limits(workers, cpus, memoryGiB)
        if not self.table or not _supported(caps):
            result = self._reference(policy)
        else:
            result = self._materialize(policy, caps, self.table.query({"Review": caps}))
            if audit and encode(result) != encode(self._reference(policy)):
                raise ValueError("resource comparison differs from independent replay")
        if self._adjustments(policy):
            result["readerSha256"] = digest(encode(["whole-rate/v2", result["readerSha256"],
                                                    files.source_digest(sys.modules[__name__])]))
        return result

    @property
    def context(self):
        """Only complete histories have a v1 context usable outside this adapter."""
        if self.source_gaps or self.slots_only:
            raise ValueError("need a complete capacity review for a v1 context")
        return self._reference_context()

    def _check(self, report):
        capacity_fork.check_context(self._context, report)
        if report["policy"]["allow"] != list(self.allow):
            raise ValueError("capacity report has a different scope")

    def coverage(self, report):
        self._check(report)
        replay = self.view(**_ceilings(report["policy"]))
        if encode(replay) != encode(report):
            raise ValueError("capacity report differs from replay")
        return capacity_fork.coverage(replay)

    def offer(self, parent):
        """Reproduce the parent before deriving an alternative at the same scope."""
        self._check(parent)
        if self.source_gaps:
            return None

        def replay(policy):
            return self.view(**_ceilings(policy), audit=True)

        def derive(policy):
            peaks = self._peaks()
            if not peaks:
                return policy, []
            caps = _limits(**_ceilings(policy))
            if self._can_protect(peaks, [caps]):
                selected, (pair,) = self.table.query({"Protect": [1, [caps]]})
                peaks = self._check_peaks(selected, peaks)
                return _covered_policy(policy, peaks, pair)
            return capacity_fork.relax(policy, peaks)

        return capacity_fork.offer(self._context, parent, replay=replay, derive=derive)

    def _peaks(self):
        return capacity_fork.pressures(self.rows, self.ties, self.allow)

    def _can_protect(self, peaks, limits):
        # The index uses exact byte counts. Above the exact GiB round
        # trip range, replay the policy that can actually be returned.
        return self.table and all(map(_supported, limits)) and peaks[2]["required"]["memoryBytes"] <= 2**53

    def _check_peaks(self, native_peaks, expected):
        witnesses = []
        for key, at in zip(capacity.GATES, native_peaks["witnesses"], strict=True):
            row = self.rows[at["row"]]
            tie = None if at["group"] is None else self.ties[at["group"]]
            witnesses.append(dict(resource=key, id=row["id"], required=(tie or row)["required"],
                                  together=tie["members"] if tie else []))
        if (encode(witnesses) != encode(expected)
                or tuple(native_peaks["need"][k] for k in ("slots", "rate", "size"))
                != tuple(w["required"][w["resource"]] for w in expected)):
            raise ValueError("resource witnesses differ from independent replay")
        return witnesses

    def protect(self, alternatives):
        """Compare requested and relaxed ceilings, retaining unknown decisions in both."""
        if (self.slots_only or self.source_gaps or self.base["summary"]["violations"]
                or not self.allow or "all" in self.allow):
            raise ValueError("need a complete, consistent capacity history and a restricted scope")
        peaks = self._peaks()
        if not peaks:
            raise ValueError("no visible demand outside scope")
        policies = [self.policy(**edit) for edit in alternatives]
        limits = [_limits(**_ceilings(policy)) for policy in policies]
        outside = sum(r["purpose"] not in self.allow for r in self.rows)
        compiled = self._can_protect(peaks, limits)
        trials = []
        for start in range(0, len(limits), 4096):
            part = policies[start:start + 4096]
            if compiled:
                native_peaks, pairs = self.table.query({"Protect": [1, limits[start:start + len(part)]]})
                peaks = self._check_peaks(native_peaks, peaks)
                if len(pairs) != len(part):
                    raise ValueError("incomplete counterproposal comparison")
            for i, policy in enumerate(part):
                if compiled:
                    pair = pairs[i]
                    edit, reasons = _covered_policy(policy, peaks, pair)
                    before = self._summary(pair["original"])
                    after = self._summary(pair["covered"]["summary"])
                    preserved = pair["covered"]["preserved"]
                else:
                    edit, reasons = capacity_fork.relax(policy, peaks)
                if not compiled or i % 32 == 0:
                    parent = self._reference(policy)
                    child = self._reference(edit) if reasons else parent
                    check = parent["summary"], child["summary"], capacity_fork.coverage(child)["preserved"]
                    if compiled and encode((before, after, preserved)) != encode(check):
                        raise ValueError(f"counterproposal {start + i + 1} differs from independent replay")
                    before, after, preserved = check
                if after["unexpected"] or after["extraUnexpected"] or after["violations"]:
                    raise ValueError("counterproposal still conflicts outside the intended purposes")
                covered = dict(ceilings=_ceilings(edit), summary=after, raised=[r["resource"] for r in reasons],
                               preservedOutside=preserved, unknownOutside=outside - preserved)
                trials.append(dict(ceilings=_ceilings(policy), summary=before, covered=covered))
        # The witnesses reference internal rows. A returned edit must
        # never alter the baseline for the next comparison.
        return dict(witnesses=deepcopy(peaks), trials=trials)

    def sweep(self, alternatives):
        """Summary per alternative in input order, with a periodic scalar audit."""
        alternatives = list(alternatives)
        policies = [self.policy(**p) for p in alternatives]
        limits = [_limits(**p) for p in alternatives]
        if not self.table or not all(map(_supported, limits)):
            return [self._reference(p)["summary"] for p in policies]
        results = []
        for start in range(0, len(limits), 4096):
            block = self.table.query({"Sweep": limits[start:start + 4096]})
            results.extend(self._summary(row) for row in block)
        if len(results) != len(policies):
            raise ValueError("incomplete resource comparison")
        for i in range(0, len(results), 32):
            if encode(results[i]) != encode(self._reference(policies[i])["summary"]):
                raise ValueError(f"resource comparison {i + 1} differs from independent replay")
        return results
