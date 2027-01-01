"""A file that a job wrote, read back from the diff that its result keeps of what it changed."""
from __future__ import annotations

import hashlib
import json
import re


def _apply_unified_diff(base: bytes, diff_lines: list[bytes], start: int) -> bytes | None:
    """Apply the unified-diff hunks starting at `diff_lines[start:]` onto `base`, returning the patched
    bytes or None if any hunk does not match `base` cleanly."""
    had_newline = base.endswith(b"\n")
    src = base[:-1].split(b"\n") if had_newline else (base.split(b"\n") if base else [])
    out: list[bytes] = []
    pos = 0
    trailing_newline = True
    i = start
    saw_hunk = False
    while i < len(diff_lines):
        line = diff_lines[i]
        if line.startswith((b"diff --git ", b"--- ", b"+++ ")):
            break
        m = re.match(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if not m:
            i += 1
            continue
        saw_hunk = True
        old_start = int(m.group(1))
        idx = max(old_start - 1, 0)
        if idx < pos or idx > len(src):
            return None
        out.extend(src[pos:idx])
        pos = idx
        i += 1
        while i < len(diff_lines):
            row = diff_lines[i]
            if row.startswith((b"@@ ", b"diff --git ", b"--- ", b"+++ ")):
                break
            if row == b"\\ No newline at end of file":
                if i > 0 and diff_lines[i - 1].startswith((b"+", b" ")):
                    trailing_newline = False
                i += 1
                continue
            if row.startswith(b" "):
                if pos >= len(src) or src[pos] != row[1:]:
                    return None
                out.append(src[pos])
                pos += 1
            elif row.startswith(b"-"):
                if pos >= len(src) or src[pos] != row[1:]:
                    return None
                pos += 1
            elif row.startswith(b"+"):
                out.append(row[1:])
                trailing_newline = True
            else:
                break
            i += 1
    if not saw_hunk:
        return None
    out.extend(src[pos:])
    if not out:
        return b""
    if pos < len(src):
        trailing_newline = had_newline
    return b"\n".join(out) + (b"\n" if trailing_newline else b"")


def from_diff(diff: bytes | None, path: str, result_json: bytes | None, *, base: bytes | None = None) -> bytes | None:
    """A file a job added (or modified, when `base` holds its pre-job content), read back from the diff its
    result keeps of what it changed, and only when it is the bytes the result recorded for it: the digest
    decides, so a diff that was cut, or a file the diff cannot give back whole, gives nothing. This is where
    a passed job's output is when its path is one the repository ignores (a setup's `out/` folder), or when a
    superseded pin's file was overwritten before its own commit landed."""
    if not diff or not result_json:
        return None
    if diff[:2] == b"\x1f\x8b":
        import gzip
        try:
            diff = gzip.decompress(diff)
        except (OSError, EOFError):
            return None
    try:
        recorded = next((o.get("sha256") for o in json.loads(result_json).get("outputs") or [] if o.get("path") == path), None)
    except ValueError:
        recorded = None
    if not recorded:
        return None
    lines = diff.split(b"\n")
    target = b"+++ b/" + path.encode()
    old_target = b"--- a/" + path.encode()
    for at, line in enumerate(lines):
        if line != target or not at:
            continue
        if lines[at - 1] == b"--- /dev/null":
            body = []
            trailing = True
            for row in lines[at + 1:]:
                if row.startswith(b"+"):
                    body.append(row[1:])
                    trailing = True
                elif row == b"\\ No newline at end of file":
                    trailing = False
                elif not row.startswith(b"@@"):
                    break
            data = b"\n".join(body) + (b"\n" if trailing and body else b"")
            if recorded == hashlib.sha256(data).hexdigest():
                return data
        elif base is not None and lines[at - 1] == old_target:
            data = _apply_unified_diff(base, lines, at + 1)
            if data is not None and recorded == hashlib.sha256(data).hexdigest():
                return data
    return None
