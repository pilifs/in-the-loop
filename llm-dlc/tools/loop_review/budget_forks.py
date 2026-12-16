"""Restrict one verified budget comparison, preserving its v1 report and receipt.

The index is local to the reader of this immutable parent. It never survives
a change in evidence and contains no answers from an implementation review.
"""
import math

from . import digest, encode, engine, files, native


def representable(value):
    if type(value) is int:
        return 0 <= value <= 2**53
    return type(value) is float and math.isfinite(value) and math.copysign(1, value) > 0


def terms(policy):
    return policy["multiplier"], policy["floor"]


class Forks:
    """One row per independent occurrence, including unsupported rows in every report."""

    def __init__(self, history, sha, saved):
        self.history, self.sha = history, sha
        if native.library() and "inbox" not in history:
            self.parent, self.encoded, self.parent_pin = files.reproduce(saved, history, sha, split=True)
        else:
            self.parent = files.reproduce(saved, history, sha)
            self.encoded = None
        self.policy = self.parent["policy"]
        self.names = {row["id"] for row in self.parent["rows"]}
        self.groups, self.positions, self.indices = {}, {}, []
        self.index = self._prepare()
        self.replacements = {}

    def _prepare(self):
        policy = self.policy
        if (self.encoded is None or self.parent["summary"]["violations"]
                or policy["warning"] != engine.DEFAULT["warning"]
                or not all(map(representable, terms(policy)))):
            return None
        trials = []
        keep = set(policy["keepJobs"])
        for i, row in enumerate(self.parent["rows"]):
            key, purpose = row["id"], row["purpose"]
            if row["planGap"] or key in keep or purpose in policy["keep"]:
                # An inherited exception can still be open. In particular
                # -0.0 and 0 compare equal but have different request bytes.
                if row["open"] or row["outcome"] in ("intended", "unexpected"):
                    return None
                continue
            fact = row["evidence"]
            values = fact["estimate"], fact["explicit"], fact["ceiling"], fact["timeout"], row["after"]["timeout"]
            if any(n is not None and not representable(n) for n in values):
                return None
            stages = []
            for original, step in zip(fact["steps"], row["steps"], strict=True):
                stage = original["explicit"], step["before"], step["after"], step["wall"]
                if any(n is not None and not representable(n) for n in stage):
                    return None
                stages.append(stage)
            group = self.groups.setdefault(purpose, len(self.groups))
            self.positions[key] = len(trials)
            self.indices.append(i)
            trials.append(((group, *values), row["outcome"] == "intended", fact.get("status") == "passed", stages))
        return native.Prepared({"Forks": (terms(engine.DEFAULT), terms(policy), trials)})

    def full(self, policy, *, receipt=True):
        report = files.review(self.history, self.sha, policy, self.parent if receipt else None)
        return report, files.receipt(report) if receipt else None

    def __call__(self, policy, *, receipt=True):
        parent = self.policy
        engine.check_policy(policy, self.names)
        if (self.index is None or encode(terms(policy)) != encode(terms(parent))
                or any(policy[k] != parent[k] for k in ("warning", "allow"))
                or any(not set(parent[k]).issubset(policy[k]) for k in ("keep", "keepJobs"))):
            return self.full(policy, receipt=receipt)

        groups = [self.groups[k] for k in policy["keep"] if k in self.groups]
        positions = [self.positions[k] for k in policy["keepJobs"] if k in self.positions]
        change = self.index.query({"Restrict": (groups, positions)})
        rows = self.parent["rows"].copy()
        parts = self.encoded.copy() if receipt else None
        for pos in change["substitute"]:
            i = self.indices[pos]
            if i not in self.replacements:
                # Use the pinned v1 formatter even for numerically equal
                # answers. A different JSON type changes the report digest.
                old = rows[i]
                baseline = old["planGap"], old["warningGap"], [], old["checkedJournals"]
                row = engine.compare(old["evidence"], engine.DEFAULT, baseline)
                if row["open"] or row["outcome"] != "preserved":
                    raise ValueError("restored budget differs from its recorded request")
                self.replacements[i] = row, encode(row)
            rows[i], raw = self.replacements[i]
            if receipt:
                parts[i] = raw

        def name(pos):
            return None if pos is None else rows[self.indices[pos]]["id"]

        pending = change["pending"]
        unexpected = change["unexpected"]
        walls = [rows[self.indices[pos]]["evidence"]["wall"] for pos in pending]
        measured = [wall for wall in walls if engine.number(wall)]
        summary = dict(self.parent["summary"])
        summary.update(preserved=summary["preserved"] + len(change["restored"]),
                       intended=len(pending) - unexpected, unexpected=unexpected, open=len(pending),
                       first=name(pending[0]) if pending else None, firstUnexpected=name(change["firstUnexpected"]),
                       firstCrossing=name(change["firstCrossing"]), crossings=change["crossings"],
                       crossingPasses=change["crossingPasses"], changedSteps=change["changedStages"],
                       historicalSeconds=round(sum(measured), 3), missingWall=len(pending) - len(measured))
        report = dict(self.parent, policy=policy, rows=rows, summary=summary)
        report.pop("fork", None)
        if not receipt:
            return report, None
        report["fork"] = dict(policy=parent, decisionsSha256=self.parent_pin, restored=list(map(name, change["restored"])),
                              coveredCrossings=list(map(name, change["covered"])), introducedCrossings=[],
                              coveredPasses=change["coveredPasses"])
        return report, files.receipt_from_rows(report, parts)


# Full policy changes have different eligibility from a restriction of
# one parent. Preserve both gaps, even when the default review needed only
# one of the two observations.
COUNTS = ("preserved", "intended", "unexpected", "unknown", "first", "firstUnexpected", "open",
          "changedSteps", "crossings", "crossingPasses", "firstCrossing")
COVERAGE = ("total", "plans", "warnings", "journals", "sourceGaps", "violations")
SWEEP = "factory-time-sweep/v1"


def counts(report):
    inbox = report.get("inbox", {})
    return dict({k: report["summary"][k] for k in COUNTS}, linkedChanges=inbox.get("changed", 0),
                linkedOpen=inbox.get("open", 0))


def _terms(policy):
    return terms(policy), policy["warning"]


def _mask(purposes):
    if "all" in purposes:
        return (1 << (len(engine.PURPOSES) + 1)) - 1
    return sum(1 << engine.PURPOSES.index(purpose) for purpose in purposes)


def _trial(policy, positions):
    return (_terms(policy), _mask(policy["keep"]), _mask(policy["allow"]), [positions[k] for k in policy["keepJobs"]])


def _project(rows):
    from inbox_policy import flagged

    groups = {purpose: i for i, purpose in enumerate(engine.PURPOSES)}
    projected = []
    for row in rows:
        fact = row["evidence"]
        signal = request = linked = None
        if "delivery" in row:
            link = row["delivery"]
            if not fact.get("status"):
                if not row["warningGap"] and not row["violations"]:
                    return None
                linked = False  # Neither signal can be used, so this link stays open.
            else:
                flags = [flagged(fact["status"], link["otherAttention"] + warning, link["conflicts"])
                         for warning in (0, 1)]
                linked = flags[0] != flags[1]
        if not row["violations"]:
            if not row["warningGap"]:
                if not representable(fact["ratio"]):
                    return None
                signal = fact["ratio"], fact["warning"]
            if not row["planGap"]:
                values = fact["estimate"], fact["explicit"], fact["ceiling"], fact["timeout"]
                if any(n is not None and not representable(n) for n in values):
                    return None
                # Two Python integers can have a product that rounds to
                # the same float as the previous limit. The ceiling must
                # clip such products before they affect an exact comparison.
                if type(fact["estimate"]) is int and fact["ceiling"] > 2**53:
                    return None
                stages = []
                for step in fact["steps"]:
                    stage = step["explicit"], step["timeout"], step["wall"]
                    if any(n is not None and not representable(n) for n in stage):
                        return None
                    stages.append(stage)
                request = (*values, stages)
        projected.append((groups.get(row["purpose"], len(groups)), request, signal,
                          fact.get("status") == "passed", linked))
    return projected


class Sweep:
    """Compile a complete original history once. A proposal never becomes a sibling's parent."""

    def __init__(self, history, sha):
        self.history, self.sha = history, sha
        self.base = files.review(history, sha, engine.DEFAULT)
        rows = self.base["rows"]
        self.names = [r["id"] for r in rows]
        self.positions = {key: i for i, key in enumerate(self.names)}
        self.index = None
        if native.library() and (projected := _project(rows)) is not None:
            self.index = native.Prepared({"Policies": [_terms(engine.DEFAULT), projected]})

    def compare(self, policies):
        if not 1 <= len(policies) <= 4096:
            raise ValueError("choose 1 to 4096 time policies")
        for policy in policies:
            engine.check_policy(policy, self.positions)
        # Preserve Python's integer products, signed zero and duration
        # strings outside the lossless domain of the compiled projection.
        if self.index is None or not all(all(map(representable, (*terms(p), p["warning"]))) for p in policies):
            return [counts(files.review(self.history, self.sha, p)) for p in policies]
        results = self.index.query({"Policies": [_trial(p, self.positions) for p in policies]})
        for item, _ in zip(results, policies, strict=True):
            for key in ("first", "firstUnexpected", "firstCrossing"):
                if item[key] is not None:
                    item[key] = self.names[item[key]]
            if sum(item[k] for k in COUNTS[:4]) != len(self.names):
                raise ValueError("time comparison omitted an observation")
        return results

    def report(self, changes, parent):
        if not isinstance(changes, list) or not all(isinstance(edit, dict) for edit in changes):
            raise ValueError("expected an array of time policy edits")
        previous = parent["policy"] if parent else engine.DEFAULT
        policies = [previous | edit for edit in changes]
        rows = self.compare(policies)
        if self.index is not None:
            # Audit both edges and regularly spaced interior alternatives.
            for i in sorted({0, len(rows) - 1, *range(63, len(rows), 64)}):
                if encode(rows[i]) != encode(counts(files.review(self.history, self.sha, policies[i]))):
                    raise ValueError(f"time policy {i + 1} differs from full replay")
        coverage = {k: self.base["summary"][k] for k in COVERAGE}
        coverage["linked"] = self.base.get("inbox", {}).get("linked", 0)
        return dict(schema=SWEEP, revision=self.history["revision"], historySha256=self.sha, coverage=coverage,
                    parentReportSha256=digest(encode(parent)) if parent else None,
                    choices=[dict(number=i, policy=p, **row) for i, (p, row) in enumerate(zip(policies, rows, strict=True), 1)])


def choose(history, sha, parent, path, selected, expected):
    """Expand replacements on a fixed parent. Reopen the selected edit through ordinary replay."""
    import json

    def unique(pairs):
        values = dict(pairs)
        if len(pairs) != len(values):
            raise ValueError("repeated field in time policy")
        return values

    changes = json.loads(path.read_bytes(), object_pairs_hook=unique)
    result = Sweep(history, sha).report(changes, parent)
    pin = digest(encode(result))
    if expected is not None and pin != expected:
        raise ValueError("time policies or their effects differ from the supplied sweep digest")
    if selected is None:
        return dict(result, sweepSha256=pin)
    if not 1 <= selected <= len(changes):
        raise ValueError("select a policy within the sweep")
    choice = result["choices"][selected - 1]
    report = files.review(history, sha, choice["policy"], parent)
    actual = counts(report)
    if encode({k: choice[k] for k in actual}) != encode(actual):
        raise ValueError("selected time policy differs from full replay")
    return report
