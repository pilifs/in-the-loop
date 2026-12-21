"""Combine the intent of two signed runner reviews and trace lost observations across them."""
from dataclasses import dataclass
from functools import partial
import json

from . import bundle, digest, encode, engine, impact, implementation, proposal, rules

FRAME = "factory-combined-review/v1"


@dataclass(frozen=True)
class Joint:
    """Separate scopes for changes to the request and changes to the warning."""
    budget: dict
    warning: dict
    minimums: dict

    def __post_init__(self):
        for name in ("budget", "warning"):
            policy = getattr(self, name)
            engine.check_policy(policy, set())
            if implementation.scope(policy) != name:
                raise ValueError(f"expected a purpose-based {name} change")
        for purpose, cutoff in self.minimums.items():
            if purpose not in engine.PURPOSES or purpose in self.budget["keep"] or not engine.number(cutoff):
                raise ValueError("invalid estimate exception")

    def terms(self, fact, *, warning):
        policy = self.warning if warning else self.budget
        purpose = fact.get("purpose")
        if purpose in policy["keep"]:
            return engine.DEFAULT
        if not warning and purpose in self.minimums and fact["estimate"] >= self.minimums[purpose]:
            return engine.DEFAULT
        return policy

    def controls(self):
        # The inputs for the budget controls are independent of the chosen warning.
        for key, value in implementation.controls(self.warning):
            if key[0] == "warning":
                yield key, value
            else:
                yield self._budget(*key[1:])
        for purpose, cutoff in sorted(self.minimums.items()):
            for estimate in (max(0, cutoff - 1), cutoff, cutoff + 1):
                yield self._budget(purpose, estimate, None, 86400)

    def _budget(self, purpose, estimate, explicit, ceiling):
        fact = dict(purpose=purpose, estimate=estimate, explicit=explicit, ceiling=ceiling)
        return implementation.budget_input(fact), engine.limit(fact, self.terms(fact, warning=False))

    def sources(self, policy=None):
        # Never splice code from a signed parent. Generate both functions from local templates.
        raw = implementation.edit(proposal.BASE.encode(), self.budget, self.minimums)
        raw = implementation.edit(raw, self.warning)
        return dict(choices=raw.decode(), rules=proposal._source(rules).decode() if policy is None else policy)

    def apply(self, history, sha, inbox, answer, baseline=None):
        intent = dict(budget=self.budget, warning=self.warning, minimumEstimates=self.minimums)
        report, replies = impact.apply(history, sha, intent, inbox, self.budget,
                                        baseline or impact.baseline(history), answer, joint=self)
        report["schema"] = "factory-combined-impact/v1"
        report["warningPolicy"] = self.warning
        report["minimumEstimates"] = self.minimums
        return report, replies


def _parent(kind, link, **options):
    if set(link) != {"review", "sha256", "attempt"} or type(link["attempt"]) is not int:
        raise ValueError(f"expected an exact {kind} review and attempt")
    bundle._hex(link["sha256"])
    raw = link["review"].encode("ascii")
    n = link["attempt"]
    summary, report, evidence = proposal.inspect(raw, expected=link["sha256"], selected=n, single=True, **options)
    if not summary["ok"] or not report["summary"]["intended"] or report["policy"]["keepJobs"]:
        raise ValueError(f"select a complete matching {kind} review with a change and no named exceptions")
    if implementation.scope(report["policy"]) != kind:
        raise ValueError(f"wrong parent for the {kind} rule")
    candidate = summary["attempts"][n - 1]
    parent = dict(sha256=link["sha256"], attempt=n, programSha256=candidate["programSha256"],
                  reportSha256=candidate["reportSha256"], policy=report["policy"],
                  publisher=evidence["publisher"], witness=summary["fingerprint"])
    return parent, report, evidence


def _same_inputs(budget, warning):
    # Two publishers use independent nonces. Require the same original history
    # pin AND identical ordered public inputs, including the numeric types.
    def visible(report):
        for row in report["rows"]:
            fact = {k: v for k, v in row["evidence"].items() if k not in ("commitment", "contextSha256")}
            notice = row.get("delivery")
            yield encode([fact, [notice["otherAttention"], notice["conflicts"]] if notice else None])

    if (budget["revision"] != warning["revision"]
            or budget["summary"]["sourceGaps"] != warning["summary"]["sourceGaps"]
            or any(a != b for a, b in zip(visible(budget), visible(warning), strict=True))):
        raise ValueError("parent reviews differ in their projected inputs or inbox evidence")


def _options(budget, warning):
    """A changed warning requires its original request. Find the other jobs with the exact same inputs."""
    required, minimums = {}, {}
    for b, w in zip(budget["rows"], warning["rows"], strict=True):
        if w["outcome"] == "intended" and b["open"]:
            fact = b["evidence"]
            purpose, estimate = fact["purpose"], fact["estimate"]
            required.setdefault(encode(implementation.budget_input(fact)), w["id"])
            minimums[purpose] = min(estimate, minimums.get(purpose, estimate))
    matching = {}
    for row in budget["rows"]:
        if row["open"] and (example := required.get(encode(implementation.budget_input(row["evidence"])))):
            matching[row["id"]] = example
    b, w = budget["policy"], warning["policy"]
    yield Joint(b, w, {}), matching
    if minimums:
        yield Joint(dict(b, keep=sorted(set(b["keep"]).union(minimums))), w, {}), matching
        yield Joint(b, w, minimums), matching


def _compare(joint, history, sha, baseline, parents, budget, warning, matching, answer):
    report, replies = joint.apply(history, sha, history["inbox"], answer, baseline)
    interactions, restored = [], []
    for row, b, w in zip(report["rows"], budget["rows"], warning["rows"], strict=True):
        if b["open"] and not row["open"] and not row["planGap"]:
            restored.append(row["id"])
        if w["outcome"] != "intended":
            continue
        notice = w.get("delivery", {})
        expected = w["after"]["warning"]
        if row["open"]:
            state = "open"
        elif row["planGap"]:
            state = "unconfirmed"
        elif row["after"].get("warning") != expected or row.get("delivery", {}).get("after") != notice.get("after"):
            state = "different"
        else:
            state = "preserved"
        interactions.append(dict(id=row["id"], purpose=row["purpose"], before=w["before"]["warning"],
                                 warning=expected, flagBefore=notice.get("before"), flagAfter=notice.get("after"),
                                 state=state))
    report["combination"] = dict(parents=parents, interactions=interactions, restored=restored,
                                 budgetChanges=budget["summary"]["open"],
                                 minimumRestored=len(matching), matching=matching, minimumEstimates=joint.minimums,
                                 protected=sorted(set(joint.budget["keep"]) - set(budget["policy"]["keep"])))
    return report, replies


def prepare(links, *, publisher=None, openings=(), policy=None):
    # Original registrations imply the frozen v1 source. A later reader
    # can reconstruct a new archive even after its own checkout changes.
    if policy is not None and (not isinstance(policy, str) or not proposal.default_rules(policy.encode())):
        raise ValueError("unknown combined timeout policy baseline")
    if set(links) != {"budget", "warning"}:
        raise ValueError("expected one budget review and one warning review")
    b, budget, original = _parent("budget", links["budget"])
    w, warning, evidence = _parent("warning", links["warning"], publisher=publisher, openings=openings)
    bundle._check(original["originalSha256"], evidence["originalSha256"], "original history")
    _same_inputs(budget, warning)
    # Use the warning import for occurrence identities, disclosures and request digests.
    package = json.loads(links["warning"]["review"].partition("\n")[0])["body"]["event"]["package"]
    history, sha = package["history"], warning["historySha256"]
    baseline = impact.baseline(history)
    cases = []
    for joint, matching in _options(budget, warning):
        candidate, _ = proposal.build(joint.sources(policy))
        compare = partial(_compare, joint, history, sha, baseline, dict(budget=b, warning=w), budget, warning, matching)
        cases.append((candidate, compare))
    return cases, evidence


def registration(links, cases):
    result = dict(parents=links, programs=[c["programSha256"] for c, _ in cases])
    policy = cases[0][0]["sources"]["rules"]
    if digest(policy.encode()) == proposal.CHECKED_RULES:
        result["rules"] = policy
    return result


def describe(report):
    pair = report["combination"]
    for kind, parent in pair["parents"].items():
        print(f"Parent {kind} · {parent['sha256']} · attempt {parent['attempt']}")
        print(f"  Publisher {parent['publisher']} · witness {parent['witness']}")
    print(f"Minimum budgets to restore for the observed warning changes · {pair['minimumRestored']:,} · "
          f"restored here {len(pair['restored']):,}")
    print(f"Remaining budget changes · {pair['budgetChanges'] - len(pair['restored']):,} of {pair['budgetChanges']:,}")
    for field, title in (("protected", "Keep original budgets"), ("minimumEstimates", "Keep from these estimates (s)")):
        if pair[field]:
            print(title, "·", encode(pair[field]).decode())
    first = next((r for r in pair["interactions"] if r["state"] != "preserved"), None)
    if first:
        print("First unsupported warning change ·", first["id"], "·", first["state"])
    else:
        print("All parent warning changes supported · first", pair["interactions"][0]["id"])
