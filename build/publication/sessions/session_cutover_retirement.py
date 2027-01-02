"""Measure links, blocks and a passive legacy reader. Report only, never retire real records."""
from collections import Counter
import gzip
from io import BytesIO
import os
import stat
import time

from factory import session_store_fixture as stores
from factory.services import session_archive as archive, session_archive_store as store, session_events
from factory.services import session_other_stores as other
from factory.services import session_store_parity as parity
from factory.services.session_archive_store import digest, encode
from factory.services.session_cutover import need, Stop


def blocks(root):
    """Charge an inode once. Never follow a checkout symlink or assume unseen links are free."""
    groups, seen, references = {}, {}, Counter()
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        role = path.relative_to(root).parts[0]
        row = groups.setdefault(role, Counter())
        if stat.S_ISLNK(info.st_mode):
            row["symlinks"] += 1
            continue
        need(stat.S_ISREG(info.st_mode), "unexpected retirement entry")
        identity = info.st_dev, info.st_ino
        references[identity] += 1
        seen[identity] = info.st_nlink, info.st_blocks * 512
        row["files"] += 1
        row["apparent"] += info.st_size
    return dict(groups=groups, apparent=sum(r["apparent"] for r in groups.values()),
                uniqueAllocated=sum(amount for _, amount in seen.values()),
                uniqueFiles=len(seen), linkedNames=references.total() - len(seen),
                unseenLinks=sum(n - references[k] for k, (n, _) in seen.items()))


def blockers(*, restored, covered, pending, confirmed, off_host, backup_allowed):
    requirements = {"independent restore": restored, "all references": covered,
                    "settled obligations": type(pending) is int and pending == 0, "separate retirement approval": confirmed,
                    "permitted backup": off_host is False or backup_allowed is True}
    return [name for name, satisfied in requirements.items() if satisfied is not True]


class Passive:
    """Whole-object and page writer stand-ins. Reading retained material needs no routine writer."""

    def __init__(self, root):
        self.root = root
        for name in ("pages", "archive", "spool", "retained", "checkout"):
            (self.root / name).mkdir(parents=True)
        self.routine = True
        self.writes = Counter()
        self.receipts = {}

    def observe(self, number, data):
        if self.routine:
            packed = gzip.compress(data, mtime=0)
            page = self.root / "pages" / str(number)
            body = self.root / "archive" / str(number)
            with body.open("xb") as out:
                out.write(packed)
            page.write_text(str(len(data)))
            self.receipts[number] = ("archive", 1, digest(packed), digest(data), len(data))
            self.writes.update(pages=1, gzip=1, bytes=len(packed))

    def read(self, number, receipt):
        need(self.receipts.get(number) == receipt and receipt[:2] == ("archive", 1), "foreign receipt")
        packed = (self.root / "archive" / str(number)).read_bytes()
        need(digest(packed) == receipt[2], "bad retained copy")
        data = gzip.decompress(packed)
        need((digest(data), len(data)) == receipt[3:], "bad original")
        return data


class Compatible:
    """Resolve the requested occurrence and storage generation only. Never try the other format."""

    def __init__(self, old, new, permits):
        self.old, self.new, self.permits = old, new, permits

    def read(self, name):
        pin = self.permits().get(name)
        need(pin is not None, "unverified or denied version")
        form, identity, receipt, sha, size = pin
        if form == "legacy":
            body = self.old.read(identity, receipt)
        elif form == "events":
            item = self.new.verified(identity)
            need(digest(encode(item)) == receipt, "different private proof")
            out = BytesIO()
            self.new.restore(identity, out)
            body = out.getvalue()
        else:
            raise Stop("unknown representation")
        need(self.permits().get(name) == pin and len(body) == size and digest(body) == sha,
             "changed version or permission")
        return body


def retire(root):
    old = Passive(root / "assets")
    # Identical independent inputs for both paths. The new write also performs immediate readback.
    inputs = [stores.A, stores.A+stores.B, stores.A, stores.C]
    start = time.perf_counter_ns()
    for n, body in enumerate(inputs):
        old.observe(n, body)
        need(old.read(n, old.receipts[n]) == body, "legacy mismatch")
    legacy_ns = time.perf_counter_ns() - start
    os.link(old.root / "pages/0", old.root / "checkout/index")
    os.link(old.root / "archive/1", old.root / "retained/1")
    (old.root / "spool/pending").write_bytes(b"intent")
    old.routine = False
    prior = old.writes.copy()
    old.observe(4, b"new format\n")
    need(prior == old.writes and not (old.root / "pages/4").exists(), "retired writer ran")
    cache = {n: old.read(n, r) for n, r in old.receipts.items()}
    cache.clear()                        # Only a disposable read cache is evicted.
    start = time.perf_counter_ns()
    with stores.trial() as trial:
        new_ns = time.perf_counter_ns() - start
        counts = {"sessions": trial.compare()}
        need(counts["sessions"]["status"] == "verified", "unverified session inventory")
        physical = blocks(trial.origin._bucket.root)
        before = trial.origin.counts.copy()
        original = archive.Reader(stores.LAYOUT, trial.origin, trial.origin.reader, trial.current)
        pins = {}
        for n, req in enumerate(trial.requests):
            sha, size = digest(inputs[n]), len(inputs[n])
            pins["old", n] = ("legacy", n, old.receipts[n], sha, size)
            pins["new", n] = ("events", req, digest(encode(original.verified(req))), sha, size)
        verified = trial.origin.counts.copy()
        start = time.perf_counter_ns()
        trial.view = session_events.replay(stores.REPO, trial.view.events.values())
        reader = archive.Reader(stores.LAYOUT, trial.origin, trial.origin.reader, trial.current)
        compat = Compatible(old, reader, lambda: pins)
        for n, body in enumerate(inputs):
            need(compat.read(("new", n)) == body == compat.read(("old", n)), "compatibility mismatch")
        restore_ns = time.perf_counter_ns() - start
        cold = trial.origin.counts - verified
        # Identical bytes are still available under the old name. They must not satisfy a denied new name.
        trial.closed.add(digest(inputs[0]))
        try:
            compat.read(("new", 0))
        except store.Denied:
            pass
        else:
            raise Stop("fell back after denial")
        trial.closed.clear()
        try:
            old.read(0, ("sessions", *old.receipts[0][1:]))
        except Stop:
            pass
        else:
            raise Stop("borrowed receipt")
        bundle, allowed, unrelated = stores.originals(root / "originals")
        for role in ("private", "archive"):
            counts[role] = other.original(role, stores.CUTOFF, 1, bundle, allowed[role],
                                          unrelated if role == "archive" else {}, observed_generation=1)
        delivery, members, data = stores.origins()
        for role in ("legacy", "replacement"):
            counts[role] = other.public(role, stores.CUTOFF, 1, delivery, members, data)
        summary = parity.report(stores.CUTOFF, counts)["destinations"]
        need(all(r["status"] == "verified" for r in summary.values()), "unverified destination")
        retained = blocks(old.root)
        need(retained["linkedNames"] == 2 and not retained["unseenLinks"], "link accounting")
        old.routine = True
        old.observe(5, b"reactivated\n")
        need(old.read(5, old.receipts[5]) == b"reactivated\n" and old.writes["pages"] == 5, "failed restart")
        stop = blockers(restored=True, covered=False, pending=1, confirmed=False, off_host=True, backup_allowed=False)
        need("permitted backup" in stop and "settled obligations" in stop, "missing retention gates")
        return dict(legacyWriteReadNs=legacy_ns, segmentedWriteReadNs=new_ns, bothColdReadNs=restore_ns,
                    legacy=prior, newOperations=before, pinReads=verified - before, coldOperations=cold, restored=len(inputs),
                    retained=retained, sessionAllocation=physical["uniqueAllocated"],
                    coexistenceAllocated=physical["uniqueAllocated"] + retained["uniqueAllocated"],
                    staged=summary["replacement"]["staged"], served=summary["legacy"]["served"],
                    perStore={name: dict(logical=r["logical"], physical=r["physical"]) for name, r in summary.items()},
                    retiredRoutineWrites=0, reactivated=True, blockers=stop, keep=["VF-145", "VF-147"],
                    physicalRetirement="stop", unverifiedCopies=1)
