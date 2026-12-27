"""Invented v1 observations and disposable local custody. No programs or external authority."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import JOURNAL, LINE, encoded, key
from factory.services import session_events as events, session_journal, session_occurrences as evidence
from factory.services.session_capture import Frozen
from factory.services.session_history import Incomplete, digest, encode
from factory.services.session_redaction import Seal
from factory.services import session_archive, session_capture, session_commits, session_redaction, session_release
from factory.test_session_events import REPO, REVISION, VISIBLE, ref, say, target, request, attempt, receipt

EARLY, CHILD, PRIMARY, EQUAL, TAIL, SILENT, DENIED = map(ref, range(2, 15, 2))


class Example:
    def __init__(self):
        self.events, self.reads = [], []
        self.expected = evidence.Population()
        self.observe(1, 101)
        self.observe(3, 111, parent=101)
        self.observe(5, 101, previous=EARLY)
        self.observe(7, 102)
        pins = [dict(cut=cut, activity=ref(801), basis="unknown", authors=[]) for cut in (PRIMARY, EQUAL)]
        self.events.extend([say(21, "CutBindingPrepared", attempt=ref(51), revision=REVISION, change=ref(52), pins=pins),
                            say(22, "CutGitObserved", attempt=ref(51), revision=REVISION,
                                landing="c"*40, line=REVISION, outcome="accepted")])
        accepted, = events.replay(REPO, self.events).joins()
        self.binding = accepted["id"]
        where = target(24, 1, cut=EQUAL, access="public", encoding="release", purpose="read")
        self.events.extend([accepted, *request(24, self.binding, where), attempt(26, 25, where),
                            receipt(27, 25, 26, where)])
        self.observe(9, 101, previous=PRIMARY)
        self.observe(11, 103)
        self.observe(13, 104)

        self.expected.revisions[REVISION] = dict(identity=key("protected"),
            members=[[EARLY, None], [CHILD, EARLY], [PRIMARY, None], [EQUAL, None]])
        self.expected.attempts[ref(51)] = dict(revision=REVISION, request=key("writer"))
        page = dict(title="Example", note="", policy=1, status="ended", approval=digest(b"approved"),
                    gzipBytes=0, brief=None)
        grant = dict(id="neighbor", sha256=digest(VISIBLE), bytes=len(VISIBLE), url=None,
                     metadata=digest(encode(page)), receipt=ref(27))
        self.decisions = {EQUAL: dict(authority=ref(624), disposition="eligible", grant=grant, page=page),
                          DENIED: dict(authority=ref(701), disposition="held"),
                          SILENT: dict(authority=ref(702), disposition="private")}
        self.members = [dict(cut=PRIMARY, parent=None, role="primary"), dict(cut=EQUAL, parent=None, role="primary"),
                        dict(cut=EARLY, parent=None, role="retained"), dict(cut=CHILD, parent=EARLY, role="retained")]
        self.accepted = dict(binding=self.binding, preparation=ref(21), attempt=ref(51), writerAttempt=ref(51),
                             writerEvent=ref(21), outcome=ref(22), landing="c"*40)

    def observe(self, n, stream, *, parent=None, previous=None):
        body = b"x" * n
        seal = Seal(REPO, ref(2000 + (parent or stream)), ref(stream), 1, ref(3000+n), n, previous, ref(n),
                    ref(n+1), ref(201), ref(202), ref(203), len(VISIBLE), digest(VISIBLE))
        self.record(seal, "child" if parent else "main", body)

    def record(self, seal, role, body):
        self.events.extend(seal.events(occurred="2026-12-27T00:00:00.000Z", actor=dict(kind="unknown")))
        self.expected.observe(Frozen(seal.stream, seal.session, role, seal), "claude-code", body, key(seal.cut))

    def inputs(self):
        view = events.replay(REPO, self.events)
        prefix = session_journal.Prefix(digest(encode(self.events)), len(self.events), view)
        detail = dict(identity=key("protected"), members=self.members, accepted=self.accepted)
        doc = dict(form=1, repo=REPO, line=REVISION, head=prefix.head, seq=prefix.seq, prefix=prefix.digest(),
                   journal="d"*40, providers={}, blocked={}, sources={cut: key(source) for cut, source in self.expected.sources.items()},
                   revisions={REVISION: detail},
                   attempts={ref(51): dict(revision=REVISION, request=key("writer"),
                                           status="accepted", preparation=ref(21))})
        self.pin = evidence.Pin(REPO, REVISION, prefix.head, prefix.seq, prefix.digest(), doc["journal"],
                                key("policy"), key(vars(self.expected)), key(self.decisions),
                                digest(encode(doc)), key("custody"))
        return dict(pin=self.pin, current=lambda: self.pin, prefix=prefix.export(), supplement=encode(doc),
                    expected=self.expected, decisions=self.decisions, read=self.read)

    def open(self):
        return evidence.Reader(**self.inputs())

    def read(self, sha):
        self.reads.append(sha)
        return VISIBLE

    def prepared(self):
        data = next(e for e in self.events if e["kind"] == "CutBindingPrepared")["data"]
        return {name: value for name, value in data.items() if name != "repo"}

    def second_attempt(self, *, pins=None):
        """A refused request of the same revision. PINS is what its own preparation says in the journal."""
        first = self.prepared()
        self.events.extend([say(41, "CutBindingPrepared", **dict(first, attempt=ref(53), pins=pins or first["pins"])),
                            say(42, "CutGitObserved", attempt=ref(53), revision=REVISION, outcome="refused")])
        self.expected.attempts[ref(53)] = dict(revision=REVISION, request=key("second"))
        return dict(revision=REVISION, request=key("second"), status="refused", preparation=ref(41))

    def changed(self, edit):
        """The supplement and its pin agree with each other, and still say something else than the evidence."""
        inputs = self.inputs()
        doc = json.loads(inputs["supplement"])
        edit(doc)
        self.pin = replace(self.pin, supplement=digest(encode(doc)))
        return dict(inputs, pin=self.pin, supplement=encode(doc))


class Occurrences(unittest.TestCase):
    def test_exact_primary_and_retained_edges_survive_independent_restart(self):
        case = Example()
        reader = case.open()
        before = reader.revision(REVISION)
        self.assertEqual(before["members"], case.members)
        self.assertEqual(before["accepted"], case.accepted)
        self.assertEqual(len(before["trace"]["bindings"]), 2)
        self.assertEqual(reader.mapping()[CHILD], [dict(revision=REVISION, parent=EARLY, role="retained")])
        self.assertEqual(len(reader.inventory()["commits"]), 4)
        before["members"].clear()
        self.assertEqual(reader.revision(REVISION), case.open().revision(REVISION))

    def test_same_primary_prefix_cannot_replace_the_protected_supplement(self):
        case = Example()
        frozen = case.inputs()
        for bad in (None, b"", frozen["supplement"] + b" "):
            with self.assertRaises(Incomplete):
                evidence.Reader(**dict(frozen, supplement=bad))
        case.expected.sources.pop(EARLY)
        with self.assertRaises(Incomplete):
            evidence.Reader(**frozen)
        self.assertFalse(case.reads)

    def test_new_supplement_pin_cannot_hide_omissions_or_substitutions(self):
        for damage in (lambda c: c.members.pop(2),
                       lambda c: c.members[2].update(cut=EQUAL),
                       lambda c: c.members[3].update(parent=PRIMARY),
                       lambda c: c.members[2].update(role="primary"),
                       lambda c: c.accepted.update(writerEvent=ref(44)),
                       lambda c: c.accepted.update(attempt=ref(55)),
                       lambda c: c.accepted.update(binding=ref(77)),
                       lambda c: c.expected.sources[EARLY].update(seal=key("substitute")),
                       lambda c: c.expected.sources.pop(EARLY)):
            case = Example()
            damage(case)
            with self.assertRaises(Incomplete):
                case.open()
            self.assertFalse(case.reads)

    def test_unbound_equal_and_child_evidence_never_supplies_authority(self):
        case = Example()
        reader = case.open()
        self.assertEqual(reader.release_inputs()["decisions"], dict(
            pending=[EARLY, PRIMARY, TAIL], eligible=[EQUAL], private=[CHILD, SILENT], denied=[DENIED]))
        for cut, kind in [(SILENT, "uncommitted"), (TAIL, "tail")]:
            self.assertEqual(reader.occurrence(cut)["kind"], kind)
            self.assertEqual(reader.mapping()[cut], [])
        self.assertEqual(reader.coverage()["custody"], dict(unauthorized=7))
        for cut in (SILENT, TAIL, CHILD, EARLY, PRIMARY, DENIED):
            case = Example()
            case.decisions[cut] = deepcopy(case.decisions[EQUAL])
            with self.assertRaises(Incomplete):
                case.open()
            self.assertFalse(case.reads)

    # guards: esc-c93a07691bcb42a491eb86bbe52a9d31
    def test_historical_read_checks_the_exact_receipt_and_final_current_pin(self):
        for field, wrong in (("authority", ref(625)), ("receipt", "legacy-verified"), ("metadata", key("stale"))):
            case = Example()
            row = case.decisions[EQUAL]
            (row if field == "authority" else row["grant"])[field] = wrong
            with self.assertRaises(Incomplete):
                case.open()
            self.assertFalse(case.reads)
        case = Example()
        reader = case.open()
        copy = json.loads(reader.approved_history())
        self.assertEqual(copy.keys(), {"form", "supplement", "retained", "history"})
        self.assertEqual((copy["supplement"], copy["retained"]), (case.pin.supplement, {REVISION: 2}))
        self.assertEqual(len(copy["history"]["objects"]), 1)
        self.assertEqual(case.reads, [digest(VISIBLE)])

        def move(sha):
            case.pin = replace(case.pin, policy=key("moved"))
            return VISIBLE

        with self.assertRaises(Incomplete):
            evidence.Reader(**dict(case.inputs(), read=move)).approved_history()

    def test_withdrawal_invalidates_all_cached_answers_and_preserves_denial(self):
        case = Example()
        cached = case.open()
        case.events.append(say(29, "CutWithdrawn", cut=EQUAL, access="public", permission=2,
                               previous=ref(24), authority=ref(702)))
        current = case.open()
        for lookup in (cached.mapping, cached.coverage, cached.approved_history, cached.inventory,
                       cached.release_inputs, lambda: cached.revision(REVISION), lambda: cached.occurrence(EQUAL)):
            with self.assertRaises(Incomplete):
                lookup()
        self.assertEqual(current.occurrence(EQUAL)["visibility"], "withdrawn")
        self.assertEqual(current.occurrence(DENIED)["visibility"], "held")
        self.assertFalse(case.reads)

    def test_correction_does_not_move_the_original_binding(self):
        case = Example()
        before = case.open().revision(REVISION)
        view = events.replay(REPO, case.events)
        seal = Seal(previous=None, revises=None, **view.cut(EQUAL))
        case.record(replace(seal, cut=ref(76), digest=digest(b"changed"), revises=EQUAL), "main", b"x"*7)
        current = case.open()
        self.assertEqual(current.revision(REVISION), before)
        self.assertEqual(current.occurrence(ref(76))["revises"], EQUAL)
        self.assertEqual(current.occurrence(ref(76))["visibility"], "pending")
        self.assertEqual(current.mapping()[ref(76)], [])
        self.assertEqual(current.mapping()[EQUAL][0]["revision"], REVISION)

    def refused(self, case, inputs, state=None):
        with self.assertRaises(Incomplete) as found:
            evidence.Reader(**inputs)
        if state:
            self.assertEqual(str(found.exception), state)
        self.assertFalse(case.reads)

    def test_every_attempt_in_the_journal_is_in_the_supplement(self):
        case = Example()
        row = case.second_attempt()
        reader = evidence.Reader(**case.changed(lambda doc: doc["attempts"].update({ref(53): row})))
        self.assertEqual(reader.revision(REVISION)["attempts"], {ref(51): "accepted", ref(53): "refused"})
        self.assertEqual(reader.revision(REVISION)["accepted"]["attempt"], ref(51))

        case = Example()
        case.second_attempt()
        del case.expected.attempts[ref(53)]
        self.refused(case, case.inputs(), "unknown attempt")
        case = Example()
        row = case.second_attempt(pins=case.prepared()["pins"][:1])
        self.refused(case, case.changed(lambda doc: doc["attempts"].update({ref(53): row})))

    # guards: esc-3917016d1b4d4c589e085056a5fd8561
    def test_a_supplement_that_agrees_only_with_itself_is_refused(self):
        def other_status(doc):
            doc["attempts"][ref(51)]["status"] = "satisfied"

        def no_binding(doc):
            del doc["revisions"][REVISION]["accepted"]

        def no_blocks(doc):
            del doc["blocked"]

        def no_providers(doc):
            del doc["providers"]

        for edit in (other_status, no_binding, no_blocks, no_providers):
            case = Example()
            self.refused(case, case.changed(edit))
        for field, value in (("line", "e"*40), ("head", key("other")), ("seq", 3), ("repo", ref(9)), ("form", 2)):
            case = Example()
            with self.subTest(field=field):
                self.refused(case, case.changed(lambda doc: doc.update({field: value})), "mixed selection")

    def test_one_cut_cannot_stand_for_two_complete_inputs(self):
        case = Example()
        seal = Seal(previous=None, revises=None, **events.replay(REPO, case.events).cut(SILENT))
        frozen, descriptor = Frozen(seal.stream, seal.session, "main", seal), key(seal.cut)
        case.expected.observe(frozen, "claude-code", b"x"*seal.boundary + b"half", descriptor)
        with self.assertRaisesRegex(Incomplete, "changed complete input"):
            case.expected.observe(frozen, "claude-code", b"y"*seal.boundary, descriptor)

    def test_a_child_needs_a_parent_of_its_own_session(self):
        # Here also the independent expectation is wrong. The sessions in the journal still say so.
        for parent, state in ((EQUAL, "foreign parent"), (None, "missing parent")):
            case = Example()
            case.members[3]["parent"] = parent
            case.expected.revisions[REVISION]["members"][1] = [CHILD, parent]
            case.expected.revisions[REVISION]["members"].sort(key=lambda m: (m[0], m[1] or ""))
            self.refused(case, case.inputs(), state)

    def test_an_unlanded_rewrite_gives_no_membership(self):
        case = Example()
        rev = "9"*40
        case.events.append(say(41, "CutBindingPrepared", **dict(case.prepared(), attempt=ref(53), revision=rev)))
        case.expected.attempts[ref(53)] = dict(revision=rev, request=key("second"))
        case.expected.revisions[rev] = deepcopy(case.expected.revisions[REVISION])

        def private(doc):
            doc["attempts"][ref(53)] = dict(revision=rev, request=key("second"), status="private", preparation=ref(41))
            doc["revisions"][rev] = dict(identity=key("protected"), members=case.members)

        reader = evidence.Reader(**case.changed(private))
        self.assertIsNone(reader.revision(rev)["accepted"])
        self.assertEqual(len(reader.revision(rev)["members"]), 4)
        self.assertEqual({edge["revision"] for edges in reader.mapping().values() for edge in edges}, {REVISION})

    def test_a_hold_in_the_journal_is_no_pending_decision(self):
        case = Example()
        where = target(31, 1, cut=PRIMARY, access="public", encoding="release", purpose="read",
                       descriptor=ref(331), representation=ref(332))
        held, _ = request(31, case.binding, where)
        held["data"]["allow"] = False
        case.events.append(held)
        reader = case.open()
        self.assertEqual(reader.occurrence(PRIMARY)["visibility"], "held")
        self.assertIn(PRIMARY, reader.release_inputs()["decisions"]["denied"])

    def test_authority_is_asked_until_the_end_of_every_answer(self):
        names = ("mapping", "coverage", "inventory", "approved_history", "release_inputs", "revision", "occurrence")
        for name in names:
            case = Example()
            inputs = case.inputs()
            calls, limit = [0], [None]

            def current():
                calls[0] += 1
                return case.pin if limit[0] is None or calls[0] < limit[0] else replace(case.pin, policy=key("moved"))

            reader = evidence.Reader(**dict(inputs, current=current))
            args = dict(revision=(REVISION,), occurrence=(EQUAL,)).get(name, ())
            calls[0] = 0
            getattr(reader, name)(*args)
            limit[0] = calls[0]
            self.assertGreater(limit[0], 1)
            calls[0] = 0
            with self.subTest(name=name), self.assertRaises(Incomplete):
                getattr(reader, name)(*args)

    # guards: esc-2cc36bc9eea44327bd23f3a56b32eb53
    def test_nobody_asked_is_not_the_same_as_decided_pending(self):
        case = Example()
        case.decisions[PRIMARY] = dict(authority=ref(703), disposition="pending")
        reader = case.open()
        said = {cut: reader.occurrence(cut) for cut in (EARLY, PRIMARY, EQUAL, SILENT, DENIED)}
        self.assertEqual({cut: row["releaseDecision"] for cut, row in said.items()},
                         {EARLY: None, PRIMARY: "pending", EQUAL: "eligible", SILENT: "private", DENIED: "held"})
        self.assertEqual((said[EARLY]["visibility"], said[PRIMARY]["visibility"]), ("pending", "pending"))

    def test_release_and_archive_never_drop_a_retained_member(self):
        case = Example()
        reader = case.open()
        given = dict(base="8"*40, revisions=[REVISION], approvals={EQUAL: {}}, origin="replacement", generation=1,
                     staging=[], jobs={}, workspaces=[])
        session = events.replay(REPO, case.events).cut(EQUAL)["session"]
        with self.assertRaisesRegex(Incomplete, "alias changed"):
            reader.release_census(aliases={session: "somebody"}, **given)
        with self.assertRaisesRegex(Incomplete, "incomplete release selection"):
            reader.release_census(aliases={session: "neighbor"}, **dict(given, approvals={}))
        census = reader.release_census(aliases={session: "neighbor"}, **given)
        plan = SimpleNamespace(revisions=[REVISION])
        with patch.object(session_release, "freeze", return_value=plan), \
                self.assertRaisesRegex(Incomplete, "unsupported retained release"):
            reader.freeze_release(None, census, digest(census))
        # A request for the retained cut that names the binding of the commit's other pins.
        subject = dict(target=dict(cut=EARLY), binding=case.binding)
        with patch.object(session_archive, "_subject", return_value=subject), \
                self.assertRaisesRegex(Incomplete, "missing original archive binding"):
            reader.archive_source(None, ref(1), self.fail, None)


class Journal:
    """The rules of the real journal, held in memory in place of the itl program."""

    def __init__(self):
        self.repo, self.rows = REPO, []
        self.prefix = session_journal.Prefix(digest(encode([])), 0, events.replay(REPO, []))

    def read(self):
        return self.prefix

    def append(self, *rows, expect=None):
        if expect and expect != self.prefix.head:
            raise events.Conflict("journal moved")
        view = events.replay(REPO, [*self.rows, *rows])
        self.rows = list(view.events.values())
        self.prefix = session_journal.Prefix(digest(encode(self.rows)), len(self.rows), view)
        return self.read()


class Writer:
    """Stands in for Git and the commit writer: candidates, requests, receipts and one line."""

    def __init__(self, workspace):
        self.root, self.directory = workspace, workspace / ".git" / "writer"
        self.commits, self.requests, self.receipts, self.refused = {}, {}, {}, set()
        self.refs = {LINE: "0"*40, JOURNAL: "0"*40}
        self.record = SimpleNamespace(answer_to=lambda attempt: attempt in self.refused)

    def ref(self, name):
        if name in (LINE, JOURNAL):
            return self.refs[name]

    def retired_attempt(self, attempt):
        return self.requests.get(attempt)

    def saved_attempt(self, attempt):
        return self.requests[attempt]

    def receipt(self, submission):
        return self.receipts.get(submission)

    def settle_before_retry(self):
        pass

    def reachable(self, revision):
        found = {revision}
        for parent in self.commits.get(revision, {}).get("parents", ()):
            found |= self.reachable(parent)
        return found

    def ancestor(self, old, new):
        return old in self.reachable(new)

    def call(self, command, option, form, revision):
        commit = self.commits[revision]
        return (commit["message"] if form == "--format=%B" else " ".join(commit["parents"])).encode()

    def request(self, submission, expected, revision, *, attempt, producer, policy, **_):
        row = dict(submission=submission, before=expected, candidate=revision, attempt=attempt, producer=producer,
                   policy=policy, parents=self.commits[revision]["parents"], tree=key(revision))
        return self.requests.setdefault(attempt, row)

    def accept(self, attempt, members=()):
        request = self.requests[attempt]
        revision = request["candidate"]
        descriptor = key(["landing", attempt])[:40]
        self.commits[descriptor] = dict(parents=[self.refs[JOURNAL]], message="")
        self.receipts[request["submission"]] = dict(
            state="accepted", attempt=attempt, candidate=revision, parents=request["parents"], tree=request["tree"],
            before=request["before"], after=revision, descriptor=descriptor, evidence=dict(sessionMembers=dict(members)))
        self.refs.update({LINE: revision, JOURNAL: descriptor})


class Unsynced(sqlite3.Connection):
    """Nothing in these tests outlives them, so no database waits for the disk, whatever it asks for."""

    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        super().execute("PRAGMA synchronous=OFF")
        super().execute("PRAGMA journal_mode=MEMORY")

    def execute(self, sql, *args):
        return super().execute("SELECT 1" if sql.startswith("PRAGMA synchronous") else sql, *args)


def line(text):
    return encode(dict(type="user", message=dict(role="user", content=text))) + b"\n"


class Local(unittest.TestCase):
    """The real capture, custody, preparation, recovery and freeze. Only the two outside programs are stand-ins.

    The exercise in session_occurrence_fixture.py does the same with the real ones. Each scenario writes the members
    that it expects down by itself."""

    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = session_journal._environment(top)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        for access in session_commits.artifacts.BUCKETS:
            self.assertFalse(list(session_commits.artifacts.store_for(access).list("")))
        connect = sqlite3.connect
        self.enterContext(patch.object(sqlite3, "connect", lambda *a, **k: connect(*a, **k, factory=Unsynced)))
        self.enterContext(patch.object(os, "fsync", lambda _: None))
        self.enterContext(patch.object(session_commits.Commits, "_after", lambda *_: []))
        self.enterContext(patch.object(session_commits.writer_checks, "Evidence",
                                       lambda *_: SimpleNamespace(policy=lambda revision: self.writer_policy)))
        self.enterContext(patch.object(session_commits.checkpoint, "outgoing_commits", self.outgoing))
        self.writer_policy = "policy-1"
        policy = session_redaction.Policy(ref(990), ref(991), (), "", secrets.token_bytes(32), frozenset(), frozenset())
        self.state = session_redaction.State(policy, frozenset(), frozenset())
        self.journal = Journal()
        self.owner = session_capture.Captures(top, self.journal, lambda: self.state, excluded=("consultation",))
        self.git = Writer(self.owner.workspace)
        self.addCleanup(self.owner.db.close)
        self.book = session_commits.Commits(self.owner, self.git, None)
        self.expected = evidence.Population(excluded=("consultation",))
        self.decisions = {}
        self.main = self.put("alpha.jsonl", line("first"))

    def outgoing(self, services, revision, bases):
        return sorted(self.git.reachable(revision) - self.git.reachable(bases[0]) - {"0"*40})

    def put(self, name, body):
        path = self.owner.providers.claude / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        return path

    def append(self, path, text):
        path.write_bytes(path.read_bytes() + line(text))

    def observe(self):
        """The auditor takes the inventory and the bytes before the producer does."""
        files = self.owner.providers.list()
        raw = {name: item.path.read_bytes() for name, item in files.items()}
        cuts = {}
        for row in self.owner.reconcile():
            descriptor, = self.owner.db.execute("SELECT descriptor FROM sealed WHERE cut=?", (row.seal.cut,)).fetchone()
            self.expected.observe(row, "claude-code", raw[row.name], descriptor)
            cuts[row.session, row.role] = row.seal.cut
        for name, item in files.items():
            if item.restricted:
                self.expected.original(name, item.session, item.role, raw[name])
        return cuts

    def intend(self, *, private=False, carry=None, parents=None, producer="alpha"):
        """What prepare() saves before it asks the writer, with the real choice of pins and retained cuts."""
        pins, links, retained = self.book._freeze(self.owner.reconcile(producer=producer), producer, carry)
        number = len(self.git.commits) + 1
        revision, parents = f"{number:040x}", parents or [self.git.ref(LINE)]
        message = session_commits._message("Example", list(dict.fromkeys((sid, sha) for sid, sha, _ in links)))
        self.git.commits[revision] = dict(parents=parents, message=message)
        detail = dict(revision=revision, parents=parents, paths=[], maker=producer, origin={}, change=ref(700+number),
                      nativeChange="", pins=pins, links=links, retained=retained, policy=self.writer_policy)
        with self.owner.db as db:
            db.execute("INSERT INTO preparations VALUES(?,?,?)", (revision, encoded(detail), key(detail)))
            attempt = self.book._prepare_event(detail, dict(submission="commit/" + key(revision), private=private,
                                                            expected=self.git.ref(LINE)))
        self.owner.flush()
        return revision, attempt

    def commit(self, members, *, land=True, **options):
        request = self.book.request(self.intend(**options)[1])
        self.expected.prepare(self.book, request, members)
        if land:
            self.git.accept(request["attempt"])
            self.book.recover()
        return request

    def open(self):
        pin, prefix, supplement = evidence.freeze(self.book, self.expected, self.decisions)
        return evidence.Reader(pin, lambda: evidence.witness(self.book, pin, self.expected, self.decisions),
                               prefix, supplement, self.expected, self.decisions, self.fail)

    def rewrite(self):
        """The child stands still and gets two parents. After the landing it goes on, and a session ends silently."""
        child = self.put("alpha/subagents/child.jsonl", line("child"))
        cuts = self.observe()
        self.first, self.kid = cuts["alpha", "main"], cuts["alpha", "child"]
        before = [(self.first, None), (self.kid, self.first)]
        self.one = self.commit(before, land=False, private=True)["candidate"]
        self.append(self.main, "two")
        self.second = self.observe()["alpha", "main"]
        self.members = [*before, (self.second, None), (self.kid, self.second)]
        self.two = self.commit(self.members, carry=self.one)["candidate"]
        self.append(child, "later")
        self.put("quiet.jsonl", line("silent"))
        self.quiet = self.observe()["quiet", "main"]

    # guards: esc-42179ea688144cb9875ae77e6ee2a0db
    def test_example_transfers_only_the_accepted_occurrence_under_the_write_fence(self):
        from factory import session_occurrence_fixture as example
        from factory.test_session_archive import layout

        with patch.object(example, "Checkout", return_value=SimpleNamespace(book=self.book)):
            case = example.Scene(self.owner, self.state)
        self.expected = case.expected
        seen = case.observe()
        case.first, case.first_child = seen[example.ALPHA, "main"], seen[example.ALPHA, "child"]
        case.quiet, case.beta = seen["alpha", "main"], seen[example.BETA, "main"]
        case.revision = self.commit([(case.beta, None)], producer=example.BETA)["candidate"]
        self.append(case.neighbor, "after acceptance")
        case.tail = case.observe()[example.BETA, "main"]
        case.prefix = self.journal.read()
        bound = case.prefix.view.required(case.revision)["binding"]

        with example.stores.rehearsal(layout()) as origin, patch.object(self.owner, "guard", wraps=self.owner.guard) as guard:
            def observe_fence(phase, verb, kind):
                if (verb, kind) == ("PUT", "current"):
                    if phase == "before":
                        guard.reset_mock()
                    else:
                        guard.assert_called()
            origin.hook = observe_fence
            case.archive(layout(), origin)
            self.assertEqual(origin.counts["PUT current"], 1)
            self.assertEqual(origin.counts["PUT receipts"], 1)

        view = self.journal.read().view
        grant = view.events[view.permissions[case.beta, "ordinary"]]["data"]
        self.assertEqual(grant["binding"], bound)
        self.assertEqual(view.status(case.beta, "ordinary"), "verified")
        self.assertEqual(view.status(case.tail, "ordinary"), "unauthorized")
        self.assertEqual(len(view.receipts), 1)

    def test_a_rewrite_keeps_every_member_with_its_parent(self):
        self.rewrite()
        reader = self.open()
        answer = reader.revision(self.two)
        self.assertCountEqual([(m["cut"], m["parent"]) for m in answer["members"]], self.members)
        self.assertEqual(len(self.journal.read().view.required(self.two)["pins"]), 2)
        self.assertEqual({edge["parent"] for edge in reader.mapping()[self.kid]}, {self.first, self.second})
        self.assertIsNone(reader.revision(self.one)["accepted"])
        self.assertEqual((reader.mapping()[self.quiet], reader.occurrence(self.quiet)["archive"]), ([], "unauthorized"))

    def both_refuse(self, reader):
        """Neither the open reader nor a new selection may answer."""
        for ask in (lambda: reader.revision(self.two), self.open):
            with self.assertRaises(Incomplete):
                ask()

    def test_custody_that_does_not_match_the_expectation_is_a_gap(self):
        self.put("alpha/tool-results/one.txt", b"old output")
        self.observe()
        self.put("alpha/tool-results/one.txt", b"new output")
        self.rewrite()
        reader = self.open()
        answer = reader.revision(self.two)
        db = self.owner.db
        for damage in ("INSERT INTO inputs VALUES('unknown','alpha','helper',1,'x',NULL)",
                       "UPDATE inputs SET role='helper' WHERE role='child'",
                       "INSERT INTO owed VALUES('x',1,'y')",
                       "INSERT INTO originals VALUES('unknown',1,'x',NULL,x'00')",
                       "UPDATE originals SET suffix=x'00' WHERE suffix=CAST('old output' AS BLOB)",
                       "INSERT INTO sealed SELECT 'unknown',name,'unknown',session,stream,seal,scanner,generation "
                       f"FROM sealed WHERE cut='{self.quiet}'",
                       f"DELETE FROM sealed WHERE cut='{self.first}'",
                       "INSERT INTO preparations VALUES('unknown','{}','x')",
                       "UPDATE attempts SET recorded='x' WHERE outcome IS NOT NULL"):
            db.execute("SAVEPOINT damage")
            try:
                db.execute(damage)
                with self.subTest(damage=damage[:60]):
                    self.both_refuse(reader)
            finally:
                db.execute("ROLLBACK TO damage")
                db.execute("RELEASE damage")
        self.assertEqual(reader.revision(self.two), answer)

    def test_missing_segments_are_a_gap_also_outside_every_commit(self):
        self.rewrite()
        reader = self.open()
        for cut in (self.quiet, self.first):
            row = self.owner.db.execute("SELECT * FROM sealed WHERE cut=?", (cut,)).fetchone()
            path = self.owner.store.stream(row["stream"]) / "cuts" / row["descriptor"]
            path.rename(path.with_suffix(".held"))
            with self.subTest(segments=cut):
                self.both_refuse(reader)
            path.with_suffix(".held").rename(path)
        self.assertEqual(len(reader.revision(self.two)["members"]), 4)

    def test_a_selection_needs_the_whole_independent_expectation(self):
        self.rewrite()
        for number, change in enumerate((
                lambda e: setattr(e, "excluded", ()),
                lambda e: e.sources[self.quiet].update(seal=key("other")),
                lambda e: e.sources[self.quiet].update(descriptor="other"),
                lambda e: e.revisions[self.two]["members"].pop(),
                lambda e: e.revisions[self.two].update(identity=key("other")),
                lambda e: e.revisions.pop(self.one),
                lambda e: e.attempts.popitem())):
            kept, self.expected = self.expected, deepcopy(self.expected)
            change(self.expected)
            with self.subTest(change=number), self.assertRaises(Incomplete):
                self.open()
            self.expected = kept
        self.open()

    def ends_the_reader(self, *moves):
        """Each move builds on the ones before it. The last one may also stop every later selection."""
        for move in moves:
            reader = self.open()
            move()
            with self.subTest(move=move.__name__), self.assertRaisesRegex(Incomplete, "stale"):
                reader.revision(self.two)

    def test_a_moved_decision_policy_or_expectation_ends_an_open_reader(self):
        self.rewrite()

        def decide():
            self.decisions[self.quiet] = dict(authority=ref(702), disposition="held")

        def withdraw():
            self.state = replace(self.state, withdrawn=frozenset({self.first}))

        def edition():
            self.state = replace(self.state, policy=replace(self.state.policy, edition=ref(77)))

        def expect():
            self.expected.excluded = ("consultation", "another")

        self.ends_the_reader(decide, withdraw, edition, expect)

    def test_a_moved_line_journal_or_custody_ends_an_open_reader(self):
        self.rewrite()

        def landing():
            self.git.commits["f"*40] = dict(parents=[self.git.ref(LINE)], message="")
            self.git.refs[LINE] = "f"*40

        def custody():
            self.owner.db.execute("UPDATE attempts SET intent=intent || ' '")

        def journal():
            self.journal.append(say(902, "CutGap", stream=ref(901), generation=1, reason="incomplete"))

        self.ends_the_reader(landing, custody, journal)

    def test_git_and_the_journal_must_tell_the_same_outcome(self):
        cut = self.observe()["alpha", "main"]
        request = self.commit([(cut, None)], land=False)
        self.git.accept(request["attempt"])
        with self.assertRaisesRegex(Incomplete, "missing journal outcome"):
            self.open()  # Git is ahead until the producer recovers
        self.book.recover()
        self.open()
        receipt_ = self.git.receipts[request["submission"]]
        for field, value in (("tree", key("other")), ("before", "e"*40), ("parents", ["e"*40]), ("candidate", "e"*40),
                             ("state", "satisfied"), ("after", "e"*40)):
            kept = receipt_[field]
            receipt_[field] = value
            with self.subTest(field=field), self.assertRaises(Incomplete):
                self.open()
            receipt_[field] = kept
        saved = self.git.requests[request["attempt"]]
        for field in ("producer", "policy", "submission"):
            kept, saved[field] = saved[field], "other"
            with self.subTest(field=field), self.assertRaises(Incomplete):
                self.open()
            saved[field] = kept
        self.git.commits[request["candidate"]]["message"] = "Example without its links"
        with self.assertRaises(Incomplete):
            self.open()

    def side_and_merge(self):
        cut = self.observe()["alpha", "main"]
        side = self.commit([(cut, None)], land=False)
        merge = self.commit([(cut, None)], land=False, parents=[self.git.ref(LINE), side["candidate"]])
        self.git.accept(merge["attempt"], members={side["candidate"]: side["attempt"]})
        self.git.refused.add(side["attempt"])
        self.book.recover()
        return cut, side, merge

    def test_a_side_request_that_a_merge_satisfies_keeps_both_attempts(self):
        cut, side, merge = self.side_and_merge()
        reader = self.open()
        answer = reader.revision(side["candidate"])
        self.assertEqual(answer["attempts"], {side["attempt"]: "refused"})
        self.assertEqual(answer["accepted"]["writerAttempt"], side["attempt"])
        self.assertNotEqual(answer["accepted"]["attempt"], side["attempt"])
        self.assertEqual({edge["revision"] for edge in reader.mapping()[cut]}, {side["candidate"], merge["candidate"]})

        members = self.git.receipts[merge["submission"]]["evidence"]["sessionMembers"]
        members[side["candidate"]] = merge["attempt"]
        with self.assertRaises(Incomplete):
            self.open()
        members[side["candidate"]] = side["attempt"]
        self.git.refused.clear()
        with self.assertRaisesRegex(Incomplete, "missing refusal"):
            self.open()

    # guards: esc-66869b3e1d14495c88a7a2d975d85904
    def test_a_superseded_attempt_without_a_request_stays_distinct(self):
        cut = self.observe()["alpha", "main"]
        revision, attempt = self.intend()  # interrupted before the writer was asked
        self.writer_policy = "policy-2"
        self.book.recover()
        fresh = self.commit([(cut, None)])["candidate"]
        with self.assertRaises(Incomplete):
            self.open()  # nobody has told the auditor of the first preparation
        self.expected.prepare(self.book, dict(candidate=revision, attempt=attempt), [(cut, None)])
        reader = self.open()
        self.assertEqual(reader.revision(revision)["attempts"], {attempt: "superseded"})
        self.assertIsNone(reader.revision(revision)["accepted"])
        self.assertEqual([edge["revision"] for edge in reader.mapping()[cut]], [fresh])
        self.assertNotIn(revision, reader.release_inputs()["coverage"])
        self.assertEqual(reader.coverage()["attempts"], dict(accepted=1, superseded=1))

        self.owner.db.execute("UPDATE attempts SET outcome=NULL WHERE id=?", (attempt,))
        with self.assertRaisesRegex(Incomplete, "unverified supersession"):
            self.open()  # still open, so the producer may yet send it
        self.owner.db.execute("UPDATE attempts SET outcome='superseded' WHERE id=?", (attempt,))
        self.git.requests[attempt] = dict(self.git.requests[self.expected_attempt(fresh)], attempt=attempt)
        with self.assertRaises(Incomplete):
            self.open()  # the writer did get it, only the answer was lost

    def expected_attempt(self, revision):
        return next(a for a, row in self.expected.attempts.items() if row["revision"] == revision)

    def publish(self, number, cut, revision):
        """An invented verifier's answer for one primary pin, under the rules of the real journal."""
        seal = self.owner.lookup(cut)
        where = target(number, 1, cut=cut, access="public", encoding="release", purpose="read",
                       representation=ref(number+4), length=seal.length, digest=seal.digest)
        binding = self.journal.read().view.required(revision)["binding"]
        granted = request(number, binding, where)
        self.journal.append(*granted, attempt(number+2, number+1, where), receipt(number+3, number+1, number+2, where))
        page = dict(title="Example", note="", policy=1, status="ended", approval=digest(b"approved"),
                    gzipBytes=0, brief=None)
        self.decisions[cut] = dict(authority=granted[0]["data"]["authority"], disposition="eligible", page=page,
                                   grant=dict(id=f"public-{number}", sha256=seal.digest, bytes=seal.length, url=None,
                                              metadata=digest(encode(page)), receipt=ref(number+3)))

    # guards: esc-4b9478d7136b42adabdac41f0e48b6de
    def test_a_new_policy_edition_holds_only_what_it_changes(self):
        self.put("beta.jsonl", line("beta"))
        beta = self.observe()["beta", "main"]
        old = self.commit([(beta, None)], producer="beta")["candidate"]
        self.publish(501, beta, old)
        self.assertEqual(self.open().occurrence(beta)["visibility"], "public")

        self.state = replace(self.state, policy=replace(self.state.policy, edition=ref(77)))
        self.append(self.main, "under the new edition")
        cuts = self.observe()  # beta is still active, so its new version belongs to this commit too
        alpha, later = cuts["alpha", "main"], cuts["beta", "main"]
        new = self.commit([(alpha, None), (later, None)])["candidate"]
        self.publish(601, alpha, new)
        reader = self.open()
        self.assertEqual(reader.occurrence(alpha)["visibility"], "public")
        said = reader.occurrence(beta)
        self.assertEqual((said["visibility"], said["releaseReason"], said["releaseDecision"]),
                         ("held", "policy changed", "eligible"))
        self.assertEqual((reader.occurrence(later)["revises"], reader.occurrence(later)["visibility"]), (beta, "pending"))
        self.assertEqual([edge["revision"] for edge in reader.mapping()[beta]], [old])
        self.assertNotIn(beta, reader.release_inputs()["decisions"]["eligible"])

    def test_current_edition_withdrawal_stops_an_approved_read(self):
        cut = self.observe()["alpha", "main"]
        revision = self.commit([(cut, None)])["candidate"]
        self.publish(501, cut, revision)
        cached = self.open()
        self.assertEqual(cached.occurrence(cut)["visibility"], "public")
        self.state = replace(self.state, withdrawn=frozenset({cut}))
        with self.assertRaisesRegex(Incomplete, "stale"):
            cached.approved_history()
        current = self.open()
        self.assertEqual(current.occurrence(cut)["releaseReason"], "withdrawn")
        self.assertEqual(current.release_inputs()["decisions"], {"denied": [cut]})
        self.assertEqual(json.loads(current.approved_history())["history"]["objects"], {})

    def approved_before_and_after_a_new_edition(self):
        """One session, committed and approved under two policy editions. Its bytes stay the same."""
        first = self.observe()["alpha", "main"]
        old = self.commit([(first, None)])["candidate"]
        self.publish(501, first, old)
        self.state = replace(self.state, policy=replace(self.state.policy, edition=ref(77)))
        second = self.observe()["alpha", "main"]
        self.assertEqual(self.owner.lookup(first).digest, self.owner.lookup(second).digest)
        new = self.commit([(second, None)])["candidate"]
        self.assertEqual(self.open().occurrence(first)["releaseReason"], "policy changed")
        self.publish(601, second, new)
        self.decisions[second]["grant"]["id"] = self.decisions[first]["grant"]["id"]
        return first, second, old, new

    # guards: esc-6fa0869ba661414ca6876d4e7fb7dd95
    def test_a_shared_address_keeps_the_old_and_new_decisions_separate(self):
        first, second, old, new = self.approved_before_and_after_a_new_edition()
        self.put("neighbor.jsonl", line("neighbor"))
        neighbor = self.observe()["neighbor", "main"]
        self.decisions[neighbor] = dict(authority=ref(711), disposition="private")
        reader = self.open()
        self.assertEqual([(reader.occurrence(cut)["visibility"], reader.occurrence(cut)["releaseReason"])
                          for cut in (first, second)], [("held", "policy changed"), ("held", "shared address held")])
        self.assertEqual([reader.occurrence(cut)["releaseDecision"] for cut in (first, second)], ["eligible"]*2)
        self.assertEqual([reader.revision(revision)["trace"]["state"] for revision in (old, new)], ["held"]*2)
        self.assertEqual(reader.occurrence(neighbor)["visibility"], "private")
        self.assertEqual(json.loads(reader.approved_history())["history"]["objects"], {})
        reader_mapping = reader.mapping()
        for previous in (None, "private"):
            self.decisions.pop(first, None)
            if previous:
                self.decisions[first] = dict(authority=ref(712), disposition=previous)
            current = self.open()
            self.assertEqual(current.occurrence(first)["releaseDecision"], previous)
            self.assertEqual(current.occurrence(second)["releaseReason"], "shared address held")
            self.assertEqual(current.occurrence(second)["releaseDecision"], "eligible")
            self.assertEqual(current.mapping(), reader_mapping)

    def test_the_same_bytes_approved_again_never_undo_a_withdrawal(self):
        first, second, _, _ = self.approved_before_and_after_a_new_edition()
        self.state = replace(self.state, withdrawn=frozenset({first}))
        reader = self.open()
        self.assertEqual([(reader.occurrence(cut)["visibility"], reader.occurrence(cut)["releaseReason"])
                          for cut in (first, second)], [("held", "withdrawn")]*2)
        self.assertEqual(json.loads(reader.approved_history())["history"]["objects"], {})

    # guards: esc-7e7846029d7c469190987ff7fab6feb9
    def test_a_killed_session_with_an_incomplete_last_record_is_accounted_for(self):
        self.main.write_bytes(line("first") + b'{"ty')
        self.put("quiet.jsonl", line("silent"))
        cuts = self.observe()
        revision = self.commit([(cuts["alpha", "main"], None)])["candidate"]
        reader = self.open()
        self.assertEqual(reader.occurrence(cuts["alpha", "main"])["pendingBytes"], 4)
        self.assertEqual(reader.occurrence(cuts["quiet", "main"])["pendingBytes"], 0)
        self.assertEqual(reader.coverage()["pendingBytes"], 4)
        self.assertEqual(len(reader.revision(revision)["members"]), 1)
        # The record is finished later. The earlier cut keeps its place and nothing is pending.
        self.main.write_bytes(line("first") + line("second"))
        self.observe()
        self.assertEqual(self.open().coverage()["pendingBytes"], 0)

    # guards: esc-3d18dd834a10469ebac308e44a0d3b46
    def test_a_file_that_nobody_captured_is_reported(self):
        self.observe()
        self.put("late.jsonl", line("late"))
        reader = self.open()
        self.assertEqual(reader.coverage()["providers"].get("unseen", 0), 1)
        self.observe()
        self.append(self.main, "more")
        found = self.open().coverage()["providers"]
        self.assertEqual((found.get("unseen", 0), found.get("changed", 0), found.get("covered", 0)), (0, 1, 1))

    # guards: esc-7bd39f50e43044cfb88e30f820e23d7b
    def test_a_local_outcome_must_agree_with_the_journal(self):
        cut = self.observe()["alpha", "main"]
        self.commit([(cut, None)])
        self.open()
        for wrong in ("'refused'", "'satisfied'", "NULL"):
            self.owner.db.execute(f"UPDATE attempts SET outcome={wrong}")
            with self.subTest(outcome=wrong), self.assertRaises(Incomplete):
                self.open()


if __name__ == "__main__":
    unittest.main()
