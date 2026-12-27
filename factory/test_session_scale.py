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
from factory.services import dark_box, session_events as cuts, session_journal, session_scale as scale
from factory.test_session_events import (DIGEST, REPO, REVISION, association, attempt, receipt, ref,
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
                self.assertEqual(scale.position(consumer.read()), scale.position(journal.read()))
