"""Quick controls for the offline rehearsal. These tests launch no clients."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from factory import harness_roles as roles
from factory.base.problem import Problem
from factory.briefs import brief_queue as queue, queue_settings
from factory.clients import offline_transcript, offline_usage
from factory.clients.trial_transport import OpenCode, Pi


class Roles(unittest.TestCase):
    def test_rotations_have_explicit_offline_settings_and_never_enable_the_queue(self):
        pairs = set()
        for client in roles.CLIENTS:
            entry = roles.fixture(client)
            settings, _, plans = roles.plans(dict(defaults={}), entry)
            self.assertEqual([s for s in queue.steps_of(settings) if s in queue.START_STEPS],
                             ["setup-start", "domain-start", "review-start", "final-start"])
            for name, plan in plans.items():
                self.assertFalse(plan["queueEligible"])
                self.assertEqual(plan["billingProfile"], "offline")
                pairs.add((name, plan["client"]))
            self.assertEqual(plans["domain"], plans["final"])
            for key in ("client", "setupClient", "reviewClient"):
                with self.assertRaises(Problem):
                    queue_settings.checked({key: client})
        self.assertEqual(pairs, {(role, client) for role in roles.MODES for client in roles.CLIENTS})

    def test_no_default_reviewer_or_unavailable_profile_can_pass_preflight(self):
        entry = roles.fixture("pi")
        for key, value in (("review", "auto"), ("reviewClient", "auto"), ("reviewEffort", "max"),
                           ("setupClient", "other"), ("model", "elsewhere"), ("holdAfter", "no"),
                           ("handoverCompactAt", "450k"), ("reviewCompactAt", "33k"),
                           ("session", "previous"), ("cycles", "0"), ("workspace", ""), ("archive", "stock")):
            with self.subTest(key=key), patch.dict(entry["settings"], {key: value}), self.assertRaises(Problem):
                roles.plans(dict(defaults={}), entry)
        for role in roles.MODES:
            with patch.dict(entry["billing"], {role: "live"}), self.assertRaises(Problem):
                roles.plans(dict(defaults={}), entry)
        del entry["settings"]["effort"]
        with self.assertRaises(Problem):
            roles.plans(dict(defaults={"effort": "low"}), entry)

    def test_previous_sessions_are_specific_to_client_and_role(self):
        data = {}
        for client in roles.CLIENTS:
            settings = dict(reviewClient=client, reviewSession="previous")
            queue.record_session(data, client, client+"-domain", "product")
            queue.record_review_session(data, settings, client+"-review")
        for client in roles.CLIENTS:
            self.assertEqual(queue.previous_session(data, client, "product"), client+"-domain")
            for request, expected in [("previous", client+"-review"), ("new", None), ("chosen", "chosen")]:
                self.assertEqual(queue.review_session(data, dict(reviewClient=client, reviewSession=request)), expected)

    def test_context_uses_the_latest_call_only_and_unknown_cannot_authorize_handover(self):
        cut = dict(phase="settled", operation="prompt")
        def row(read):
            usage = dict(input=read, output=3, cacheRead=5, cacheWrite=0)
            return offline_usage.attach(dict(type="assistant", message={}), "pi", dict(usage=usage), "assistant")
        size = offline_transcript.context_size([row(8500), row(2000)], cut)
        self.assertEqual(size, 2008)
        report = dict(session="s", contextTokens=size, compactedSince=False)
        self.assertEqual(roles.handover(report, 2000), "compact-first")
        self.assertEqual(roles.handover(report, 4000), "nothing")
        with self.assertRaises(Problem):
            roles.handover(report, 450000)
        for last in [row(None), row(-1), row(True), row("0")]:
            self.assertIsNone(offline_transcript.context_size([row(8500), last], cut))
        with self.assertRaises(Problem):
            roles.handover(dict(report, contextTokens=None), 4000)
        self.assertEqual(roles.handover(dict(report, contextTokens=None, compactedSince=True), 4000), "nothing")

    def test_final_rejects_a_stale_head_or_different_native_checkpoint_and_a_second_start(self):
        entry = roles.fixture("pi")
        entry["runs"] = dict(domain="domain", review="review")
        settings, _, plans = roles.plans(dict(defaults={}), entry)
        domain = dict(session="a", thread="one", cut="one", checkpoint="pi-leaf")
        review = dict(session="b", thread="two", cut="two")
        selection = dict(domainRun="domain", reviewRun="review", base="one", head="two")

        def final(**changes):
            return roles.final_prompt(None, None, entry, settings, plans["final"], domain, review,
                                      dict(selection, **changes))
        with patch.object(roles, "binding", return_value=domain):
            self.assertIn("one final review", final())
            for changes in (dict(head="old"), dict(domainRun="other"), dict(reviewRun="other")):
                with self.assertRaises(Problem):
                    final(**changes)
            with patch.dict(review, session="a"), self.assertRaises(Problem):
                final()
            with patch.dict(entry["runs"], final="already"), self.assertRaises(Problem):
                final()
        for field in ("thread", "checkpoint", "cut"):
            with patch.object(roles, "binding", return_value=dict(domain, **{field: "moved"})), self.assertRaises(Problem):
                final()

    def test_controller_receipt_must_match_the_role(self):
        entry = roles.fixture("pi")
        settings, origin, plans = roles.plans(dict(defaults={}), entry)
        for phase in ("setup", "domain", "review"):
            record = queue.ran_with(entry, settings, settings, origin, phase)
            bound = dict(plans[phase], session="fixture", updated="now")
            roles.check_launch(record, bound, "fixture")
            with self.assertRaises(Problem):
                roles.check_launch(record, dict(bound, model="other"), "fixture")

    def test_a_failed_or_unfinished_call_never_passes_as_a_closing_answer(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "turn"
            answer = dict(type="assistant", message=dict(content=[dict(type="text", text="done")]))
            result = dict(type="result", subtype="success", result="done", is_error=False)
            call = dict(type="assistant", message=dict(content=[dict(type="tool_use", id="a")]))
            def read(*rows):
                path.write_text("".join(json.dumps(row)+"\n" for row in rows))
                return roles.outcome(path)[1]
            self.assertEqual(read(answer, result), "answered")
            self.assertEqual(read(call, answer, result), "no answer")
            self.assertEqual(read(answer, dict(result, is_error=True, subtype="error_timeout")), "stopped")
            for rows in ((answer,), (result, result)):
                with self.assertRaises(Problem):
                    read(*rows)

    # guards: esc-4b92bba0782d4ee3bef31cf0b3a2fb0e
    def test_only_interrupted_inspections_must_wait_for_the_host(self):
        plan = roles.plans(dict(defaults={}), roles.fixture("pi"))[2]["domain"]
        for stop in (TimeoutError, KeyboardInterrupt, None):
            with self.subTest(stop=stop), patch.object(roles.agent_client, "binding", return_value=None), \
                    patch.object(roles.agent_client, "main", side_effect=StopIteration) as start:
                with self.assertRaises(StopIteration):
                    roles.exercise_turn(Path("."), Path("state"), plan, "fixture", "Inspect", stop=stop)
                args, = start.call_args.args
                if stop:
                    self.assertIn("--offline-commands", args)
                    self.assertEqual(args[args.index("--offline-commands") + 1], "hold")
                else:
                    self.assertNotIn("--offline-commands", args)

    def test_managed_turn_uses_its_own_deadline(self):
        binding = Mock(record=dict(native=dict(id="session")))
        binding.begin.return_value = dict(message="prompt")
        pi, oc = Pi(None, binding), OpenCode(1, "", binding)
        pi.send = Mock(return_value="request")
        pi.read = Mock(side_effect=TimeoutError)
        oc.http = Mock(return_value=dict(id="prompt", sessionID="session"))
        oc.snapshot = Mock(side_effect=TimeoutError)
        with patch("factory.clients.trial_transport.time.monotonic", return_value=42):
            for session in (pi, oc):
                session.verify = Mock()
                with self.assertRaises(TimeoutError):
                    session.run("prompt", "fixture", on_tool=Mock(), timeout=80)
        pi.read.assert_called_once_with(122)
        oc.snapshot.assert_called_once_with(binding.record["native"], deadline=122)

    def test_writes_are_confined_to_the_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "allowed"
            root.mkdir()
            other = Path(d) / "forbidden"
            with self.assertRaises(Problem), roles.temporary_writes(root):
                (root / "ok").write_text("test")
                other.write_text("refused")
            self.assertFalse(other.exists())


if __name__ == "__main__":
    unittest.main()
