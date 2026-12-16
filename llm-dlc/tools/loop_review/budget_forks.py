"""Restrict one verified budget comparison, preserving its v1 report and receipt.

The index is local to the reader of this immutable parent. It never survives
a change in evidence and contains no answers from an implementation review.
"""
import math

from . import encode, engine, files, native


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
