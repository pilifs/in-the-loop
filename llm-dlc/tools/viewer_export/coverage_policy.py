"""Shared evidence checks for initial and incremental records. Private diagnostics stay local."""
import json
from pathlib import Path
import re

from . import wire

COPY = "llm-dlc/site/copy.json"
POLICY = json.loads((Path(__file__).resolve().parents[2] / "site/policy.json").read_bytes())


def metrics_gap(sid, manifest, metrics):
    if not manifest or manifest.get("session_id") != sid:
        return "unbound manifest"
    if not isinstance(metrics, dict) or metrics.get("session_id") != sid:
        return "missing or unbound metrics"
    source = metrics.get("source")
    log = (manifest.get("log") or {}).get("sha256")
    if not isinstance(source, dict) or not log or source.get("log_sha256") != log:
        return "metrics for another log"
    policy = manifest.get("redaction_policy")
    if type(policy) is not int or source.get("redaction_policy") != policy:
        return "metrics for another policy"
    if not isinstance(metrics.get("totals"), dict) or not isinstance(metrics.get("by_day"), list):
        return "missing usage tables"
    return None


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for v in value.values() if isinstance(value, dict) else value:
            yield from strings(v)


def fields(obj, names):
    return isinstance(obj, dict) and all(isinstance(obj.get(k), str) and obj[k].strip() for k in names)


def established(change):
    if not change:
        return False
    claims = {c["id"]: c for review in change["reviews"] for c in review["claims"]}
    return any((c["sides"].get("fix") or {}).get("conclusion") == "established"
               and (c["sides"].get("fix") or {}).get("kind") != "qualified counterexample"
               for c in claims.values())


def editorial(doc, lookup):
    """Return public candidates and exact reasons to withhold the entire copy projection."""
    slots = doc.get("copy") if isinstance(doc, dict) else None
    if not isinstance(slots, list) or not slots:
        return [], ["missing or empty copy inventory"]
    allowed = POLICY["required"] | POLICY["optional"]
    rows, errors = {}, []
    for entry in slots:
        if not fields(entry, ["page", "slot", "format", "text"]):
            return [], ["malformed or empty copy slot"]
        key = wire.derive_record_key("site-copy", entry)
        if key in rows:
            raise wire.CollisionError(f"duplicate site-copy key {key}")
        data = {"origin": COPY, **entry}
        wire.validator().validate_element("site-copy", data, forbid_dev_only=True)
        rows[key] = data
        if (data.get("draft") or allowed.get(key) != data["format"]
                or data["origin"] not in POLICY["origins"]):
            errors.append(f"{key}: draft, unknown slot, origin or format")
        if key.startswith("issues.RC-") and not lookup("issue", key.split(".")[1]):
            errors.append(f"{key}: missing issue")
        value = data["text"]
        if data["format"] == "json":
            try:
                value = json.loads(value)
            except ValueError:
                errors.append(f"{key}: invalid JSON")
                continue
            if key == "prompts.list" and (not isinstance(value, list) or not value
                    or not all(fields(p, POLICY["promptFields"]) for p in value)):
                errors.append(f"{key}: invalid prompts")
            if key == "home.featured" and (
                    not fields(value, POLICY["featuredFields"])
                    or not fields(value, [k for k in ("lead", "diagramCaption") if k in value])
                    or value.get("diagramKind", "none") not in ("two-releases", "none")
                    or not isinstance(value.get("steps", []), list)
                    or not all(fields(s, POLICY["stepFields"]) for s in value.get("steps", []))
                    or not established(lookup("change", value["changeId"]))):
                errors.append(f"{key}: invalid feature or missing established claim")
        if any(re.search(r"\[[^\]\n]{2,}\](?!\()", s) for s in strings(value)):
            errors.append(f"{key}: placeholder")
    errors.extend(f"{k}: missing required copy" for k in sorted(POLICY["required"].keys() - rows.keys()))
    return sorted(rows.items()), errors


def observe(previous, inspected, gaps, at, evidence):
    """Track recurrences by scope and key. Missing observations outside the scan do not resolve."""
    records = dict(previous)
    for scope, keys in inspected.items():
        for name, item in previous.items():
            if item["scope"] == scope and (keys is None or item["key"] in keys) and name not in gaps:
                if item["status"] != "resolved":
                    records[name] = dict(item, status="resolved", last=at, resolution=evidence)
    for name, gap in gaps.items():
        prior = previous.get(name)
        status = "new" if not prior else "regressed" if prior["status"] == "resolved" else "still open"
        records[name] = dict(gap, status=status, first=prior["first"] if prior else at, last=at,
                             resolution=None, evidence=evidence)
    return records


def authorize(seed, decision, env, destinations, repo):
    """Only an isolated dev rehearsal may advance with enumerated omissions."""
    from . import ledger_reader as ledger
    gaps = {k: v for k, v in seed.coverage.items() if v != "complete"}
    if (env != "dev" or set(destinations) != {"dev"} or not seed.resume or not gaps
            or not gaps.keys() <= {"brief", "session", "usage-day"} or not isinstance(decision, dict)
            or decision.get("seedId") != seed.seed_id or decision.get("policy") != "viewer-dev/1"
            or not fields(decision, ["owner", "expires"]) or decision.get("limitations") != gaps
            or decision.get("behavior") != {k: "hide" for k in gaps}
            or wire.parse_iso_datetime(wire.validate_protocol_ts(decision["expires"])) <= wire.parse_iso_datetime(wire.utc_now_ms())):
        raise wire.SeedError("unauthorized omissions or expired dev authorization")
    auth = ledger.read_authority_snapshot(repo)
    anchor = seed.resume
    _, event = ledger.read_ledger_batch(auth.ledger_path, after_seq=anchor["eventSeq"], limit=1)
    if (auth.mode != "active" or auth.reconciliation_lag
            or ledger.verify_history_continuity(repo, auth, stored_baseline=anchor,
                stored_seq=anchor["eventSeq"], stored_event_id=anchor["eventId"], anchor_event=event)
            or (ledger.confirmed_checkpoint(auth) or {}).get("after") != seed.source["sha"]
            or not ledger.is_ancestor(repo, seed.source["sha"], auth.line_sha)):
        raise wire.SeedError("dev authorization requires a confirmed checkpoint and verified cursor")
