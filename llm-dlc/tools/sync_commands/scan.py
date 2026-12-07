"""The `sync.py scan` command."""
from __future__ import annotations

import re
from collections import Counter


def run(sync, args: list[str]) -> int:
    """Preview a publish without writing anything: redact each transcript in memory, then report
    what the redactor changed, what it would still change (an error: a rule that is not
    idempotent) and what it leaves for a person to judge. Output is masked, because it lands in
    the transcript of the session that runs it. Only what a transcript gained since its last
    `sync` is redacted, and a log `check` scanned is not scanned again; --full does it all."""
    src, full = sync.claude_project_dir(), sync.full_audit(args)
    args = [a for a in args if a != "--full"]
    named = args not in ([], ["--all"])
    paths = [sync.transcript_of(a) for a in args] if named else sync.session_transcripts()
    redact, errors = sync.Redactor(), 0
    scans, checks, transcripts = sync.preview_caches(redact, full)
    for p in paths:
        for key, path in sync.transcripts_of(p):
            if not named and sync.older_than_stamp(path):
                continue
            name = sync.sid_of(p) if path == p else f"{sync.sid_of(p)} agent {path.stem}"
            raw, data = sync.redacted_now(path, sync.sid_of(p), key, redact, transcripts)
            found = scans.hits(sync.sid_of(p), sync.sha256(data), data)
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
                print(f"  note  {len(waiting)} value(s) of review kinds are redacted and not reviewed ({sync._kinds_of(waiting)})")
            if back:
                print(f"  note  {len(back)} value(s) approved since stand redacted: put back when the log is sealed again")
    sync.save_previewed(scans, checks)
    if redact.skipped:
        print(f"left out as reviewed false positives: {sync._skipped(redact)}")
    return 1 if errors else 0
