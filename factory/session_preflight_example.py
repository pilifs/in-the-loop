"""Invent the owner's evidence and the candidate independently. Never accept an input path."""
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import resource
import sys
import tempfile
import time

from factory.base.refs import key
from factory.landing import session_inventory, session_parity, session_stores
from factory.services import session_events as events, session_occurrences as protected, session_pages as pages
from factory.services import session_archive, session_archive_store, session_scale as scale
from factory.services import session_other_stores as other, session_preflight as preflight
from factory.services import session_release_delivery as delivery, session_store_parity as parity
from factory.services.session_capture import Frozen
from factory.services.session_history import digest, encode
from factory.services.session_redaction import Seal
from factory.services.session_release import Member
from factory.services.session_store_plan import History, Version, Protection, Pointer
from factory.session_parity_fixture import write
from factory.session_release_fixture import alias, ref
from factory.session_store_fixture import BASE, HEAD, CUTOFF, LAYOUT, REPO, TIME

BODY = b'{"type":"invented"}\n'
RAW = b"invented restricted bytes\n"
MAIN = ref(4)
POLICY = key(["n1", "s1", "d1"])


def records(root, name, boundary, rows):
    """Owner-side inventory of exact canonical records and EOF, separate from later reads."""
    h = sha256()
    with (root / name).open("xb") as out:
        header = encode([preflight.FORM, name, key(boundary)]) + b"\n"
        h.update(header)
        out.write(header)
        count = 0
        for row in rows:
            data = encode(row) + b"\n"
            h.update(data)
            out.write(data)
            count += 1
        return dict(rows=count, bytes=out.tell(), sha256=h.hexdigest())


def _fact(n, kind, **data):
    return events.event(kind, ref(n), repo=REPO, actor={"kind": "unknown"}, occurred=TIME, **data)


def _legacy(n):
    data = encode(dict(type="invented", n=n)) + b"\n"
    name = "old-" + str(n)
    return dict(occurrence=name, session=name.ljust(490, "s"), client="codex", kind="uncommitted", access="restricted",
                stream=name.ljust(490, "t"), generation=None, cutId=None, sha256=digest(data), bytes=len(data),
                state="verified", cut=None, origin="raw", current=True, visibility="private"), data


class Example:
    def __init__(self, root, *, extra=0, pending=False, native=False):
        self.root, self.extra = root, extra
        self.events, self.rows, self.expected = [], [], protected.Population()
        for n, stream, previous, visibility in ((1, 71, None, "private"), (3, 72, None, "public"),
                                                (5, 71, ref(2), "private"), (7, 73, None, "held")):
            cut = ref(n+1)
            raw = b"z"*n
            rendered = BODY if n in (3, 7) else raw
            seal = Seal(REPO, ref(100+stream), ref(stream), 1, ref(200+n), n, previous, ref(n), cut,
                        ref(500), ref(501), ref(502), len(rendered), digest(rendered))
            self.events.extend(seal.events(occurred=TIME, actor={"kind": "unknown"}))
            self.expected.observe(Frozen(seal.stream, seal.session, "main", seal), "codex", raw, key(cut))
            (root / ("restricted-" + digest(raw))).write_bytes(raw)
            (root / ("ordinary-" + digest(rendered))).write_bytes(rendered)
            self.rows.append(dict(occurrence=cut, session=seal.session, client="codex", cut=cut,
                kind="main" if n < 5 else "tail" if n == 5 else "uncommitted", stream=seal.stream,
                generation=1, access="ordinary", cutId=key(cut), sha256=digest(rendered), bytes=len(rendered),
                state="verified", origin="itl", current=n != 1, visibility=visibility))
        self.rows.append(dict(occurrence="raw", session="raw", client="codex", kind="tool-output",
                              access="restricted", stream=None, generation=None, cutId=None, sha256=digest(RAW),
                              bytes=len(RAW), state="verified", cut=None, origin="raw", current=True, visibility="private"))
        (root / ("restricted-" + digest(RAW))).write_bytes(RAW)
        (root / ("release-" + digest(BODY))).write_bytes(BODY)
        for i in range(extra):
            row, data = _legacy(i)
            (root / ("restricted-" + row["sha256"])).write_bytes(data)
        self.events.extend([
            _fact(9, "CutBindingPrepared", attempt=ref(51), revision=HEAD, change=ref(52),
                  pins=[dict(cut=MAIN, activity=ref(53), basis="unknown", authors=[])]),
            _fact(10, "CutGitObserved", attempt=ref(51), revision=HEAD, landing=HEAD, line=HEAD, outcome="accepted"),
            _fact(11, "CutBindingAccepted", preparation=ref(9), outcome=ref(10))])
        self.target = self._request(12, "ordinary", "rendered", "archive", 1)
        self._request(16, "public", "release", "read", 4)
        if pending:
            self._request(20, "raw", "protected", "archive", 3, pending=True)
        if extra:
            self.events.extend(_fact(n, "CutGitObserved", attempt=ref(n+3000), revision=HEAD, outcome="refused")
                               for n in range(1000, 2025))
        self.page = dict(title="Invented", note="", status="ended", policy=1, approval=key("review"),
                         gzipBytes=0, brief=None)
        self.grant = dict(id=alias(72), url=None, receipt=ref(19), sha256=digest(BODY), bytes=len(BODY),
                          metadata=key(self.page))
        origin = scale._Origin(2, 1, REPO, ref(300), key("start"), scale.RECORDER,
                               key({f.name: digest(f.read_bytes()) for f in (events.KINDS, scale.session_parts.KINDS)}),
                               POLICY, 1)
        end = scale._End(0, origin.generation, key(asdict(origin)), 0)
        requests = []
        for i in range(0, len(self.events), scale.PAGE):
            batch = self.events[i:i+scale.PAGE]
            request, chain = end.batch(batch)
            end = scale._End(end.seq + len(batch), key(request), chain, end.batches+1)
            requests.append([request, end.head, batch])
        self.prefix = encode(dict(form=1, repo=REPO, seq=end.seq, events=self.events))
        pending_digest = sha256()
        if pending:
            pending_digest.update(encode(dict(request=ref(21), decision=ref(20), attempt=None, state="requested",
                                              target=self.events[19]["data"]["target"])) + b"\n")
        sources = dict.fromkeys(preflight.checks.SOURCES, 0)
        sources.update(providers=4+extra, raw=1+extra, commits=2, facts=4)
        sources.update({"workspace-0": 0, "workspace-1": 0})
        self.boundary = dict(base=BASE, revision=HEAD, commits=[HEAD], writer="d"*40,
                             position=dict(asdict(origin), **asdict(end)), prefix=digest(self.prefix), policy=POLICY,
                             cutoff=CUTOFF, stores={role: [ref(i), 1] for i, role in
                               enumerate(("sessions", "archive", "private", "legacy", "replacement"), 1)},
                             workspaces=2, sources=sources, pending=pending_digest.hexdigest())
        self.files = dict.fromkeys(preflight.FILES)
        self.save("journal", requests)
        self.save("inventory", self._inventory())
        if not extra:
            self.save("supplement", [self._supplement()])
        self.selection = pages.pin(REPO, HEAD, end.head, end.seq, self.streams())
        self.receipt = pages.produce(root / "portable", self.selection, lambda: self.selection,
                                     self.streams(), lambda _: BytesIO(BODY))
        self.files["portable"] = asdict(self.receipt)
        if native:
            assert not extra
            self._stores()

    def _request(self, n, access, encoding, purpose, destination, pending=False):
        target = dict(cut=MAIN, access=access, encoding=encoding, purpose=purpose, permission=1,
                      descriptor=ref(100+n), representation=ref(200+n), length=len(BODY), digest=digest(BODY),
                      destination=ref(destination), environment=ref(50), storeGeneration=1, receiptFormat="v1")
        self.events.extend([_fact(n, "CutPermission", authority=ref(n+600), allow=True, binding=ref(11), target=target),
                            _fact(n+1, "CutEffectRequested", decision=ref(n), descriptor=target["descriptor"])])
        if not pending:
            self.events.extend([_fact(n+2, "CutEffectAttempted", request=ref(n+1), result="performed",
                                      descriptor=target["descriptor"]),
                                _fact(n+3, "CutReceipt", request=ref(n+1), attempt=ref(n+2), observed="verified",
                                      target=target)])
        return target

    def save(self, name, rows):
        self.files[name] = records(self.root, name, self.boundary, rows)

    def _inventory(self):
        rows = []
        for row in self.rows:
            ident = session_inventory.capture(row)
            rows.append(["providers" if row["cut"] else "raw", dict(ident, file=row["sha256"])])
            if row["cut"]:
                rows.append(["facts", dict(session=row["session"], sha256=row["sha256"],
                                          disposition="public" if row["cut"] == MAIN else "withheld")])
                if row["cut"] in (MAIN, ref(2)):
                    rows.append(["commits", dict(ident, binding=HEAD)])
        # Keep only the sort keys and regenerate the wide observations on demand.
        ordered = [(row["sha256"], -1, (kind, row)) for kind, row in rows]
        ordered.extend((_legacy(i)[0]["sha256"], i, None) for i in range(self.extra))
        for sha, n, item in sorted(ordered, key=lambda entry: entry[0]):
            if item:
                yield item
            else:
                identity = session_inventory.capture(_legacy(n)[0])
                yield "raw", dict(identity, file=sha)
                yield "providers", identity

    def _supplement(self):
        expected = self.expected
        expected.revisions[HEAD] = dict(identity=key("protected"), members=[[ref(2), None], [MAIN, None]])
        expected.attempts[ref(51)] = dict(revision=HEAD, request=key("writer"))
        decisions = {MAIN: dict(disposition="eligible", authority=ref(616), grant=self.grant, page=self.page),
                     **{ref(n): dict(disposition="held" if n == 8 else "private", authority=ref(700+n))
                        for n in (2, 6, 8)}}
        accepted = dict(binding=ref(11), preparation=ref(9), attempt=ref(51), writerAttempt=ref(51),
                        writerEvent=ref(9), outcome=ref(10), landing=HEAD)
        members = [dict(cut=MAIN, role="primary", parent=None), dict(cut=ref(2), role="retained", parent=None)]
        doc = dict(form=1, repo=REPO, line=HEAD, head=self.boundary["position"]["head"], seq=len(self.events),
                   prefix=digest(self.prefix), journal=self.boundary["writer"], providers={}, blocked={},
                   sources={cut: key(row) for cut, row in expected.sources.items()},
                   revisions={HEAD: dict(identity=key("protected"), members=members, accepted=accepted)},
                   attempts={ref(51): dict(revision=HEAD, request=key("writer"), status="accepted", preparation=ref(9))})
        pin = protected.Pin(REPO, HEAD, doc["head"], doc["seq"], doc["prefix"], doc["journal"], POLICY,
                            key(vars(expected)), key(decisions), key(doc), key("custody"))
        return dict(pin=asdict(pin), population=vars(expected), decisions=decisions, document=doc)

    def streams(self):
        def candidates():
            yield from self.rows
            for i in range(self.extra):
                yield _legacy(i)[0]
        return pages.Streams(iter(self.events), [HEAD], candidates(), [[MAIN, HEAD]], [[MAIN, self.grant]],
                             [[MAIN, self.page]], [{"models": {}}])

    def _stores(self):
        # Only the standalone small exercise runs the actual five disposable Q173 comparisons.
        docs, blobs = {}, {}
        for role, row, body in (("private", self.rows[-1], RAW), ("archive", self.rows[1], BODY)):
            part = dict(key="whole", sha256=digest(body), bytes=len(body))
            receipt = dict(part, store=role, source="origin", generation=row["generation"],
                           access=row["access"], encoding="identity")
            page = dict(page=1, snapshot="fixed", last=True, objects=[dict(part, receipt=receipt, file="one")])
            item = dict({k: row[k] for k in session_stores.LOGICAL}, parts=[part], encoding="identity")
            docs["plan-"+role] = dict(store=role, cutoff=CUTOFF, items=[item])
            docs[role] = dict(store=role, cutoff=CUTOFF, source="origin", snapshot="fixed", pages=[page],
                              reconciled=dict(snapshot="fixed", through=CUTOFF, objects=1))
            blobs[role, "one"] = body
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle"
            bundle = session_parity.Bundle(path, write(path, docs, blobs))
            for role, row in (("private", self.rows[-1]), ("archive", self.rows[1])):
                outcomes = {}
                occ = row["occurrence"]
                report = other.original(role, CUTOFF, 1, bundle, {occ: row}, {}, observed_generation=1, outcomes=outcomes)
                self.save(role, [report, [occ, key(session_inventory.capture(row)), outcomes[occ]]])
        with session_archive_store.rehearsal(LAYOUT, clock=lambda: 1) as origin:
            view = events.replay(REPO, self.events[:13])

            def current():
                return session_archive.Authority(view, {self.target["descriptor"]: "ordinary"},
                                                 lambda _: False, lambda _: False)

            writer = session_archive.Writer(LAYOUT, origin, origin.reader, origin.writer, current)
            writer.transfer(ref(13), BytesIO(BODY), writer.claim(60))
            view = events.replay(REPO, self.events)
            history = History(REPO, BASE, HEAD, (HEAD,), CUTOFF, self.selection.head, self.prefix, LAYOUT.sessions,
                              (Version(MAIN, ref(13), ref(15), BODY),), (Pointer(ref(13), 1, 1),),
                              (Protection(ref(13), "ordinary", False, False),))
            outcomes = {}
            report = parity.compare(history, history.pin(), parity.Directory(origin, origin.reader), current, outcomes=outcomes)
            self.save("sessions", [report, [ref(13), key([MAIN, self.target, ref(15)]), outcomes[ref(13)]]])
        service = delivery.Delivery("legacy", 1)
        item = delivery.approved(self.grant["id"], BODY)
        member = Member(MAIN, self.rows[1]["session"], item.key, len(BODY), (item.key,), (item.key,),
                        MAIN, item, MAIN, ref(16))
        for role in delivery.ORIGINS:
            service.transfer(role, item, BODY, lambda: None)
        service.verify([item], lambda: None)
        for role in delivery.ORIGINS:
            outcomes = {}
            report = other.public(role, CUTOFF, 1, service, [member], {MAIN: BODY}, outcomes=outcomes)
            self.save(role, [report, [MAIN, key(self.grant), outcomes[MAIN]]])

    def pin(self):
        return encode(dict(form=preflight.FORM, boundary=self.boundary, files=self.files))

    def compare(self, **options):
        pin = self.pin()
        return preflight.compare(self.root, pin, lambda: digest(pin), **options)


def exercise(large):
    with tempfile.TemporaryDirectory() as tmp:
        case = Example(Path(tmp), extra=8200 if large else 0, pending=large, native=not large)
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        timings = []
        for i in range(2):
            start = time.monotonic()
            result = case.compare()
            timings.append(round(time.monotonic() - start, 3))
            if i:
                assert result == first  # noqa: F821  Set by an earlier pass of the loop.
            first = result  # noqa: F841  The next pass reads it.
        print(json.dumps(dict(result=result, seconds=timings, fixtureKiB=before, inventoryBytes=case.files["inventory"]["bytes"],
                              peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss), sort_keys=True))
        assert result["eligible"] == (not large)
        if large:
            assert case.files["inventory"]["bytes"] > 16 << 20 and case.boundary["sources"]["raw"] > 8192
            assert result["stages"]["journal"]["events"] > 1024 and result["stages"]["journal"]["pending"] == 1
            assert result["stages"]["inventory"]["occurrences"] == result["stages"]["portable"]["occurrences"] == 8205
            assert result["bytes"] > 16 << 20 and result["stages"]["joins"]["status"] == "checked"
            assert result["stages"]["supplement"]["status"] == result["stages"]["sessions"]["status"] == "v1-limit"


if __name__ == "__main__":
    if sys.argv[1:] not in (["large"], ["small"]):
        raise SystemExit("choose small or large")
    exercise(sys.argv[1] == "large")
