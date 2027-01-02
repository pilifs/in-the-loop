"""One live disclosure decision per read. Neither holds nor their evidence enter the store."""

from __future__ import annotations

import itertools
import json
import re
import stat
import subprocess
from pathlib import Path

from factory.base.problem import Problem
from factory.base.refs import LINE, OID, key
import held_results
from local_tree import LocalTree, blobs
from records import layout, spec_digest


class Unavailable(Exception):
    """Only a fixed diagnostic may leave the guard."""


def watch(root: Path) -> list[Path]:
    """A new hold is renamed into home. Decisions replace hold.json inside an existing hold."""
    home = held_results.home()
    try:
        try:
            mode = home.lstat().st_mode
        except FileNotFoundError:
            return [home]
        if not stat.S_ISDIR(mode):
            raise Unavailable("policy-unavailable")
        paths = [home]
        for folder in home.iterdir():
            if folder.name.startswith("H"):
                path = folder / "hold.json"
                if not stat.S_ISDIR(folder.lstat().st_mode) or not stat.S_ISREG(path.lstat().st_mode):
                    raise Unavailable("policy-unavailable")
                paths.append(path)
        return paths
    except OSError:
        raise Unavailable("policy-unavailable") from None


def read(root: Path) -> Policy:
    try:
        watch(root)  # Never follow a redirected hold or block reading a special file.
        rows = held_results.holds(root)
        if any(not _path(row["case"]) for row in rows):
            raise Unavailable("policy-unavailable")
        active = [row for row in rows if row["state"] != held_results.CLEARED]
        # Include releases so a cursor preceding an intervening hold cannot silently skip that interval.
        fingerprint = key([(r["id"], r["case"], r["state"], (r["decided"] or {}).get("at"),
                            (r["decided"] or {}).get("mayGo")) for r in rows])
        tree = LocalTree(Path(held_results.repository(root)), LINE) if active else None
        return Policy(fingerprint, active, tree)
    except (Problem, OSError, ValueError, TypeError, KeyError, IndexError, RecursionError, subprocess.SubprocessError):
        raise Unavailable("policy-unavailable") from None


def _paths(job):
    return ([layout.job_rel(job, form) for form in ("flat", "shards")]
            + [layout.result_rel(job, form) + "/result.json" for form in ("flat", "shards")])


def _documents(tree, pairs):
    """Read only the four possible names per job at the exact pins. Bound before fetching any bytes."""
    names = [f"{pin}:{path}".encode() for job, pin in pairs for path in _paths(job)]
    headers = tree._git_bytes("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize) %(objectmode)",
                              input_bytes=b"\n".join(names) + b"\n").splitlines()
    needed, selected = {}, []
    for name, header in zip(names, headers, strict=True):
        if header == name + b" missing":
            selected.append(None)
            continue
        match = re.fullmatch(rb"([0-9a-f]{40}) blob ([0-9]+) 100(?:644|755)", header)
        if not match or int(match[2]) > layout.RECEIPT_BYTES:
            selected.append(b"")  # unreadable, unlike a known absence
            continue
        needed[match[1]] = int(match[2])
        selected.append(match[1])
    data = blobs(tree, needed) if needed else {}
    for pair, ids in zip(pairs, itertools.batched(selected, 4), strict=True):
        specs, receipts = set(ids[:2]) - {None}, set(ids[2:]) - {None}
        if b"" in ids or len(specs) != 1 or len(receipts) > 1:
            continue
        yield pair, (data[specs.pop()], data[receipts.pop()] if receipts else None)


def _distinct(pairs):
    doc = dict(pairs)
    if len(doc) != len(pairs):
        raise ValueError("ambiguous record")
    return doc


def _path(value):
    return (isinstance(value, str) and value.strip() and not set(value.split("/")) & {"", ".", ".."}
            and "\\" not in value and "\0" not in value)


class Policy:
    def __init__(self, fingerprint, active, tree):
        self.fingerprint = fingerprint
        self.restricted = bool(active)
        self.stamp = fingerprint, tree.sha if tree else None
        self._tree = tree
        self._active = active
        self._cases = {row["case"] for row in active}
        self._visible = {}
        self._specs = {}

    def _permitted(self, job, raw, receipt):
        from upstream_results import hidden

        try:
            spec = json.loads(raw, object_pairs_hook=_distinct)
            case = spec["case"]
            # 'case' is commonly a batch label. Check actual paths too, including holds on
            # a result folder itself, and children of a job's declared output directory.
            if spec["id"] != job or spec["schema"] != "itl-job/v2" or not _path(case):
                return False
            if any(case in held.split("/") for held in self._cases):
                return False
            names = _paths(job)
            paths = [case, *names[:2], *(p.removesuffix("/result.json") for p in names[2:])]
            if not isinstance(spec.get("outputs", []), list):
                return False
            outputs = [{"path": out} if isinstance(out, str) else out for out in spec.get("outputs", [])]
            paths.extend(out["path"] for out in outputs)
            if any(not _path(p) or hidden(p, self._cases) for p in paths):
                return False
            # A step can refer to the held case even when the declared outputs do not.
            if held_results._in_record(self._active, json.dumps(dict(spec, outputs=outputs)).encode()):
                return False
            if receipt is None:
                return True
            row = json.loads(receipt, object_pairs_hook=_distinct)
            return (row["id"] == job and row["job"]["sha256"] == spec_digest(spec)
                    and row["job"]["spec"] == spec and not held_results._in_record(self._active, receipt))
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return False

    def prepare(self, pairs):
        """After releasing the database snapshot, check both observed and current associations."""
        if not self.restricted:
            return
        pending = dict.fromkeys(pair for pair in pairs if pair not in self._visible)
        try:
            # At most 8 pairs × two pins × four names × 256 KiB before de-duplication.
            for page in itertools.batched(pending, 8):
                valid = [(job, pin) for job, pin in page if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}", job)
                         and re.fullmatch(OID, pin)]
                if not valid:
                    continue
                names = dict.fromkeys([*valid, *((job, self._tree.sha) for job, _ in valid)])
                docs = dict(_documents(self._tree, names))
                for job, pin in valid:
                    then, today = docs.get((job, pin)), docs.get((job, self._tree.sha))
                    self._visible[job, pin] = bool(then and today and then[0] == today[0]
                                                   and self._permitted(job, *then)
                                                   and (then == today or self._permitted(job, *today)))
                    if self._visible[job, pin]:
                        self._specs[job, pin] = spec_digest(json.loads(then[0]))
        except (OSError, ValueError, TypeError, subprocess.SubprocessError):
            raise Unavailable("policy-unavailable") from None

    def visible(self, job: str, line: str) -> bool:
        if not self.restricted:
            return True
        self.prepare([(job, line)])
        return self._visible.get((job, line), False)

    def matches(self, job, line, digest):
        """A retained attempt may carry a different specification under the same job ID."""
        return bool(line and digest and self.visible(job, line) and self._specs.get((job, line)) == digest)
