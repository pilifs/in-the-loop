"""Opt-in session continuation against real, disposable ITL journals only."""
from contextlib import contextmanager
from copy import copy
from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cost_tier import cost
from factory.services import dark_box, session_events as cuts, session_journal, session_parts as parts, session_scale as scale
from factory.test_session_events import (DIGEST, REPO, REVISION, WHEN, association, attempt, receipt, ref,
                                         relocated, request, say, target, turn)


@contextmanager
def fixture():
    with scale.rehearsal(REPO, policy=DIGEST) as journal:
        folder = journal._work._directory
        subprocess.run([dark_box.program(), "work", "kinds", "check"], cwd=folder, capture_output=True,
                       env=session_journal._environment(folder.parent), check=True, timeout=5)
        yield journal


def gap(i):
    return say(2000 + i, "CutGap", stream=ref(700), reason="missing", generation=1)


def fill(journal, end):
    start = journal.read().seq
    while start < end:
        start = journal.append(*(gap(i) for i in range(start, min(start + scale.PAGE, end)))).seq


@unittest.skipUnless(os.environ.get("ITL") or shutil.which("itl"), "needs itl work")
class Continuation(unittest.TestCase):
    @cost("tool")
    def test_permissions_and_predecessors_span_1024_after_discarding_the_index(self):
        with fixture() as journal:
            where = target(28, 3, storeGeneration=2)
            rows = relocated() + [attempt(31, 29, where), receipt(32, 29, 31, where)]
            held = target(50, 1, cut=ref(4), representation=ref(5001))
            deny = request(50, rows[6]["id"], held)[0]
            deny["data"]["allow"] = False
            old = journal.append(*rows, deny)
            fill(journal, 1023)
            self.assertEqual(journal.read().seq, 1023)
            observation, seal = turn(70, 11, 2, previous=ref(2))
            before = journal.append(observation)
            self.assertEqual(before.seq, 1024)
            after = journal.append(seal, expect=before.head)
            self.assertEqual(after.seq, 1025)
            self.assertEqual(before.view.heads[ref(11)], ref(2))
            self.assertEqual(after.view.heads[ref(11)], ref(71))
            self.assertEqual(after.view.verification(where), ref(32))
            correction = say(33, "CutCorrected", receipt=ref(32), reason="wrong-object")
            corrected = journal.append(correction)
            self.assertEqual(corrected.view.status(ref(2), "ordinary"), "corrected")
            closed = journal.append(say(34, "CutWithdrawn", cut=ref(2), access="ordinary",
                                        permission=4, authority=ref(690), previous=ref(28)))
            point, earlier = scale.position(closed), scale.position(old)
            journal._db.close()
            with journal.resume(point) as reader:
                current = reader.append(*rows, expect=old.head)
                self.assertEqual(scale.position(current), point)
                self.assertTrue(scale.extends(earlier, current))
                self.assertEqual(current.view.status(ref(2), "ordinary"), "withdrawn")
                self.assertEqual(current.view.status(ref(4), "ordinary"), "held")
                self.assertIsNone(current.view.verification(where))
                self.assertIn(ref(30), current.view.stale)
                for change in (dict(actor={"kind": "person", "known": "terminal"}),
                               dict(occurred="2026-12-27T00:00:00.001Z")):
                    with self.assertRaises(cuts.Conflict):
                        reader.append(dict(rows[0], **change))
                with self.assertRaises(cuts.Conflict):
                    reader.append(*request(52, rows[6]["id"], target(52, 5), previous=ref(34)))
                self.assertEqual(reader.append(gap(3000), expect=current.head).seq, 1028)

    @cost("tool")
    def test_pending_joins_and_verified_events_equal_v1_from_either_reporting_order(self):
        with fixture() as journal:
            rows = association()
            rows[-2:] = reversed(rows[-2:])
            proposed = journal.append(*rows)
            self.assertEqual(list(proposed.view.joins()), list(cuts.replay(REPO, rows).joins()))
            with journal.resume(scale.position(proposed)) as consumer:
                joined = consumer.append(*consumer.read().view.joins(), expect=proposed.head)
                self.assertTrue(scale.extends(scale.position(proposed), joined))
                with self.assertRaises(cuts.Gap):
                    proposed.view.required(REVISION)
                more = relocated()[7:]
                actual = journal.append(*more, expect=joined.head).view
                control = cuts.replay(REPO, [*rows, *proposed.view.joins(), *more])
                self.assertEqual(actual.required(REVISION), control.required(REVISION))
                self.assertEqual(list(actual.events.values()), list(control.events.values()))
                self.assertEqual(list(actual.effects()), list(control.effects()))
                self.assertEqual(actual.representations, control.representations)
                self.assertEqual(set(actual.stale), control.stale)
                self.assertEqual(list(actual.joins()), [])
                pending = request(45, joined.view.bindings[REVISION],
                                  target(45, 1, cut=ref(4), representation=ref(5001)))
                later = request(47, joined.view.bindings[REVISION], target(47, 4), previous=ref(28))
                current = journal.append(*pending, *later)
                self.assertEqual([r["decision"] for r in current.view.effects()], [ref(47), ref(45)])

    @cost("tool")
    def test_full_external_pin_and_fresh_journal_identity_are_required(self):
        with fixture() as journal:
            empty = scale.position(journal.read())
            old = journal.append(*turn(1, 11))
            point = scale.position(old)
            for k, v in point.items():
                other = {**point, k: v + 1 if type(v) is int else "f" * len(v)}
                self.assertFalse(scale.extends(other, old), k)
            self.assertFalse(scale.extends({**point, "reader": True}, old))
            with self.assertRaises(cuts.Gap), journal.resume(empty):
                self.fail("an older externally pinned end cannot attest a newer tail")
            consumer = copy(journal._work)
            consumer._by = dark_box.client().service("session-consumer")
            reopened = session_journal._Rehearsal(consumer, REPO)
            with scale.resume(reopened, empty, policy=DIGEST, catch_up=True) as reader:
                self.assertEqual(scale.position(reader.read()), point)
                with self.assertRaises(cuts.Invalid):
                    reader.append(gap(1))
            with self.assertRaises(cuts.Gap), scale.resume(reopened, point, policy="2"*64):
                self.fail("accepted a different reader policy")
            with fixture() as other:
                same = other.append(*turn(1, 11))
                self.assertFalse(scale.extends(point, same))
                with self.assertRaises(cuts.Gap), other.resume(point):
                    self.fail("copied a checkpoint between journals")
            with self.assertRaises(cuts.Gap), journal.resume({**point, "digest": "a"*64}):
                self.fail("trusted wrong ordered evidence")
            with patch.object(journal, "_origin", replace(old._origin, journal=ref(900))):
                with self.assertRaises(cuts.Gap):
                    journal.read()
            copied = consumer._directory / ".itl/events" / cuts.KINDS.name
            original = copied.rename(copied.parent.parent / "other.toml")
            copied.symlink_to(original)
            with self.assertRaises(cuts.Gap):
                journal.read()

    @cost("tool")
    def test_lost_reply_fenced_competitor_and_foreign_requests(self):
        with fixture() as journal:
            start = journal.read()
            apply = journal._work.apply
            itl = dark_box.client()

            def lose(*changes, **opts):
                apply(*changes, **opts)
                raise itl.Unrecorded("invented lost reply")

            with patch.object(journal._work, "apply", lose), self.assertRaises(itl.Unrecorded):
                journal.append(gap(1))
            self.assertEqual(journal.append(gap(1), expect=start.head).seq, 1)
            first = journal.read()
            with journal.resume(scale.position(first)) as other:
                def race(*changes, **opts):
                    other.append(gap(2), expect=first.head)
                    return apply(*changes, **opts)

                with patch.object(journal._work, "apply", race), self.assertRaises(cuts.Conflict):
                    journal.append(gap(3), expect=first.head)
                with self.assertRaises(cuts.Conflict):
                    journal.append(gap(3), expect=first.head)
                self.assertEqual(list(journal.read().view.events), [gap(1)["id"], gap(2)["id"]])
                def followed(*changes, **opts):
                    receipt = apply(*changes, **opts)
                    other.append(gap(5), expect=receipt["head"])
                    return receipt

                with patch.object(journal._work, "apply", followed):
                    committed = journal.append(gap(3))
                self.assertEqual(list(committed.view.events), [gap(i)["id"] for i in (1, 2, 3, 5)])
                self.assertEqual(scale.position(committed), scale.position(other.read()))
                other.append(gap(4))
                apply(itl.put("unrelated", 1, 0))
                with self.assertRaises(cuts.Gap):
                    journal.read()

    @cost("tool")
    def test_partial_or_mixed_pages_never_commit_a_cursor(self):
        with fixture() as journal:
            with journal.resume(scale.position(journal.read())) as consumer:
                fill(journal, scale.PAGE + 2)
                ask = consumer._work.ask
                for fault in ("seq", "missing", "reordered", "actor", "head", "after"):
                    def broken(*questions):
                        result = ask(*questions)
                        if questions[-1]["list"]["after"]:
                            page = result["answers"][-1]
                            rows = page["events"]
                            if fault == "seq":
                                rows[0]["seq"] -= 1
                            if fault == "missing":
                                rows.pop()
                            if fault == "reordered":
                                rows[0]["event"], rows[1]["event"] = rows[1]["event"], rows[0]["event"]
                            if fault == "actor":
                                rows[0]["event"]["actor"] = {"kind": "person", "known": "terminal"}
                            if fault == "head":
                                result["head"] = "f" * 64
                            if fault == "after":
                                page["after"] = 12
                        return result

                    with self.subTest(fault=fault), patch.object(consumer._work, "ask", broken):
                        with self.assertRaises(cuts.Invalid):
                            consumer.read()
                        self.assertEqual(consumer._end.seq, 0)
                status = consumer._work.status

                def advanced():
                    journal.append(gap(4000))
                    return status()

                with patch.object(consumer._work, "status", advanced), self.assertRaises(cuts.Conflict):
                    consumer.read()
                self.assertEqual(consumer._end.seq, 0)
                self.assertEqual(scale.position(consumer.read()), scale.position(journal.read()))


def pins(count):
    return [dict(cut=ref(1001 + 2*i), activity=ref(3000 + i), authors=[], basis="unknown",
                 **({"childOf": ref(1001)} if i else {})) for i in range(count)]


def binding(n, selected):
    return parts.preparation(ref(n), repo=REPO, attempt=ref(500 + n), revision=f"{n:040x}", change=ref(40),
                             actor={"kind": "unknown"}, occurred=WHEN, pins=selected)


def git(n):
    return say(100 + n, "CutGitObserved", revision=f"{n:040x}", attempt=ref(500 + n),
               landing="c"*40, line="b"*40, outcome="accepted")


def alter(event, **fields):
    return cuts._event(parts.DECLARATIONS, event["kind"], event["id"], event["occurred"], event["actor"],
                       {**event["data"], **fields})


@unittest.skipUnless(os.environ.get("ITL") or shutil.which("itl"), "needs itl work")
class Wide(unittest.TestCase):
    @cost("tool")
    def test_staged_child_requires_a_sealed_parent_even_when_the_root_pin_arrives_later(self):
        with fixture() as journal:
            start = journal.append(*(e for i in range(33) for e in turn(1000 + 2*i, i)))
            selected = pins(33)
            selected.append(selected.pop(0))
            for invalid in (ref(999999), ref(1000)):
                selected[0]["childOf"] = invalid
                with self.assertRaises(cuts.Gap):
                    journal.append(binding(33, selected)[0])
                self.assertEqual(journal.read().head, start.head)
            selected[0]["childOf"] = ref(1001)
            first, *rest = binding(33, selected)
            pending = journal.append(first, git(33))
            self.assertFalse(pending.view.prepared)
            prepared = journal.append(*rest)
            bound = journal.append(*prepared.view.joins())
            self.assertEqual(bound.view.required(f"{33:040x}")["pins"], selected)

    @cost("tool")
    def test_ordered_pins_and_child_links_share_one_preparation_across_wire_limits(self):
        with fixture() as journal:
            journal.append(*(event for i in range(61) for event in turn(1000 + 2*i, i)))
            for n in (31, 32, 33, 61):
                records = binding(n, pins(n))
                self.assertEqual(records[-1]["kind"], "CutBindingPrepared" if n <= 32 else parts.MANIFEST)
                self.assertTrue(all(len(cuts._encode(row)) <= cuts.MAX_BYTES for row in records))
                prepared = journal.append(*records, git(n))
                self.assertEqual(prepared.view.prepared[ref(500 + n)], ref(n))
                self.assertEqual(prepared.view.record(ref(n)), records[-1])
                joined = journal.append(*prepared.view.joins(), expect=prepared.head)
                self.assertEqual(joined.view.required(f"{n:040x}")["pins"], pins(n))
            accepted = joined.view.bindings[f"{61:040x}"]
            requested = journal.append(*request(700, accepted, target(700, 1, cut=ref(1121))))
            with journal.resume(scale.position(requested)) as reader:
                current = reader.append(*records)
                self.assertEqual(current.head, requested.head)
                self.assertEqual(current.view.required(f"{61:040x}")["pins"], pins(61))
                self.assertEqual(current.view.status(ref(1121), "ordinary"), "requested")

    @cost("tool")
    def test_byte_limit_splits_a_short_list_without_expanding_the_event(self):
        selected = pins(16)
        for i, pin in enumerate(selected):
            pin.update(authors=[ref(300 + k) for k in range(23 if i else 20)], basis="ambiguous")
        near, = binding(62, selected)
        self.assertLess(cuts.MAX_BYTES - len(cuts._encode(near)), 35)
        selected[0]["authors"].append(ref(320))
        with self.assertRaisesRegex(cuts.Invalid, "event too large"):
            say(63, "CutBindingPrepared", attempt=ref(563), revision=f"{63:040x}", change=ref(40), pins=selected)
        split = binding(63, selected)
        self.assertEqual(split[-1]["kind"], parts.MANIFEST)
        with fixture() as journal:
            events = [event for i in range(16) for event in turn(1000 + 2*i, i)]
            prepared = journal.append(*events, near, *split, git(63))
            actual = journal.append(*prepared.view.joins())
            self.assertEqual(actual.view.required(f"{63:040x}")["pins"], selected)
            self.assertEqual(actual.view.record(near["id"]), near)

    @cost("tool")
    def test_incomplete_duplicate_reordered_and_substituted_groups_cannot_bind(self):
        with fixture() as journal:
            records = binding(33, pins(33))
            *pieces, final = records
            original = journal.append(*(e for i in range(33) for e in turn(1000 + 2*i, i)), git(33))
            for batch in ([pieces[1]], [pieces[0], pieces[0]], [*pieces[:-1], final]):
                with self.assertRaises(cuts.Invalid):
                    journal.append(*batch)
                self.assertEqual(journal.read().head, original.head)
            partial = journal.append(*pieces[:-1])
            with journal.resume(scale.position(partial)) as reader:
                self.assertFalse(reader.read().view.prepared)
                self.assertEqual(list(reader.read().view.joins()), [])
                with self.assertRaises(cuts.Invalid):
                    reader.append(say(77, "CutBindingAccepted", preparation=pieces[0]["id"], outcome=git(33)["id"]))
                with self.assertRaises(cuts.Invalid):
                    reader.append(*binding(33, pins(1)))
                with self.assertRaises(cuts.Invalid):
                    reader.append(*request(80, ref(33), target(80, 1, cut=ref(1001))))
                wrong = pins(33)
                wrong[-1]["activity"] = ref(4000)
                with self.assertRaises(cuts.Invalid):
                    reader.append(binding(33, wrong)[-2])
                waiting = reader.append(pieces[-1])
                ids = final["data"]["parts"]
                for fake in (alter(final, parts=ids[:-1]), alter(final, parts=ids[::-1]),
                             alter(final, parts=[*ids[:-1], ids[0]]), alter(final, count=31),
                             alter(final, revision="f" * 40), dict(final, actor={"kind": "person", "known": "terminal"})):
                    with self.assertRaises(cuts.Invalid):
                        reader.append(fake)
                    self.assertEqual(reader.read().head, waiting.head)
                complete = reader.append(*records, expect=waiting.head)
                self.assertEqual(len(list(complete.view.joins())), 1)
                self.assertFalse(complete.view.pending)
                self.assertFalse(complete.view.reserved)
                self.assertEqual(len(waiting.view.pending), 1)
                self.assertEqual(reader.append(*records).seq, complete.seq)

    @cost("tool")
    def test_cross_part_membership_is_checked_before_any_atomic_commit(self):
        with fixture() as journal:
            old = journal.append(*(e for i in range(33) for e in turn(1000 + 2*i, i)))
            for fields in (dict(childOf=ref(1003)), dict(cut=ref(1003)), dict(authors=[ref(2)])):
                selected = pins(33)
                selected[-1].update(fields)
                with self.assertRaises(cuts.Invalid):
                    journal.append(*binding(33, selected), git(33))
                self.assertEqual(journal.read().head, old.head)
