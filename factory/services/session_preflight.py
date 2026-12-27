"""Inactive, private comparison of an explicitly selected, immutable export. No discovery."""
from contextlib import contextmanager
from dataclasses import fields
import json
import os
from pathlib import Path
import sqlite3
import stat
from hashlib import sha256

from factory.base.refs import key
from factory.landing.session_inventory import DIGEST, natural, label
from factory.services import session_events, session_history, session_pages, session_parts, session_scale
from factory.services import session_preflight_checks as checks, session_store_parity
from factory.services.session_history import Incomplete, encode, digest, require

FORM = "session-preflight/1"
ROLES = session_store_parity.ROLES
FILES = ("journal", "inventory", "supplement", "portable", *ROLES)
LIMIT = 4 << 20
ROW = 64 << 10
MAX_ROWS = session_pages.MAX_ROWS
MAX_BYTES = session_pages.COPY
INVALID = (OSError, sqlite3.Error, *session_history.INVALID)


def _positive(value):
    return natural(value) and value > 0


def _canonical(raw):
    data = json.loads(raw)
    require(encode(data) == raw)
    return data


def _boundary(b):
    require(b.keys() == {"base", "revision", "commits", "writer", "position", "prefix", "policy", "stores",
                         "cutoff", "sources", "workspaces", "pending"})
    commits = b["commits"]
    require(type(commits) is list and 0 < len(commits) <= 8192, "unsupported")
    require(commits[-1] == b["revision"] and len(set(commits)) == len(commits) and b["base"] not in commits
            and all(session_history.GIT.fullmatch(r) for r in [b["base"], b["writer"], *commits]))
    require(_positive(b["cutoff"]) and b["stores"].keys() == set(ROLES))
    require(all(type(pair) is list and len(pair) == 2 and label(pair[0]) and _positive(pair[1])
                for pair in b["stores"].values()) and len({p[0] for p in b["stores"].values()}) == len(ROLES))
    require(_positive(b["workspaces"]) and b["workspaces"] <= 10000)
    expected = set(checks.SOURCES) | {f"workspace-{i}" for i in range(b["workspaces"])}
    require(b["sources"].keys() == expected and all(natural(n) for n in b["sources"].values()))
    p = b["position"]
    require(p.keys() == {f.name for cls in (session_scale._Origin, session_scale._End) for f in fields(cls)})
    require(_positive(p["form"]) and _positive(p["reader"]) and
            (p["form"], p["reader"], p["recorder"]) ==
            (session_scale.FORM, session_scale.READER, session_scale.RECORDER), "unsupported")
    require(session_events._opaque(p["repo"]) and session_events._opaque(p["journal"])
            and all(_positive(p[k]) for k in ("seq", "entries", "batches")) and p["seq"] <= MAX_ROWS
            and all(DIGEST.fullmatch(p[k]) for k in ("generation", "policy", "head", "digest"))
            and p["policy"] == b["policy"] and DIGEST.fullmatch(b["prefix"]) and DIGEST.fullmatch(b["pending"]))
    require(p["declarations"] == key({f.name: digest(f.read_bytes())
                                      for f in (session_events.KINDS, session_parts.KINDS)}), "unsupported")


class _Changed(Exception):
    pass


class Export:
    def __init__(self, root, pin, current, resume):
        require(type(pin) is bytes and 0 < len(pin) <= LIMIT, "unsupported")
        self.current, self.seal, self.revoked = current, digest(pin), False
        self.check()
        require(resume is None or resume == self.seal, "changed")
        data = _canonical(pin)
        require(data.keys() == {"form", "boundary", "files"} and data["form"] == FORM, "unsupported")
        self.boundary, self.files = data["boundary"], data["files"]
        require(self.files.keys() == set(FILES))
        _boundary(self.boundary)
        self.position = self.boundary["position"]
        self.id = key(self.boundary)
        self.root = Path(root)
        self.tmp = Path(os.environ["TMPDIR"])
        for folder in (self.tmp, self.root):
            require(folder.is_absolute() and folder.resolve(strict=True) == folder and folder.is_dir())
            info = folder.stat()
            require(info.st_uid == os.getuid() and not info.st_mode & 0o077)
        require(not self.tmp.is_relative_to("/tmp") and not self.tmp.is_relative_to(self.root))
        self.work = session_pages.Work()
        self.reads = self.bytes = 0

    def check(self):
        try:
            current = self.current()
        except Exception:
            current = None
        if self.revoked or type(current) is not str or current != self.seal:
            self.revoked = True
            raise _Changed

    @contextmanager
    def open(self, name, limit=MAX_BYTES, size=None):
        self.check()
        path = self.root / name
        stamp = session_store_parity._stamp(path.lstat())
        require(stamp[2] <= limit, "unsupported")
        require(size is None or stamp[2] == size, "totals")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
            require(session_store_parity._stamp(os.fstat(src.fileno())) == stamp)
            yield src
            require(src.tell() == stamp[2] and session_store_parity._stamp(path.lstat()) == stamp, "changed")
            self.bytes += stamp[2]
            self.reads += 1
        self.check()

    def body(self, access, sha):
        require(access in ("ordinary", "restricted", "release") and DIGEST.fullmatch(sha))
        return self.open(access + "-" + sha, session_pages.OBJECT)

    def records(self, name, width=ROW):
        pin = self.files[name]
        require(pin is not None, "withheld")
        require(pin.keys() == {"bytes", "rows", "sha256"} and _positive(pin["bytes"]) and
                _positive(pin["rows"]) and DIGEST.fullmatch(pin["sha256"]))
        require(pin["rows"] <= MAX_ROWS, "unsupported")
        with self.open(name, size=pin["bytes"]) as src:
            header = encode([FORM, name, self.id]) + b"\n"
            require(src.readline(len(header) + 1) == header, "changed")
            h = sha256(header)
            for n in range(pin["rows"]):
                if n % session_scale.PAGE == 0:
                    self.check()
                raw = src.readline(width + 1)
                require(len(raw) <= width, "unsupported")
                require(raw.endswith(b"\n"), "missing")
                h.update(raw)
                yield _canonical(raw[:-1])
            require(not src.read(1) and h.hexdigest() == pin["sha256"], "totals")


def _stage(fn, *args):
    try:
        return dict(status="checked", **fn(*args))
    except InterruptedError:
        raise
    except FileNotFoundError:
        status = "missing"
    except Incomplete as error:
        status = error.state if error.state in (
            "unsupported", "v1-limit", "v2-events", "missing", "withheld", "changed", "totals",
            "denied", "differs", "incomplete", "unsupported-shape", "zero", "dependency") else "incompatible"
        if error.state.startswith("unsupported "):
            status = "unsupported"
    except sqlite3.OperationalError:
        status = "scratch-unavailable"
    except INVALID:
        status = "incompatible"
    return dict(status=status)


def compare(root, pin, current, *, resume=None, progress=None):
    """CURRENT returns the independently retained digest for this purpose or None.

    Resume always starts cold. An interrupted comparison conveys no stage credit.
    """
    result = dict(form=FORM, eligible=False, switch=False, authority=False, stages={})
    try:
        source = Export(root, pin, current, resume)
        stages = result["stages"]
        with session_scale.index.index() as db:
            checks.schema(db)
            for name, fn in (("journal", checks.journal), ("inventory", checks.inventory),
                             ("supplement", checks.supplement), ("portable", checks.portable),
                             ("joins", checks.joins), *((role, checks.native) for role in ROLES)):
                source.check()
                db.execute("SAVEPOINT stage")
                row = stages[name] = _stage(fn, source, db, stages, name)
                if row["status"] != "checked":
                    db.execute("ROLLBACK TO stage")
                db.execute("RELEASE stage")
                if progress:
                    progress(name)
                source.check()
            scratch = db.execute("PRAGMA page_count").fetchone()[0] * db.execute("PRAGMA page_size").fetchone()[0]
            result.update(reads=source.reads, bytes=source.bytes, indexBytes=scratch + source.work.scratch)
        source.check()
        if all(stages[r]["status"] == "checked" for r in ("legacy", "replacement")):
            if stages["legacy"]["selected"] == stages["replacement"]["selected"]:
                stages["route"] = dict(status="differs")
        result["eligible"] = (all(s["status"] == "checked" for s in stages.values())
                              and not stages["journal"]["pending"] and not stages["portable"]["partial"]
                              and not stages["supplement"]["open"])
        result["status"] = "compared" if result["eligible"] else "stop"
        return result
    except _Changed:
        status = "selection-changed"
    except InterruptedError:
        status = "interrupted"
    except Incomplete as error:
        status = "selection-changed" if error.state == "changed" else "invalid-selection"
    except INVALID:
        status = "unavailable"
    return dict(form=FORM, eligible=False, switch=False, authority=False, status=status, stages={})
