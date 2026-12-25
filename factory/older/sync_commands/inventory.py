"""The policy side of the local inventory. Only this explicit refresh traverses scan targets."""
from __future__ import annotations

from collections import Counter, defaultdict
import re
import sys
import zlib

import decisions_store
import git_objects
import held_results
import redaction_rules as rules
import redactor
import review_index as index
from sync_interfaces import Services


class Survey:
    def __init__(self):
        self.omissions = Counter()
        self.missing = set()
        self.deliveries = {}

    def skip(self, reason):
        self.omissions[reason] += 1

    def omitted(self, sid, sha, info):
        if info.get("withdrawn"):
            self.deliveries[index.digest(sid), sha] = ("withheld", None)
            self.skip("withheld")
        else:
            if not info.get("url"):
                self.missing.add((index.digest(sid), sha))
            self.skip("published or named" if info.get("url") else "missing")

    def receipts(self, services):
        # The normal maps combine trace_publication.public_locations with local release receipts.
        import promotion
        urls, again = services.traces.publication_maps()
        for (sid, sha), url in urls.items():
            if url:
                self.deliveries[index.digest(sid), sha] = ("published", sha)
        for (sid, sha), new in again.items():
            if new and urls.get((sid, new)):
                self.deliveries[index.digest(sid), sha] = ("resealed", new)
        for (sid, digest), row in promotion.publications(services).items():
            if row["disposition"] in ("unpublished", "withdrawn"):
                self.deliveries[index.digest(sid), digest.removeprefix("sha256:")] = (row["disposition"], None)


def _identity(services, kind, fid):
    # For a non-review kind the scanner used a plain digest. Never copy that digest to this file.
    return fid if kind in rules.REVIEW_KINDS else services.decisions.reviewed_name(fid)


def _classify(services, redact, entry, names):
    for field, observed in (("leaks", "error"), ("review", "warning")):
        for kind, found in entry[field].items():
            for fid in found:
                policy = "approved" if fid in redact.approved_ids() else (
                    "reviewed" if redact.decided(kind, fid, entry.get("plain")) else "check")
                mid = fid[:rules.MARKER_ID] if kind in rules.REVIEW_KINDS else None
                yield index.Hit(kind, _identity(services, kind, fid), mid, observed, policy)
    for kind, counts in (entry.get("marked") or {}).items():
        for mid in counts:
            matches = names[kind, mid]
            if len(matches) == 1:
                fid, = matches
                policy = "restoration eligible" if fid in redact.approved_ids() else (
                    "reviewed" if redact.decided(kind, fid) else "masked")
            else:
                fid, policy = mid, "unresolved"
            yield index.Hit(kind, fid, mid, "masked", policy)


def refresh(services, full):
    root = services.repo.REPO
    path = index.file(root, services.state.STATE)
    workspace = index.scope(root)
    stamp = index.stamp(root, path)
    started = index.now()
    redact = services.state.Redactor()
    if not services.state.finding_key_kept():
        raise index.Missing("A stable local policy identity is required for refresh.")
    namespace = services.state.finding_key_id()
    survey = Survey()
    scans, checks, transcripts = services.state.preview_caches(redact, full)
    names = defaultdict(set)

    def register(kind, fid):
        if kind in rules.REVIEW_KINDS and re.fullmatch("[0-9a-f]{32}", fid):
            names[kind, fid[:rules.MARKER_ID]].add(fid)

    # Gather every candidate before resolving any prefix. Scanner caches also retain masks.
    # Only the keys of the structured results are passed on to the database.
    rows = []
    with git_objects.offline():
        for sid, log, sha, data, size, label in services.traces.scan_targets(redact, False, transcripts, checks, inventory=survey):
            try:
                entry = scans.hits(log, sha, data, size)
            except (ValueError, EOFError, OSError, zlib.error):
                survey.missing.add((index.digest(sid), sha))
                survey.skip("damaged")
                continue
            for kind, hits in entry["review"].items():
                for fid in hits:
                    register(kind, fid)
            rows.append((sid, sha, label, entry))
        survey.receipts(services)
    if scans.path is not None and checks.path is not None:
        services.state.save_previewed(scans, checks)
    for kind, fid in services.decisions.review_names(redact):
        register(kind, fid)
    for fid, (kind, _) in redact.marked.items():
        register(kind, fid)
    for _, value in redact.approved:
        for kind in rules.REVIEW_KINDS:
            register(kind, redact.id_of(kind, value))
    private = {index.digest(s) for row in held_results.holds(root) for s in row["sessions"]}
    with index.connect(path, create=True) as db:
        newer = db.execute("SELECT at FROM coverage WHERE scope=?", (workspace,)).fetchone()
        if (newer and newer[0] > started) or stamp != index.stamp(root, path):
            raise index.Missing("Inputs changed during refresh. Retry with a fresh view.")
        for item in db.execute("SELECT kind,identity FROM items WHERE namespace=? AND marker IS NOT NULL", (namespace,)):
            register(*item)
        observations = []
        for sid, sha, label, entry in rows:
            token = index.digest(sid)
            name = sid if token not in private and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", sid) else None
            target = index.Target(token, name, label, sha)
            observations.append((target, list(_classify(services, redact, entry, names))))
        count = index.replace(db, workspace, namespace, index.now(), observations, survey.omissions,
                              stamp, full or services.state.full_audit([]), survey.deliveries, private, survey.missing)
    print(f"Current workspace, {len(rows)} eligible targets, {count} review items. {sum(survey.omissions.values())} omitted.")
    print("Only the ordinary review scope was indexed. Run python3 factory redaction list.")
    return 0


def _open(services, row, redact):
    sid, source = row["locator"], row["source"]
    if not sid or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", sid) or index.digest(sid) != row["session"]:
        return None
    if not re.fullmatch("[0-9a-f]{64}", row["digest"]):
        return None
    if source == "log":
        data = services.traces.load_log(sid, row["digest"])
    elif source.startswith(("transcript", "subagent-")):
        parent = services.traces.transcript_of(sid)
        if not parent.is_file() or services.traces.sid_of(parent) != sid:
            return None
        for key, path in services.traces.transcripts_of(parent):
            if source == ("transcript" if key == sid else "subagent-" + index.digest(key)):
                data = services.traces.redacted_now(path, sid, key, redact, services.state.transcript_cache(redact, False))[1]
                break
        else:
            return None
    else:
        readers = dict(summary=services.traces.summary_path, manifest=services.traces.manifest_path, metrics=services.traces.metrics_path, notes=services.traces.notes_path)
        if source in readers:
            path = readers[source](sid)
        else:
            path = next((p for p in services.traces.run_copies(sid) if source == "run-" + index.digest(p.name)), None)
        data = path.read_bytes() if path else None
    return data if data is not None and services.repo.sha256(data) == row["digest"] else None


def _examples(services, redact, item, row):
    # Verify the identifier from the requested bytes. No private value cache, no fallback walk.
    data = _open(services, row, redact)
    if data is None:
        return
    kind, fid = item["kind"], item["identity"]
    for line in data.decode(errors="replace").splitlines():
        if row["observed"] == "masked":
            values = [rules.marker(kind, fid)]
        else:
            leaks, review = redact.hits_of_line(line)
            values = [v for k, v in (leaks if row["observed"] == "error" else review)
                      if k == kind and _identity(services, k, redact.id_of(k, v)) == fid]
        for value in values:
            pos = line.find(value)
            if pos != -1:
                text = decisions_store.masked_excerpt(redact, line, pos, len(value))
                yield text.replace(redactor._mask(value), value) if row["observed"] == "masked" else text


def inspect(services, args):
    if not services.state.person_at_terminal():
        raise index.Missing("Inspect in your own private terminal.")
    session = args[:1] == ["--session"]
    sha, limit = None, 1
    if session:
        if len(args) == 3 and args[1] == "--digest":
            sha = args[2].removeprefix("sha256:")
            if not re.fullmatch("[0-9a-f]{64}", sha):
                return 2
        elif len(args) != 1:
            return 2
        sid = input("Session ID in this private terminal: ").strip()
        if not sid:
            return 2
    else:
        if len(args) >= 2 and args[-2] == "--contexts":
            if not re.fullmatch(r"[1-9]|10", args[-1]):
                raise index.Missing("Use 1 to 10 contexts per item.")
            args, limit = args[:-2], int(args[-1])
        if not args:
            return 2
    holds = held_results.holds(services.repo.REPO)
    with index.connect(index.file(services.repo.REPO, services.state.STATE)) as db:
        if session:
            items = index.for_session(db, sid, sha)
            active = [r["id"] for r in holds if r["state"] == held_results.WAITS or
                      (r["state"] == held_results.KEPT and sid in r["sessions"])]
            print("Applicable holds  " + (", ".join(active) or "none known"))
            print("Indexed items  " + (", ".join(items) or "none on record, coverage may be incomplete"))
            return 0
        selections = [(item, list(index.references(db, item["id"]))) for item in (index.resolve(db, arg) for arg in args)]
    private = {index.digest(s) for hold in holds for s in hold["sessions"]}
    withdrawn = services.traces.withdrawn_logs()
    redact = services.state.Redactor()
    for item, refs in selections:
        print(f"R{item['id']}  {item['kind']}")
        shown, missing = set(), 0
        for row in refs:
            if len(shown) == limit:
                break
            if (item["namespace"] != services.state.finding_key_id() or row["scope"] != index.scope(services.repo.REPO)
                    or row["session"] in private or row["delivery"] in ("withdrawn", "withheld")
                    or (row["locator"], row["digest"]) in withdrawn or (row["locator"], row["served"]) in withdrawn):
                missing += 1
                continue
            try:
                seen = False
                for text in _examples(services, redact, item, row):
                    seen = True
                    if text not in shown:
                        print("  " + text)
                        shown.add(text)
                    if len(shown) == limit:
                        break
                if not seen:
                    missing += 1
            except (OSError, ValueError, RuntimeError):
                missing += 1
        for row in [r for r in refs if r["served"] and r["session"] not in private][:limit]:
            if all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in ("digest", "served")):
                print(f"  Named {row['digest']}   served {row['served']}")
        if missing or not shown:
            print(f"  Context unavailable for {missing} checked references. Refresh in the source workspace.")
    return 0


def run(services: Services, args: list[str]) -> int:
    try:
        if args[0] == "inspect":
            return inspect(services, args[1:])
        if args[0] != "refresh":
            import review_attention
            return review_attention.run(index.file(services.repo.REPO, services.state.STATE), args)
        if args not in (["refresh"], ["refresh", "--full"]):
            return 2
        return refresh(services, "--full" in args)
    except index.Missing as problem:
        print(problem, file=sys.stderr)
    except (EOFError, KeyboardInterrupt):
        print("Cancelled.", file=sys.stderr)
    except Exception:
        print("Review unavailable. Check private storage and the last recorded outcome before retrying.", file=sys.stderr)
    return 1
