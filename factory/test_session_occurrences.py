"""Independently counted v1 observations. No files, processes or real authority."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.services import session_events as events, session_journal, session_occurrences as evidence
from factory.services.session_capture import Frozen
from factory.services.session_history import Incomplete, digest, encode
from factory.services.session_redaction import Seal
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
                   journal="d"*40, sources={cut: key(source) for cut, source in self.expected.sources.items()},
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
        self.assertEqual(len(json.loads(reader.approved_history())["objects"]), 1)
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


if __name__ == "__main__":
    unittest.main()
