"""Q173 example. Only invented records and new, isolated directories and origin bindings."""
from contextlib import contextmanager
from io import BytesIO
import gzip
import json
from pathlib import Path

from factory.base.places import scratch
from factory.landing.session_parity import Bundle
from factory.services import session_archive, session_archive_store as store, session_events, session_journal
from factory.services import session_other_stores as other, session_store_parity as parity
from factory.services.session_release import Member
from factory.services.session_release_delivery import Delivery, approved
from factory.services.session_store_plan import History, Pointer, Protection, Version
from factory.session_parity_fixture import write
from factory.session_release_fixture import alias, ref


A, B, C = b"A\n", b"B\n", b"C\n"
REPO, TIME = ref(500), "2026-12-27T00:00:00.000Z"
BASE, HEAD, CUTOFF = "1"*40, "2"*40, 7
LAYOUT = store.Layout(*(store.Location(ref(i), ref(50), 1, "fixture-" + name)
                        for i, name in enumerate(("sessions", "originals", "restricted", "public"), 1)))


class Trial:
    """The transfer schedule and accepted cuts come from a separate fixture history."""

    def __init__(self, origin, *, pending=False, lost=False):
        self.origin = origin
        self.directory = parity.Directory(origin, origin.reader)
        self.view = session_events.replay(REPO, [])
        self.classes, self.closed, self.legacy_closed = {}, set(), set()
        self.writer = session_archive.Writer(LAYOUT, origin, origin.reader, origin.writer, self.current)
        self.lease = self.writer.claim(60)
        self.requests, self.versions, self.commits, self.schedule = [], [], [], []
        self.lost = False
        if lost:
            def interrupt(phase, verb, kind):
                if (phase, verb, kind) == ("after", "PUT", "receipts") and not self.lost:
                    self.lost = True
                    raise store.LostReply("disposable reply lost")
            origin.hook = interrupt
        self.send(100, 10, 1, A, A)
        self.send(200, 10, 1, A+B, B, parent=self.requests[0])
        self.send(300, 20, 1, A, A)
        self.send(400, 10, 2, C, C, pending=pending)
        prefix = session_journal.Prefix(store.digest(store.encode(list(self.view.events))), len(self.view.events), self.view)
        self.history = History(REPO, BASE, HEAD, tuple(self.commits), CUTOFF, prefix.head, prefix.export(),
                               LAYOUT.sessions, tuple(self.versions),
                               (Pointer(self.requests[3], 3, 1), Pointer(self.requests[2], 1, 1)),
                               tuple(Protection(req, "ordinary", False, False) for req in self.requests))
        self.pin = self.history.pin()

        # Freeze the independent event script and source expectations before any transfer.
        # Show the writer only the prefix available at each scheduled put.
        rows = tuple(self.view.events.values())
        for seq, request, data in self.schedule:
            self.view = session_events.replay(REPO, rows[:seq])
            self.writer.transfer(request, BytesIO(data), self.lease)
        self.view = session_events.replay(REPO, rows)

    def current(self):
        return session_archive.Authority(self.view, self.classes, self.legacy_closed.__contains__, self.closed.__contains__)

    def emit(self, n, kind, **data):
        row = session_events.event(kind, ref(n), repo=REPO, occurred=TIME, actor={"kind": "unknown"}, **data)
        self.view._add(row)
        return row["id"]

    def send(self, n, stream, gen, data, delta, *, parent=None, pending=False):
        previous = self.view.heads.get(ref(stream))
        observed = self.emit(n, "CutObserved", session=ref(stream+1), stream=ref(stream), generation=gen,
                             source=ref(n+50), boundary=len(data), **({"previous": previous} if previous else {}))
        cut = self.emit(n+1, "CutSealed", observation=observed, normalizer=ref(51), redaction=ref(52),
                        decisions=ref(53), length=len(data), digest=store.digest(data))
        revision = HEAD if n == 400 else f"{n:040x}"
        self.commits.append(revision)
        prep = self.emit(n+2, "CutBindingPrepared", revision=revision, change=ref(n+20), attempt=ref(n+21),
                         pins=[dict(cut=cut, activity=ref(n+22), authors=[], basis="unknown")])
        outcome = self.emit(n+3, "CutGitObserved", revision=revision, attempt=ref(n+21), outcome="accepted",
                            landing=revision, line=revision)
        binding = self.emit(n+4, "CutBindingAccepted", preparation=prep, outcome=outcome)
        target = dict(cut=cut, access="ordinary", purpose="archive", permission=1,
                      descriptor=ref(n+23), representation=ref(n+24), encoding="rendered",
                      length=len(data), digest=store.digest(data), destination=ref(1), environment=ref(50),
                      storeGeneration=1, receiptFormat="v1")
        decision = self.emit(n+5, "CutPermission", target=target, binding=binding, allow=True, authority=ref(n+25))
        self.classes[target["descriptor"]] = "ordinary"
        request = self.emit(n+6, "CutEffectRequested", decision=decision, descriptor=target["descriptor"])
        self.versions.append(Version(cut, request, ref(n+8), delta, parent))
        self.requests.append(request)
        self.schedule.append((len(self.view.events), request, data))
        attempt = self.emit(n+7, "CutEffectAttempted", request=request, result="performed", descriptor=target["descriptor"])
        if not pending:
            self.emit(n+8, "CutReceipt", request=request, attempt=attempt, target=target, observed="verified")

    def withdraw(self, index):
        cut = self.versions[index].cut
        self.emit(700+index, "CutWithdrawn", cut=cut, previous=self.view.permissions[cut, "ordinary"],
                  access="ordinary", permission=2, authority=ref(900))

    def compare(self, **options):
        return parity.compare(self.history, self.pin, self.directory, self.current, **options)


@contextmanager
def trial(**options):
    with store.rehearsal(LAYOUT, clock=lambda: 1) as origin:
        yield Trial(origin, **options)


def originals(root):
    """Two pinned Q99 projections. The ordinary directory also holds an unrelated job."""
    blobs, docs, allowed = {}, {}, {}
    for role, access, body in (("archive", "ordinary", A), ("private", "restricted", b"invented raw\n")):
        row = dict(occurrence=role, sha256=store.digest(body), bytes=len(body), access=access,
                   stream=None, cutId=None, generation=None)
        allowed[role] = {role: dict(row, state="verified")}
        packed = gzip.compress(body, mtime=0)
        part = dict(key="whole", sha256=store.digest(packed), bytes=len(packed))
        receipt = dict(part, store=role, source="origin", generation=None, access=access, encoding="gzip")
        objects = [dict(part, receipt=receipt, file="one")]
        blobs[role, "one"] = packed
        if role == "archive":
            job = b"unrelated job"
            blobs[role, "other"] = job
            unrelated = {"job": dict(sha256=store.digest(job), bytes=len(job))}
            objects.append(dict(unrelated["job"], key="job", file="other"))
        docs["plan-" + role] = dict(store=role, cutoff=CUTOFF, items=[dict(row, parts=[part], encoding="gzip")])
        docs[role] = dict(store=role, cutoff=CUTOFF, source="origin", snapshot="fixed",
                          pages=[dict(page=1, objects=objects, last=True, snapshot="fixed")],
                          reconciled=dict(snapshot="fixed", through=CUTOFF, objects=len(objects)))
    return Bundle(root, write(root, docs, blobs)), allowed, unrelated


def origins():
    """The independent public selection covers only the first two approved boundaries."""
    members, data = [], {}
    for cut, body in ((ref(101), A), (ref(201), A+B)):
        data[cut] = body
        item = approved(alias(11), body)
        members.append(Member(cut, ref(11), item.key, len(body), tuple(m.original for m in members) + (item.key,),
                              (item.key,), cut, item, cut, ref(800 + len(members))))
    delivery = Delivery("legacy", 1)

    def permit():
        if delivery.denied or delivery.generation != 1:
            raise ValueError("selection changed")

    for member in members:
        for role in ("legacy", "replacement"):
            delivery.transfer(role, member.item, data[member.name], permit)
    delivery.verify([m.item for m in members], permit)
    return delivery, members, data


def exercise():
    with scratch("session-parity-") as folder, trial(lost=True) as t:
        bundle, allowed, unrelated = originals(Path(folder) / "bundle")
        delivery, members, data = origins()
        verifier = parity.Comparison(t.history, t.pin, t.directory, t.current)
        verifier.advance(3)
        saved = verifier.checkpoint()
        resumed = parity.Comparison(t.history, t.pin, t.directory, t.current,
                                    resume=saved.document, resume_pin=saved.pin)
        native = resumed.report()
        while not native["progress"]["done"]:
            native = resumed.advance(3)
        results = {"sessions": native}
        for role in ("private", "archive"):
            results[role] = other.original(role, CUTOFF, 1, bundle, allowed[role],
                                           unrelated if role == "archive" else {}, observed_generation=1)
        for role in ("legacy", "replacement"):
            results[role] = other.public(role, CUTOFF, 1, delivery, members, data)
        return parity.report(CUTOFF, results)


if __name__ == "__main__":
    print(json.dumps(exercise(), sort_keys=True))
