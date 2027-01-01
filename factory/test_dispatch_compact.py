"""Disposable clients and an in-memory Pairs journal. No input to a working terminal."""
from contextlib import chdir
import base64
import hashlib
import io
import json
import socket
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
from factory.base.problem import Problem
from factory.services import dispatch_compact as control, dispatch_codex as codex, dispatch_pane as pane
from factory.services import dispatch_groups, pair_dispatch
from factory.services.dispatch_files import Vault
from factory.test_dispatch_groups import DispatchFixture, packet


class Control(DispatchFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.d.verifier.rehearsal = False
        self.d.vault = Vault(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve())
        self.enterContext(patch.object(control, "foreground"))
        self.locate = self.enterContext(patch.object(pane, "locate"))
        self.original = pane.compact
        self.send = self.enterContext(patch.object(pane, "compact"))

    def request(self):
        return control.compact(self.d, "Birch-W", dry_run=False)

    def test_operator_only_and_never_an_ordinary_message(self):
        from factory.services import dispatch_approval
        with patch.object(control, "foreground", dispatch_approval.foreground), patch.object(control, "connect") as connect, \
                patch.object(sys, "stderr", io.StringIO()), patch.dict(os.environ, CODEX_THREAD_ID="reader"):
            self.assertEqual(control.main(["Birch-W", "--idle"]), 1)
            for args in ([], ["Birch-W"], ["Birch-W", "--idle", "text"], ["Birch-W", "--idle", "--dry-run"]):
                with self.assertRaises(SystemExit):
                    control.main(args)
            connect.assert_not_called()
        for command in ("/compact", "dispatch compact Birch-W --idle", "/usr/local/lib/itl-pairs/dispatch compact Birch-W --idle"):
            self.assertTrue(dispatch_groups.reserved(self.d.work, packet(["Birch-W"], command)))
        self.d.verifier.rehearsal = True
        with self.assertRaisesRegex(Problem, "installed"):
            self.request()
        self.locate.assert_not_called()

    def test_exact_seat_even_after_close_and_no_mailbox_effect(self):
        ref = self.values["pairs/active/Birch-W"][0]
        self.d.work.events.side_effect = lambda **kw: [self.records[ref]]
        self.d.work.show.side_effect = lambda _: dict(event=dict(kind="PairHandoff", actor=self.actor,
                                                       data=dict(member=ref, state="closed"), inputs=[ref]))
        self.values["pairs/active/Birch-W"] = (None, 2)
        self.locate.return_value = None
        with patch.object(codex, "compact", side_effect=lambda thread, check, dry: (check(), thread, dry)) as ask:
            result = control.compact(self.d, "Birch-W", dry_run=True)
        self.assertIn("reader", result)
        self.assertEqual(ask.call_args.args[2], True)
        self.d.work.apply.assert_not_called()
        self.d.programs.queue.assert_not_called()
        self.send.assert_not_called()

    def test_stop_replacement_or_move_during_lookup_refuses_send(self):
        def send(target, actor, check, dry_run):
            self.values[field] = changed
            check()
            self.fail("stale request")
        self.send.side_effect = send
        for field, changed in [(pair_dispatch.CONTROL, (None, 2)), ("pairs/moving/Birch-W", ("sync", 1)),
                               ("pairs/owner/Birch-W", ("other", 2)), ("pairs/active/Birch-W", (self.ref, 2))]:
            with self.subTest(field=field), patch.dict(self.values), self.assertRaises(Problem):
                self.request()
        self.assertEqual(self.send.call_count, 4)

    def test_changed_conversation_or_stop_never_submits_partial_input(self):
        target = pane.Pane("10", "%3", "23", "/dev/pts/1", "codex", 45, "67")
        self.locate.return_value = target
        self.send.side_effect = self.original
        with patch.object(pane, "address", return_value="3"), patch.object(pane, "verify") as verify, \
                patch.object(pane, "tmux", side_effect=["› ", "10", "› ", "10"]), patch.object(pane, "send") as send:
            def pause(*args, **kwargs):
                self.values[pair_dispatch.CONTROL] = ("stopped", 1)
            with patch.dict(self.values), self.assertRaisesRegex(Problem, "partial input"):
                send.side_effect = pause
                self.request()
            send.assert_called_once_with(target, "3", submit=False, change=None)
            send.reset_mock()
            send.side_effect = None
            verify.side_effect = [None, Problem("different client")]
            with self.assertRaisesRegex(Problem, "partial input"):
                self.request()
            send.assert_called_once_with(target, "3", submit=False, change=None)

    def test_concurrent_requests_do_not_queue(self):
        owner = self.desk.manifest(self.batch)["recipients"][0]["owner"]
        with control.exclusive(self.d, owner), self.assertRaisesRegex(Problem, "in progress"):
            self.request()
        self.locate.assert_not_called()

    def test_dry_run_error_never_reports_unconfirmed(self):
        err = io.StringIO()
        with patch.object(control, "connect", return_value=self.d), \
                patch.object(control, "compact", side_effect=OSError("boom")), \
                patch.object(sys, "stderr", err):
            self.assertEqual(control.main(["Birch-W", "--dry-run"]), 1)
        self.assertIn("Nothing was sent", err.getvalue())
        self.assertNotIn("unconfirmed", err.getvalue().lower())


class Daemon(unittest.TestCase):
    def test_local_websocket_reads_only_the_matching_answer(self):
        nonce = os.urandom(16)
        magic = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        accept = base64.b64encode(hashlib.sha1(base64.b64encode(nonce) + magic).digest())
        left, right = socket.socketpair()
        with left, right:
            right.settimeout(1)
            right.sendall(b"HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
            with patch.object(os, "urandom", return_value=nonce):
                client = codex.Connection(left)
            self.assertIn(b"Upgrade: websocket", right.recv(1024))
            result = {"thread": {"id": "a" * 150}}
            body = json.dumps(dict(id=2, result=result)).encode()
            # A ping may be interleaved with a fragmented text message.
            right.sendall(b'\x81\x02{}\x01\x04' + body[:4] + b'\x89\x00\x80\x7e' + (len(body) - 4).to_bytes(2) + body[4:])
            params = dict(threadId="b" * 100, includeTurns=False)
            self.assertEqual(client.request(2, "thread/read", **params), result)
            frame = right.recv(1024)
            self.assertEqual(frame[:2], b"\x81\xfe")
            # Only the first frame is the call. A masked pong may follow it.
            frame = frame[:8 + int.from_bytes(frame[2:4], "big")]
            mask = frame[4:8]
            raw = bytes(b ^ mask[n % 4] for n, b in enumerate(frame[8:]))
            self.assertEqual(json.loads(raw), dict(id=2, method="thread/read", params=params))
            right.sendall(b'\x81\x08{"id":4}')
            with self.assertRaisesRegex(Problem, "refused"):
                client.request(3, "thread/compact/start", threadId="reader")
            client.response.close()

    def test_shared_server_needs_exact_idle_thread_and_does_not_resume(self):
        thread = "11111111-1111-4111-8111-111111111111"
        with patch.object(codex, "home", return_value=Path("/fiction")), patch.object(codex.socket, "socket") as sock, \
                patch.object(codex, "Connection") as connection:
            sock.return_value.__enter__.return_value.getsockopt.return_value = codex.struct.pack("3i", 1, os.getuid(), 1)
            ask = connection.return_value.request
            for state, who in (("active", thread), ("notLoaded", thread), ("idle", "another")):
                ask.side_effect = [{}, {"thread": dict(id=who, status=dict(type=state))}]
                with self.assertRaisesRegex(Problem, "exact idle"):
                    codex.compact(thread, Mock(), False)
                self.assertEqual(ask.call_count, 2)
                ask.reset_mock()
            for dry, lost in ((True, False), (False, False), (False, True)):
                ask.reset_mock()
                ask.side_effect = [{}, {"thread": dict(id=thread, status=dict(type="idle"))}, {"data": []}, OSError() if lost else {}]
                if lost:
                    with self.assertRaisesRegex(Problem, "unconfirmed"):
                        codex.compact(thread, Mock(), dry)
                else:
                    codex.compact(thread, Mock(), dry)
                methods = [call.args[1] for call in ask.call_args_list]
                self.assertEqual(methods, ["initialize", "thread/read", "thread/queue/list"] + ([] if dry else ["thread/compact/start"]))
                self.assertEqual(ask.call_args_list[1].kwargs, dict(threadId=thread, includeTurns=False))
                if not dry:
                    self.assertEqual(ask.call_args.kwargs, dict(threadId=thread))

    # guards: esc-2de58b5018fc40bca1c56f0ea275fb8d
    def test_queued_or_unavailable_work_blocks_both_controls(self):
        thread = "11111111-1111-4111-8111-111111111111"
        with patch.object(codex, "home", return_value=Path("/fiction")), patch.object(codex.socket, "socket") as sock, \
                patch.object(codex, "Connection") as connection:
            sock.return_value.__enter__.return_value.getsockopt.return_value = codex.struct.pack("3i", 1, os.getuid(), 1)
            ask = connection.return_value.request
            for change in (None, ("effort", "high")):
                for queue in ({"data": [{}]}, {"data": [], "nextCursor": "more"}, {}, Problem("unavailable"), OSError()):
                    ask.reset_mock()
                    ask.side_effect = [{}, {"thread": dict(id=thread, status=dict(type="idle"))}, queue]
                    with self.assertRaisesRegex(Problem, "queue"):
                        codex.submit(thread, Mock(), False, change)
                    ask.assert_called_with(3, "thread/queue/list", threadId=thread, limit=1)
                    self.assertEqual(ask.call_count, 3)

    def test_presend_errors_and_invalid_thread_are_not_unconfirmed(self):
        with self.assertRaisesRegex(Problem, "registered Codex thread"):
            codex.compact("not-a-uuid", Mock(), True)
        thread = "11111111-1111-4111-8111-111111111111"
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        with patch.object(codex, "home", return_value=root):
            for dry in (True, False):
                with self.assertRaisesRegex(Problem, "Cannot reach") as caught:
                    codex.compact(thread, Mock(), dry)
                self.assertNotIn("unconfirmed", str(caught.exception).lower())
        left, right = socket.socketpair()
        with left, right:
            right.settimeout(1)
            right.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            real_close = codex.http.client.HTTPResponse.close
            closed = []
            def track_close(response):
                closed.append(response)
                return real_close(response)
            with patch.object(codex.http.client.HTTPResponse, "close", track_close):
                with self.assertRaisesRegex(Problem, "refused"):
                    codex.Connection(left)
                self.assertEqual(len(closed), 1)


CLIENT = r"""
import os, sys, json, tty
from pathlib import Path
client, root = Path(sys.executable).name, Path(sys.argv[1])
pid = os.getpid()
if client == "claude":
    folder = root / ".claude/sessions"
    folder.mkdir(parents=True)
    began = Path("/proc/self/stat").read_text().rpartition(")")[2].split()[19]
    (folder / f"{pid}.json").write_text(json.dumps(dict(pid=pid, procStart=began, sessionId="reader")))
else:
    folder = root / (".codex/thread-writer-locks" if client == "codex" else ".gemini/antigravity-cli/presence")
    folder.mkdir(parents=True)
    lock = (folder / "reader.lock").open("w")
tty.setraw(0)
prompt = dict(claude="❯\xa0", codex="› ", agy="> ")[client]
os.write(1, ("\r\n" + prompt).encode())
(root / (client + ".ready")).touch()
with (root / (client + ".input")).open("wb", buffering=0) as out:
    while True:
        data = os.read(0, 128)
        out.write(data)
        os.write(1, data)
"""


class Terminal(unittest.TestCase):
    # guards: esc-c4ff8e4d8c9a4d3db2118120b86cafa6
    def test_drafts_are_never_hints(self):
        for client, prefix in pane.PROMPT.items():
            for hint in ("\033[2mTry this\033[0m", "\033[2;3mTry this\033[0m", "\033[2;38;5;244mTry this\033[0m",
                         "\033[2;38:2::100:100:100mTry this\033[0m"):
                self.assertTrue(pane.prompt(prefix + " " + hint, client), hint)
            for draft in ("x", "  saved", "\033[38;5;2mtext", "\033[38;2;2;2;2mtext", "\033[38:5:2mtext",
                          "\033[2mhint\033[0mtext", "\033[2mhint\033[0;1mdraft\033[0m", "\033[2mhint\033[22;31mdraft\033[0m"):
                self.assertFalse(pane.prompt(prefix + " " + draft, client), draft)

    def test_exited_client_and_malformed_pane_fail_cleanly(self):
        gone = pane.Pane("10", "%3", "23", "/dev/pts/1", "claude", 2**30, "67")
        with self.assertRaisesRegex(Problem, "Foreground client"):
            pane.verify(gone, dict(client="claude", id="reader"))
        with patch.object(pane, "tmux", return_value="10 %3 23 /dev/pts/1\n"):
            with self.assertRaisesRegex(Problem, "Unexpected tmux address"):
                pane.locate(dict(client="claude", id="reader"))

    def test_foreign_lock_paths_cannot_identify_a_terminal(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for client, folder in (("codex", "thread-writer-locks"), ("agy", "presence")):
            other = root / "other" / folder
            other.mkdir(parents=True)
            with (other / "reader.lock").open("w"), self.assertRaises(ValueError):
                pane.processes.conversations(client, os.getpid(), root, standard_home=True)

    @cost("tool")
    def test_three_dedicated_clients_only_receive_the_native_command(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        # Keep the Unix socket short even under a long TMPDIR.
        self.enterContext(patch.object(pane, "TMUX", ("/usr/bin/tmux", "-S", "server", "-f", "/dev/null")))
        self.enterContext(chdir(root))
        self.enterContext(patch.object(pane, "home", return_value=root))
        self.addCleanup(pane.tmux, "kill-server")
        for i, client in enumerate(pane.PROMPT):
            exe = root / client
            exe.symlink_to(sys.executable)
            subprocess.run([*pane.TMUX, "new-window" if i else "new-session", "-d", str(exe), "-c", CLIENT, str(root)],
                           check=True, capture_output=True, timeout=2)
            until((root / (client + ".ready")).exists, seconds=1)
            actor = dict(client=client, id="reader")
            target = pane.locate(actor)
            self.assertIsNotNone(target, client)
            self.assertIsNone(pane.locate(dict(actor, id="other")))
            received = root / (client + ".input")
            self.assertIn("no input", pane.compact(target, actor, Mock(), True))
            self.assertEqual(received.read_bytes(), b"")
            self.assertIn("submitted", pane.compact(target, actor, Mock(), False))
            until(lambda: received.read_bytes().endswith(b"\r"), seconds=1)
            self.assertEqual(received.read_bytes(), b"/compact\r")

    # guards: esc-f4240cf5a69a4d2e9b842ac62e019aaf esc-2d0761221493476ea13802207c3a6f96
    @cost("tool")
    def test_synchronized_narrow_and_scrollback_panes(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(pane, "TMUX", ("/usr/bin/tmux", "-S", "server", "-f", "/dev/null")))
        self.enterContext(chdir(root))
        self.enterContext(patch.object(pane, "home", return_value=root))
        self.addCleanup(pane.tmux, "kill-server")
        exe = root / "claude"
        exe.symlink_to(sys.executable)
        scrollback = CLIENT.replace(r'os.write(1, ("\r\n" + prompt).encode())',
                                    r'os.write(1, (prompt + "/compact\r\nCompacted.\r\n" + prompt).encode())')
        subprocess.run([*pane.TMUX, "new-session", "-d", "-x", "80", "-y", "24", str(exe), "-c", scrollback, str(root)],
                       check=True, capture_output=True, timeout=2)
        until((root / "claude.ready").exists, seconds=1)
        actor = dict(client="claude", id="reader")
        target = pane.locate(actor)
        self.assertIsNotNone(target)
        received = root / "claude.input"
        sibling = root / "sibling.input"
        # Synchronized panes must never broadcast keystrokes to a sibling pane.
        subprocess.run([*pane.TMUX, "split-window", "-d", "-t", target.target,
                        sys.executable, "-c",
                        "import os, sys, tty; tty.setraw(0); out=open(sys.argv[1],'wb',buffering=0)\n"
                        "while True: out.write(os.read(0, 64))", str(sibling)],
                       check=True, capture_output=True, timeout=2)
        until(sibling.exists, seconds=1)
        pane.tmux("set-window-option", "-t", target.target, "synchronize-panes", "on")
        with self.assertRaises(Problem):
            pane.compact(target, actor, Mock(), False)
        self.assertEqual(received.read_bytes(), b"")
        self.assertEqual(sibling.read_bytes(), b"")
        pane.tmux("set-window-option", "-t", target.target, "synchronize-panes", "off")
        other_pane = [p for p in pane.tmux("list-panes", "-F", "#{pane_id}").splitlines() if p != target.target][0]
        pane.tmux("kill-pane", "-t", other_pane)
        # A pane too narrow for the command must refuse before typing anything.
        pane.tmux("resize-window", "-t", target.target, "-x", "10", "-y", "24")
        with self.assertRaises(Problem):
            pane.compact(target, actor, Mock(), False)
        self.assertEqual(received.read_bytes(), b"")
        pane.tmux("resize-window", "-t", target.target, "-x", "80", "-y", "24")
        # An earlier /compact in scrollback must not block Enter on the current prompt.
        self.assertIn("submitted", pane.compact(target, actor, Mock(), False))
        until(lambda: received.read_bytes().endswith(b"\r"), seconds=1)
        self.assertEqual(received.read_bytes(), b"/compact\r")
        # Even with an earlier /compact in scrollback, a same-length draft on the cursor row must refuse Enter.
        draft_root = root / "draft"
        draft_root.mkdir()
        draft_exe = draft_root / "claude"
        draft_exe.symlink_to(sys.executable)
        draft_client = CLIENT.replace(r'os.write(1, ("\r\n" + prompt).encode())',
                                      r'os.write(1, (prompt + "/compact\r\nCompacted.\r\n" + prompt + "my draft").encode())')
        subprocess.run([*pane.TMUX, "new-window", "-d", str(draft_exe), "-c", draft_client, str(draft_root)],
                       check=True, capture_output=True, timeout=2)
        until((draft_root / "claude.ready").exists, seconds=1)
        with patch.object(pane, "home", return_value=draft_root):
            draft_target = pane.locate(actor)
            self.assertIsNotNone(draft_target)
            with self.assertRaises(Problem):
                pane.send(draft_target, "2", submit=True)
        self.assertEqual((draft_root / "claude.input").read_bytes(), b"")
        # Dismissals can consume Enter and inline suggestions can alter a command.
        for n, screen in enumerate((r'"Esc to dismiss\r\n" + prompt',
                                    r'prompt + "/compact\x1b[2m hint\x1b[0m\x1b[5D"')):
            client_root = root / str(n)
            client_root.mkdir()
            script = CLIENT.replace(r'"\r\n" + prompt', screen)
            subprocess.run([*pane.TMUX, "new-window", "-d", str(exe), "-c", script, str(client_root)],
                           check=True, capture_output=True, timeout=2)
            until((client_root / "claude.ready").exists, seconds=1)
            with patch.object(pane, "home", return_value=client_root):
                target = pane.locate(actor)
                self.assertIsNotNone(target)
                with self.assertRaises(Problem):
                    if n == 0:
                        pane.compact(target, actor, Mock(), False)
                    else:
                        pane.send(target, pane.address(target, 10), submit=True)
            self.assertEqual((client_root / "claude.input").read_bytes(), b"")
