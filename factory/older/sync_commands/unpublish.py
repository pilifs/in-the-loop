"""The `sync.py unpublish` command."""
from __future__ import annotations

from sync_interfaces import Services

import sys
import re


def run(services: Services, args: list[str]) -> int:
    reason = None
    if len(args) == 4 and args[2] == "--reason" and args[3].strip():
        args, reason = args[:2], args[3].strip()
    if len(args) != 2 or not re.fullmatch(r"[0-9a-f]{64}", args[1]):
        print("usage: sync.py unpublish SESSION_ID SHA256 [--reason TEXT]", file=sys.stderr)
        return 2
    sid, sha = args
    try:
        services.traces.real_cdn("unpublish")  # a withdrawal is of the real CDN: there is nothing of it to rehearse
    except RuntimeError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    if not services.state.person_at_terminal():
        print("refused: a person must take down a public log, from their own terminal. Ask them to run this command.",
              file=sys.stderr)
        return 1
    if reason:
        try:
            occurrence = services.traces.withdrawal_occurrence(sid, sha)
        except (OSError, RuntimeError, ValueError, EOFError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    url = services.traces.log_url(sid, sha)
    from factory.landing.writer_workspace import configured
    if authority := configured(services.repo.REPO):
        from factory.landing import writer_publication
        import promotion
        try:
            writer_publication.mark_withdrawal(sid, sha, occurrence if reason else None)
            with writer_publication.destination_lock(sid, sha):
                names = set([sha, promotion.resealed(services).get((sid, sha), sha)])
                writer_publication.retract(services, sid, sha, names)
            fields = {"session": sid, "sha256": sha, "representations": sorted(names), "readback": "absent"}
            disposition = "withdrawn" if reason else "unpublished"
            details = {"reason": reason, "occurrence": occurrence} if reason else {"url": url}
            fact = services.traces.record_publication(sid, sha, disposition, **details)
            services.traces.seal_publications([fact])
            with authority.ledger() as ledger, ledger.transaction():
                ledger.fact(authority.baseline()["repository"], "TraceWithdrawn", writer_publication.destination(sid, sha),
                            writer_publication.key([disposition, sid, sha, details]), fields)
            print(f"{disposition} {url}")
            return 0
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"withdrawal pending: {exc}", file=sys.stderr)
            return 1
    try:
        services.traces.delete_log(sid, sha)
    except (OSError, RuntimeError, ValueError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    try:
        services.traces.purge_url(url)
    except (OSError, RuntimeError) as e:
        print(f"ERROR deleted from R2 but not purged: {e}", file=sys.stderr)
        return 1
    services.traces.UploadRecord().mark(sid, sha, None)
    m = services.traces.load_manifest(sid)
    entry = m.setdefault("logs", {}).setdefault(sha, {})
    entry.pop("url", None)
    # would give every reader of the manifest its URL back, and no upload would send it again
    if reason:
        entry["withdrawn"] = services.state.without_home(reason)
        entry["withheldOccurrence"] = occurrence
        fact = services.traces.record_publication(sid, sha, "withdrawn", reason=reason, occurrence=occurrence)
    else:
        fact = services.traces.record_publication(sid, sha, "unpublished", url=url)
    services.traces.seal_publications([fact])
    services.traces.save_manifest(sid, m)
    print(f"unpublished {url}" + (f" and withdrew it: {reason}" if reason else ""))
    if any(sha in services.traces.commit_logs(c) for c in m.get("commits", [])) and not reason:
        print("note: a commit still points at this log; withdraw it with --reason, or `check` will fail")
    return 0
