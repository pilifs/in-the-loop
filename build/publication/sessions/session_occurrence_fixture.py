"""Q172. Only invented inputs, the disposable Q103 checkout and the local Q101 store."""
from collections import Counter
from contextlib import contextmanager, closing
from dataclasses import asdict, replace
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import sqlite3
import uuid
from unittest.mock import patch

from factory.base.refs import LINE, key
from factory.landing import session_inventory
from factory.older import sync
from factory.services import session_archive as archive, session_archive_source, session_archive_store as stores
from factory.services import session_capture as capture, session_commits, session_events as events
from factory.services import session_occurrences as evidence, session_redaction as redaction
from factory.services import session_release as release, session_release_delivery as delivery
from factory.services.session_history import Incomplete, digest, encode
from factory.session_commit_fixture import Checkout, environment


ALPHA, BETA, QUIET, BESIDE = (str(uuid.UUID(int=n)) for n in range(1, 5))


@contextmanager
def gap():
    try:
        yield
    except Incomplete:
        pass
    else:
        raise AssertionError("missing gap")


class Range:
    """Q105's read-only Git interface on the disposable Q103 line. No manifests or jobs in this fixture."""

    def __init__(self, shop):
        self.git, self.base = shop.authority, shop.base

    def refs(self):
        return self.base, self.git.ref(LINE)

    def range(self, base, head):
        assert self.refs() == (base, head) and self.git.ancestor(base, head)
        return tuple(self.git.call("rev-list", "--topo-order", head, "--not", base).decode().split())

    def inventory(self, base, head):
        logs = set()
        for revision in self.range(base, head):
            message = self.git.call("show", "-s", "--format=%B", revision).decode()
            logs.update(sync.session_trailers(message))
            assert set(self.git.call("ls-tree", "-r", "--name-only", revision).decode().splitlines()) <= {
                "a", "b", "handwritten.md"}
        return logs, set(), set()


def prompt(text):
    return encode(dict(type="user", message=dict(role="user", content=text))) + b"\n"


def write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return path


class Scene:
    def __init__(self, owner, state):
        self.owner, self.state = owner, state
        self.shop = Checkout(owner)
        self.book = self.shop.book
        self.expected = evidence.Population(excluded=tuple(owner.providers.excluded))
        self.decisions = {}
        self.current = None
        self.main = write(owner.providers.claude / (ALPHA + ".jsonl"), prompt("one"))
        self.child = write(owner.providers.claude / ALPHA / "subagents/child.jsonl", prompt("child"))
        self.neighbor = write(owner.providers.claude / (BETA + ".jsonl"), prompt("one"))
        owner.prompt(BETA)

    def observe(self):
        # The provider inventory and file bytes are taken before Q103 sees the batch.
        files = self.owner.providers.list()
        raw = {name: item.path.read_bytes() for name, item in files.items()}
        observations = self.owner.reconcile()
        assert {row.name for row in observations} == {name for name, item in files.items() if not item.restricted}
        handles = {}
        for row in observations:
            client = {"claude": "claude-code", "codex": "codex", "agy": "agy"}[files[row.name].client]
            descriptor, = self.owner.db.execute("SELECT descriptor FROM sealed WHERE cut=?", (row.seal.cut,)).fetchone()
            self.expected.observe(row, client, raw[row.name], descriptor)
            handles[row.session, row.role] = row.seal.cut
        for name, item in files.items():
            if item.restricted:
                self.expected.original(name, item.session, item.role, raw[name])
        return handles

    def primer(self, layout):
        # First establish a positively selected range on the actual producer.
        handles = self.observe()
        self.beta = handles[BETA, "main"]
        request = self.book.prepare(self.shop.snapshot({"b": b"independent\n"}), BETA)
        self.prior = self.revision = request["candidate"]
        self.expected.prepare(self.book, request, [(self.beta, None)])
        assert self.book.admit(request["attempt"])[0]["state"] == "accepted"
        self.prefix = self.book.recover()
        other = handles[ALPHA, "main"]
        self.decisions[other] = dict(authority=capture.opaque(), disposition="private")
        self.public_control(layout)
        plan = self.release_plan(self.select())
        assert [m.name for m in plan.members] == [self.beta]
        self.decisions.pop(other)

    def release_plan(self, reader):
        git = Range(self.shop)
        base, head = git.refs()
        aliases = {self.owner.lookup(k).session: v["session"] for k, v in self.expected.sources.items()}
        body = self.owner.verify(self.beta, materialize=True)
        approvals = {self.beta: dict(body=self.beta, object=asdict(delivery.approved(BETA, body)))}
        census = reader.release_census(base=base, revisions=git.range(base, head), aliases=aliases,
            approvals=approvals, origin="replacement", generation=1, staging=[], jobs={}, workspaces=["fixture"])
        return reader.freeze_release(git, census, digest(census))

    def rewrite(self):
        a = self.observe()
        self.first, self.first_child, self.beta = a[ALPHA, "main"], a[ALPHA, "child"], a[BETA, "main"]
        before = [(self.first, None), (self.first_child, self.first), (self.beta, None)]
        original = self.book.prepare(self.shop.snapshot({"a": b"one\n"}), ALPHA, private=True)
        self.initial = original["candidate"]
        self.expected.prepare(self.book, original, before)
        message = self.shop.authority.call("show", "-s", "--format=%B", self.initial).decode()
        write(self.main, self.main.read_bytes() + prompt("two"))
        write(self.child, self.child.read_bytes() + prompt("next"))
        b = self.observe()
        self.second, self.second_child = b[ALPHA, "main"], b[ALPHA, "child"]
        after = [*before, (self.second, None), (self.second_child, self.second)]
        request = self.book.prepare(self.shop.snapshot({"a": b"two\n"}), ALPHA, message=message, carry=self.initial)
        self.revision, self.attempt = request["candidate"], request["attempt"]
        self.expected.prepare(self.book, request, after)
        answer, _ = self.book.admit(self.attempt)
        assert answer["state"] == "accepted"
        self.prefix = self.book.recover()
        assert len(self.prefix.view.required(self.revision)["pins"]) == 3
        assert not self.shop.authority.ancestor(self.initial, self.revision)
        assert self.owner.lookup(self.first).digest == self.owner.lookup(self.beta).digest

    def finish(self):
        write(self.main, self.main.read_bytes() + prompt("tail"))
        write(self.owner.providers.claude / (QUIET + ".jsonl"), prompt("silent") + b'{"ty')
        write(self.owner.providers.claude / (BESIDE + ".jsonl"), prompt("held"))
        write(self.owner.providers.claude / ALPHA / "tool-results/one.txt", b"private output")
        for n in (8, 9):
            sid = str(uuid.UUID(int=n))
            meta = dict(type="session_meta", payload=dict(id=sid, cwd=str(self.owner.workspace), source="subagent"))
            write(self.owner.providers.codex / "2026/12/01" / f"rollout-demo-{sid}.jsonl", encode(meta) + b"\n")
        assert self.select().coverage()["providers"]["unseen"] == 4
        c = self.observe()
        self.tail, self.quiet, self.denied = c[ALPHA, "main"], c[QUIET, "main"], c[BESIDE, "main"]
        self.decisions[self.denied] = dict(authority=capture.opaque(), disposition="held")
        self.decisions[self.quiet] = dict(authority=capture.opaque(), disposition="private")
        self.decisions[self.second] = dict(authority=capture.opaque(), disposition="pending")
        self.prefix = self.owner.journal.read()

    def fact(self, kind, **fields):
        return events.event(kind, capture.opaque(), repo=self.owner.repo, occurred=capture.now(),
                            actor={"kind": "unknown"}, **fields)

    def grant(self, cut, access, destination, binding=None):
        # This uses the real permission rule. The fixture supplies the authority's decision.
        seal = self.owner.lookup(cut)
        where = dict(cut=cut, access=access, permission=1, descriptor=capture.opaque(),
                     representation=capture.opaque(), length=seal.length, digest=seal.digest,
                     destination=destination.destination, environment=destination.environment,
                     storeGeneration=destination.generation, receiptFormat="v1")
        if access == "ordinary":
            where.update(purpose="archive", encoding="rendered")
        else:
            where.update(purpose="read", encoding="release")
        bound = binding or self.prefix.view.bindings[self.revision]
        grant = self.fact("CutPermission", binding=bound, target=where, allow=True, authority=capture.opaque())
        request = self.fact("CutEffectRequested", decision=grant["id"], descriptor=where["descriptor"])
        self.prefix = self.owner.journal.append(grant, request, expect=self.prefix.head)
        return grant, request["id"], where

    def select(self):
        pin, prefix, supplement = evidence.freeze(self.book, self.expected, self.decisions)
        self.current = pin
        self.prefix = self.owner.journal.read()
        self.saved = (pin, prefix, supplement)
        return self.read()

    def read(self):
        pin, prefix, supplement = self.saved
        def by_digest(sha):
            assert sha == self.owner.lookup(self.beta).digest
            return self.owner.verify(self.beta, materialize=True)
        def current():
            return evidence.witness(self.book, self.current, self.expected, self.decisions)
        return evidence.Reader(pin, current, prefix, supplement, self.expected, self.decisions, by_digest)

    def archive(self, layout, origin):
        for cut in (self.first, self.first_child, self.quiet, self.tail):
            for access, destination in (("ordinary", layout.sessions), ("public", layout.public)):
                try:
                    self.grant(cut, access, destination)
                except events.Invalid:
                    pass
                else:
                    raise AssertionError("unexpected permission")
        _, request, target = self.grant(self.beta, "ordinary", layout.sessions)
        def authority():
            return archive.Authority(self.owner.journal.read().view, {target["descriptor"]: "ordinary"},
                                     lambda _: False, lambda _: False)
        writer = session_archive_source.Writer(layout, origin, origin.reader, origin.writer, authority)
        lease = writer.claim(90)
        with self.select().archive_source(self.book, request, authority, layout.sessions) as source:
            result = writer.perform(request, source, lease, attempt=capture.opaque(), receipt=capture.opaque(),
                                    occurred=capture.now())
        self.prefix = self.owner.journal.append(*result, expect=self.prefix.head)
        self.select()
        reader = archive.Reader(layout, origin, origin.reader, authority)
        restored = BytesIO()
        reader.restore(request, restored)
        assert restored.getvalue() == self.owner.verify(self.beta, materialize=True)
        assert not writer.perform(request, None, lease, attempt=capture.opaque(), receipt=capture.opaque(), occurred=capture.now())
        self.archive_request, self.authority = request, authority

    def public_control(self, layout):
        # A simulated public verifier, on an independently selected primary only. No route or upload.
        approved, request, target = self.grant(self.beta, "public", layout.public)
        tried = self.fact("CutEffectAttempted", request=request, descriptor=target["descriptor"], result="performed")
        receipt = self.fact("CutReceipt", request=request, attempt=tried["id"], target=target, observed="verified")
        self.prefix = self.owner.journal.append(tried, receipt, expect=self.prefix.head)
        page = dict(title="Invented", note="", policy=1, status="ended", approval=digest(b"approved"),
                    gzipBytes=0, brief=None)
        grant = dict(receipt=receipt["id"], id=BETA, url=None, metadata=key(page),
                     sha256=target["digest"], bytes=target["length"])
        self.decisions[self.beta] = dict(authority=approved["data"]["authority"], disposition="eligible",
                                         grant=grant, page=page)

    def compare(self, reader):
        def read(access, handle):
            assert access == "ordinary"
            return BytesIO(self.owner.verify(handle, materialize=True))

        gaps, differences = Counter(), Counter()
        records, links, _, _, _ = session_inventory.inventory(reader.inventory(), read, gaps, differences)
        assert not gaps and not differences and records.keys() == self.expected.sources.keys()
        assert sorted(links) == sorted(("commits", revision, cut)
            for revision in (self.prior, self.revision)
            for cut, _ in self.expected.revisions[revision]["members"])
        assert reader.mapping()[self.first_child] == [
            dict(revision=self.revision, parent=self.first, role="retained")]
        assert reader.mapping()[self.second_child] == [
            dict(revision=self.revision, parent=self.second, role="primary")]
        assert not reader.mapping()[self.quiet] and not reader.mapping()[self.tail]
        assert reader.occurrence(self.tail)["kind"] == "tail"
        assert reader.occurrence(self.quiet)["kind"] == "uncommitted"
        assert reader.occurrence(self.first)["archive"] == "unauthorized"
        ordinary = reader.occurrence(self.beta)
        assert ordinary["archive"] == "verified" and ordinary["archivePermission"] and ordinary["archiveReceipt"]
        selections = reader.release_inputs()["decisions"]
        assert {k: set(v) for k, v in selections.items()} == dict(
            eligible={self.beta}, private={self.first_child, self.second_child, self.quiet},
            pending={self.first, self.second, self.tail}, denied={self.denied})
        assert reader.occurrence(self.quiet)["pendingBytes"] == reader.coverage()["pendingBytes"] == 4
        assert reader.occurrence(self.second)["releaseDecision"] == "pending"
        assert reader.occurrence(self.tail)["releaseDecision"] is None
        portable = json.loads(reader.approved_history())
        assert portable["supplement"] == reader.pin.supplement
        assert portable["retained"] == {self.prior: 0, self.revision: 2}
        assert len(portable["history"]["objects"]) == 1
        return reader.revision(self.revision), reader.coverage(), ordinary, reader.mapping()

    def gaps(self, cached):
        # Only change the invented copy. Restore it before each next control.
        db = self.owner.db
        for mode in ("missing", "substitute", "membership", "parent", "outcome"):
            db.execute("SAVEPOINT example")
            try:
                if mode == "missing":
                    db.execute("DELETE FROM sealed WHERE cut=?", (self.first,))
                elif mode == "substitute":
                    db.execute("UPDATE sealed SET seal=(SELECT seal FROM sealed WHERE cut=?) WHERE cut=?",
                               (self.beta, self.first))
                elif mode == "outcome":
                    db.execute("UPDATE attempts SET outcome=NULL WHERE id=?", (self.attempt,))
                else:
                    detail = self.book.details(self.revision)
                    if mode == "membership":
                        detail["retained"] = []
                    else:
                        child = next(p for p in detail["retained"] if p["cut"] == self.first_child)
                        child["childOf"] = self.second
                    db.execute("UPDATE preparations SET details=?, identity=? WHERE revision=?",
                               (encode(detail).decode(), key(detail), self.revision))
                with gap():
                    cached.revision(self.revision)
                with gap():
                    evidence.freeze(self.book, self.expected, self.decisions)
            finally:
                db.execute("ROLLBACK TO example")
                db.execute("RELEASE example")

    def correction(self, cached):
        before = cached.revision(self.revision)
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        with gap():
            cached.coverage()
        after = self.observe()
        corrected = after[BETA, "main"]
        current = self.select()
        assert current.occurrence(corrected)["revises"] == self.beta
        assert current.occurrence(corrected)["visibility"] == "pending"
        assert current.occurrence(corrected)["archive"] == "unauthorized"
        assert not current.mapping()[corrected]
        retained = current.revision(self.revision)
        assert all(retained[k] == before[k] for k in ("members", "accepted", "attempts", "identity"))
        original = current.occurrence(self.beta)
        assert original["archive"] == "verified" and original["releaseDecision"] == "eligible"
        assert original["visibility"] == "held" and original["releaseReason"] == "policy changed"
        assert not json.loads(current.approved_history())["history"]["objects"]
        assert current.occurrence(self.denied)["visibility"] == "held"
        return current

    def merged_side(self):
        # The older policy was superseded before a writer request could be made.
        old = self.observe()[BETA, "main"]

        def stop(where):
            if where == "after-binding":
                raise InterruptedError

        with patch.object(self.owner, "fault", stop):
            try:
                self.book.prepare(self.shop.snapshot({"early": b"early\n"}), BETA)
            except InterruptedError:
                pass
            else:
                raise AssertionError("interruption missed")
        attempt, revision = self.owner.db.execute("SELECT id,revision FROM attempts").fetchone()
        self.expected.prepare(self.book, dict(candidate=revision, attempt=attempt), [(old, None)])
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        # An ordinary side request is still open when a merge admits its revision.
        beta = self.observe()[BETA, "main"]

        def prepare(changes, parents=None):
            request = self.book.prepare(self.shop.snapshot(changes, parents=parents), BETA)
            self.expected.prepare(self.book, request, [(beta, None)])
            return request

        side = prepare({"side": b"side\n"})
        main = prepare({"main": b"line\n"})
        assert self.book.admit(main["attempt"])[0]["state"] == "accepted"
        self.book.recover()
        pending = self.select().revision(side["candidate"])
        assert pending["accepted"] is None and pending["attempts"] == {side["attempt"]: "open"}
        merge = prepare({"side": b"side\n"}, [main["candidate"], side["candidate"]])
        assert self.book.admit(merge["attempt"])[0]["state"] == "accepted"
        assert self.book.admit(side["attempt"])[0]["state"] == "stale"
        self.book.recover()
        reader = self.select()
        obsolete = reader.revision(revision)
        assert obsolete["attempts"] == {attempt: "superseded"} and obsolete["accepted"] is None
        done = reader.revision(side["candidate"])
        link = done["accepted"]
        assert link["writerAttempt"] == side["attempt"] and link["attempt"] != side["attempt"]
        assert link["landing"] == reader.revision(merge["candidate"])["accepted"]["landing"]
        assert done["attempts"] == {side["attempt"]: "refused"}
        assert len(reader.mapping()[beta]) == 3
        return reader.coverage()["attempts"]


@contextmanager
def scene():
    import artifacts
    policy = redaction.Policy(capture.opaque(), capture.opaque(), (), "", secrets.token_bytes(32),
                              frozenset(), frozenset())
    state = redaction.State(policy, frozenset(), frozenset())
    with capture.rehearsal(lambda: state, excluded={str(uuid.UUID(int=9))}) as owner:
        with patch.dict(os.environ, environment(owner), clear=True):
            for access in artifacts.BUCKETS:
                assert not list(artifacts.store_for(access).list(""))
            case = Scene(owner, state)
            owner.current = lambda: case.state
            yield case


def exercise():
    with scene() as case:
        merged = case.merged_side()
    with scene() as case:
        layout = stores.Layout(*(stores.Location(capture.opaque(), capture.opaque(), 1, "fixture-" + role)
                                 for role in ("sessions", "originals", "restricted")),
                               stores.Location(release.location("replacement"), release.handle("disposable"),
                                               1, "fixture-public"))
        case.primer(layout)
        case.rewrite()
        case.finish()
        reader = case.select()
        assert len(reader.revision(case.revision)["members"]) == 5
        assert reader.revision(case.initial)["accepted"] is None
        assert not reader.mapping()[case.tail] and not reader.mapping()[case.quiet]
        try:
            case.release_plan(reader)
        except delivery.Blocked as problem:
            assert str(problem) == "unsettled obligation"
        else:
            raise AssertionError("pending release")
        with stores.rehearsal(layout) as origin:
            case.archive(layout, origin)
            reader = case.select()
            expected = case.compare(reader)
            case.gaps(reader)
            # Fresh producer connection and consumer reconstructed from the frozen documents.
            case.expected = evidence.Population(**json.loads(encode(vars(case.expected))))
            case.decisions = json.loads(encode(case.decisions))
            with closing(sqlite3.connect(case.owner.top / "custody.sqlite")) as db, patch.object(case.owner, "db", db):
                db.row_factory = sqlite3.Row
                case.book = session_commits.Commits(case.owner, case.shop.authority, case.shop.services)
                assert case.compare(case.read()) == expected
                assert case.compare(case.select()) == expected
                restored = BytesIO()
                archive.Reader(layout, origin, origin.reader, case.authority).restore(case.archive_request, restored)
                assert restored.getvalue() == case.owner.verify(case.beta, materialize=True)
            case.book = case.shop.book
            counts = expected[1]
            cached = case.correction(case.read())
            old = case.prefix.view.permissions[case.beta, "public"]
            withdrawal = case.fact("CutWithdrawn", cut=case.beta, access="public", previous=old,
                                   permission=2, authority=capture.opaque())
            case.prefix = case.owner.journal.append(withdrawal, expect=case.prefix.head)
            with gap():
                cached.revision(case.revision)
            latest = case.select()
            assert latest.occurrence(case.beta)["visibility"] == "withdrawn"
            assert latest.occurrence(case.denied)["visibility"] == "held"
            counts["afterCorrection"] = latest.coverage()["history"]["occurrences"]
            counts["mergeAttempts"] = merged
            return counts


if __name__ == "__main__":
    # Refuse to ask even for the two empty listings outside the documented fresh layout.
    import artifacts
    home = Path(os.environ["HOME"])
    root = home.parent
    paths = dict(HOME="home", XDG_STATE_HOME="state", XDG_CACHE_HOME="cache", XDG_CONFIG_HOME="config",
                 XDG_DATA_HOME="data", TMPDIR="tmp", ITL_ORIGINALS_HOME="archive", ITL_ORIGINALS_CACHE="lists",
                 ITL_TRANSFERS_HOME="transfers", ITL_WORK_HOME="journals")
    if (not __debug__ or not root.name.startswith("occurrence-check-") or not root.is_absolute()
            or any(Path(os.environ.get(k, "")).resolve() != root / v for k, v in paths.items())
            or os.environ.get("ITL_ORIGINALS_STORE") != "dir:" + str(root / "store")
            or os.environ.get("ITL_HOOKS") != "off" or os.environ.get("ITL_ORIGINALS_UPLOAD") != "manual"):
        raise SystemExit("Use the disposable occurrence exercise layout.")
    for access in artifacts.BUCKETS:
        assert not list(artifacts.store_for(access).list(""))
        print(access, 0)
    print(json.dumps(exercise(), sort_keys=True))
