"""Read a revision's immutable trace bindings and verified publication facts locally."""

import json
import re
import artifacts

from factory.landing.commit_writer import Authority
import promotion
from factory.landing.writer_checks import Evidence
from factory.landing.writer_publication import destination, fenced
from factory.landing.writer_workspace import configured


def makers(state, change):
    """Return the recorded makers only if the records for this change can be read in full.

    The writer attributes a change to a sole maker. Losing a damaged second entry could make one
    session look unique. An unreadable change ID leaves us unable to exclude the entry either.
    """
    if not change:
        return []
    sessions = set()
    try:
        for line in (state / "commits-made.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get("change"), str) or not row["change"].strip():
                return []
            if row["change"] != change:
                continue
            session = row.get("session")
            if not isinstance(session, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", session):
                return []
            sessions.add(session)
    except (OSError, ValueError):
        return []
    return sorted(sessions)


def check_historical_links(git, repository, history):
    """Cross-check approved links at an older Git pin without borrowing its release state."""
    if repository != history.pin.repo:
        raise ValueError("different session repository")
    bound = history.trace(git.sha)
    if bound["state"] == "unknown":
        raise ValueError("revision outside the pinned range")
    links = [r for r in bound["bindings"] if r["state"] == "available"]
    for link in links:
        sid, digest = link["session"], link["binding"]
        paths = [f"{root}/{sid}/manifest.json" for root in ("traces", "changes/traces", "llm-dlc/traces")]
        found = False
        for raw in git.read_many(paths).values():
            doc = json.loads(raw)
            if doc.get("session_id", sid) != sid:
                raise ValueError("historical session identity mismatch")
            log = doc.get("log") or {}
            entries = doc.get("logs") or {}
            if ((entries.get(digest) or {}).get("withdrawn")
                    or log.get("sha256") == digest and log.get("withdrawn")):
                raise ValueError("historical reference needs reconciliation")
            found |= (digest in entries or log.get("sha256") == digest
                      or any(c.get("log_sha256") == digest for c in doc.get("commits", ())))
        if not found:
            raise ValueError("historical reference missing")
    history.check()
    return len(links)


def lookup(s, revision, *, history=None):
    if history is not None:
        return history.trace(revision)
    import checkpoint

    authority = configured(s.repo.REPO)
    repository = authority or Authority(s.repo.REPO)
    if (s.repo.REPO / ".jj").exists():
        target = checkpoint.resolve(s, revision)
    else:
        rev = "HEAD" if revision == "@-" else revision
        sha = repository.call("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
        _, _, message = repository.call("cat-file", "commit", sha).partition(b"\n\n")
        target = {"commit": sha, "change": None, "description": message.decode(errors="replace")}
    reader = Evidence(repository, s)
    urls, successors = promotion.published_urls(s), promotion.resealed(s)
    current = promotion.publications(s)
    cursor = None
    if authority:
        with authority.ledger() as ledger:
            cursor = ledger.cursor()
    rows = []
    named = list(s.repo.session_trailers(target["description"]))
    historical = re.findall(
        r"(?m)^LLM-Trace-Log: https://[^\s]+/([^/\s]+)/([0-9a-f]{64})\.jsonl\.gz$", target["description"]
    )
    for pair in historical:
        if pair not in named:
            named.append(pair)
    for sid, sha in named:
        row = {"session": sid, "binding": sha or None, "state": "legacy-link-only"}
        if sha:
            manifest = reader.manifest(target["commit"], sid)
            item = (manifest.get("logs") or {}).get(sha) or {}
            rep = successors.get((sid, sha), sha)
            fact = current.get((sid, "sha256:" + sha), {})
            row.update(representation=rep, location=s.traces.log_url(sid, rep), state="pending")
            if (
                item.get("withdrawn")
                or fact.get("disposition") == "withdrawn"
                or fenced(s, sid, sha)
                or fenced(s, sid, rep)
            ):
                row.update(
                    state="withdrawn", reason=fact.get("reason") or item.get("withdrawn") or "publication fenced"
                )
                marker = artifacts.home() / "publication-fences" / (destination(sid, sha) + ".withdrawn")
                if marker.is_file():
                    fence = json.loads(marker.read_bytes())
                    if fence.get("readback") != "absent":
                        row.update(state="withdrawal-pending", reason="awaiting deletion and cache purge readback")
                    elif fence.get("disposition") == "unpublished":
                        row.update(state="withheld", reason="unpublished by its owner")
            elif url := urls.get((sid, rep)):
                row.update(state="available", publicUrl=url)
            elif item.get("cutId"):
                row["custody"] = item["cutId"]
            elif (sid, sha) in historical or item.get("url"):
                row["historicalLocator"] = item.get("url") or row["location"]
            if authority and row["state"] not in ("withdrawn", "withdrawal-pending"):
                with authority.ledger() as ledger:
                    decision = ledger.db.execute(
                        "SELECT payload FROM views WHERE aggregate=?", (destination(sid, sha),)
                    ).fetchone()
                    transfer = ledger.db.execute(
                        """SELECT d.state,d.detail FROM deliveries d JOIN events e ON e.id=d.event
                        WHERE e.kind='PublicTransferRequested' AND json_extract(e.payload,'$.aggregate')=?
                        ORDER BY e.seq DESC LIMIT 1""",
                        (destination(sid, sha),),
                    ).fetchone()
                if transfer and not decision:
                    row.pop("publicUrl", None)
                    row["state"] = "failed" if transfer["state"] in ("retry", "blocked") else "pending"
                    if transfer["detail"]:
                        row["reason"] = json.loads(transfer["detail"]).get("reason")
        rows.append(row)
    states = {r["state"] for r in rows}
    overall = (
        next(iter(states))
        if len(states) == 1
        else "partially-available"
        if "available" in states
        else "pending"
        if states
        else "unbound"
    )
    return {
        "schema": "itl-trace-view/v1",
        "revision": target["commit"],
        "change": target["change"],
        "madeBy": makers(s.state.STATE, target["change"]),
        "asOf": cursor or target["commit"],
        "state": overall,
        "bindings": rows,
    }


def run(s, args, machine):
    if len(args) > 1:
        return 2
    try:
        doc = lookup(s, args[0] if args else "@-")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"trace: {exc}")
        return 1
    if machine:
        print(json.dumps(doc, sort_keys=True))
    else:
        print(f"{doc['revision']}  {doc['state']}  (as of {doc['asOf']})")
        print(f"  made by {', '.join(doc['madeBy'])}" if doc["madeBy"] else "  maker unknown")
        for row in doc["bindings"]:
            print(
                f"  {row['session']}  {row['binding'] or 'legacy'}  {row['state']}  {row.get('publicUrl') or row.get('reason') or ''}"
            )
    return 0
