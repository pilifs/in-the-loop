"""Derive occurrences and release expectations from independent, projected evidence."""
from collections import Counter, defaultdict
from hashlib import sha256
import re

from factory.landing.session_work import CLIENTS

LAYOUTS = ("traces", "changes-traces", "llm-dlc-traces")
BINDINGS = ("trailers", "commits", "jobs")
CAPTURES = (*LAYOUTS, *BINDINGS, "providers", "raw")
EVENTS = ("attempts", "ledger", "facts", "fences", "closures", "tags")
IDENTITY = {"occurrence", "session", "client", "kind", "stream", "generation", "cutId", "sha256", "bytes", "access"}
KINDS = {"main", "coactive", "helper", "uncommitted", "tail", "tool-output", "successor"}
DENIALS = ("withdrawn", "withheld", "unpublished")
DIGEST = re.compile("[0-9a-f]{64}")


def require(ok):
    if not ok:
        raise ValueError("invalid observation")


def label(value):
    return isinstance(value, str) and 0 < len(value) <= 512


def natural(value):
    return type(value) is int and 0 <= value < 2**53


def capture(row):
    require(all(label(row[k]) for k in ("session", "occurrence")))
    require(row["kind"] in KINDS and row["client"] in CLIENTS and row["access"] in ("ordinary", "restricted"))
    require(row["sha256"] is None or DIGEST.fullmatch(row["sha256"]))
    require(row["bytes"] is None or natural(row["bytes"]))
    require(row["generation"] is None or natural(row["generation"]))
    require(row["stream"] is None or label(row["stream"]))
    if row["cutId"] is not None:
        require(DIGEST.fullmatch(row["cutId"]) and row["stream"] and row["generation"] is not None)
    return {k: row[k] for k in IDENTITY}


def recover(row, read):
    """Only an actual read of the pinned bytes counts as recoverable."""
    state = row.get("state", "reference")
    require(state in ("reference", "absent", "excluded", "unreadable"))
    if "file" not in row:
        return state
    require(state == "reference" and row["sha256"] and row["bytes"] is not None)
    digest, length = sha256(), 0
    try:
        with read(row["access"], row["file"]) as src:
            while chunk := src.read(65536):
                digest.update(chunk)
                length += len(chunk)
                if length > row["bytes"]:
                    break
    except (OSError, ValueError):
        return "unreadable"
    return "verified" if (digest.hexdigest(), length) == (row["sha256"], row["bytes"]) else "corrupt"


def disposition(observations):
    """Only current, positive release evidence can admit a name. Preserve opposing evidence."""
    states = {o["disposition"] for o in observations}
    successors = {o["successor"] for o in observations if o["disposition"] == "resealed"}
    positive = "public" in states
    ambiguous = len(successors) > 1
    successor = None if ambiguous else next(iter(successors), None)
    for deny in DENIALS:
        if deny in states:
            return deny, successor, positive or ambiguous
    if ambiguous:
        return "ambiguous", None, True
    if successor:
        return "resealed", successor, positive
    return ("public" if positive else "pending"), None, False


def event(source, row):
    allowed = {
        "attempts": {"attempted", "verified"},
        "fences": {"withdrawn", "unpublished"},
        "ledger": {"public", "withdrawn", "unpublished", "resealed"},
        "facts": {"public", "withdrawn", "unpublished", "resealed", "withheld"},
        "tags": {"public", "withdrawn", "resealed"},
        "closures": {"withdrawn", "withheld"},
    }
    state = row["disposition"]
    require(state in allowed.get(source, {"withdrawn"}))
    require(DIGEST.fullmatch(row["sha256"]))
    fields = {"sha256", "disposition"}
    if source != "closures":
        require(label(row["session"]))
        fields.add("session")
    if state == "resealed":
        require(DIGEST.fullmatch(row["successor"]) and row["successor"] != row["sha256"])
        fields.add("successor")
    require(row.keys() == fields)


def inventory(sources, read, gaps, differences):
    """One occurrence can appear in many sources. Never coalesce by digest."""
    records, states, links = {}, defaultdict(set), []
    events, closures = defaultdict(list), defaultdict(list)
    layouts, other, marks, evidence_counts = set(), set(), set(), Counter()
    cuts, latest = {}, {}
    for source, rows in sources.items():
        seen = set()
        for row in rows:
            if source not in CAPTURES:
                event(source, row)
                evidence_counts[row["disposition"]] += 1
                if source == "closures":
                    closures[row["sha256"]].append(row)
                else:
                    pair = row["session"], row["sha256"]
                    # Publication-fact batches are in observation order, including ties.
                    # A withdrawal survives even a later upload already in flight.
                    if source == "facts":
                        if row["disposition"] != "withdrawn":
                            latest[pair] = row
                            continue
                        latest.pop(pair, None)
                    events[pair].append(row)
                continue

            ident = capture(row)
            fields = IDENTITY | {"file", "state"}
            name = row["occurrence"]
            (layouts if source in LAYOUTS else other).add(name)
            if row["cutId"]:
                desc = tuple(row[k] for k in ("session", "stream", "generation", "sha256", "bytes"))
                if cuts.setdefault(row["cutId"], desc) != desc:
                    gaps["ambiguous-cut"] += 1
            if source in BINDINGS:
                fields.add("binding")
                require(label(row["binding"]))
                links.append((source, row["binding"], name))
            if source in LAYOUTS:
                fields |= {"withdrawn", "resealed", "address"}
                require(row["sha256"] and all(type(row.get(k, False)) is bool for k in ("withdrawn", "address")))
                pair = row["session"], row["sha256"]
                if row.get("withdrawn"):
                    marks.add(pair)
                    evidence_counts["withdrawn"] += 1
                if "resealed" in row:
                    require(DIGEST.fullmatch(row["resealed"]) and row["resealed"] != row["sha256"])
                    evidence_counts["resealed"] += 1
                    events[pair].append({"disposition": "resealed", "successor": row["resealed"]})
                if row.get("address"):
                    evidence_counts["address"] += 1
            require(row.keys() <= fields)
            if source == "raw" or row["kind"] == "tool-output":
                require(row["access"] == "restricted")
            key = name, row.get("binding")
            if key in seen:
                differences["duplicate-observation"] += 1
            seen.add(key)
            if records.setdefault(name, ident) != ident:
                gaps["ambiguous-identity"] += 1
            state = recover(row, read)
            states[name].add(state)
            if state in ("unreadable", "corrupt"):
                gaps[state] += 1

    names = defaultdict(list)
    for name, record in records.items():
        evidence = states[name] - {"reference"}
        if len(evidence) > 1:
            gaps["conflicting-custody"] += 1
        record["state"] = min(evidence, default="reference")
        if record["state"] == "reference":
            gaps["reference-only"] += 1
        if record["sha256"]:
            names[record["session"], record["sha256"]].append(record)
    if not records:
        gaps["empty-inventory"] += 1

    # Closures apply to ordinary copies across sessions. A release decision is per name.
    for digest in closures.keys() - {sha for _, sha in names}:
        gaps["unbound-closure"] += 1
    for pair, fact in latest.items():
        events[pair].append(fact)
    manifest_denials = 0
    for pair in marks:
        if not any(e["disposition"] == "withdrawn" for e in events[pair] + closures[pair[1]]):
            manifest_denials += 1
        events[pair].append({"disposition": "withdrawn"})
    decisions = {}
    for pair in events.keys() | names.keys():
        sid, digest = pair
        evidence = events[pair] + closures[digest]
        state, successor, conflict = disposition(evidence)
        if conflict:
            differences["conflicting-dispositions"] += 1
        # A denial is decisive even when the competing mappings cannot be resolved.
        ambiguous = successor is None and any(e["disposition"] == "resealed" for e in evidence)
        if ambiguous or pair not in names or (successor and (sid, successor) not in names):
            gaps["unresolved-publication"] += 1
        if state == "public" and any(r["access"] != "ordinary" or r["state"] != "verified" for r in names[pair]):
            gaps["public-without-eligible-bytes"] += 1
            state = "withheld"
        decisions[pair] = dict(session=sid, sha256=digest, disposition=state, successor=successor)

    allowed = {"archive": {}, "private": {}, "legacy": {}, "replacement": {}}
    for name, row in records.items():
        if row["state"] != "verified":
            continue
        if row["access"] == "restricted":
            allowed["private"][name] = row
            continue
        state = decisions[row["session"], row["sha256"]]["disposition"]
        if state not in ("withheld", "withdrawn", "ambiguous"):
            allowed["archive"][name] = row
        if state == "public":
            for origin in ("legacy", "replacement"):
                allowed[origin][name] = dict(row, access="public")

    counts = dict(occurrences=len(records), sessions=len({r["session"] for r in records.values()}),
                  bindings=len(links), legacyWithoutCut=sum(r["cutId"] is None for r in records.values()),
                  kinds=Counter(r["kind"] for r in records.values()), clients=Counter(r["client"] for r in records.values()),
                  custody=Counter(r["state"] for r in records.values()),
                  manifestOnlyOccurrences=len(layouts - other), manifestOnlyWithdrawals=manifest_denials,
                  evidence=evidence_counts,
                  dispositions=Counter(d["disposition"] for d in decisions.values()))
    return records, links, decisions, allowed, counts
