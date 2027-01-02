"""Bounded observer of an actual disposable Q101 directory, with private resume evidence."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import json
import os
import re
import stat

from factory.services import session_archive_store as store, session_events
from factory.services.session_archive_store import digest, encode
from factory.services.session_store_plan import MAX_OBJECTS, Plan, require

FORM = "session-store-parity/v1"
ROLES = ("private", "archive", "sessions", "legacy", "replacement")
INVALID = (OSError, ValueError, TypeError, AttributeError, IndexError, KeyError, RecursionError, OverflowError)


def _stamp(info):
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


class Directory:
    """Read the flat stand-in directly. Listing only known keys would miss orphans."""

    def __init__(self, origin, reader):
        require(type(origin) is store._Origin and reader is origin.reader)
        self.origin, self.reader = origin, reader

    def _root(self):
        origin = self.origin
        origin._check(self.reader, "read")
        require(origin.listed is True and origin.location == self.reader.location)
        root = origin._bucket.root
        require(root.resolve() == root and root.name == origin.location.bucket)
        return root

    def listing(self):
        with self.origin._lock:
            root = self._root()
            objects = {}
            with os.scandir(root) as entries:
                for entry in entries:
                    require(len(objects) < MAX_OBJECTS and entry.name not in objects)
                    stamp = _stamp(entry.stat(follow_symlinks=False))
                    version = self.origin._versions.get(entry.name) if entry.name.startswith("current-") else None
                    objects[entry.name] = (*stamp, version)
            return objects

    def page(self, offset, limit):
        names = sorted(self.listing())
        end = min(offset + limit, len(names))
        return names[offset:end], end == len(names)

    def read(self, name, stamp):
        with self.origin._lock:
            path = self._root() / name
            require(path.name == name and _stamp(path.lstat()) == stamp[:-1])
            limit = store.PART if name.startswith("parts-") else store.METADATA
            require(stamp[2] <= limit)
            with path.open("rb") as source:
                require(_stamp(os.fstat(source.fileno())) == stamp[:-1])
                data = source.read(limit + 1)
                require(len(data) == stamp[2] and _stamp(os.fstat(source.fileno())) == stamp[:-1])
            return data


def _access(plan, current):
    """Only a current verification of the exact frozen request can establish a readable cut."""
    authority = current()
    view = authority.view
    frozen = plan.view
    require(view.repo == frozen.repo and len(view.events) <= session_events.LIMIT)
    require(list(view.events.values())[:len(frozen.events)] == list(frozen.events.values()))
    states = {}
    for version in plan.history.versions:
        name, cut = version.request, version.cut
        s = plan.subjects[name]
        target = s["target"]
        protection = plan.protection[name]
        closures = (protection.old_closed, protection.sessions_closed, authority.legacy_closed(target["digest"]),
                    authority.sessions_closed(target["digest"]))
        state = view.status(cut, "ordinary")
        if any(value is True for value in closures):
            reason = "digest-closed"
        elif state in ("withdrawn", "held"):
            reason = "cut-denied"
        elif (not all(value is False for value in closures) or protection.classification != "ordinary"
              or authority.classes.get(target["descriptor"]) != "ordinary"):
            reason = "unknown-protection"
        elif view.permissions.get((cut, "ordinary")) != s["decision"]:
            reason = "stale-permission"
        elif state == "corrected" or version.receipt in view.corrected:
            reason = "stale-receipt"
        elif state != "verified":
            reason = "pending-verification"
        elif not version.receipt or any(v.verification(target) != version.receipt for v in (view, frozen)):
            reason = "stale-receipt"
        else:
            reason = "allowed"
        states[name] = reason
    return states


def _matches(name, expected, raw, origin):
    if not name.startswith("current-"):
        # Exact encoding, field types and order are part of the inventory and receipt.
        return raw == expected
    try:
        nonce = json.loads(raw)["nonce"]
        return (isinstance(nonce, str) and re.fullmatch("[a-f0-9]{32}", nonce)
                and encode(dict(expected, nonce=nonce)) == raw
                and origin._versions.get(name) == digest(raw))
    except INVALID:
        return False


def logical_result(reason, chain, results):
    """A verified object can prove bytes for several cuts. Approval is always per request."""
    if reason != "allowed":
        return reason
    return "verified" if chain and all(results.get(key) == "verified" for key in chain) else "unverified-chain"


def _required(plan, states):
    """Even an inherited prefix needs its physical receipt. Its permission is not inherited."""
    needed = {name for name in plan.objects if name.startswith("current-")}
    chain = {}
    for v in plan.history.versions:
        chain[v.request] = (*chain.get(v.parent, ()), *plan.links[v.request], *plan.parts[v.request])
        if states[v.request] == "allowed":
            needed.update(chain[v.request])
    return needed, chain


@dataclass(frozen=True)
class Resume:
    """Keep the checkpoint private and retain its pin independently. It contains no object bodies."""
    document: bytes
    pin: str


class Comparison:
    """One protected snapshot. Advance by a bounded number of physical objects per call."""

    def __init__(self, history, pin, directory, current, *, resume=None, resume_pin=None):
        self.outcomes, self._checked, self._done = {}, {}, False
        self._current, self._directory = current, directory
        self._report = dict(role="sessions", status="incomplete", gaps=Counter(), differences=Counter(),
                            boundary=None, generation=None, logical=dict(expected=0, verified=0, denied=0),
                            physical=dict(expected=0, objects=0, parts=0, receipts=0, bytes=0,
                                          partReads=0, verified=0, pointers=0, verifiedPointers=0))
        try:
            self._plan = plan = Plan(history, pin)
            require(history.location == directory.origin.location)
            self._report.update(boundary=history.cutoff, generation=history.location.generation)
            self._report["logical"]["expected"] = len(history.versions)
            self._report["physical"]["expected"] = len(plan.objects)
            self._access = _access(plan, current)
            self._needed, self._chain = _required(plan, self._access)
            self._listing = directory.listing()
            self._names = sorted(self._listing)
            self._snapshot = digest(encode([FORM, pin, self._listing, self._access]))
            if resume is not None or resume_pin is not None:
                require(resume_pin == digest(resume))
                self._resume(resume)
        except INVALID:
            self._stop("unverified-resume" if resume is not None else "missing-or-invalid-input")

    def _stop(self, reason):
        self._done = True
        self.outcomes.clear()
        self._report["status"] = "incomplete"
        self._report["gaps"][reason] += 1

    def _resume(self, saved):
        require(len(saved) <= 1 << 20)
        snapshot, results = json.loads(saved)
        require(snapshot == self._snapshot and type(results) is list)
        # A fresh cursor can precede the final empty page. Completed scans cannot be saved.
        require(not results or len(results) < len(self._names))
        for key, state in zip(self._names, results):
            require(state in ("verified", "different", "unreadable", "excluded", "extra"))
            self._checked[key] = state
        require(self.checkpoint().document == saved)

    def checkpoint(self):
        require(not self._done)
        doc = encode([self._snapshot, list(self._checked.values())])
        return Resume(doc, digest(doc))

    def _inspect(self, key):
        if key not in self._plan.objects:
            return "extra"
        if key not in self._needed:
            return "excluded"
        try:
            raw = self._directory.read(key, self._listing[key])
        except INVALID:
            return "unreadable"
        return ("verified" if _matches(key, self._plan.objects[key], raw, self._directory.origin)
                else "different")

    def advance(self, limit=64):
        """An incomplete listing is never reported as proof of absence."""
        require(type(limit) is int and 1 <= limit <= 256)
        if self._done:
            raise ValueError("comparison already finished")
        try:
            require(self._directory.origin.location == self._plan.history.location)
            if _access(self._plan, self._current) != self._access:
                self._stop("decision-changed")
            else:
                offset = len(self._checked)
                batch, last = self._directory.page(offset, limit)
                require(batch == self._names[offset:offset+limit] and last is (offset + len(batch) == len(self._names)))
                for key in batch:
                    self._checked[key] = self._inspect(key)
                require(self._listing == self._directory.listing())
                if _access(self._plan, self._current) != self._access:
                    self._stop("decision-changed")
                elif last:
                    self._finish()
        except INVALID:
            self._stop("incomplete-listing")
        return self.report()

    def _finish(self):
        p, results, report = self._plan, self._checked, self._report
        physical, logical = report["physical"], report["logical"]
        gaps, differences = report["gaps"], report["differences"]
        for key in p.objects.keys() - results.keys():
            differences["missing-" + key.partition("-")[0]] += 1
        for key, result in results.items():
            physical["objects"] += 1
            physical["bytes"] += self._listing[key][2]
            if result == "extra":
                differences["extra-object"] += 1
                continue
            kind = key.partition("-")[0]
            if kind == "parts":
                physical["parts"] += 1
                physical["partReads"] += int(result != "excluded")
            if kind == "receipts":
                physical["receipts"] += 1
            if kind == "current":
                physical["pointers"] += 1
                physical["verifiedPointers"] += int(result == "verified")
            if result == "verified":
                physical["verified"] += 1
            elif result == "unreadable":
                gaps["unreadable-" + kind] += 1
            elif result == "different":
                differences["wrong-" + kind] += 1

        for request, reason in self._access.items():
            reason = logical_result(reason, self._chain[request], results)
            if reason in ("digest-closed", "cut-denied"):
                logical["denied"] += 1
                differences[reason] += 1
            elif reason == "verified":
                # The source hash covers this exact ordered chain. Every received part and
                # canonical descriptor, including parent offsets, matched it byte for byte.
                logical["verified"] += 1
            else:
                gaps[reason] += 1
            self.outcomes[request] = reason
        report["status"] = "incomplete" if gaps else "differs" if differences else "verified"
        self._done = True

    def report(self):
        """Only closed categories and counts may leave the protected caller."""
        result = deepcopy(self._report)
        result["progress"] = dict(done=self._done, inspected=len(self._checked))
        if not self._done:
            result["status"] = "progress"
        return result


def compare(history, pin, directory, current, *, page_size=64, outcomes=None):
    observer = Comparison(history, pin, directory, current)
    report = observer.report()
    while not report["progress"]["done"]:
        report = observer.advance(page_size)
    if outcomes is not None:
        outcomes.clear()
        outcomes.update(observer.outcomes)
    return report


def _complete_header(row, role, cutoff):
    if not cutoff or not isinstance(row, dict) or row.get("role") != role or row.get("boundary") != cutoff:
        return False
    if type(row["boundary"]) is not int or type(row.get("generation")) is not int or row["generation"] <= 0:
        return False
    if row.get("status") in ("progress", "differs", "incomplete"):
        return True
    counts = row.get("logical", {})
    expected = counts.get("expected")
    return (row.get("status") == "verified" and type(expected) is int and expected > 0
            and type(counts.get("verified")) is int and counts["verified"] == expected
            and not row.get("gaps") and not row.get("differences") and bool(row.get("physical")))


def report(cutoff, destinations):
    """Five independent answers. Missing evidence for one role never changes the others."""
    result = {}
    cutoff = cutoff if type(cutoff) is int and cutoff > 0 else None
    for role in ROLES:
        row = destinations.get(role)
        if not _complete_header(row, role, cutoff):
            row = dict(role=role, boundary=cutoff, status="incomplete", gaps={"missing-or-unpinned": 1})
        result[role] = row
    return dict(schema=FORM, boundary=cutoff, destinations=result)
