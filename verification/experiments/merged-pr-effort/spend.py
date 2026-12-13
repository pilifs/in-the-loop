"""Compare original case-local charges. Run this file to reproduce the synthetic controls."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json

from cohort import protocol
from merge_provider import instant
import session_costs


ARMS = ("adaptive", "fixed")


def money(value):
    """The usage ledger reports USD to six decimal places."""
    usd = Decimal(str(value))
    if not usd.is_finite() or usd < 0 or usd != usd.quantize(Decimal("0.000001")):
        raise ValueError("invalid charge")
    return usd


def measure(attempt, used):
    """Match the independently enumerated phase turns against the run's own ledger."""
    phases = {}
    total = Decimal(0)
    unknown = 0
    missing_tokens = 0
    tokens = 0
    if not attempt["phases"]:
        raise ValueError("an execution needs a phase")
    for phase, record in attempt["phases"].items():
        run = record["run"]
        if run in used:
            raise ValueError("execution charged twice")
        used.add(run)
        expected = record["expectedTurns"]
        if not expected or len(set(expected)) != len(expected) or expected[-1] != record["finalTurn"]:
            raise ValueError("incomplete expected turn inventory")
        turns = {}
        for row in record["turns"]:
            key = row["key"]
            if row["run"] != run or key in turns or key not in expected:
                raise ValueError("duplicate, foreign or unexpected turn")
            turns[key] = row
        known = Decimal(0)
        missing = []
        phase_tokens = 0
        missing_usage = []
        for key in expected:
            row = turns.get(key, {})
            if row.get("turnUsd") is None:
                missing.append(key)
            else:
                known += money(row["turnUsd"])
            if row.get("tokens") is None:
                missing_usage.append(key)
            elif type(row["tokens"]) is int and row["tokens"] >= 0:
                phase_tokens += row["tokens"]
            else:
                raise ValueError("invalid token count")
        phases[phase] = {"run": run, "knownUsd": float(known), "unknownCharges": missing,
                         "knownTokens": phase_tokens, "unknownTokenCounts": missing_usage,
                         "reservationCents": record["reservationCents"], "input": record["input"],
                         "inheritedUsd": record["inheritedUsd"], "turns": len(expected)}
        total += known
        tokens += phase_tokens
        unknown += len(missing)
        missing_tokens += len(missing_usage)
    return {"outcome": attempt["outcome"], "phases": phases, "knownUsd": float(total),
            "settledUsd": None if unknown else float(total), "unknownCharges": unknown,
            "knownTokens": tokens, "unknownTokenCounts": missing_tokens, "allowance": attempt["allowance"]}


def compare(plan, pairs, audits):
    """Retain all spend, pairing only complete, unassisted first outcomes under equal limits."""
    seen = set()
    first_total = {arm: Decimal(0) for arm in ARMS}
    full = dict(first_total)
    excluded = dict(first_total)
    tokens = dict.fromkeys(ARMS, 0)
    unknown = 0
    valid = 0
    results = {}
    for case in pairs:
        identity = case["identity"]
        if identity in results:
            raise ValueError("duplicate pair")
        reasons = []
        first = {}
        retries = {}
        for arm in ARMS:
            attempt = case.get(arm)
            if not attempt:
                reasons.append(f"{arm} absent")
                continue
            row = measure(attempt, seen)
            first[arm] = row
            full[arm] += money(row["knownUsd"])
            unknown += row["unknownCharges"]
            if row["unknownCharges"] or row["unknownTokenCounts"]:
                reasons.append(f"{arm} incomplete usage")
            if attempt["exposure"] != "unexposed":
                reasons.append(f"{arm} {attempt['exposure']}")
            if attempt["outcome"] not in ("reported", "blocked", "budget-stopped", "held-by-policy", "failed"):
                reasons.append(f"{arm} unfinished")
            if (attempt["allowance"]["cents"] != plan["armBudgetCents"]
                    or instant(attempt["allowance"]["at"]) > instant(attempt["startedAt"])):
                reasons.append(f"{arm} changed allowance")
            retries[arm] = []
            previous = attempt
            for retry in attempt["later"]:
                allowance = retry["allowance"]
                if (allowance["previous"] != previous["allowance"]["id"] or not allowance["reason"]
                        or not allowance["visible"] or not instant(previous["endedAt"]) < instant(allowance["at"])
                        <= instant(retry["startedAt"]) <= instant(retry["endedAt"])):
                    raise ValueError("a later attempt needs the first outcome and dated allowance lineage")
                previous = retry
                measured = measure(retry, seen)
                retries[arm].append(measured)
                full[arm] += money(measured["knownUsd"])
                unknown += measured["unknownCharges"]
        if len(first) == 2 and case["adaptive"]["inputsAndLimits"] != case["fixed"]["inputsAndLimits"]:
            reasons.append("different inputs or limits")
        result = {"first": first, "later": retries, "excludedFor": reasons, "deltaUsd": None}
        results[identity] = result
        if reasons:
            for arm, row in first.items():
                excluded[arm] += money(row["knownUsd"])
            continue
        valid += 1
        for arm, row in first.items():
            first_total[arm] += money(row["settledUsd"])
            tokens[arm] += row["knownTokens"]
        result["deltaUsd"] = float(money(first["adaptive"]["settledUsd"]) - money(first["fixed"]["settledUsd"]))
        result["deltaTokens"] = first["adaptive"]["knownTokens"] - first["fixed"]["knownTokens"]
    overhead = [measure(a, seen) for a in audits]
    saving = None
    if first_total["fixed"]:
        saving = float(100 * (first_total["fixed"] - first_total["adaptive"]) / first_total["fixed"])
    return {"pairs": results, "registered": len(results), "measured": valid, "missingOrInvalid": len(results) - valid,
            "comparableSettledUsd": {k: float(v) for k, v in first_total.items()}, "comparableTokens": tokens,
            "savingPercent": saving, "knownExcludedFirstUsd": {k: float(v) for k, v in excluded.items()},
            "knownCohortUsdIncludingRetries": {k: float(v) for k, v in full.items()}, "unknownCharges": unknown,
            "audit": {"cases": overhead, "knownUsd": float(sum(money(x["knownUsd"]) for x in overhead)),
                      "unknownCharges": sum(x["unknownCharges"] for x in overhead)}}


def synthetic(plan):
    """Two equal $12 first attempts. The session totals and later assistance deliberately differ."""
    def attempt(run, inherited):
        turns = []
        for key, total, tokens in (("work", 6, 600), ("compact", 9, 300), ("summary", 12, 300)):
            event = {"client": "claude", "total_cost_usd": inherited + total}
            row = session_costs.reckon(event, turns, seen={"stateUsd": inherited})
            turns.append({**row, "key": key, "tokens": tokens, "run": run})
        return {"exposure": "unexposed", "inputsAndLimits": "same", "outcome": "reported", "later": [],
                "startedAt": "2026-12-01T00:05:00Z",
                "allowance": {"id": run + "-initial", "cents": plan["armBudgetCents"], "at": "2026-12-01T00:00:00Z"},
                "endedAt": "2026-12-01T01:00:00Z", "phases": {"domain": {
                    "run": run, "input": "reused", "inheritedUsd": inherited,
                    "reservationCents": plan["reservationsCents"]["domain"],
                    "expectedTurns": ["work", "compact", "summary"], "finalTurn": "summary", "turns": turns}}}

    pair = {"identity": "synthetic", "adaptive": attempt("a", 0), "fixed": attempt("f", 100)}
    missing = deepcopy(pair)
    missing["adaptive"]["phases"]["domain"]["turns"].pop()
    stopped = deepcopy(pair)
    stopped["adaptive"]["outcome"] = "budget-stopped"
    retry = attempt("a-assisted", 12)
    retry["exposure"] = "assisted"
    retry["allowance"] = {"id": "raised", "previous": "a-initial", "at": "2026-12-01T01:15:00Z",
                          "cents": plan["armBudgetCents"] * 2, "reason": "repair after the first stop",
                          "visible": ["budget-stopped", "fixed review"]}
    retry["startedAt"] = "2026-12-01T01:20:00Z"
    retry["endedAt"] = "2026-12-01T02:00:00Z"
    stopped["adaptive"]["later"].append(retry)
    controls = {"inherited": compare(plan, [pair], []), "missingFinal": compare(plan, [missing], []),
                "raisedAfterStop": compare(plan, [stopped], []), "empty": compare(plan, [], [])}
    if (controls["inherited"]["comparableSettledUsd"] != {"adaptive": 12, "fixed": 12}
            or controls["inherited"]["savingPercent"] != 0
            or controls["missingFinal"]["savingPercent"] is not None
            or controls["missingFinal"]["knownExcludedFirstUsd"] != {"adaptive": 9, "fixed": 12}
            or controls["missingFinal"]["unknownCharges"] != 1
            or controls["raisedAfterStop"]["savingPercent"] != 0
            or controls["raisedAfterStop"]["knownCohortUsdIncludingRetries"] != {"adaptive": 24, "fixed": 12}
            or controls["empty"]["savingPercent"] is not None):
        raise ValueError("synthetic accounting control failed")
    return {"synthetic": True, "original": pair, "controls": controls}


if __name__ == "__main__":
    print(json.dumps(synthetic(protocol()), indent=2, sort_keys=True))
