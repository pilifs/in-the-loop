"""Only invented admissions, receipts, stores and refs in these exercises."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import encoded, key
from factory.landing.writer_ledger import Ledger
from factory.services.session_journal import _environment
from factory.services.session_release_delivery import Blocked, Interrupted
from factory.services.session_release_git import DEVELOP
from factory.services.watcher_checkpoint import _checks, rehearsal, request_id, schedule
from factory.watcher_checkpoint_fixture import authorize, evidence, observe
from cost_tier import cost


def manifest(sid):
    return {f"llm-dlc/traces/{sid}/manifest.json":
            encoded(dict(session_id=sid, log=dict(sha256=key(sid)))).encode()}


class Cadence(unittest.TestCase):
    # guards: esc-bddb5597692842f7987807b223c36985
    def test_documented_quick_selection_has_a_pre_suite_baseline(self):
        guide = Path(__file__).with_name("watcher-checkpoint.md").read_text()
        base = "02547ec2c760f4bec5a3e565258953314609f6fc"
        commands = [line for line in guide.splitlines() if line.startswith("checkpoint_trial lib/tools/test_costs.py")]
        self.assertEqual(commands, [
            f"checkpoint_trial lib/tools/test_costs.py run --dry-run --changed --from {base}",
            f"checkpoint_trial lib/tools/test_costs.py run --changed --from {base}",
        ])
        self.assertIn('ln -s "$(command -v node)" "$D/bin/node"', guide)

    def test_oldest_or_fifth_and_trusted_triggers(self):
        arrivals = [dict(at=t) for t in (0, 50, 100, 150, 200, 500)]
        self.assertFalse(schedule("immediate", 0, [], [])["due"])
        self.assertTrue(schedule("immediate", 0, arrivals[:1], [])["due"])
        self.assertFalse(schedule("grouped", 899, arrivals[:4], [])["due"])
        self.assertTrue(schedule("grouped", 900, arrivals[:4], [])["due"])
        self.assertEqual(schedule("grouped", 500, arrivals, [])["dueAt"], 200)
        self.assertEqual(schedule("grouped", 500, arrivals, [dict(at=109)])["dueAt"], 109)


class Trial(unittest.TestCase):
    def setUp(self):
        self.git, self.owner, self.resume = self.enterContext(rehearsal())
        self.controller = self.resume()
        self.base, self.head = self.git.refs()
        self.owner.restrictions("clear")

    def tearDown(self):
        # Check every ref independently, including an unexpected tag or promotion.
        root = Path(self.git.destination()[0])
        lines = subprocess.check_output(
            ["git", "--no-replace-objects", "-c", "core.hooksPath=/dev/null", "show-ref"],
            cwd=root, env={**_environment(root), "GIT_ALLOW_PROTOCOL": ""}, timeout=5,
        ).decode().splitlines()
        self.assertEqual(sorted(lines), sorted([f"{self.base} refs/heads/main", f"{self.git.refs()[1]} {DEVELOP}"]))

    def admit(self, *, public=None, side=None, files=None):
        parents = [self.head] + ([side] if side else [])
        self.head = self.git.commit(parents, files=files)
        self.owner.admit(self.head, public or self.head, key(["receipt", self.head]))
        return self.head

    def queue(self):
        self.owner.mode(True)
        self.admit()
        pin = self.controller.select()
        return pin, authorize(self.owner, self.controller, pin)

    def fresh(self, pin):
        return evidence(pin, self.controller.handback())

    @cost("tool")
    def test_shadow_and_flush_never_supply_authority(self):
        original = self.git._refs()
        self.admit()
        pin = self.controller.select()
        self.assertEqual(self.controller.enqueue(pin)["state"], "intended")
        self.assertEqual(self.resume().handback()["requests"], {})
        self.owner.mode(True)
        self.owner.trigger("manual", self.head)
        with self.assertRaises(Blocked):
            self.controller.enqueue(pin)
        self.assertEqual(self.git._refs(), original)
        with rehearsal("grouped") as (git, owner, resume):
            base = git.refs()[1]
            line = git.commit([base])
            owner.admit(line, line, key("local"))
            self.assertIsNone(resume().select())
            owner.trigger("dependency", line)
            self.assertEqual(resume().select()["target"], line)
            self.assertEqual(git.refs(), (base, base))

    @cost("tool")
    def test_new_arrival_never_replaces_tested_projection_or_its_baseline(self):
        self.owner.mode(True)
        public = self.git.commit([self.base])
        first = self.admit(public=public, files=manifest("local"))
        pin = self.controller.select()
        certificate = self.fresh(pin)
        self.assertNotEqual(pin["local"]["tree"], pin["outgoing"]["tree"])
        later_public = self.git.commit([public])
        later = self.admit(public=later_public)
        with self.assertRaises(Blocked):
            self.owner.grant(self.controller.select(), certificate, 30)
        self.owner.grant(pin, certificate, 30)
        identity = self.controller.enqueue(pin)["id"]
        final = self.resume().deliver(identity)
        self.assertEqual(final["state"], "confirmed")
        self.assertEqual(final["receipt"]["observed"], public)
        self.assertEqual(self.git.refs(), (self.base, public))
        status = self.controller.handback()
        self.assertEqual(status["waiting"], [later])
        self.assertEqual(status["covered"][first]["public"], public)
        follow = self.controller.select()
        self.assertEqual((follow["local"]["base"], follow["outgoing"]["base"]), (first, public))

    @cost("tool")
    def test_each_gate_and_both_quick_runs_must_match(self):
        self.owner.mode(True)
        self.admit(public=self.git.commit([self.base]))
        pin = self.controller.select()
        original = self.fresh(pin)
        epoch = self.controller.handback()["epoch"]
        for gate in ("claims", "guard", "custody", "lint", "questions", "redaction", "preview"):
            for change in ({"complete": False}, {"decision": "open"}, {"subject": key("different")},
                           {"receipt": key("different")}):
                bad = deepcopy(original)
                bad[gate].update(change)
                with self.assertRaises(Blocked):
                    _checks(pin, epoch, bad, 0)
        for side in ("local", "outgoing"):
            bad = deepcopy(original)
            del bad["quick"][side]
            with self.assertRaises(Blocked):
                _checks(pin, epoch, bad, 0)
            for field, value in (("from", self.head), ("treeVerified", False), ("endTree", "changed"),
                                 ("inputs", key("other")), ("firstAttempt", False), ("executed", 0),
                                 ("complete", False), ("skipped", 1), ("replays", "different")):
                bad = deepcopy(original)
                bad["quick"][side][field] = value
                with self.assertRaises(Blocked):
                    _checks(pin, epoch, bad, 0)
        for field in ("destination", "target", "line", "mapping"):
            with self.assertRaises(Blocked):
                self.owner.grant({**pin, field: "changed"}, original, 60)
        self.assertEqual(self.git.refs(), (self.base, self.base))

    # guards: esc-d38e77cf87e3418ba162ad1f81033355
    @cost("tool")
    def test_first_failure_survives_new_permission_and_restart(self):
        self.owner.mode(True)
        public = self.base
        for name, change in (("local", {"result": "failed/incomplete"}), ("outgoing", {"result": "incomplete"}),
                             ("local", {"skipped": 1}), ("outgoing", {"replays": "mismatch"})):
            public = self.git.commit([public])
            self.admit(public=public)
            pin = self.controller.select()
            bad = self.fresh(pin)
            bad["quick"][name].update(change)
            with self.assertRaises(Blocked):
                self.owner.grant(pin, bad, 60)
            self.owner.revoke()
            with self.assertRaises(Blocked):
                authorize(self.owner, self.resume(), pin)
            self.assertIn(key(pin), self.resume().handback()["failedFirst"])
        self.admit(public=self.git.commit([public]))
        authorize(self.owner, self.resume(), self.controller.select())
        self.assertEqual(self.git.refs(), (self.base, self.base))

    # guards: esc-f2916a9306d34857b202f1ed8dfb917d
    @cost("tool")
    def test_checks_cannot_predate_an_admission(self):
        self.owner.mode(True)
        self.admit()
        early = self.controller.handback()
        self.owner.advance(100)
        self.admit()
        pin = self.controller.select()
        with self.assertRaises(Blocked):
            self.owner.grant(pin, evidence(pin, early), 200)
        authorize(self.owner, self.resume(), pin)
        self.assertEqual(self.git.refs(), (self.base, self.base))

    # guards: esc-ab94a7a7bbe5428eb09304392da24dbe
    @cost("tool")
    def test_extension_requires_new_observations(self):
        self.owner.mode(True)
        self.admit()
        pin = self.controller.select()
        initial = self.fresh(pin)
        self.owner.grant(pin, initial, 30)
        self.owner.advance(29)
        self.owner.grant(pin, initial, 30)
        with self.assertRaises(Blocked):
            self.owner.grant(pin, initial, 1000)
        self.owner.grant(pin, self.fresh(pin), 31)
        self.owner.advance(1)
        self.owner.grant(pin, self.fresh(pin), 1000)
        self.assertEqual(self.controller.enqueue(pin)["state"], "queued")
        self.assertEqual(self.git.refs(), (self.base, self.base))

    @cost("tool")
    def test_global_stop_keeps_two_admissions_and_an_absent_side_parent(self):
        self.owner.mode(True)
        ordinary_stop = self.owner.hold()
        side = self.git.commit([self.base], files=manifest("retained"))
        held = self.owner.hold("revision", side)
        session = self.owner.hold("session", "retained")
        first = self.admit()
        second = self.admit(side=side)
        self.assertEqual(self.git.tree(self.base), self.git.tree(second))
        pin = self.controller.select()
        self.assertIn(side, pin["local"]["history"])
        self.assertIn(["retained", key("retained")], pin["local"]["sessions"])
        self.owner.trigger("manual", second)
        self.owner.advance(3600)
        self.owner.mode(False)
        self.owner.mode(True)
        self.assertEqual(len(self.resume().handback()["holds"]), 3)
        for token in (ordinary_stop, held, session):
            stale = self.fresh(pin)
            with self.assertRaises(Blocked):
                self.owner.grant(pin, stale, 3700)
            self.owner.release(token)
        with self.assertRaises(Blocked):
            self.owner.grant(pin, stale, 3700)
        self.assertEqual(self.git.refs(), (self.base, self.base))
        identity = authorize(self.owner, self.resume(), pin)
        self.resume().deliver(identity)
        self.resume().deliver(identity)
        status = self.resume().handback()
        self.assertEqual(status["checkpoints"], 1)
        self.assertEqual(set(status["covered"]), {first, second})
        self.assertEqual(self.git._refs(), {"refs/heads/main": self.base, DEVELOP: second})

    @cost("tool")
    def test_queued_delivery_requires_unchanged_current_authority(self):
        pin, identity = self.queue()
        self.owner.revoke()
        with self.assertRaises(Blocked):
            self.resume().deliver(identity)
        self.owner.grant(pin, self.fresh(pin), 20)
        with self.assertRaises(Blocked):
            self.controller.deliver(identity)
        self.controller.enqueue(pin)
        self.owner.restrictions("restricted")
        with self.assertRaises(Blocked):
            self.controller.deliver(identity)
        self.owner.restrictions("clear")
        old = self.fresh(pin)
        self.owner.grant(pin, old, 30)
        self.controller.enqueue(pin)
        self.owner.advance(30)
        with self.assertRaises(Blocked):
            self.controller.deliver(identity)
        for _ in range(2):
            with self.assertRaises(Blocked):
                self.owner.grant(pin, old, 90)
        self.assertEqual(self.git.refs(), (self.base, self.base))
        self.assertEqual(self.controller.handback()["requests"][identity]["attempts"], 0)

    @cost("tool")
    def test_same_writer_command_and_pending_delivery_as_existing_queue(self):
        from factory.landing import writer_publication

        pin, identity = self.queue()
        self.assertEqual(request_id(pin), identity)
        store = self.controller._store
        fixture = SimpleNamespace(ledger=lambda: Ledger(store.path),
                                  baseline=lambda: {"repository": pin["repository"]})
        event_id = key([pin["repository"], "RequestCheckpoint", identity])
        with Ledger(store.path, readonly=True) as ledger:
            command = ledger.command(identity)
            self.assertEqual([row["state"] for row in ledger.status(event_id)], ["pending"])
        # Queue only, on that same disposable ledger, with both real inputs replaced.
        output = StringIO()
        with (redirect_stdout(output),
              patch("publication_guard.gates.selected", return_value={"conflict": False, "commit": self.head}),
              patch.object(writer_publication.checkpoint, "remote_ref", return_value=self.base)):
            writer_publication.request_checkpoint(object(), fixture, self.head, queue_only=True)
        self.assertEqual(json.loads(output.getvalue())["checkpointRequest"], identity)
        with Ledger(store.path, readonly=True) as ledger:
            self.assertEqual(ledger.command(identity), command)
            self.assertEqual(len(ledger.status(event_id)), 1)
        self.assertEqual(self.git.refs(), (self.base, self.base))

    @cost("tool")
    def test_newer_request_can_overtake_but_older_cannot_claim_its_transition(self):
        older_pin, older = self.queue()
        self.admit()
        newer = authorize(self.owner, self.controller, self.controller.select())
        self.assertEqual(self.resume().deliver(newer)["state"], "confirmed")
        lost = self.resume().deliver(older)
        self.assertEqual(lost["state"], "overtaken")
        self.assertEqual(lost["answer"]["individualTransition"], "unconfirmed")
        self.assertNotIn("receipt", lost)
        state = self.controller.handback()
        self.assertEqual(state["covered"][older_pin["line"]]["request"], newer)
        self.assertEqual(state["checkpoints"], 1)
        self.assertEqual(self.git.refs(), (self.base, self.head))

    @cost("tool")
    def test_wrong_expected_remote_requires_a_new_selection(self):
        pin, older = self.queue()
        self.admit()
        stale = authorize(self.owner, self.controller, self.controller.select())
        self.controller.deliver(older)
        lost = self.controller.deliver(stale)
        self.assertEqual((lost["state"], lost["reason"]), ("failed", "remote-moved"))
        self.assertEqual(self.git.refs(), (self.base, pin["line"]))
        self.assertEqual(self.resume().select()["before"], pin["line"])
        self.assertEqual(self.controller.handback()["waiting"], [self.head])

    @cost("tool")
    def test_unrelated_movement_during_checks_stops_enqueue(self):
        self.owner.mode(True)
        self.admit()
        pin = self.controller.select()
        self.owner.grant(pin, self.fresh(pin), 10)
        other = self.git.commit([self.base])
        self.git.checkpoint(self.base, other)
        with self.assertRaises(Blocked):
            self.controller.enqueue(pin)
        with self.assertRaises(Blocked):
            self.controller.select()
        self.assertEqual(self.git.refs(), (self.base, other))
        self.assertEqual(self.resume().handback()["requests"], {})

    @cost("tool")
    def test_interruption_before_send_and_competing_identical_update(self):
        pin, identity = self.queue()
        with self.assertRaises(Interrupted):
            self.controller.deliver(identity, interrupt="before-send")
        self.git.checkpoint(self.base, self.head)
        result = self.resume().deliver(identity)
        self.assertEqual(result["state"], "already-present")
        self.assertEqual(result["answer"]["individualTransition"], "unconfirmed")
        self.assertEqual(self.controller.handback()["waiting"], [pin["line"]])
        self.assertNotIn("receipt", result)
        self.assertEqual(self.controller.handback()["checkpoints"], 0)

    @cost("tool")
    def test_retry_first_reconciles_and_rechecks_holds(self):
        pin, identity = self.queue()
        with self.assertRaises(Interrupted):
            self.controller.deliver(identity, interrupt="before-send")
        result = self.resume().deliver(identity)
        self.assertEqual((result["state"], result["reason"], result["attempts"]), ("failed", "unchanged", 1))
        self.assertEqual(self.controller.enqueue(pin)["id"], identity)
        held = self.owner.hold()
        with self.assertRaises(Blocked):
            self.resume().deliver(identity)
        self.owner.release(held)
        with self.assertRaises(Blocked):
            self.resume().deliver(identity)
        self.assertEqual(self.git.refs(), (self.base, self.base))
        self.assertEqual(authorize(self.owner, self.controller, pin), identity)
        self.assertEqual(self.resume().deliver(identity)["attempts"], 2)
        self.assertEqual(self.controller.handback()["checkpoints"], 1)

    @cost("tool")
    def test_receipt_loss_uses_the_exact_ref_witness_once(self):
        _, identity = self.queue()
        with self.assertRaises(Interrupted):
            self.controller.deliver(identity, interrupt="before-receipt")
        request = self.resume().handback()["requests"][identity]
        self.assertEqual(request["state"], "uncertain")
        self.assertNotIn("receipt", request)
        self.assertEqual(self.git.refs(), (self.base, self.head))
        with patch.object(self.git, "checkpoint", side_effect=AssertionError("duplicate update")):
            result = self.resume().deliver(identity)
            self.assertEqual(self.resume().recover(identity), result)
        self.assertEqual(result["state"], "confirmed")
        self.assertEqual(result["answer"]["receiptSha256"], key(result["receipt"]))
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(self.resume().handback()["checkpoints"], 1)

    @cost("tool")
    def test_receipt_reconciliation_after_pause_requires_explicit_release_and_fresh_checks(self):
        pin, identity = self.queue()
        with self.assertRaises(Interrupted):
            self.controller.deliver(identity, interrupt="after-receipt")
        request = self.controller.handback()["requests"][identity]
        self.assertEqual(request["receipt"]["after"], self.head)
        held = self.owner.hold("revision", self.head)
        self.owner.mode(False)
        with self.assertRaises(Blocked):
            self.resume().recover(identity)
        self.owner.mode(True)
        with self.assertRaises(Blocked):
            self.resume().recover(identity)
        self.owner.release(held)
        with self.assertRaises(Blocked):
            self.resume().recover(identity)
        self.assertEqual(authorize(self.owner, self.resume(), pin), identity)
        final = self.resume().recover(identity)
        self.assertEqual(final["receipt"], request["receipt"])
        self.assertEqual(final["attempts"], 1)
        self.assertEqual(self.git.refs(), (self.base, self.head))
        self.owner.mode(False)
        self.assertTrue(self.resume().handback()["shadow"])
        self.assertEqual(self.resume().handback()["checkpoints"], 1)

    @cost("tool")
    def test_projected_side_hold_and_unknown_revision_stop_queued_delivery(self):
        self.owner.mode(True)
        side = self.git.commit([self.base])
        public = self.git.commit([self.git.commit([self.base]), side])
        self.admit(public=public)
        pin = self.controller.select()
        identity = authorize(self.owner, self.controller, pin)
        held = self.owner.hold("revision", side)
        with self.assertRaisesRegex(Blocked, "held ancestor"):
            self.resume().deliver(identity)
        self.owner.release(held)
        self.owner.hold("revision", key("unprovable")[:40])
        with self.assertRaises(ValueError):
            authorize(self.owner, self.resume(), pin)
        self.assertEqual(self.git.refs(), (self.base, self.base))

    @cost("tool")
    def test_missing_transition_witness_never_overrides_a_saved_receipt(self):
        _, identity = self.queue()
        with self.assertRaises(Interrupted):
            self.controller.deliver(identity, interrupt="after-receipt")
        with patch.object(self.git, "witnessed", return_value=False):
            with self.assertRaisesRegex(Blocked, "inconsistent readback"):
                self.resume().recover(identity)
        status = self.resume().handback()
        self.assertEqual(status["checkpoints"], 0)
        self.assertEqual(status["requests"][identity]["state"], "uncertain")
        self.assertEqual(self.git.refs(), (self.base, self.head))


class Comparison(unittest.TestCase):
    def setUp(self):
        # Independently check the archive list seen by a clean exercise.
        from factory.base.places import scratch

        root = Path(self.enterContext(scratch("checkpoint-compare-")))
        archive = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        output = subprocess.check_output([sys.executable, str(archive), "list", "--offline", "--json"],
                                         env=_environment(root), cwd=root, timeout=5)
        self.assertEqual(json.loads(output), [])

    @cost("tool")
    def test_immediate_trace(self):
        self.assertEqual(observe("immediate"), dict(checkpoints=9, pending=0, oldestSeconds=0,
                                                  maxAgeAtCheckpoint=15, dependencySeconds=[15]))

    @cost("tool")
    def test_grouped_trace(self):
        self.assertEqual(observe("grouped"), dict(checkpoints=3, pending=1, oldestSeconds=60,
                                                 maxAgeAtCheckpoint=900, dependencySeconds=[15]))
