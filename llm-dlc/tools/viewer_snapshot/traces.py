"""Historical trace metadata and UTC commit inventory. No log payloads."""

from collections import Counter, defaultdict
import json
import re

from viewer_export import readers, wire, ledger_reader
from .files import load

ROOTS = ("llm-dlc/traces", "changes/traces", "traces")
FILE = re.compile(r"(?:llm-dlc/traces|changes/traces|traces)/([\w-]+)/(manifest|metrics)\.json")
FIELDS = dict(apiCalls="api_calls", toolCalls="tool_calls", input="input_tokens", output="output_tokens",
              cacheRead="cache_read_tokens", cacheWrite="cache_write_tokens")


def metadata(git, manifests_only=False):
    paths = [p for p in git.list_paths(*ROOTS) if FILE.fullmatch(p)
             and (not manifests_only or p.endswith("/manifest.json"))]
    for i in range(0, len(paths), 64):
        for path, raw in git.read_many(paths[i:i+64]).items():
            sid, name = FILE.fullmatch(path).groups()
            yield path, raw, sid, name


def publications(git, state, originals):
    """Freeze only per-binding public resolutions, including replacement and withdrawal decisions."""
    from factory.older import sync

    # Never carry a successful tag resolution across separate handoff checks.
    readers._release_facts.cache_clear()
    facts, reps = readers._load_publication_facts(state, git.repo_root)
    db = ledger_reader.read_authority_snapshot(git.repo_root).ledger_path
    if not db:
        raise ValueError("writer unavailable for publication checks")
    records, destinations = [], set()
    for _, raw, sid, _ in metadata(git, True):
        m = json.loads(raw)
        if m.get("session_id", sid) != sid:
            raise ValueError("manifest identity mismatch")
        latest = (m.get("log") or {}).get("sha256")
        logs = m.get("logs") or {}
        digests = sorted(set(logs) | ({latest} if latest else set()))
        records.append((sid, logs, digests))
        for d in digests:
            destinations.update(readers.trace_destination(sid, h) for h in (d, reps.get((sid, d), d)))
    views = ledger_reader.read_ledger_views(db, aggregates=destinations)
    transfers = ledger_reader.read_public_transfer_states(db, aggregates=destinations)
    result = {}
    for sid, logs, digests in records:
        for digest in digests:
            rep = reps.get((sid, digest), digest)
            status, url = readers._resolve_session_archive_state(
                session_id=sid, manifest={"log": {"sha256": digest}, "logs": logs},
                pub_facts=facts, resealed=reps, originals_home=originals,
                ledger_views=views, ledger_transfers=transfers)
            # A verified writer readback can name a replacement before the tag reaches this host.
            view = views.get(readers.trace_destination(sid, digest), {}).get("payload", {})
            if view.get("kind") == "TracePublished" and view.get("readback") == "verified":
                rep = view.get("sha256") or rep
            if url and url != sync.log_url(sid, rep):
                raise ValueError(f"unverified public destination for session {sid}")
            result[sid + "/" + digest] = [status, url, rep]
    return result


def commits(git, audit, bindings):
    from factory.older import sync

    # Include historical link-only and non-final trailers in the audit. The public count
    # uses exactly the exporter's Git trailer rule.
    history = git._git_bytes("log", git.sha,
                             "--format=%H%x00%cI%x00%(trailers:key=LLM-Trace,valueonly,separator=%x2C)%x00%B%x00")
    fields = history.split(b"\0")
    days = defaultdict(list)
    cuts, seen = set(), set()
    undigested = link_only = 0
    for i in range(0, len(fields)-1, 4):
        oid, stamp, trailer, msg = fields[i:i+4]
        oid = oid.strip().decode("ascii")
        if oid in seen:
            continue
        seen.add(oid)
        date = wire.format_protocol_ts(stamp.decode())[:10]
        pairs = sync.session_trailers(msg.decode(errors="replace"))
        cuts.update(s + "/" + d for s, d in pairs if d)
        undigested += any(not d for s, d in pairs)
        link_only += b"LLM-Trace-Log:" in msg and not any(d for _, d in pairs)
        days[date].append((oid, bool(trailer.strip())))
    for date, entries in days.items():
        data = dict(date=date, commits=len(entries), traced=sum(v for _, v in entries))
        refs = [audit.input("commit-day", oid, wire.canonical_bytes([oid, date, traced]),
                            period=date[:7], format="commit metadata", key=date) for oid, traced in entries]
        audit.row("commit-day", date, data, refs)
    audit.complete("commit-day")
    audit.detail("history", dict(commits=len(seen), reachableBindings=len(cuts), linkOnly=link_only,
                                 undigested=undigested, trailerOnly=sorted(cuts - bindings)))


class TraceTree:
    """Present old trace roots to A's current reader. Host URLs are resolved separately."""
    def __init__(self, root, blobs):
        self.repo_root = root
        self.blobs = blobs

    def read_many(self, paths):
        return {p: self.blobs[p] for p in paths if p in self.blobs}


def collect_history(git, repository, history):
    """Build only the private session audit in memory. Never load a host publications file."""
    from .snapshot_inventory import Audit

    audit = Audit()
    bundle = readers.read_sessions_bundle(git, repository=repository, history=history)
    pin = history.pin
    ref = audit.input("session", "approved session boundary",
                      wire.canonical_bytes(dict(pin.boundary(), census=pin.census, edition=pin.edition)),
                      origin="offline", format="session history v1")
    for kind, rows in (("session", bundle["sessions"]), ("usage-day", bundle["usageDays"]),
                       ("trace-archive", [bundle["archive"]])):
        for key, data in rows:
            audit.row(kind, key, data, [ref])
        if bundle["coverage"] == "complete":
            audit.complete(kind)
        else:
            audit.partial(kind, "awaiting a complete approved session boundary")
    audit.detail("traces", history.read()["coverage"])
    history.check()
    return audit


def collect(git, audit, capture, sessions):
    pub = load(capture / "publications.json") if (capture / "publications.json").exists() else {}
    sources = defaultdict(list)
    bindings, latest, schemas, blobs = set(), {}, Counter(), {}
    totals = Counter()
    locators = 0
    dates = {}
    missing = {}
    for path, raw, sid, name in metadata(git):
        doc = json.loads(raw)
        schema = doc.get("schema", "legacy")
        schemas[schema] += 1
        dest = f"llm-dlc/traces/{sid}/{name}.json"
        if dest in blobs:
            if json.loads(blobs[dest]) != doc:
                raise wire.CollisionError(f"divergent trace copies for {sid}/{name}")
            audit.input("session", path, raw, "duplicate", format=schema, key=sid)
            continue
        if doc.get("session_id", sid) != sid:
            raise ValueError(f"trace identity mismatch at {path}")
        if schema not in ("legacy", f"llm-trace-{name}/v1") and not (
                name == "metrics" and schema == "llm-trace-metrics/v2"):
            audit.input("session", path, raw, "unsupported", format=schema, key=sid)
            audit.partial("session", "unsupported trace metadata")
            audit.partial("usage-day", "unsupported trace metadata")
            continue
        dates[sid] = str(doc.get("started") or dates.get(sid) or "undated")[:7]
        sources[sid].append(audit.input("session", path, raw, format=schema, period=dates[sid], key=sid))
        if name == "manifest":
            logs = doc.get("logs") or {}
            bindings.update(sid + "/" + d for d in logs)
            locators += sum(bool(v.get("url")) for v in logs.values() if isinstance(v, dict))
            latest[sid] = (doc.get("log") or {}).get("sha256")
        # Daily totals use the same validated inputs as the emitted buckets.
        blobs[dest] = raw

    commits(git, audit, bindings)
    if not sources:
        return
    bundle = readers.read_sessions_bundle(TraceTree(git.repo_root, blobs), only_session_ids=set(sources),
                                          queue_sessions=sessions)
    usage_refs = defaultdict(set)
    archive_refs = [ref for refs in sources.values() for ref in refs]
    for sid, pending in bundle["pending"].items():
        name = "manifest" if sid not in latest else "metrics"
        path = f"llm-dlc/traces/{sid}/{name}.json"
        missing[sid] = name if path not in blobs else pending["reason"]
        audit.input("session", path, blobs.get(path), "missing" if path not in blobs else "withheld",
                    reason=pending["reason"], key=sid)
        for kind in ("session", "usage-day"):
            audit.partial(kind, f"{sid}: {pending['reason']}")
    queue_ref = None
    if sessions:
        queue_ref = audit.input("session", "queue attribution", wire.canonical_bytes(sessions),
                                origin="watcher", format="queue sessions")
    for sid, data in bundle["sessions"]:
        refs = sources[sid]
        metrics = json.loads(blobs[f"llm-dlc/traces/{sid}/metrics.json"])
        for day in metrics["by_day"]:
            totals.update({k: int(day.get(v) or 0) for k, v in FIELDS.items()})
        key = sid + "/" + str(latest.get(sid))
        if key in pub:
            data["archiveState"], data["publicUrl"], _ = pub[key]
            refs.append(audit.input("session", key, wire.canonical_bytes(pub[key]),
                                    origin="host", format="archive resolution", key=sid))
        elif data["archiveState"] == "pending":
            data["archiveState"] = "unknown"
        if queue_ref and sid in sessions:
            refs.append(queue_ref)
        audit.row("session", sid, data, refs)
        for contribution in bundle["contributions"][sid]:
            usage_refs[contribution["bucket_key"]].update(refs[:2])
    for kind in ("session", "usage-day", "trace-archive"):
        audit.complete(kind)
    if not (capture / "publications.json").exists():
        audit.partial("session", "offline, no publication or queue evidence")
    archive_key, archive = bundle["archive"]
    if archive["publicBase"] != "https://terminalvalue.net/raw-traces/":
        raise ValueError("unexpected trace archive base")
    audit.row("trace-archive", archive_key, archive, archive_refs)
    rounded = Counter()
    for key, data in bundle["usageDays"]:
        rounded.update({k: data.get(k, data["tokens"].get(k, 0)) for k in FIELDS})
        audit.row("usage-day", key, data, usage_refs[key])
    rollup = git.read_many(["llm-dlc/traces/metrics.json"])
    for path, raw in rollup.items():
        audit.input("usage-day", path, raw, "superseded", reason="aggregate cross-check only")
    overall = json.loads(next(iter(rollup.values()), b"{}")).get("totals", {})
    audit.detail("traces", dict(schemas=schemas, missing=missing, bindings=len(bindings), manifestLocators=locators,
                                states=Counter(v[0] for v in pub.values()),
                                reseals=sum(k.split("/")[1] != v[2] for k, v in pub.items()),
                                exact=sum(d["exact"] for k,d in bundle["usageDays"]),
                                estimated=sum(not d["exact"] for k,d in bundle["usageDays"]),
                                dayTotals=totals, roundedTotals=rounded,
                                roundingDelta={k: rounded[k]-totals[k] for k in FIELDS},
                                rollupDelta={k: totals[k]-overall[v] for k,v in FIELDS.items() if v in overall}))
