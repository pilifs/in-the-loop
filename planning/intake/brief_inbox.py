"""Local submissions. Only an explicit intake decision can create a queue entry."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time

from factory.base import brief_paths
from factory.briefs import durable_brief
from factory.briefs import queue_state
from factory.briefs.queue_settings import Problem, name_for

INBOX = Path("planning/inbox")
QUIET_SECONDS = 5
REMIND_SECONDS = 900
# What drafts can share that lets only one of them in, the strictest first, and what the person can do.
SHARED = (("text", "Only one draft with this text can be admitted, under any name. Compare their notes and attachments, then choose"),
          ("file name", "Preview one as manual/NAME.md or auto/NAME.md. Before the others follow, rename them with their notes and attachments"),
          ("queue name", "The first one admitted takes this queue name. Preview the others with another --name"))


def private(root):
    return (root / queue_state.QUEUE).parent / "intake"


def regular(path):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise Problem(f"{path.name} must be a regular file, without links")
        return info
    except OSError as exc:
        raise Problem(f"{path.name}: {exc.strerror}") from None


def read(path):
    before = regular(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not os.path.samestat(before, os.fstat(f.fileno())):
            raise Problem(f"{path.name} changed during inspection")
        from checkpoint import MAX_BLOB
        if before.st_size > MAX_BLOB:
            raise Problem(f"{path.name} exceeds the checkpoint size limit")
        raw = f.read(before.st_size + 1)
    after = regular(path)
    if (not os.path.samestat(before, after) or before.st_ctime_ns != after.st_ctime_ns
            or len(raw) != before.st_size):
        raise Problem(f"{path.name} changed during inspection")
    return raw


def safe_dir(root, path):
    base = Path(root).resolve()
    target = Path(path)
    if not target.is_absolute():
        target = base / target
    elif target.is_relative_to(root):
        target = base / target.relative_to(root)
    if ".." in target.parts:
        raise Problem(f"intake folders must be inside the checkout without links: {target.name}")
    try:
        resolved = target.resolve()
    except (OSError, RuntimeError):
        raise Problem(f"intake folders must be inside the checkout without links: {target.name}") from None
    if resolved != target or not resolved.is_relative_to(base):
        raise Problem(f"intake folders must be inside the checkout without links: {target.name}")


def paths(root):
    for mode in ("manual", "auto"):
        folder = root / INBOX / mode
        safe_dir(root, folder)
        for path in sorted(folder.glob("*.md")):
            if not path.name.startswith(".") and not path.name.endswith(".intake.md"):
                yield mode, path


def locate(root, target):
    options = [(mode, p) for mode, p in paths(root)
               if target in (str(p), str(p.relative_to(root)), p.name, p.stem, f"{mode}/{p.name}")]
    if len(options) != 1:
        raise Problem(f"need one submission matching {target!r} in {INBOX}/manual or auto (found {len(options)})")
    mode, path = options[0]
    regular(path)
    return mode, path


def inputs(source):
    raw = read(source)
    note = source.with_suffix(".intake.md")
    guidance = read(note) if note.is_symlink() or note.exists() else None
    if not raw.strip():
        raise Problem(f"empty submission {source.name}")
    return raw, guidance


def inventory(root, data):
    """What a listing or a notice says of each submission."""
    return [row for row, _ in submissions(root, data)]


def submissions(root, data, only=None):
    """Scan only submissions. A broken neighbor must not interrupt dispatch. Beside each row stands the digest of its
    text, None where that can't be read. It stays out of the row, which is shown and tells one notice from another.
    ONLY is one draft as `locate` gives it. The files of the others aren't opened then."""
    known = {e["intake"]["sourceSha256"]: e for e in queue_state.everywhere(data)
             if e.get("intake", {}).get("sourceSha256")}
    for mode, path in [only] if only else paths(root):
        row, sha = {"file": str(path.relative_to(root)), "mode": mode}, None
        try:
            raw, note = inputs(path)
            sha = hashlib.sha256(raw).hexdigest()
            if sha in known:
                entry = known[sha]
                if entry["intake"].get("pending"):
                    row.update(status="admission pending", name=entry["name"])
                elif entry["intake"].get("file") == path.name:
                    continue
                else:
                    row.update(status="duplicate", name=entry["name"])
            else:
                revised = any((e.get("intake") or {}).get("file") == path.name for e in known.values())
                row["status"] = "needs user review" if mode == "manual" or revised else "needs watcher assessment"
            # No payload or private instructions in a watcher notification.
            folder = path.with_suffix(".artifacts")
            safe_dir(root, folder)
            info = []
            if folder.exists():
                if not folder.is_dir():
                    raise Problem("artifact folder is not a directory")
                for child in sorted(folder.rglob("*")):
                    if child.is_symlink():
                        raise Problem("artifact links are unsupported")
                    if not child.is_dir():
                        st = regular(child)
                        info.append((str(child.relative_to(folder)), st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino))
            files = [path] + ([path.with_suffix(".intake.md")] if note is not None else [])
            latest = max(
                [max(st.st_mtime_ns, st.st_ctime_ns) for p in files for st in (regular(p),)]
                + [max(r[2], r[3]) for r in info]
            )
            row.update(hasNote=note is not None, attachments=len(info),
                       fingerprint=queue_state.digest([sha, hashlib.sha256(note or b"").hexdigest(), info]))
            if row["status"] in ("needs user review", "needs watcher assessment") and time.time_ns() - latest < QUIET_SECONDS * 10**9:
                row["status"] = "settling"
        except (OSError, ValueError, Problem) as exc:
            row.update(status="needs attention", problem=str(exc))
        yield row, sha


def left_behind(root):
    """The inbox that nobody watches, if files still lie in it. It says how many and opens none. Their names are private."""
    for folder in brief_paths.INBOXES:
        at, count = root / folder, 0
        if Path(folder) == INBOX or not at.is_dir():
            continue

        def fail(exc):
            raise exc

        try:
            for where, folders, files in os.walk(at, onerror=fail):
                here = Path(where)
                kept = here.parent == at and here.name in ("manual", "auto") and ".gitkeep" in files    # Git's own two
                count += len(files) - kept + sum((here / name).is_symlink() for name in folders)
        except OSError as exc:
            return {"folder": folder, "problem": f"can't be read: {exc.strerror}"}
        if count:
            return {"folder": folder, "files": count, "next": f"Nobody watches this folder. Compare it with {INBOX} and carry the files over"}
    return None


def conflicts(found):
    """The drafts among FOUND (submissions) that can't all be admitted as they are, in groups, the strictest first.
    A draft that belongs to a queue entry already is left out: its row says so."""
    groups = {}
    for row, sha in found:
        if sha is None or "name" in row:
            continue
        path = Path(row["file"])
        keys = (sha, path.name, name_for(path, set()))
        for level, key in enumerate(keys):
            groups.setdefault((level, key), []).append((row["file"], keys))
    out = []
    for (level, key), drafts in sorted(groups.items(), key=lambda group: group[0][0]):
        # Drafts that all share something stricter are in that group already, and this remedy would not help them.
        if len(drafts) > 1 and all(len({keys[stricter] for _, keys in drafts}) > 1 for stricter in range(level)):
            shared, remedy = SHARED[level]
            out.append({"shared": shared, **({"name": key} if shared == "queue name" else {}),
                        "files": [file for file, _ in drafts], "next": remedy})
    return out


def earlier_notices(path):
    """The saved list of earlier notices, and the rows of it that can be relied on. The list only prevents repeats,
    so whatever is damaged counts as never said. A list that can't be read is an error of its own."""
    def sound(row):
        try:
            return isinstance(row["key"], str) and not isinstance(row["at"], bool) and math.isfinite(row["at"])
        except (KeyError, TypeError, OverflowError):
            return False

    try:
        saved = json.loads(path.read_bytes())
    except FileNotFoundError:
        return {}, {}
    except (ValueError, RecursionError):
        return None, {}
    return saved, {file: row for file, row in saved.items() if sound(row)} if isinstance(saved, dict) else {}


def notice(root, data=None):
    """Wake an existing watcher on a new or changed submission, including an idle queue."""
    try:
        left = left_behind(root)
        if not left and not (root / INBOX).is_dir():
            return None
        rows = [r for r in inventory(root, data if data is not None else queue_state.read(root))
                if r["status"] != "settling"]
    except (OSError, Problem, KeyError, ValueError, TypeError) as exc:
        return {"kind": "intake", "problem": str(exc)}
    seen, now, failed = private(root) / "seen.json", time.time(), None
    current = {r["file"]: queue_state.digest(r) for r in rows}
    if left:
        current[left["folder"]] = queue_state.digest(left)
    try:
        saved, previous = earlier_notices(seen)
    except OSError as exc:
        saved, previous, failed = None, {}, exc
    # Retry an unhandled automatic request after a lost wake. Manual drafts notify once.
    # A time far ahead, from a clock that was wrong, must not silence the retry.
    changed = [r for r in rows if previous.get(r["file"], {}).get("key") != current[r["file"]]
               or (r["status"] == "needs watcher assessment" and abs(now - previous[r["file"]]["at"]) >= REMIND_SECONDS)]
    if left and previous.get(left["folder"], {}).get("key") == current[left["folder"]]:
        left = None    # said before, and as many files as then
    named = {r["file"] for r in changed} | ({left["folder"]} if left else set())
    new = {file: {"key": key, "at": now} if file in named else previous[file] for file, key in current.items()}
    if not failed and new != saved:
        try:
            durable_brief.write_atomic(seen, json.dumps(new))
        except OSError as exc:
            failed = exc
    said = {"kind": "intake", **({"problem": str(failed)} if failed else {}), **({"leftBehind": left} if left else {})}
    if changed:
        said.update(submissions=changed, note="Review auto submissions with /intake-brief. Manual drafts await the user."
                    + (" The list of earlier notices can't be read or saved, so these repeat until that is fixed." if failed else
                       " The list of earlier notices was damaged and is rebuilt, so some of these can be repeats." if saved != previous
                       else ""))
    return said if changed or left or failed else None
