"""The `sync.py unpublish` command."""
from __future__ import annotations

import sys
import re


def run(sync, args: list[str]) -> int:
    """Take one log off the CDN: delete the R2 object, purge the edge caches, forget the URL.
    With --reason, require a verified restore first and record the reason and occurrence in the manifest.
    The local snapshot stays in place."""
    reason = None
    if len(args) == 4 and args[2] == "--reason" and args[3].strip():
        args, reason = args[:2], args[3].strip()
    if len(args) != 2 or not re.fullmatch(r"[0-9a-f]{64}", args[1]):
        print("usage: sync.py unpublish SESSION_ID SHA256 [--reason TEXT]", file=sys.stderr)
        return 2
    sid, sha = args
    try:
        sync.real_cdn("unpublish")  # a withdrawal is of the real CDN: there is nothing of it to rehearse
    except RuntimeError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    if reason:
        try:
            occurrence = sync.withdrawal_occurrence(sid, sha)
        except (OSError, RuntimeError, ValueError, EOFError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    url = sync.log_url(sid, sha)
    if sync.R2Client.configured():
        try:
            sync.R2Client.from_file().delete(sync.CDN_BUCKET, f"raw-traces/{sid}/{sha}.jsonl.gz")
        except (OSError, RuntimeError, ValueError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    else:
        with sync.transfers.budget().admit("wrangler", "DELETE", write=True):
            r = sync.subprocess.run([sync.NODE, str(sync.WRANGLER), "r2", "object", "delete",
                                f"{sync.CDN_BUCKET}/raw-traces/{sid}/{sha}.jsonl.gz", "--remote"],
                               cwd=sync.CDN_DIR, capture_output=True, text=True, timeout=300,
                               env={**sync.os.environ, "WRANGLER_SEND_METRICS": "false"})
        if r.returncode != 0:
            print(f"ERROR wrangler r2 object delete failed:\n{r.stdout}{r.stderr}", file=sys.stderr)
            return 1
    try:
        sync.purge_url(url)
    except (OSError, RuntimeError) as e:
        print(f"ERROR deleted from R2 but not purged: {e}", file=sys.stderr)
        return 1
    sync.UploadRecord().mark(sid, sha, None)
    m = sync.load_manifest(sid)
    entry = m.setdefault("logs", {}).setdefault(sha, {})
    entry.pop("url", None)
    import promotion  # a later fact about the same log, and the latest stands: without one, the fact of its upload
    me = sync  # would give every reader of the manifest its URL back, and no upload would send it again
    if reason:
        entry["withdrawn"] = reason
        entry["withheldOccurrence"] = occurrence
        fact = promotion.record_publication(me, sid, sha, "withdrawn", reason=reason, occurrence=occurrence)
    else:
        fact = promotion.record_publication(me, sid, sha, "unpublished", url=url)
    promotion.seal_publications(me, [fact])
    sync.save_manifest(sid, m)
    print(f"unpublished {url}" + (f" and withdrew it: {reason}" if reason else ""))
    if any(sha in sync.commit_logs(c) for c in m.get("commits", [])) and not reason:
        print("note: a commit still points at this log; withdraw it with --reason, or `check` will fail")
    return 0
