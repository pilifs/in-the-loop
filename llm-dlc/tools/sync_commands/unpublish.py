"""The `sync.py unpublish` command."""
from __future__ import annotations

from sync_interfaces import Services

import os
import subprocess
import transfer_budget as transfers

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
    if reason:
        try:
            occurrence = services.traces.withdrawal_occurrence(sid, sha)
        except (OSError, RuntimeError, ValueError, EOFError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    url = services.traces.log_url(sid, sha)
    if services.traces.R2Client.configured():
        try:
            services.traces.R2Client.from_file().delete(services.traces.CDN_BUCKET, f"raw-traces/{sid}/{sha}.jsonl.gz")
        except (OSError, RuntimeError, ValueError) as e:
            print(f"ERROR {e}", file=sys.stderr)
            return 1
    else:
        with transfers.budget().admit("wrangler", "DELETE", write=True):
            r = subprocess.run([services.traces.NODE, str(services.traces.WRANGLER), "r2", "object", "delete",
                                f"{services.traces.CDN_BUCKET}/raw-traces/{sid}/{sha}.jsonl.gz", "--remote"],
                               cwd=services.traces.CDN_DIR, capture_output=True, text=True, timeout=300,
                               env={**os.environ, "WRANGLER_SEND_METRICS": "false"})
        if r.returncode != 0:
            print(f"ERROR wrangler r2 object delete failed:\n{r.stdout}{r.stderr}", file=sys.stderr)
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
