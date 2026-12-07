"""The `sync.py scan` command."""
from __future__ import annotations

import re
from collections import Counter


def run(args: list[str], *, Redactor, _kinds_of, _skipped, claude_project_dir, full_audit, older_than_stamp,
        preview_caches, redacted_now, save_previewed, session_transcripts, sha256, sid_of, transcript_of,
        transcripts_of) -> int:
    src, full = claude_project_dir(), full_audit(args)
    args = [a for a in args if a != "--full"]
    named = args not in ([], ["--all"])
    paths = [transcript_of(a) for a in args] if named else session_transcripts()
    redact, errors = Redactor(), 0
    scans, checks, transcripts = preview_caches(redact, full)
    for p in paths:
        for key, path in transcripts_of(p):
            if not named and older_than_stamp(path):
                continue
            name = sid_of(p) if path == p else f"{sid_of(p)} agent {path.stem}"
            raw, data = redacted_now(path, sid_of(p), key, redact, transcripts)
            found = scans.hits(sid_of(p), sha256(data), data)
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
                print(f"  note  {len(waiting)} value(s) of review kinds are redacted and not reviewed ({_kinds_of(waiting)})")
            if back:
                print(f"  note  {len(back)} value(s) approved since stand redacted: put back when the log is sealed again")
    save_previewed(scans, checks)
    if redact.skipped:
        print(f"left out as reviewed false positives: {_skipped(redact)}")
    return 1 if errors else 0
