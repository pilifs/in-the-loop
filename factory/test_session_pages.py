"""Page and history evidence on disposable, invented sources only."""
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import session_events, session_pages as pages, session_history
from factory.test_session_history import Example, FIRST, MAIN, OLD, REPO, REVISION, SECOND, TAIL, exchange, ref, say
from factory.test_session_views import accepted, pending_tail
from factory.services.session_history import Incomplete, digest, encode


HEAD = "journal-head-before-restore"


def streams(data):
    def records():
        for row in data.rows:
            fields = row.copy()
            del fields["commits"]
            yield fields

    return pages.Streams(iter(data.events), iter([OLD, FIRST, SECOND, REVISION]), records(),
                         ([r["occurrence"], rev] for r in data.rows for rev in r["commits"]),
                         ([key, dict(g, metadata=digest(encode(data.pages[key])))] for key, g in data.grants.items()),
                         ([key, p] for key, p in data.pages.items()), [data.pricing])


def expected(data):
    return pages.pin(REPO, REVISION, HEAD, len(data.events), streams(data))


class SessionPages(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.folder / "history"
        self.data = Example()
        self.selection = expected(self.data)

    def produce(self, width=256, **kwargs):
        return pages.produce(self.path, self.selection, lambda: self.selection, streams(self.data),
                             lambda key: BytesIO(self.data.objects[key]), page_bytes=width, **kwargs)

    def read(self, receipt, revision=FIRST, permit=accepted, **kwargs):
        return pages.read(self.path, receipt, lambda: self.selection, permit, revision=revision, **kwargs)

    def test_cold_read_preserves_three_layouts_and_the_original_revision(self):
        for layout, width in zip(("traces", "changes-traces", "llm-dlc-traces"), (69, 512, 4096)):
            data = self.data = Example(layout)
            data.advance(20, MAIN + TAIL, SECOND)
            old = data.open()
            self.selection = expected(data)
            self.assertEqual(self.selection.prefix, old.pin.prefix)
            receipt = self.produce(width)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            data.objects.clear()
            result = self.read(receipt, occurrence=ref(11))
            self.assertEqual(result["trace"], old.trace(FIRST))
            self.assertEqual(result["trace"]["bindings"][0]["representation"], digest(MAIN))
            self.assertEqual(result["occurrence"], dict(origin="itl", current=False, hasCut=True,
                                                        visibility="public", bindings=1, linked=True))
            self.assertEqual(result["coverage"], old.coverage())
            self.assertEqual(result["coverage"]["visible"], 3)
            self.assertEqual(result["inventory"], dict(links=3, events=18, grants=4, legacyWithoutCut=5,
                origins={layout: 1, "providers": 3, "raw": 1, "itl": 2}, helpers={"private": 1},
                visibility=dict(public=4, private=1, unrelated=1, excluded=1)))
            self.assertEqual(self.read(receipt, OLD)["trace"], old.trace(OLD))
            self.assertEqual(self.read(receipt, SECOND)["trace"], old.trace(SECOND))
            self.path.unlink()

    def test_unknown_absent_and_uncommitted_have_distinct_membership(self):
        self.data.add("empty", None, "changes-traces", [SECOND], visibility="absent")
        self.data.rows[-1]["state"] = "absent"
        self.selection = expected(self.data)
        receipt = self.produce()
        result = self.read(receipt, SECOND, occurrence="empty")
        self.assertEqual(result["trace"]["bindings"], [dict(state="absent")])
        self.assertFalse(result["occurrence"]["hasCut"])
        for name, state in (("other", "unrelated"), ("scratch", "excluded"), ("child", "private"),
                            ("neighbor", "public"), ("missing", "unknown")):
            result = self.read(receipt, "9"*40, occurrence=name)
            self.assertEqual(result["trace"]["state"], "unknown")
            self.assertEqual(result["occurrence"]["visibility"], state)
            self.assertFalse(result["occurrence"].get("bindings"))
            self.assertNotIn("raw-traces", str(result))

    def test_reconcile_all_pages_before_reading_any_object(self):
        for spoil in (lambda d: d.rows.pop(), lambda d: d.rows[-1].update(commits=[]),
                      lambda d: d.rows[-1].update(current=False), lambda d: d.rows.append(d.rows[0]),
                      lambda d: d.grants[ref(11)].update(receipt=ref(18)),
                      lambda d: d.events.append(d.events[-1]), lambda d: d.events.pop(0),
                      lambda d: d.events.append(say(87, "CutCorrected", receipt=ref(17), reason="invalid-proof"))):
            self.data = Example()
            spoil(self.data)
            self.selection = expected(self.data)
            with self.assertRaises(Incomplete):
                pages.produce(self.path, self.selection, lambda: self.selection, streams(self.data), self.fail)
            self.assertEqual(list(self.folder.iterdir()), [])

    def test_a_valid_new_census_or_edition_cannot_replace_the_pinned_one(self):
        for spoil in (lambda d: d.deny("old", "held"), lambda d: d.pages["old"].update(note="later"),
                      lambda d: d.pricing.update(as_of="2027-01-01"), lambda d: d.rows[0].update(commits=[]),
                      lambda d: d.grants["old"].update(url=None)):
            self.data = Example()
            spoil(self.data)
            with self.assertRaisesRegex(Incomplete, "stale"):
                self.produce()
            self.assertFalse(self.path.exists())

    def test_a_late_withdrawal_and_correction_preserve_exact_older_links(self):
        data = self.data
        data.advance(20, MAIN + TAIL, SECOND)
        data.advance(30, MAIN + exchange(23, "green", 5, 4), REVISION, revise=True)
        data.withdraw(20)
        self.selection = expected(data)
        del data.objects[digest(MAIN + TAIL)]
        receipt = self.produce(128)
        denied = self.read(receipt, SECOND, occurrence=ref(21))
        self.assertEqual(denied["trace"]["bindings"], [dict(state="withdrawn")])
        self.assertNotIn(digest(MAIN + TAIL), str(denied))
        self.assertEqual(self.read(receipt, FIRST)["trace"], data.open().trace(FIRST))
        self.assertEqual(self.read(receipt, REVISION)["trace"], data.open().trace(REVISION))

    def test_equal_releases_keep_distinct_identities_and_denials(self):
        self.data.add("another", MAIN, "changes-traces", [SECOND])
        self.selection = expected(self.data)
        work = pages.Work()
        receipt = self.produce(work=work)
        self.assertEqual((work.objects, self.read(receipt)["coverage"]["visible"]), (3, 4))
        self.assertEqual(self.read(receipt, SECOND)["trace"]["bindings"][0]["session"], "another")
        self.path.unlink()
        self.data.rows[-1].update(session=ref(501), current=False)
        self.data.deny("another", "held")
        self.selection = expected(self.data)
        with self.assertRaisesRegex(Incomplete, "held"):
            self.produce()

    def test_pending_helper_and_tail_stay_partial_after_restart(self):
        pending_tail(self.data)
        self.data.rows[2]["visibility"] = "pending"
        self.selection = expected(self.data)
        receipt = self.produce()
        answer = self.read(receipt)
        self.assertTrue(answer["partial"])
        self.assertEqual((answer["coverage"]["prior"], answer["coverage"]["pendingHelpers"]), (1, 1))
        self.assertEqual(answer["coverage"], self.data.open().coverage())
        self.path.unlink()
        self.data.rows[-1]["visibility"] = "held"
        self.selection = expected(self.data)
        with self.assertRaisesRegex(Incomplete, "stale"):
            self.produce()

    def test_current_pin_and_whole_session_permission_at_delivery(self):
        receipt = self.produce()
        seen = []
        def refused(sid, kind, raw):
            seen.append(kind)
            return kind != "session"

        with self.assertRaisesRegex(Incomplete, "held"):
            self.read(receipt, permit=refused)
        self.assertIn("session", seen)
        original = self.selection
        def moved(sid, kind, raw):
            if kind == "session":
                self.selection = replace(original, head="restored-head")
            return True

        with self.assertRaisesRegex(Incomplete, "stale"):
            self.read(receipt, permit=moved)
        self.selection = None
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            self.read(receipt)
        self.selection = original
        for changed in (dict(repo=ref(7)), dict(revision=OLD), dict(head="copied"),
                        dict(seq=10), dict(form=1), dict(reader=2), dict(rules="a"*64)):
            self.selection = replace(original, **changed)
            with self.assertRaises(Incomplete):
                self.read(replace(receipt, pin=self.selection))

    def test_copy_has_no_authority_after_an_interruption_or_a_changed_selection(self):
        for where in ("before checkpoint", "after checkpoint"):
            def stop(phase):
                if phase == where:
                    raise KeyboardInterrupt

            with self.assertRaises(KeyboardInterrupt):
                self.produce(progress=stop)
            self.assertEqual(list(self.folder.iterdir()), [])
            receipt = self.produce()
            before = self.read(receipt)
            with self.assertRaises(KeyboardInterrupt):
                self.read(receipt, progress=stop)
            self.assertEqual(list(self.folder.iterdir()), [self.path])
            self.assertEqual(self.read(receipt), before)
            original = self.selection
            def move(phase):
                if phase == where:
                    self.selection = replace(original, revision=OLD)

            with self.assertRaisesRegex(Incomplete, "stale"):
                self.read(receipt, progress=move)
            self.selection = original
            self.path.unlink()

    def test_replaced_oversized_missing_or_incomplete_release(self):
        bad = [MAIN[:-1], MAIN[:5] + b"\xff" + MAIN[6:], b"x" * pages.RECORD + b"\n"]
        for body in bad:
            self.data = Example()
            self.data.add("changed", body, "traces", [])
            self.selection = expected(self.data)
            with self.assertRaises(Incomplete):
                self.produce()
        self.data = Example()
        self.selection = expected(self.data)
        self.data.objects[digest(MAIN)] = MAIN.replace(b"Two", b"Six")
        with self.assertRaisesRegex(Incomplete, "stale"):
            self.produce()
        del self.data.objects[digest(MAIN)]
        with self.assertRaisesRegex(Incomplete, "missing"):
            self.produce()
        self.assertFalse(self.path.exists())
