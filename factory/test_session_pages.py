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
        bad = [MAIN[:-1], MAIN[:5] + b"\xff" + MAIN[6:]]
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
        self.data.pages["old"]["title"] = "x" * pages.RECORD
        with self.assertRaisesRegex(Incomplete, "unsupported record"):
            expected(self.data)
        self.assertFalse(self.path.exists())

    def test_page_gaps_duplication_order_and_substitution_never_reach_permission(self):
        receipt = self.produce(128)
        raw = self.path.read_bytes()
        # Identify the two first pages of the first section without using the reader.
        start = raw.index(b"\n") + 1
        middle = raw.index(b"\n", start) + 1 + 128
        end = raw.index(b"\n", middle) + 1 + 128
        a, b = raw[start:middle], raw[middle:end]
        self.assertEqual(json.loads(a.partition(b"\n")[0])[:5], [0, "events", 0, 128, 128])
        denied = []
        def forbidden(*args):
            denied.append(True)
            return True

        for replacement in (a+a, b+a, a, b, a+b[:-1], a+b+a, a+b[:-1]+bytes([b[-1] ^ 1])):
            damaged = raw[:start] + replacement + raw[end:]
            self.path.write_bytes(damaged)
            with self.assertRaises(Incomplete):
                self.read(replace(receipt, size=len(damaged)), permit=forbidden)
        # Keep the complete metadata and checkpoint. Lose or corrupt only the end.
        tail = raw.rfind(b'{"')
        for damaged in (raw[:tail-1], raw[:-1], raw+b"\n", raw[:tail-1]+b"!"+raw[tail:]):
            self.path.write_bytes(damaged)
            with self.assertRaises(Incomplete):
                self.read(replace(receipt, size=len(damaged)), permit=forbidden)
        self.path.write_bytes(raw)
        for bad in (replace(receipt, pages=receipt.pages-1), replace(receipt, manifest="0"*64)):
            with self.assertRaisesRegex(Incomplete, "stale"):
                self.read(bad, permit=forbidden)
        self.assertEqual(denied, [])

    def test_an_unchanged_release_prefix_requires_the_exact_record_boundary(self):
        self.data.advance(20, TAIL + MAIN, SECOND)
        self.selection = expected(self.data)
        with self.assertRaisesRegex(Incomplete, "stale"):
            self.produce(73)
        self.assertFalse(self.path.exists())
        # A fresh commitment to fewer links cannot match the accepted ITL pins.
        self.data.rows[-1]["commits"] = []
        self.selection = expected(self.data)
        with self.assertRaisesRegex(Incomplete, "missing"):
            self.produce(73)

    def test_split_utf8_short_reads_and_unsupported_whole_session_approval(self):
        # Cut exactly between the two UTF-8 bytes, even when the producer gets tiny reads.
        raw = b'{"type":"system","word":"' + b"a"*38 + "é".encode() + b'"}\n'
        self.assertEqual(raw[63:65], "é".encode())
        self.data.add("unicode", raw, "traces", [SECOND])
        self.selection = expected(self.data)

        class Short(BytesIO):
            def read(self, n):
                if not 0 < n <= 64:
                    raise AssertionError("unbounded read")
                return super().read(min(7, n))

        with (patch.object(session_history.History, "export", side_effect=AssertionError),
              patch.object(session_events, "replay", side_effect=AssertionError)):
            receipt = pages.produce(self.path, self.selection, lambda: self.selection, streams(self.data),
                                    lambda k: Short(self.data.objects[k]), page_bytes=64)
            self.assertEqual(self.read(receipt, SECOND)["trace"]["state"], "available")
        with patch.object(pages.index, "APPROVAL_BYTES", 32):
            self.assertEqual(self.read(receipt, None)["coverage"]["visible"], 4)
            with self.assertRaisesRegex(Incomplete, "unsupported whole-session approval"):
                self.read(receipt, SECOND, permit=self.fail)

    def test_last_selection_check_and_repeated_cold_work(self):
        receipt = self.produce()
        calls = 0
        def authorized():
            nonlocal calls
            calls += 1
            return self.selection

        work = pages.Work()
        result = pages.read(self.path, receipt, authorized, accepted, revision=FIRST, work=work)
        self.assertEqual((work.pages, work.bytes), (receipt.pages, receipt.size))
        self.assertTrue(work.lookup_pages)
        repeat = pages.Work()
        self.assertEqual(self.read(receipt, work=repeat), result)
        self.assertEqual(repeat, work)
        last, calls = calls, 0
        def changed():
            selected = authorized()
            return selected if calls < last else replace(selected, edition="0"*64)

        with self.assertRaisesRegex(Incomplete, "stale"):
            pages.read(self.path, receipt, changed, accepted, revision=FIRST)

    def test_released_names_are_denied_even_after_different_renderings(self):
        data = self.data
        rendered = MAIN + b"\n"
        data.events[1]["data"].update(digest=digest(rendered), length=len(rendered))
        data.rows[-1].update(sha256=digest(rendered), bytes=len(rendered))
        data.withdraw(10)
        data.advance(20, MAIN, SECOND, revise=True)
        self.selection = expected(data)
        with self.assertRaisesRegex(Incomplete, "held"):
            self.produce(72)
        self.assertFalse(self.path.exists())

    def test_a_helper_needs_its_approved_parent_and_one_stream(self):
        data = self.data
        data.add("extra", exchange(20, "blue", 5, 2), "llm-dlc-traces", [], kind="helper")
        data.rows[-1].update(session="old", access="ordinary", current=False, stream="child", generation=1)
        data.grants["extra"].update(id="old", url=None)
        self.selection = expected(data)
        result = self.read(self.produce(), OLD)
        self.assertEqual(result["inventory"]["helpers"], dict(public=1, private=1))
        self.assertEqual(result["coverage"], data.open().coverage())
        self.path.unlink()
        data.rows.append(dict(data.rows[-1], occurrence="duplicate"))
        data.grants["duplicate"] = data.grants["extra"]
        data.pages["duplicate"] = data.pages["extra"]
        self.selection = expected(data)
        with self.assertRaises(Incomplete):
            self.produce()
        data.deny("duplicate", "excluded")
        data.deny("old", "held")
        self.selection = expected(data)
        with self.assertRaises(Incomplete):
            self.produce()


    def test_only_selected_bytes_are_needed_for_transitive_historical_prefixes(self):
        data = self.data
        data.advance(20, MAIN + TAIL, SECOND)
        data.advance(30, MAIN + TAIL + exchange(23, "green", 4, 1), REVISION)
        self.selection = expected(data)
        old = data.open()
        del data.objects[digest(MAIN)], data.objects[digest(MAIN+TAIL)]
        work = pages.Work()
        receipt = self.produce(work=work)
        self.assertEqual(work.objects, 3)
        self.assertEqual(self.read(receipt, FIRST)["trace"], old.trace(FIRST))
        self.assertEqual(self.read(receipt, SECOND)["trace"], old.trace(SECOND))
        self.path.unlink()
        # The current bytes match their immediate predecessor but not the oldest promised prefix.
        data = self.data = Example()
        data.advance(20, TAIL + MAIN, SECOND)
        data.advance(30, TAIL + MAIN + exchange(23, "green", 4, 1), REVISION)
        self.selection = expected(data)
        with self.assertRaisesRegex(Incomplete, "stale"):
            self.produce()

    def test_a_denied_current_page_cannot_replace_an_earlier_verified_link(self):
        data = self.data
        data.advance(20, MAIN + TAIL, SECOND)
        data.withdraw(20)
        self.selection = expected(data)
        del data.objects[digest(MAIN)], data.objects[digest(MAIN+TAIL)]
        receipt = self.produce()
        for revision in (FIRST, SECOND):
            actual = self.read(receipt, revision)
            self.assertEqual(actual["trace"], data.open().trace(revision))
            self.assertNotIn(digest(MAIN+TAIL), str(actual))
        self.assertEqual(self.read(receipt, SECOND)["trace"]["bindings"], [{"state": "withdrawn"}])

    def test_last_authority_loss_leaves_no_attempt_and_never_overwrites_a_prior_copy(self):
        def current():
            return None if self.path.exists() else self.selection
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            pages.produce(self.path, self.selection, current, streams(self.data),
                          lambda key: BytesIO(self.data.objects[key]))
        self.assertEqual(list(self.folder.iterdir()), [])
        receipt = self.produce()
        with self.assertRaises(Incomplete):
            self.produce()
        self.assertEqual(self.read(receipt)["trace"]["state"], "available")

    def test_release_record_and_approval_budgets_are_separate(self):
        raw = encode(dict(type="system", text="x" * (pages.RECORD + 1))) + b"\n"
        self.data.add("long", raw, "traces", [SECOND])
        self.selection = expected(self.data)
        with patch.object(pages, "RELEASE_RECORD", len(raw)-1), self.assertRaisesRegex(Incomplete, "unsupported record"):
            self.produce(4096)
        receipt = self.produce(4096)
        with self.assertRaisesRegex(Incomplete, "unsupported whole-session approval"):
            self.read(receipt, SECOND, approval_bytes=len(raw)-1)
        self.assertEqual(self.read(receipt, SECOND, approval_bytes=len(raw))["trace"]["state"], "available")
        with self.assertRaisesRegex(Incomplete, "unsupported whole-session approval"):
            self.read(receipt, SECOND, approval_bytes=session_history.LIMIT + 1)
