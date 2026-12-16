"""Narrow an earlier stall proposal to one inclusive estimate interval per purpose.

A range selects where the *new* budget applies. The rule sees no job identity,
status or path. Only the search and its explanation use those observations.
"""
from collections import defaultdict
from dataclasses import dataclass
import math

from . import digest, encode, engine, files, implementation, path_graph, progress, proposal

STRATEGIES = ("purposes", "focused", "wide")


def clocks(report):
    """Use the step clocks independently, never a predicted stop or a new observation."""
    steps, targets, passes = {}, [], []
    missing = 0
    for row in report["rows"]:
        if not row["open"]:
            continue
        fact, key = row["evidence"], row["id"]
        stall = fact.get("stall")
        for step, old in zip(row["steps"], fact["steps"], strict=True):
            if step["after"] >= step["before"]:
                continue
            end = progress.clock(old, fact["ceiling"])
            gap = end is None or not engine.number(stall)
            room = not gap and progress.room(step["after"], end, stall)
            missing += gap
            if room or gap or step["crossed"]:
                steps.setdefault(key, []).append(dict(step, end=end, stall=stall, room=room))
        if key in steps:
            if fact["status"] == "passed":
                passes.append(key)
            elif fact["status"] == "failed" and any(s["room"] for s in steps[key]):
                targets.append(key)
    return steps, targets, passes, missing


def constraints(original, base, ordered, *, allow_empty=False):
    policy = original["policy"]
    if (implementation.scope(policy) != "budget" or policy["floor"] > engine.DEFAULT["floor"]
            or policy["multiplier"] > engine.DEFAULT["multiplier"] or not allow_empty and not original["summary"]["open"]):
        raise ValueError("fit needs an earlier budget proposal with at least one changed request")
    nodes = base["nodes"]
    _, targets, passes, _ = clocks(original)
    _, linked = path_graph.required(nodes, ordered, base["questions"])
    _, upstream = path_graph.required(nodes, ordered, [{"needs": ["job/" + key for key in passes]}])
    required = linked | upstream
    changed, outside, exceptions = [], [], []
    named = set(policy["keepJobs"])
    for row in original["rows"]:
        fact, key = row["evidence"], row["id"]
        nodes["job/" + key]["estimate"] = fact.get("estimate")
        if row["open"]:
            changed.append(key)
            if row["outcome"] == "unexpected":
                outside.append(key)
        if key in named:
            if row["planGap"]:
                raise ValueError(f"cannot generalize an unassessed job exception for {key}")
            if row["purpose"] not in policy["keep"] and engine.limit(fact, policy) != fact["timeout"]:
                exceptions.append(key)
    return dict(targets=targets, passes=passes, changed=changed, exceptions=exceptions, outside=outside,
                linked=[key for key in changed if "job/" + key in linked],
                required=[key for key in changed if "job/" + key in required])


def intervals(rows, fit):
    """An excluded estimate splits all feasible intervals, even for a different job.

    Inside a run of eligible estimates, taking the whole run maximizes coverage.
    Shrinking to its first and last target minimizes changed jobs at equal
    target count. Independent purposes make these optima additive. Break ties
    by the lowest endpoints, including on an empty set of targets.
    """
    targets = set(fit["targets"])
    excluded = set(fit["required"]) | set(fit["exceptions"]) | set(fit["outside"])
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["open"] or row["id"] in excluded:
            fact = row["evidence"]
            groups[fact["purpose"]][fact["estimate"]].append(row["id"])

    result = {key: {} for key in STRATEGIES}
    for purpose, groups_by_estimate in sorted(groups.items()):
        runs = [[]]
        for estimate, keys in sorted(groups_by_estimate.items()):
            if not excluded.isdisjoint(keys):
                runs.append([])
            else:
                runs[-1].append((estimate, len(targets.intersection(keys)), len(keys)))
        if len(runs) == 1:
            result["purposes"][purpose] = None
        for label in ("focused", "wide"):
            candidates = []
            for run in runs:
                if label == "focused":
                    hits = [i for i, (_, n, _) in enumerate(run) if n]
                    if not hits:
                        continue
                    run = run[hits[0]:hits[-1] + 1]
                if run:
                    count = sum(size for _, _, size in run)
                    candidates.append((-sum(n for _, n, _ in run), count if label == "focused" else -count,
                                       [run[0][0], run[-1][0]]))
            if candidates:
                result[label][purpose] = min(candidates)[2]
    return result


@dataclass(frozen=True)
class EstimateRule:
    """Shared execution, probes and projection for rules written on purpose and estimate."""

    policy: dict
    bands: dict

    def __post_init__(self):
        engine.check_policy(self.policy, set())
        for purpose, bounds in self.bands.items():
            if purpose not in engine.PURPOSES or purpose in self.policy["keep"]:
                raise ValueError("unsupported purpose in fitted rule")
            if bounds is not None and not all(map(engine.number, bounds)):
                raise ValueError("invalid estimate")
            self.validate(bounds)

    def terms(self, fact, *, warning=False):
        purpose = fact["purpose"]
        if warning or purpose not in self.bands:
            return engine.DEFAULT
        if self.includes(self.bands[purpose], fact["estimate"]):
            return self.policy
        return engine.DEFAULT

    def controls(self):
        for key, expected in implementation.controls(engine.DEFAULT):
            if key[0] == "warning":
                yield key, expected
            else:
                yield self._probe(*key[1:])
        for purpose, bounds in sorted(self.bands.items()):
            for edge in bounds or ():
                for estimate in (edge, math.nextafter(edge, -math.inf), math.nextafter(edge, math.inf)):
                    if engine.number(estimate):
                        yield self._probe(purpose, estimate, None, 86400)
                yield self._probe(purpose, edge, 45, 86400)
                yield self._probe(purpose, edge, None, 90)

    def _probe(self, purpose, estimate, explicit, ceiling):
        fact = dict(purpose=purpose, estimate=estimate, explicit=explicit, ceiling=ceiling)
        return implementation.budget_input(fact), engine.limit(fact, self.terms(fact))

    def source(self):
        original = proposal.BASE.encode()
        call = b"    return rules.job_limit(estimate, resources, ceiling)"
        lines = []
        for purpose, bounds in sorted(self.bands.items()):
            guard = f"purpose == {purpose!r}"
            if bounds:
                guard += " and " + self.condition(bounds)
            lines.append(f"    if {guard}:\n        return {implementation.budget_call(self.policy)}\n")
        return original.replace(call, "".join(lines).encode() + call)

    def project(self, history, sha, original, *, receipt=True):
        """An ordinary time receipt for this cohort only, checked against the general rule."""
        parent = original["policy"]
        keep = sorted(set(engine.PURPOSES) - self.bands.keys())
        names = set(parent["keepJobs"])
        for row in original["rows"]:
            if row["open"] and row["purpose"] not in keep and self.terms(row["evidence"]) is engine.DEFAULT:
                names.add(row["id"])
        policy = dict(parent, keep=keep, keepJobs=sorted(names))
        # The implementation comparison consumes all decisions but never
        # emits the derived time receipt or its parent row commitment.
        result = files.review(history, sha, policy, original if receipt else None)
        for row in result["rows"]:
            fact = row["evidence"]
            if not row["planGap"] and row["after"]["timeout"] != engine.limit(fact, self.terms(fact)):
                raise ValueError(f"estimate rule and time receipt differ at {row['id']}")
        return result


class Rule(EstimateRule):
    def validate(self, bounds):
        if bounds is not None and (len(bounds) != 2 or bounds[0] > bounds[1]):
            raise ValueError("invalid estimate interval")

    def includes(self, bounds, estimate):
        return bounds is None or bounds[0] <= estimate <= bounds[1]

    def condition(self, bounds):
        if bounds[0] == bounds[1]:
            return f"estimate == {bounds[0]!r}"
        return f"{bounds[0]!r} <= estimate <= {bounds[1]!r}"


def goals(fit, choice, time):
    steps, failed, passed, missing = clocks(time)
    retained = sorted(set(fit["targets"]).intersection(failed))
    blocked = set(choice["blocked"])
    exposed = sorted(set(passed) | {key for key in fit["passes"] if "job/" + key in blocked})
    summary = time["summary"]
    impact = time.get("impact", {})
    ok = bool(summary["open"] and not exposed and retained == fit["targets"]
              and not choice["summary"]["questions"]["blocked"] and not summary["unexpected"]
              and not summary["violations"] and not impact.get("drift") and not impact.get("controls"))
    return dict(retained=retained, exposed=exposed, missingClocks=missing, ok=ok, steps=steps)


def plan(intent, evidence, label, choice, rule):
    return dict(schema="factory-stall-plan/v1", strategy=label, bands=rule.bands, intent=intent,
                evidenceSha256=evidence, draftSha256=digest(rule.source()), choiceSha256=digest(encode(choice)))
