"""Signed settings requests use disposable journals, sockets and tmux clients only."""
from contextlib import chdir, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from child_processes import until
from cost_tier import cost
from engine.python import itl_work as itl
from factory import dispatch_bundle
from factory.base.problem import Problem
from factory.rules.dispatch_settings import command, settings
from factory.services import dispatch_codex as codex, dispatch_pane as pane, dispatch_settings as messages
from factory.services import dispatch_groups, dispatch_lab
from factory.services.pair_dispatch import CONTROL
from factory.test_dispatch_compact import CLIENT
from factory.test_dispatch_groups import packet


class Settings(unittest.TestCase):
    def test_only_validated_values_reach_client_commands(self):
        for value, expected in (("auto", "auto"), ("500k", "500000"), ("500", "500000"), ("1M", "1000000"),
                                ("100000", "100000")):
            self.assertEqual(command("claude", ("autocompact", value)), "/autocompact " + expected)
        for change in [("effort", "high\n/compact"), ("autocompact", "1;exit"), ("effort", "status"),
                       ("effort", "high' Enter"), ("effort", "ultra"), ("autocompact", "99k"), ("autocompact", True),
                       ("effort", None), ("model", "medium")]:
            with self.subTest(change=change), self.assertRaises(Problem):
                command("claude", change)
        for size in ("1000M", "1000000000"):
            with self.assertRaisesRegex(Problem, "under 1B"):
                command("claude", ("autocompact", size))
        for client in ("codex", "agy"):
            with self.assertRaises(Problem):
                command(client, ("autocompact", "100k"))
        with self.assertRaises(Problem):
            settings("agy", {"effort": "auto"})
        self.assertEqual(command("codex", ("effort", "ultra")), "/model --reasoning=ultra")
        work = Mock()
        work.value.return_value = (None, 0)
        for text in ("/effort high", "/autocompact 500k", "/model --reasoning=high", "dispatch settings approve id --idle"):
            self.assertTrue(dispatch_groups.reserved(work, packet(message=text)))

    def test_shared_codex_changes_only_idle_thread_effort(self):
        thread = "11111111-1111-4111-8111-111111111111"
        with patch.object(codex, "home", return_value=Path("/fiction")), patch.object(codex.socket, "socket") as sock, \
                patch.object(codex, "Connection") as connection:
            sock.return_value.__enter__.return_value.getsockopt.return_value = codex.struct.pack("3i", 1, os.getuid(), 1)
            ask = connection.return_value.request
            for state, dry in (("active", False), ("idle", True), ("idle", False)):
                ask.reset_mock()
                ask.side_effect = [{}, {"thread": dict(id=thread, status=dict(type=state), model="test-model", reasoningEffort="medium")}, {"data": []}, {}]
                if state == "active":
                    with self.assertRaises(Problem):
                        codex.submit(thread, Mock(), dry, ("effort", "high"))
                else:
                    output = codex.submit(thread, Mock(), dry, ("effort", "high"))
                    if dry:
                        self.assertIn("reasoningEffort medium", output)
                self.assertEqual(ask.call_args_list[0].kwargs["capabilities"], {"experimentalApi": True})
                if dry or state == "active":
                    self.assertEqual(ask.call_count, 2 if state == "active" else 3)
                else:
                    ask.assert_called_with(4, "thread/settings/update", threadId=thread, effort="high")

    def test_wait_refuses_a_changed_target_draft_or_timeout(self):
        actor = dict(client="claude", id="reader")
        d = Mock(programs=Mock(), verifier=Mock(rehearsal=False))
        change = ("effort", "medium")
        with patch.object(pane, "locate", return_value="other"), patch.object(pane, "send") as send:
            with self.assertRaisesRegex(Problem, "changed between settings"):
                messages.route(d, actor, Mock(), change, False, after="original")
            send.assert_not_called()
        target = Mock(client="claude")
        with patch.object(pane, "verify"), patch.object(pane, "address", return_value=None) as address, \
                patch.object(pane, "send") as send:
            with patch.object(pane, "SETTLE_SECONDS", 0), self.assertRaisesRegex(Problem, "did not return"):
                pane.submit(target, actor, Mock(), False, change, settle=True)
            address.return_value = "1"
            with patch.object(pane, "tmux", return_value="❯ draft"), self.assertRaisesRegex(Problem, "empty prompt"):
                pane.submit(target, actor, Mock(), False, change, settle=True)
            send.assert_not_called()

    @cost("tool")
    def test_exact_commands_in_dedicated_terminals(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(root))
        self.enterContext(patch.object(pane, "TMUX", ("/usr/bin/tmux", "-S", "server", "-f", "/dev/null")))
        self.enterContext(patch.object(pane, "home", return_value=root))
        self.addCleanup(pane.tmux, "kill-server")
        for i, (client, setting, wanted) in enumerate([
            ("claude", ("autocompact", "500k"), b"/autocompact 500000\r"),
            ("agy", ("effort", "medium"), b"/effort medium\r"),
            ("codex", ("effort", "high"), b"/model --reasoning=high\r"),
        ]):
            exe = root / client
            exe.symlink_to(sys.executable)
            subprocess.run([*pane.TMUX, "new-window" if i else "new-session", "-d", str(exe), "-c", CLIENT, str(root)],
                           check=True, capture_output=True, timeout=2)
            until((root / (client + ".ready")).exists, seconds=1)
            actor = dict(client=client, id="reader")
            target = pane.locate(actor)
            received = root / (client + ".input")
            pane.submit(target, actor, Mock(), True, setting)
            self.assertEqual(received.read_bytes(), b"")
            pane.submit(target, actor, Mock(), False, setting)
            until(lambda: received.read_bytes().endswith(b"\r"), seconds=1)
            self.assertEqual(received.read_bytes(), wanted)


class Messages(unittest.TestCase):
    def lab(self):
        lab = self.enterContext(dispatch_lab.rehearsal(16))
        self.d = lab.dispatch
        self.d.clock = lambda: 100
        self.author = lab.actors[dispatch_lab.ADVISOR]
        self.enterContext(patch.object(messages.terminal, "foreground"))
        self.enterContext(patch.object(messages.terminal, "display"))
        self.sign = self.enterContext(patch.object(messages.terminal, "sign", side_effect=lambda _, raw: lab.sign(raw)))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.target = lab.packet.parent / "dispatch"
        dispatch_bundle.build(self.target)
        return lab

    def cli(self, *args):
        env = dict(PATH=os.environ["PATH"], CLAUDE_CODE_SESSION_ID=self.author["id"])
        return subprocess.run([self.target, "settings", *args], env=env, capture_output=True, text=True, timeout=3)

    @cost("tool")
    def test_bundled_entry_skips_unmanaged_windows_and_refuses_agent_approval(self):
        self.lab()
        for seat in ("Birch-W", "Willow-R"):
            skipped = self.cli("draft", seat, "--autocompact", "500k")
            self.assertEqual(skipped.returncode, 0, skipped.stderr)
            self.assertIn("skipped", skipped.stdout)
            invalid = self.cli("draft", seat, "--autocompact", "wrong", "--effort", "high")
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("token count", invalid.stderr)
        self.assertEqual(list(self.d.work.events(kind="DispatchDraft")), [])
        drafted = self.cli("draft", "Birch-W", "--autocompact", "500k", "--effort", "high")
        self.assertEqual(drafted.returncode, 0, drafted.stderr)
        self.assertIn("skipped", drafted.stdout)
        ref = drafted.stdout.split()[-2]
        self.assertEqual(messages.read(self.d, ref)[0]["changes"], {"effort": "high"})
        refused = self.cli("approve", ref, "--idle")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("only a person", refused.stderr)
        self.assertNotEqual(self.cli("approve", ref).returncode, 0)

    # guards: esc-2512f6e78af349a6b2e53271fce6770f
    @cost("tool")
    def test_delayed_claude_redraw_between_settings(self):
        lab = self.lab()
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(root))
        self.enterContext(patch.object(pane, "TMUX", ("/usr/bin/tmux", "-S", "server", "-f", "/dev/null")))
        self.enterContext(patch.object(pane, "home", return_value=root))
        self.addCleanup(pane.tmux, "kill-server")
        exe = root / "claude"
        exe.symlink_to(sys.executable)
        client = CLIENT.replace('"reader"', repr(lab.actors["Birch-R"]["id"]))
        # Hold the redraw until the dispatcher has actually seen a hidden cursor.
        client = client.replace("        os.write(1, data)", r'''        os.write(1, data)
        if b"\r" in data:
            import time
            os.write(1, b"\x1b[?25l")
            while not (root / "redraw").exists():
                time.sleep(.01)
            os.write(1, ("\r\n" + prompt + "\x1b[?25h").encode())''')
        subprocess.run([*pane.TMUX, "new-session", "-d", "-x", "120", str(exe), "-c", client, str(root)],
                       check=True, capture_output=True, timeout=2)
        until((root / "claude.ready").exists, seconds=1)
        ref = messages.draft(self.d, self.author, "Birch-R", dict(autocompact="500k", effort="high"), 500)
        transport = Mock(programs=Mock(), verifier=Mock(rehearsal=False))
        real_route, address = messages.route, pane.address
        def route(d, *args, **kwargs):
            return real_route(transport, *args, **kwargs)
        def observe(*args, **kwargs):
            row = address(*args, **kwargs)
            if row is None:
                self.assertEqual((root / "claude.input").read_bytes(), b"/autocompact 500000\r")
                (root / "redraw").touch()
            return row
        with patch.object(messages, "route", route), patch.object(pane, "address", observe):
            messages.review(self.d, ref, dry_run=False)
        self.assertTrue((root / "redraw").exists())
        received = root / "claude.input"
        until(lambda: received.read_bytes().count(b"\r") == 2, seconds=1)
        self.assertEqual(received.read_bytes(), b"/autocompact 500000\r/effort high\r")
        self.assertIn("Submitted", messages.status(self.d, ref, self.author))

    # guards: esc-3d534bba629c4de4b6767eb077ec021c
    @cost("tool")
    def test_review_sign_and_deliver_once_with_no_ordinary_notice(self):
        lab = self.lab()
        with self.assertRaises(Problem):
            messages.draft(self.d, lab.actors["Birch-R"], "Birch-W", dict(effort="high"), 500)
        ref = messages.draft(self.d, self.author, "Birch-R", dict(autocompact="400k", effort="high"), 500)
        with self.assertRaisesRegex(Problem, "installed"):
            messages.review(self.d, ref, dry_run=False)
        with patch.object(messages, "route", return_value="simulated") as route:
            messages.review(self.d, ref, dry_run=True)
            self.assertIn("autocompact 400000", self.out.getvalue())
            self.assertIn("later sessions", self.out.getvalue())
            self.sign.assert_not_called()
            messages.review(self.d, ref, dry_run=False)
            with self.assertRaisesRegex(Problem, "Already attempted"):
                messages.review(self.d, ref, dry_run=False)
            self.sign.assert_called_once()
            self.assertEqual([c.args[3] for c in route.call_args_list if not c.args[4]],
                             [("autocompact", "400000"), ("effort", "high")])
        self.assertIn("Submitted", self.cli("status", ref).stdout)
        for kind in ("DispatchDelivery", "DispatchDraft", "DispatchApproval"):
            self.assertEqual(list(self.d.work.events(kind=kind)), [])
        with self.assertRaisesRegex(Problem, "unknown DispatchDraft"):
            self.d.proposal(ref)

    @cost("tool")
    def test_change_during_signing_and_uncertain_second_setting(self):
        lab = self.lab()
        def draft():
            return messages.draft(self.d, self.author, "Birch-R", dict(autocompact="auto", effort="max"), 500)
        old, ref = draft(), draft()
        with self.assertRaisesRegex(Problem, "replaced"):
            messages.review(self.d, old, dry_run=True)
        def change(d, raw):
            d.work.apply(itl.put(CONTROL, "stopped", 0))
            d.work.apply(itl.put(CONTROL, None, 1))
            return lab.sign(raw)
        with patch.object(messages, "route", return_value="preview") as route:
            apply = self.d.work.apply
            def advance(*changes, **kwargs):
                apply(itl.put("dispatch/test-head", True, 0))
                return apply(*changes, **kwargs)
            with patch.object(self.d.work, "apply", advance), self.assertRaises(itl.Refused):
                messages.review(self.d, ref, dry_run=False)
            self.assertEqual(self.d.work.value(messages.slot(ref)), ("pending", 1))
            self.assertTrue(route.call_args.args[-1])
            self.sign.side_effect = change
            with self.assertRaisesRegex(Problem, "changed"):
                messages.review(self.d, ref, dry_run=False)
            self.assertTrue(route.call_args.args[-1])
            self.sign.side_effect = lambda _, raw: lab.sign(raw)
            ref = draft()
            route.side_effect = ["preview", "submitted", OSError()]
            with self.assertRaises(OSError):
                messages.review(self.d, ref, dry_run=False)
            self.assertIn("effort unconfirmed", self.cli("status", ref).stdout)
            with self.assertRaisesRegex(Problem, "Already attempted"):
                messages.review(self.d, ref, dry_run=False)
            ref = draft()
            self.d.clock = lambda: 500
            with self.assertRaisesRegex(Problem, "expired"):
                messages.review(self.d, ref, dry_run=False)

    @cost("tool")
    def test_operator_draft_cancel_before_signing_and_readonly_errors(self):
        lab = self.lab()
        ref = messages.draft(self.d, itl.PERSON, "Birch-R", dict(effort="high"), 500)
        self.assertEqual(messages.status(self.d, ref, itl.PERSON), "Pending personal approval.")
        denied = self.cli("status", ref)
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("Only the author or operator", denied.stderr)
        with patch.object(messages, "route", return_value="preview") as route:
            self.sign.side_effect = KeyboardInterrupt()
            with self.assertRaisesRegex(Problem, "Cancelled"):
                messages.review(self.d, ref, dry_run=False)
            self.assertEqual(messages.status(self.d, ref, itl.PERSON), "Pending personal approval.")
            self.sign.side_effect = lambda _, raw: lab.sign(raw)
            messages.review(self.d, ref, dry_run=False)
            self.assertEqual([c.args[3] for c in route.call_args_list if not c.args[4]], [("effort", "high")])
        self.assertIn("Submitted", messages.status(self.d, ref, itl.PERSON))
        approvals = list(self.d.work.events(kind="DispatchSettingsApproval"))
        self.assertEqual(len(approvals), 1)
        self.assertEqual(approvals[0]["event"]["data"]["channel"], "rehearsal")
        err = io.StringIO()
        with patch.object(messages, "connect", return_value=self.d), \
                patch.object(messages, "review", side_effect=OSError("boom")), \
                patch.object(sys, "stderr", err):
            self.assertEqual(messages.main(["review", ref]), 1)
        self.assertIn("Nothing was sent", err.getvalue())
        self.assertNotIn("unconfirmed", err.getvalue().lower())
