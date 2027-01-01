"""Private pre-publication receipts for independent readback when ITL drops an observation."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

import immutable


ROUTES = {"job-attempts/direct": ("JobSubmissionAttempted", "job"),
          "job-attempts/batch": ("BatchSubmissionAttempted", "batch")}


def stream_id(root):
    path = Path(root).resolve(strict=True)
    meta = (path / ".git").lstat()
    if not (stat.S_ISREG(meta.st_mode) or stat.S_ISDIR(meta.st_mode)):
        raise ValueError("invalid worktree identity")
    return hashlib.sha256(os.fsencode(path) + meta.st_dev.to_bytes(8, "little")
                          + meta.st_ino.to_bytes(8, "little")).hexdigest()


def private(folder):
    default = Path.home() / ".local/state"
    states = (default / "itl", Path(os.environ.get("XDG_STATE_HOME") or default) / "itl")
    mode = folder.lstat()
    if (folder != folder.resolve(strict=True) or not stat.S_ISDIR(mode.st_mode)
            or mode.st_mode & 0o077 or mode.st_uid != os.geteuid()
            or any(folder.is_relative_to(p.resolve()) for p in states)
            or any((p / ".git").exists() or (p / ".jj").exists() for p in (folder, *folder.parents))):
        raise ValueError("choose an existing private roster directory outside repositories and journals")


def checked(row):
    kind, field = ROUTES[row["source"]]
    data = row["data"]
    if (row["version"] != 1 or row["kind"] != kind or row["key"] != data["attempt"]
            or not all(isinstance(data[k], str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,256}", data[k])
                       for k in ("attempt", field))):
        raise ValueError("invalid submission attempt")
    if field == "job":
        if data["operation"] not in ("submit", "resubmit") or not re.fullmatch("[0-9a-f]{64}", data["requestedSpec"]):
            raise ValueError("invalid requested specification")
        keys = "job operation requestedSpec"
    else:
        if type(data["rows"]) is not int or data["rows"] < 1 or not re.fullmatch("[0-9a-f]{64}", data["manifest"]):
            raise ValueError("invalid requested batch")
        keys = "batch manifest rows"
    return dict(route=row["source"].split("/")[1], attempt=data["attempt"],
                **{k: data[k] for k in keys.split()})


def record(root, row):
    """Publish once, outside jobs and ITL state. A receipt says nothing about the return."""
    folder = Path(os.environ["ITL_EVENT_ATTEMPT_ROSTER"])
    doc = dict(schema="itl-submission-attempt/v1", stream=stream_id(root), utc=row["occurred"], **checked(row))
    publish(folder, doc)


def publish(folder, doc):
    private(folder)
    raw = immutable.encoded(doc)
    name = folder / (immutable.digest(raw) + ".json")
    if name.is_symlink():
        raise ValueError("unsafe receipt destination")
    immutable.publish(name, raw)


def documents(folder, stream, schema):
    """Read only private regular files and check their content addresses before use."""
    folder = Path(folder)
    private(folder)
    entries = sorted(folder.iterdir())
    if any(path.match("*.json.conflict-*") for path in entries):
        raise ValueError("conflicting attempt receipts")
    for path in entries:
        if path.suffix != ".json":
            continue
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("unsafe receipt")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(fd)
            if not os.path.samestat(before, info) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
                raise ValueError("unsafe receipt")
            raw = source.read()
        doc = json.loads(raw)
        if (immutable.digest(raw) != path.stem or not isinstance(doc, dict)
                or doc.get("schema") != schema or raw != immutable.encoded(doc)
                or not isinstance(doc.get("stream"), str) or not re.fullmatch("[0-9a-f]{64}", doc["stream"])
                or "utc" not in doc or (doc["utc"] is not None and
                                         (not isinstance(doc["utc"], str) or not doc["utc"].strip()))):
            raise ValueError("damaged attempt receipt")
        if doc["stream"] == stream:
            yield path.stem, doc


def calls(folder, stream):
    """Use a dedicated operator-selected directory. No count inferred from this roster is exhaustive."""
    for ref, doc in documents(folder, stream, "itl-submission-attempt/v1"):
        try:
            route = "job-attempts/" + doc["route"]
            data = checked(dict(version=1, source=route, kind=ROUTES[route][0], key=doc["attempt"], data=doc))
        except (KeyError, TypeError) as exc:
            raise ValueError("damaged attempt receipt") from exc
        if data["route"] == "batch":
            data["requestedRows"] = data.pop("rows")
        yield dict(ref=ref, stream=stream, utc=doc["utc"], expectStart=True, **data)
