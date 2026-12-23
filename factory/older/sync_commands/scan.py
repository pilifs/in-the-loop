"""The `sync.py scan` command."""
from __future__ import annotations

from sync_interfaces import Services

import re
from collections import Counter


def run(services: Services, args: list[str]) -> int:
    src, full = services.traces.claude_project_dir(), services.state.full_audit(args)
    args = [a for a in args if a != "--full"]
    named = args not in ([], ["--all"])
    paths = [services.traces.transcript_of(a) for a in args] if named else services.traces.session_transcripts()
    redact, errors = services.state.Redactor(), 0
    scans, checks, transcripts = services.state.preview_caches(redact, full)
    for p in paths:
        for key, path in services.traces.transcripts_of(p):
            if not named and services.state.older_than_stamp(path):
                continue
            name = services.traces.sid_of(p) if path == p else f"{services.traces.sid_of(p)} agent {path.stem}"
            raw, data = services.traces.redacted_now(path, services.traces.sid_of(p), key, redact, transcripts)
            found = scans.hits(services.traces.sid_of(p), services.repo.sha256(data), data)
            kinds = Counter(k.decode() for k in re.findall(rb"\[REDACTED:([a-z.\-]+)(?:#[0-9a-f]+)?\]", data))
            print(f"{name}: {len(raw):,} B raw, {len(data):,} B redacted; "
                  + (", ".join(f"{k} {n}" for k, n in kinds.most_common()) if kinds else "no redaction markers"))
            for kind in redact.cached_leaks(found):
                print(f"  ERROR still unredacted after redaction: {kind}")
                errors += 1
            for warning in redact.cached_review(found):
                print(f"  warn  {warning}")
            waiting, back = redact.marked_ids(found)
            if waiting:
                print(f"  note  {len(waiting)} value(s) of review kinds are redacted and not reviewed ({services.state.kinds_of(waiting)})")
            if back:
                print(f"  note  {len(back)} value(s) approved since stand redacted: put back when the log is sealed again")
    services.state.save_previewed(scans, checks)
    if redact.skipped:
        print(f"left out as reviewed false positives: {services.state.skipped(redact)}")
    return 1 if errors else 0
