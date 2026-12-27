"""Disposable Pairs, ITL, writer and custody. No request goes to a live owner or destination."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import JOURNAL, LINE, WriterError
from factory.landing import commit_writer, writer_maintenance as locks
from factory.services import watcher_runner_checks as checks
from factory.services.watcher_runner import Runner
from factory.services.watcher_runner_lab import rehearsal
from factory.watcher_runner_fixture import _checkpoint
from cost_tier import cost


class Interrupted(BaseException):
    """Simulate losing the runner process without letting it write a conclusion."""


def results(state):
    return {row["member"]["team"]: row for row in state["rows"].values()}


def offer(trial, team, title=None, **kwargs):
    revision = trial.commit({"docs/"+team+".md": "# "+(title or team)+"\n"})
    trial.offer(team, revision, **kwargs)
    return revision


@unittest.skipUnless(shutil.which("jj") and shutil.which("itl"), "requires local jj and ITL")
class Pilot(unittest.TestCase):
    def lab(self):
        if not shutil.which("bwrap") or subprocess.run(
                ["bwrap", "--unshare-all", "--clearenv", "--ro-bind", "/usr", "/usr",
                 "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "/usr/bin/true"],
                capture_output=True, timeout=3).returncode:
            self.skipTest("no isolated namespaces for a candidate check")
        return self.enterContext(rehearsal())

    @cost("tool")
    def test_off_shadow_duplicate_worker_and_handback_cannot_move_any_ref(self):
        lab = self.lab()
        offer(lab, "ash")
        runner = Runner(lab)
        refs = lab.writer.call("show-ref")
        head = lab.work.ask()["head"]
        self.assertEqual(runner.run(), {"mode":"off"})
        lab.update(mode="shadow")
        group, = runner.run()["proposals"]
        self.assertFalse(group["authorized"])
        self.assertEqual(group["state"], "due")
        self.assertEqual(lab.work.ask()["head"], head)
        self.assertEqual(locks.read(runner.file)["body"]["rows"], {})
        lab.delegate()
        with locks.exclusive(lab.top/"runner.lock"), self.assertRaisesRegex(WriterError, "runner.busy"):
            runner.run()
        lab.update(idleSince=lab.clock)
        waiting = results(runner.run())["ash"]
        self.assertEqual(waiting["waitingUntil"], lab.clock+120)
        lab.update(reliable=False)
        lab.clock += 120
        self.assertTrue(runner.run()["stopped"])
        self.assertEqual(results(runner.handback())["ash"]["state"], "manual")
        self.assertEqual(runner.run(), {"mode":"off"})
        self.assertNotIn("grant", lab.controls())
        self.assertEqual(lab.writer.call("show-ref"), refs)

    @cost("tool")
    def test_both_the_forward_and_the_integrated_tip_have_a_receipt_before_the_next_member(self):
        lab = self.lab()
        revisions = [offer(lab, name) for name in ("ash", "birch")]
        lab.delegate()
        runner = Runner(lab)
        data = runner.run()
        pins = runner.checkpoints()
        self.assertEqual([p["revision"] for p in pins], revisions)
        self.assertEqual(pins[0]["before"], lab.base)
        self.assertEqual(pins[1]["before"], pins[0]["line"])
        self.assertEqual(pins[1]["line"], lab.writer.ref(LINE))
        self.assertEqual(len(data["first"]), 2)
        for pin, row in zip(pins, data["rows"].values()):
            self.assertFalse(pin["authorized"])
            receipt = lab.writer.receipt("land-candidate/"+pin["revision"])
            self.assertEqual(receipt["evidence"]["watcherTrial"], pin["checked"])
            self.assertEqual(receipt["evidence"]["bindings"][0]["sha256"], lab.digest)
            self.assertEqual(row["quick"]["tree"], receipt["tree"])
            self.assertEqual(row["quick"]["parents"], receipt["parents"])
            self.assertEqual(row["quick"]["ranges"]["combined"]["base"], receipt["before"])
            self.assertEqual(row["quick"]["status"], "passed")
            self.assertEqual(row["final"]["disposition"], "eligible")
        with lab.writer.ledger() as ledger:
            counts = ledger.db.execute("SELECT consumer,count(*) FROM deliveries GROUP BY consumer")
            self.assertEqual(dict(counts), dict.fromkeys(commit_writer.EFFECTS, 2))
        self.assertEqual(lab.book.outstanding(), [])
        self.assertEqual(runner.run(), data)
        self.assertEqual(_checkpoint(pins), 2)

    @cost("tool")
    def test_no_unreviewed_policy_or_maintenance_input_can_select_its_own_checks(self):
        lab = self.lab()
        hidden = lab.commit({"docs/CLAUDE.md": "Instructions"})
        rev = lab.commit({"docs/CLAUDE.md":None, "docs/a.md":"# Safe-looking tip\n"}, parents=[hidden])
        lab.offer("ash", rev, owned=[hidden,rev])
        lab.offer("birch", lab.commit({"factory/services/watcher_runner.py":"# synthetic\n"}))
        offer(lab, "cedar", kind="campaign")
        lab.delegate()
        with patch.object(checks, "quick") as quick:
            rows = results(Runner(lab).run())
            quick.assert_not_called()
        self.assertEqual([rows[k]["reason"] for k in ("ash","birch","cedar")],
                         ["paths.outside-pilot","paths.outside-pilot","owners.reserved"])
        self.assertEqual(lab.writer.ref(LINE), lab.base)

    @cost("tool")
    def test_failure_in_the_last_check_is_a_verified_refusal(self):
        lab = self.lab()
        offer(lab, "ash")
        lab.delegate()

        def moved(*args, **kwargs):
            raise ValueError("fixture observation unavailable")

        def fault(stage, _):
            if stage == "planned":
                lab.verified_repair = moved

        lab.fault = fault
        state = Runner(lab).run()
        row = results(state)["ash"]
        self.assertEqual((row["state"],row["reason"]), ("refused","fence.unavailable"))
        self.assertTrue(state["stopped"])
        self.assertEqual(lab.writer.ref(LINE), lab.base)
        # The record keeps the refusal as the next attempt's predecessor.
        last, = lab.writer.record.unanswered(row["attempt"])
        self.assertEqual((last["kind"], last["data"]["reason"]), ("LandingRefused", "fence"))

    @cost("tool")
    def test_returning_an_unanswered_intent_keeps_it_uncertain(self):
        lab = self.lab()
        revision = offer(lab, "ash")
        lab.delegate()

        def crash(stage, _):
            if stage == "planned":
                raise Interrupted()

        lab.fault = crash
        with self.assertRaises(Interrupted):
            Runner(lab).run()
        lab.restart()
        row = results(Runner(lab).handback())["ash"]
        self.assertEqual(row["state"], "uncertain")
        self.assertTrue(lab.writer.record.unanswered(row["attempt"]))
        self.assertIsNone(lab.writer.receipt("land-candidate/"+revision))
        self.assertEqual(lab.book.outstanding()[0]["kind"], "unknown-effect")

    @cost("tool")
    def test_second_parent_line_does_not_drop_a_checkpoint(self):
        lab = self.lab()
        left = offer(lab, "ash")
        right = lab.commit({"docs/right.md":"# Right\n"})
        merged = lab.commit({"docs/ash.md":"# ash\n"}, parents=[right, left])
        lab.offer("birch", merged, owned=[right, merged])
        lab.delegate()
        runner = Runner(lab)
        runner.run()
        self.assertEqual([pin["line"] for pin in runner.checkpoints()], [left, merged])

    @cost("tool")
    def test_deferred_sibling_waits_for_reconciliation_after_manual_inclusion(self):
        lab = self.lab()
        left = lab.commit({"docs/start.md":"# Changed\n"})
        right = lab.commit({"docs/start.md":"# Another\n"})
        lab.offer("ash", left, kind="managed")
        lab.offer("birch", right)
        lab.delegate()
        runner = Runner(lab)
        self.assertEqual(results(runner.run())["birch"]["state"], "deferred")
        lab.manual(left)
        self.assertEqual(results(runner.run())["birch"]["state"], "deferred")
        self.assertEqual(lab.writer.ref(LINE), left)
        self.assertEqual(len(lab.book.outstanding()), 1)

    @cost("tool")
    def test_first_combined_failure_is_never_retried_for_a_pass(self):
        lab = self.lab()
        first, second = [offer(lab, name, "Same title") for name in ("ash", "birch")]
        lab.delegate()
        runner = Runner(lab)
        state = runner.run()
        row = results(state)["birch"]
        self.assertEqual(row["quick"]["failed"], ["distinct-headings"])
        self.assertEqual(state["first"][row["quick"]["inputs"]]["status"], "failed")
        self.assertIsNone(lab.writer.receipt("land-candidate/"+second))
        self.assertEqual(lab.writer.ref(LINE), first)
        lab.restart()
        with patch.object(checks, "quick", side_effect=AssertionError("repeated failed test")) as run:
            self.assertEqual(Runner(lab).run(), state)
            run.assert_not_called()
        self.assertEqual(len(lab.book.outstanding(notices=True)), 1)

    @cost("tool")
    def test_renamed_deleted_and_reverted_paths_are_checked_from_the_reviewed_base(self):
        lab = self.lab()
        a = lab.commit({"docs/start.md": None, "docs/moved.md": "# Start\n", "docs/temporary.md": "# Temp\n"})
        b = lab.commit({"docs/temporary.md": None}, parents=[a])
        lab.offer("ash", b, owned=[a,b])
        lab.delegate()
        row = results(Runner(lab).run())["ash"]
        self.assertEqual(row["state"], "accepted")
        scope = row["quick"]["ranges"]
        self.assertEqual(scope["paths"], ["docs/moved.md", "docs/start.md", "docs/temporary.md"])
        self.assertEqual(scope["combined"]["paths"], ["docs/moved.md", "docs/start.md"])
        self.assertEqual({edge["revision"] for edge in scope["sides"]}, {a,b})

    @cost("tool")
    def test_late_hold_is_rechecked_inside_admission(self):
        lab = self.lab()
        rev = offer(lab, "ash")
        lab.delegate()
        lab.fault = lambda stage, _: lab.update(holds=[rev]) if stage == "planned" else None
        row = results(Runner(lab).run())["ash"]
        self.assertEqual(row["plan"]["disposition"], "eligible")
        self.assertEqual(row["final"]["reason"], "holds.active")
        self.assertEqual(lab.writer.ref(LINE), lab.base)
        self.assertEqual(lab.book.outstanding(notices=True)[0]["owner"], "Filip")

    @cost("tool")
    def test_revoke_between_plan_and_fence_prevents_line_movement(self):
        lab = self.lab()
        offer(lab, "ash")
        lab.delegate()
        lab.fault = lambda stage, _: lab.update(mode="off") if stage == "planned" else None
        result = Runner(lab).run()
        self.assertTrue(result["stopped"])
        self.assertEqual(results(result)["ash"]["state"], "refused")
        self.assertEqual(lab.writer.ref(LINE), lab.base)
        self.assertEqual(Runner(lab).run()["mode"], "off")

    @cost("tool")
    def test_no_flip_between_the_final_predicate_and_the_ref_transaction(self):
        lab = self.lab()
        rev = offer(lab, "ash")
        lab.delegate()
        move = lab.writer.transaction
        observations = []

        def write(lines):
            if any(line.startswith("update "+LINE+" ") for line in lines):
                with self.assertRaises(BlockingIOError):
                    lab.update(stopped=True)
                observations.append(lab.writer.ref(LINE))
            return move(lines)

        with patch.object(lab.writer, "transaction", write):
            Runner(lab).run()
        self.assertEqual(observations, [lab.base])
        self.assertEqual(lab.writer.ref(LINE), rev)

    @cost("tool")
    def test_no_second_attempt_after_an_interrupted_test(self):
        lab = self.lab()
        offer(lab, "ash")
        lab.delegate()
        with patch.object(checks, "quick", side_effect=Interrupted), self.assertRaises(Interrupted):
            Runner(lab).run()
        lab.restart()
        result = Runner(lab).run()
        self.assertTrue(result["stopped"])
        self.assertEqual(results(result)["ash"]["reason"], "quick.interrupted")
        self.assertEqual(lab.writer.ref(LINE), lab.base)

    @cost("tool")
    def test_crash_after_freezing_the_request_requires_fresh_custody_and_gates(self):
        lab = self.lab()
        rev = offer(lab, "ash")
        lab.delegate()

        def crash(stage, name):
            if stage == "frozen":
                raise Interrupted()

        lab.fault = crash
        with self.assertRaises(Interrupted):
            Runner(lab).run()
        lab.restart()
        lab.update(heldResults=[rev])
        result = Runner(lab).run()
        self.assertEqual(results(result)["ash"]["reason"], "orders.heldResults")
        self.assertEqual(lab.writer.ref(LINE), lab.base)
        self.assertEqual(len(result["first"]), 1)

    @cost("tool")
    def test_lost_ack_is_reconciled_from_the_original_writer_receipt(self):
        lab = self.lab()
        rev = offer(lab, "ash")
        lab.delegate()

        def crash(stage, name):
            if stage == "reply":
                raise Interrupted()

        lab.fault = crash
        with self.assertRaises(Interrupted):
            Runner(lab).run()
        self.assertEqual(lab.writer.ref(LINE), rev)
        journal = lab.writer.ref(JOURNAL)
        lab.restart()
        with patch.object(lab.writer, "admit", side_effect=AssertionError("duplicate effect")) as admit:
            restored = Runner(lab).run()
            admit.assert_not_called()
        self.assertEqual(results(restored)["ash"]["state"], "accepted")
        self.assertEqual(len(restored["first"]), 1)
        self.assertEqual(lab.writer.ref(JOURNAL), journal)

    def test_a_missing_sandbox_cannot_produce_a_pass(self):
        with patch.object(subprocess, "run", side_effect=OSError):
            with self.assertRaisesRegex(WriterError, "verification.incomplete"):
                checks.quick(dict(tree="not reached"))
