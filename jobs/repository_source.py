"""Evidence for a source that has not reached origin/develop.

Cleanup has no transfer path. It can use a daily writer backup that already
has a verified remote receipt. Local journal copies alone do not qualify.
"""
from __future__ import annotations

import hashlib
import itertools
import os
from pathlib import Path
import re
import sys
import tarfile

from factory.base.problem import Problem
from factory.base.refs import LINE, PREFIX
import storage

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[(HERE.parent / "__init__.py").is_file()]    # this file is in jobs/ or in the package build/jobs/


def require_clear(root):
    """Respect the daily backup's local-only boundary, including an inherited writer barrier."""
    tools = str(CHECKOUT / "llm-dlc/tools")
    if tools not in sys.path:
        sys.path.append(tools)
    try:
        import held_results
        from factory.landing.writer_workspace import configured

        writer = configured(root)
        if not writer or not writer.ref(LINE):
            raise storage.Held("protected cleanup requires the local commit writer")
        mode = writer.mode()
        if (mode.get("mode") != "active" or mode.get("excluded") or mode.get("replacements")
                or writer.call("for-each-ref", "--count=1", PREFIX + "retained/")
                or any(row["state"] != held_results.CLEARED for row in held_results.holds(root))):
            raise storage.Held("protected cleanup refused while the writer or its history is private or paused")
    except (ImportError, OSError, Problem, KeyError, TypeError) as error:
        raise storage.Held("cannot establish that protected cleanup is permitted") from error


def identity(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_ctime_ns, stat.st_mtime_ns


def verified_backup(archive, cache=None):
    """Match the local daily backup to its verified receipt before reading its exact writer tip."""
    backups = archive.rows(kind="itl-backup", access="restricted", status="complete", state="remote_verified")
    if not backups:
        return None
    row = backups[-1]
    logical = Path(row["logical"])
    if logical.parent != Path("itl-backups") or logical.name == "..":
        return None
    place = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / logical
    try:
        if place.is_symlink() or not place.is_file():
            return None
        with place.open("rb") as file:
            # Re-read the receipt on every check. Reuse a hash only in the same
            # pass and for the same open file, down to its last metadata change.
            before = identity(os.fstat(file.fileno()))
            key = (logical, row.get("id"), row["raw"]["sha256"], before)
            if cache is not None and key in cache:
                return cache[key]
            digest = hashlib.file_digest(file, "sha256").hexdigest()
            if digest != row["raw"]["sha256"]:
                return None
            file.seek(0)
            with tarfile.open(fileobj=file) as tar:
                bundle = next((tar.extractfile(part) for part in tar if part.name == "writer/refs.bundle" and part.isfile()), ())
                for header in itertools.takewhile(lambda line: line != b"\n", bundle):
                    tip, _, ref = header.decode().strip().partition(" ")
                    if ref == LINE and re.fullmatch("[0-9a-f]{40}", tip):
                        if before != identity(place.stat()):
                            return None
                        verified = {"kind": "itl-backup", "line": tip, "sha256": digest, "occurrence": row.get("id")}
                        if cache is not None:
                            cache[key] = verified
                        return verified
    except (OSError, tarfile.TarError, UnicodeError, EOFError):
        pass
    return None
