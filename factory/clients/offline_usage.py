"""Usage of each verified offline model step, independent of the selected conversation context."""
from __future__ import annotations

import json
import math
from pathlib import Path


def count(n):
    return n if type(n) is int and 0 <= n < 2**63 else None


def amount(n):
    return n if type(n) in (int, float) and 0 <= n < 1e15 and math.isfinite(n) else None


def total(values):
    values = list(values)
    return sum(values) if values and None not in values else None


def counters(source, client):
    """Translate the clients' disjoint input counters and their different output conventions."""
    oc = client == "opencode"
    raw = source.get("tokens" if oc else "usage")
    raw = raw if isinstance(raw, dict) else {}
    cache = raw.get("cache") if oc else raw
    cache = cache if isinstance(cache, dict) else {}
    fresh, output, thinking = (count(raw.get(k)) for k in ("input", "output", "reasoning"))
    read = count(cache.get("read" if oc else "cacheRead"))
    write = count(cache.get("write" if oc else "cacheWrite"))
    billed = count(raw.get("totalTokens"))
    if not any((fresh, output, thinking, read, write, billed)):
        # A provider that supplied nothing can leave an initialized all-zero structure.
        fresh = output = thinking = read = write = billed = None
    if oc:
        output = total((output, thinking))
    elif output is not None and thinking is not None and thinking > output:
        thinking = None
    hour = count(raw.get("cacheWrite1h")) if not oc else None
    if write == 0:
        hour = 0
    if write is None or hour is None or hour > write:
        hour = None
    short = write - hour if hour is not None else None
    cost = raw.get("cost")
    cost = cost if isinstance(cost, dict) else {}
    reported = amount(source.get("cost") if oc else cost.get("total"))
    origin = "client" if oc else ("provider" if cost.get("totalFromProvider") is True else "catalog")
    return dict(input_tokens=fresh, output_tokens=output, cache_read_input_tokens=read,
                cache_creation_input_tokens=write, output_tokens_details=dict(thinking_tokens=thinking),
                cache_creation=dict(ephemeral_5m_input_tokens=short, ephemeral_1h_input_tokens=hour),
                reported_total_tokens=billed, reported_cost_usd=reported,
                reported_cost_source=origin if reported is not None else None)


def attach(row, client, source, kind, *, target=None):
    """Attach only numeric evidence and fixed labels. Never copy a response, provider ID or error here."""
    usage = counters(source, client)
    row["usageKind"] = kind
    if target:
        row["usageFor"] = target
    # Only the fixture route is admitted. A bare model name from any other
    # provider, or a substituted response model, cannot select a table price.
    if client == "opencode":
        ref = source.get("model") or {}
        local = isinstance(ref, dict) and (ref.get("providerID"), ref.get("id")) == ("fixture", "local")
    else:
        local = (source.get("provider"), source.get("model")) == ("fixture", "local")
    row["usageModel"] = "fixture/local" if local and source.get("responseModel", "local") == "local" else "unknown"
    dest = row["message"] if row["type"] == "assistant" else row
    dest["usage"] = usage
    return row


def prices():
    try:
        return json.loads((Path(__file__).resolve().parents[2] / "llm-dlc/pricing.json").read_bytes())
    except (OSError, ValueError):
        return {"models": {}}


def summarize(rows, pricing, *, running=False, native=None):
    """Count chronology by stable source ID. A later tool settlement fills the open step once."""
    import metrics

    calls = {}
    for row in rows:
        if "usageKind" in row:
            key = row.get("usageFor", row["uuid"])
            if "usageFor" in row or key not in calls:
                calls[key] = metrics.offline_call(row)
    steps = list(calls.values())
    fields = (
        ("input_tokens", "input_tokens"), ("output_tokens", "output_tokens"),
        ("cache_read_input_tokens", "cache_read_tokens"), ("cache_creation_input_tokens", "cache_write_tokens"),
        ("reasoning_output_tokens", "thinking_tokens"))
    usage = {name: total(s[k] for s in steps) for name, k in fields}
    available = {name: total(s[k] for s in steps if s[k] is not None) for name, k in fields}
    missing = sum(all(s[k] is None for _, k in fields) for s in steps)
    incomplete = sum(s["context_tokens"] is None or s["output_tokens"] is None for s in steps)
    known = total(usage[k] for k in usage if k != "reasoning_output_tokens")
    issues = []
    if running:
        issues.append("attempt still running")
    if known is None:
        issues.append("missing usage")
    if any(s["reported_total_tokens"] is not None and total((s["context_tokens"], s["output_tokens"]))
           != s["reported_total_tokens"] for s in steps):
        issues.append("client total differs from token categories")
    if native is not None and any(n is not None and n != usage[k] for k, n in native.items()):
        issues.append("OpenCode session total differs from messages (possible title or generation work)")
    estimates = [metrics.costs(s, pricing)[0] for s in steps]
    estimate = total(estimates)
    reported = total(s["reported_cost_usd"] for s in steps)
    sources = {s["reported_cost_source"] for s in steps}
    source = next(iter(sources)) if len(sources) == 1 else "mixed" if sources else None
    provider = reported if source == "provider" else None
    cost = provider if provider is not None else estimate
    return dict(steps=len(steps), usage=usage, known_usage=available, steps_without_usage=missing,
                incomplete_steps=incomplete, total_tokens=known,
                known_estimated_cost_usd=total(usd for usd in estimates if usd is not None),
                known_reported_cost_usd=total(s["reported_cost_usd"] for s in steps if s["reported_cost_usd"] is not None),
                reported_total_tokens=total(s["reported_total_tokens"] for s in steps), reported_cost_usd=reported,
                reported_cost_source=source, estimated_cost_usd=estimate, unpriced_calls=estimates.count(None),
                cost_usd=None if issues else cost, issues=issues)
