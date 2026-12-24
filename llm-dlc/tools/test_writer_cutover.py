"""Exercise the public cutover barrier, explicit selections and early refusal on disposable repositories."""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import checkpoint
from factory.landing.commit_writer import LINE, WriterError
from factory.briefs import queue_state
from factory.briefs import single_run
from factory.older import sync
from factory.older.sync_commands.writer import submit
from test_writer_workflows import Outage
from factory.landing import writer_commit
from factory.landing import writer_effects
from factory.briefs import writer_polls
from factory.briefs import writer_runs
from factory.base import decided, places
from factory.landing import writer_workspace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class WhoMadeACommit(unittest.TestCase):
    def test_an_unreadable_maker_record_cannot_leave_a_sole_producer(self):
        from factory.landing.writer_trace import makers
        from factory.older.sync_commands.writer import attributed

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "commits-made.jsonl"
            services = mock.Mock()
            services.state.STATE = root
            services.repo.jj.return_value = SimpleNamespace(returncode=0, stdout="one")
            first = json.dumps({"change": "one", "session": "first"}) + "\n"
            path.write_text(first * 2)
            self.assertEqual(attributed(services, "candidate"), "first")
            path.write_text(first + json.dumps({"change": "one", "session": "other"}))
            self.assertEqual(makers(root, "one"), ["first", "other"])
            self.assertIsNone(attributed(services, "candidate"))
            damaged = [json.dumps({"change": "one", "session": s}) for s in (None, 7, [], "", " ", "bad id")]
            for tail in ["{", "null", "[]", "{}", json.dumps({"change": "one"}), *damaged]:
                with self.subTest(tail=tail):
                    for text in (first + tail, tail + "\n" + first):
                        path.write_text(text)
                        self.assertEqual(makers(root, "one"), [])
                        self.assertIsNone(attributed(services, "candidate"))

    def test_the_session_that_ran_the_command_is_named_apart_from_one_that_was_at_work_beside_it(self):
        from factory.landing import writer_trace

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".jj").mkdir()
            rows = (("one", "maker"), ("two", "beside"), ("two", 7))
            (root / "commits-made.jsonl").write_text("".join(json.dumps({"change": c, "session": s}) + "\n" for c, s in rows))
            services = mock.Mock()
            services.repo.REPO, services.state.STATE = root, root
            services.repo.session_trailers.return_value = [("maker", ""), ("beside", "")]
            with (mock.patch("checkpoint.resolve", return_value={"commit": "c" * 40, "change": "one", "description": "x"}),
                  mock.patch.object(writer_trace, "configured", return_value=None), mock.patch.object(writer_trace, "Authority"),
                  mock.patch.object(writer_trace, "Evidence"), mock.patch.object(writer_trace, "promotion"),
                  contextlib.redirect_stdout(io.StringIO()) as out):
                doc = writer_trace.lookup(services, "@-")
                writer_trace.run(services, ["@-"], False)
            self.assertEqual((doc["madeBy"], [row["session"] for row in doc["bindings"]]), (["maker"], ["maker", "beside"]))
            self.assertIn("  made by maker\n", out.getvalue())
            self.assertEqual(writer_trace.makers(root, None) + writer_trace.makers(root / "none", "one"), [])


class Cutover(unittest.TestCase):
    @cost("tool")
    def test_rejected_checkpoint_keeps_the_line_and_stopped_poll_independent(self):
        host = Outage(self)
        _, first, _ = host.producer("first", host.base)
        writer_polls.configure(host.authority, "stopped")
        wake = writer_polls.trigger(host.authority, "first", 1, "test-receipt")
        before = host.fixture.remote_ref("develop")
        hook = host.fixture.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertEqual(host.fixture.run_checkpoint("--rev", first["after"])[0], 1)
        self.assertEqual(host.fixture.remote_ref("develop"), before)
        _, second, _ = host.producer("second", first["after"])
        self.assertEqual(
            writer_effects.work(host.authority, "poll", lambda e: writer_polls.deliver(host.authority, e))[0]["result"][
                "state"
            ],
            "stopped-or-superseded",
        )
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.command(wake["id"])["answer"]["mutations"], 0)
            self.assertEqual(
                ledger.db.execute("SELECT count(*) FROM commands WHERE kind='RequestPromotion'").fetchone()[0], 0
            )
        tip = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip()
        self.assertEqual(tip, second["after"])
        self.assertEqual(host.fixture.puts, [])
        hook.unlink()
        self.assertEqual(host.fixture.run_checkpoint("--rev", first["after"])[0], 0)
        self.assertEqual(host.fixture.remote_ref("develop"), first["after"])

        # An armed wake uses the ordinary queue entry point without waiting for the handover lock.
        writer_polls.configure(host.authority, "armed")
        writer_polls.trigger(host.authority, None, None, "after-restart")
        queue = SimpleNamespace(read=lambda root: {}, cmd_next=mock.Mock(return_value={"started": "next-leg"}))
        with mock.patch("factory.briefs.brief_queue", queue):
            work = writer_effects.work(host.authority, "poll", lambda e: writer_polls.deliver(host.authority, e))
        queue.cmd_next.assert_called_once_with(host.root, False, wait=0)
        self.assertEqual(work[0]["result"]["started"], ["next-leg"])

        # A contended handover can lack a holder note. Its empty mapping is still a busy result.
        pending = writer_polls.trigger(host.authority, None, None, "busy")
        queue.cmd_next.return_value = {"busy": {}}
        with mock.patch("factory.briefs.brief_queue", queue):
            work = writer_effects.work(host.authority, "poll", lambda e: writer_polls.deliver(host.authority, e))
        self.assertEqual(work[0]["state"], "retry")
        self.assertNotIn("consecutiveFailures", work[0]["result"])
        with host.authority.ledger() as ledger:
            self.assertNotEqual(ledger.command(pending["id"])["state"], "completed")

    @cost("tool")
    def test_watcher_wait_and_blocker_events_have_the_same_occurrence_keys_after_reopening(self):
        from test_run_operations import Operations

        host = Outage(self)
        example = Operations("test_a_watch_says_each_standing_thing_once_and_again_when_it_returns")
        try:
            with mock.patch.object(writer_workspace, "configured", return_value=host.authority):
                example.test_a_watch_says_each_standing_thing_once_and_again_when_it_returns()
            with host.authority.ledger() as ledger:
                old = [(f["kind"], f["blocker"]) for f in ledger.lookup() if "blocker" in f]
                self.assertEqual(len([r for r in old if r[0] == "JobActionObserved"]), 3)
                ledger.rebuild()
                self.assertEqual([(f["kind"], f["blocker"]) for f in ledger.lookup() if "blocker" in f], old)
            self.assertEqual(
                subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(), host.base
            )
        finally:
            example.doCleanups()

    @cost("tool")
    def test_an_older_site_worker_cannot_regress_the_visible_release_and_a_fresh_clone_reads_the_tag(self):
        from factory.landing.commit_writer import Authority
        import writer_projections

        host = Outage(self)
        receipts = host.land_two()
        events = []
        for landing, _ in receipts:
            sha = landing["after"]
            code, out, err = host.fixture.run_release("--rev", sha)
            self.assertEqual(code, 0, err + out)
            with host.authority.ledger() as ledger:
                events.append(next(e for e in ledger.lookup(commit=sha) if e["kind"] == "MainAdvanced"))
        current = writer_projections.site(host.authority, events[-1])
        self.assertEqual(writer_projections.site(host.authority, events[0])["state"], "superseded")
        with self.assertRaisesRegex(WriterError, "promotion tag"):
            writer_projections.site(host.authority, {**events[0], "tag": events[-1]["tag"]})
        self.assertEqual(writer_projections.visible_site(host.authority), current)
        fresh = host.root.parent / "cold-site"
        subprocess.run(
            ["git", "clone", "--quiet", "--branch", "main", str(host.fixture.remote), str(fresh)], check=True
        )
        public = writer_projections.visible_site(Authority(fresh))
        self.assertEqual(public["revision"], current["revision"])
        self.assertEqual(public["inventory"], current["inventory"])
        from factory.landing import writer_trace

        named = hashlib.sha256(b"historical fixture").hexdigest()
        locator = sync.log_url("legacy-session", named)
        historical = host.fixture.commit(
            "Inspect an older record\n\nLLM-Trace-Log: " + locator, {"legacy.txt": "record"}
        )
        with mock.patch.object(
            sync, "fetch_log", side_effect=AssertionError("a historical lookup contacted the network")
        ):
            (row,) = writer_trace.lookup(sync.services(), historical)["bindings"]
        self.assertEqual((row["historicalLocator"], row["binding"], row["state"]), (locator, named, "pending"))
        self.assertNotIn("publicUrl", row)

    @cost("tool")
    def test_paused_baseline_imports_earlier_notification_and_preserves_the_authored_brief(self):
        host = Outage(self, baseline_files={"brief.md": "Selected by the operator\n"}, initialize=False)
        directory = (host.root / queue_state.QUEUE).parent
        directory.mkdir(exist_ok=True, parents=True)
        token = "old-observation"
        prior = {"job": "case-proof", "reason": "stuck", "level": "action", "source": "collector"}
        state = {
            "entries": [{"name": "one", "copy": "brief.md", "source": "brief.md", "state": "queued", "done": []}],
            "watchSaid": json.dumps({"jobActions": {token: prior}}),
        }
        (host.root / queue_state.QUEUE).write_text(json.dumps(state))

        def cli(*arguments):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                code = sync.run("writer", list(arguments))
                self.assertEqual(code, 0, err.getvalue())
            return json.loads(out.getvalue())

        self.assertEqual(cli("status")["mode"]["mode"], "uninitialized")
        self.assertEqual(cli("receipt", "unsubmitted")["state"], "unknown")
        self.assertFalse((host.authority.directory / "events.sqlite").exists())
        shared = host.authority.directory / "events.sqlite-shm"
        shared.parent.mkdir(exist_ok=True)
        shared.write_bytes(b"orphan")
        wal = shared.with_name("events.sqlite-wal")
        wal.write_bytes(b"unresolved")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sync.run("writer", ["init", "--base", host.base]), 1)
            self.assertIn("side files", err.getvalue())
        self.assertEqual((wal.read_bytes(), shared.read_bytes()), (b"unresolved", b"orphan"))
        wal.rename(host.root.parent / "fixture-wal")
        with shared.open("rb"), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sync.run("writer", ["init", "--base", host.base]), 1)
            self.assertIn("in use", err.getvalue())
        self.assertEqual(shared.read_bytes(), b"orphan")
        installed = cli("init", "--base", host.base, "--repository", "cutover-demo")
        retired, = shared.parent.glob("retired-*/events.sqlite-shm")
        self.assertEqual(retired.read_bytes(), b"orphan")
        self.assertEqual(installed["mode"]["mode"], "paused")
        self.assertEqual(cli("init", "--base", host.base)["import"], installed["import"])
        self.assertEqual(writer_effects.work(host.authority, "notify", self.fail), [])
        (host.root / "brief.md").write_text("Changed after initial authorization\n")
        loaded = writer_runs.brief_at(host.authority, host.root, state["entries"][0], 0)
        self.assertEqual(loaded["digest"], hashlib.sha256(b"Selected by the operator\n").hexdigest())
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.status(), [])
            self.assertEqual(
                ledger.db.execute("SELECT count(*) FROM events WHERE kind='JobActionObserved'").fetchone()[0], 1
            )
            self.assertEqual(writer_polls.mode(ledger)["authority"], "watcher-only")
        cli("activate", "--version", "1")
        landed = host.producer("after-cutover", host.base)[1]
        cli("pause")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sync.run("writer", ["activate", "--version", "2"]), 1)
        self.assertEqual(cli("activate", "--version", "1")["tip"], landed["after"])
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(),
            landed["after"],
        )

    @cost("tool")
    def test_limits_are_scoped_and_an_old_preparation_cannot_launch_after_reselection(self):
        host = Outage(self, baseline_files={"kept": "a" * 129, "small": "old"})
        oversized = host.root / "oversized"
        oversized.write_bytes(b"x" * 129)
        boundary = host.root / "boundary"
        boundary.write_bytes(b"x" * 128)
        (host.root / "small").write_text("new")
        with mock.patch.object(checkpoint, "MAX_BLOB", 128):
            with mock.patch.object(host.authority, "call", wraps=host.authority.call) as git:
                writer_commit.check_sizes(host.authority, ["boundary", "small"])
            self.assertFalse(any("--modified" in call.args for call in git.call_args_list))
            with self.assertRaisesRegex(WriterError, "129 bytes"):
                writer_commit.check_sizes(host.authority, ["oversized"])
            # A large tracked file matters only if it changed.
            writer_commit.check_sizes(host.authority, ["kept", "boundary"])
            (host.root / "kept").write_text("changed" * 20)
            with self.assertRaisesRegex(WriterError, "kept: 140 bytes"):
                writer_commit.check_sizes(host.authority, ["kept", "boundary"])
        (host.root / "kept").write_text("a" * 129)
        (host.root / "small").write_text("old")
        long = writer_workspace.generated_subject("Merge", "one very long case " * 10)
        self.assertTrue(long.startswith("Merge "))
        self.assertLessEqual(len(long), 72)
        run = single_run.Run(host.root, "selected")
        args = SimpleNamespace(
            leg_id=None, queue_record=None, brief=None, start_revision=host.base, prompt="Use my exact parent"
        )
        original = writer_runs.register(host.authority, sync.services(), run, args)
        later = host.fixture.commit("Admit an unrelated change", {"next": "present"})
        self.assertEqual(submit(sync.services(), host.authority, "later", host.base, later)["state"], "accepted")
        with host.authority.ledger() as ledger:
            self.assertIsNone(writer_runs.blocked(host.authority, ledger, run, original))
        with contextlib.redirect_stdout(io.StringIO()) as selected:
            self.assertEqual(
                sync.run("writer", ["select-parent", "--run", run.name, "--generation", "0", "--rev", later]), 0
            )
        self.assertEqual(json.loads(selected.getvalue())["payload"]["parent"], later)
        with self.assertRaisesRegex(WriterError, "selected parent"):
            writer_runs.reserve(host.authority, run, original)
        args.start_revision = None
        replacement = writer_runs.register(host.authority, sync.services(), run, args)
        self.assertNotEqual(replacement["id"], original["id"])
        # A failed check stays a failed check, even if a second read would permit the launch.
        for start in (lambda: writer_runs.reserve(host.authority, run, replacement),
                      lambda: writer_runs._drive(sync.services(), host.authority, replacement)):
            with mock.patch.object(queue_state, "read", side_effect=[queue_state.Problem("first read"), {"entries": []}]) as read:
                with self.assertRaisesRegex(queue_state.Problem, "first read"):
                    start()
                read.assert_called_once()
        self.assertTrue(writer_runs.reserve(host.authority, run, replacement))
        # Each answer is kept with what it rests on, a refusal too.
        kept = [r for r in decided.rows(decided.folder(host.root), "runs/start")
                if r["basis"]["asked"]["step"] == "reserve"]
        self.assertEqual([r["answer"] for r in kept], [{"refused": "member generation or selected parent changed"}, {"reserved": True}])
        chosen = [r["basis"]["selected"]["parent/" + run.name]["command"] for r in kept]
        self.assertEqual((chosen[0], bool(chosen[0])), (chosen[1], True))
        self.assertFalse(writer_runs.reserve(host.authority, run, replacement))
        # A queue that can't be read gives no other answer to a launch that is refused or done before anyone asks the queue.
        with mock.patch.object(queue_state, "read", side_effect=queue_state.Problem("cannot read the existing queue")) as read:
            self.assertFalse(writer_runs.reserve(host.authority, run, replacement))
            with host.authority.ledger() as ledger:
                self.assertEqual(writer_runs.blocked(host.authority, ledger, run, original), "run or writer generation superseded")
            read.assert_not_called()
        self.assertFalse(decided.gaps(decided.folder(host.root)))
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(), later
        )

    @cost("tool")
    def test_disposable_end_to_end_cutover_rehearsal_claude_worker_launch_landing_and_publication(self):
        """Disposable cutover rehearsal exercising the actual operational path: install writer, start a worker from
        a retained brief with visibility boundaries and an interrupted launch handoff (asserting one launch), commit
        through the Claude capture path with reviewed dropped types + an unreviewed type warning, land the worker's
        change, and publish via the queued promotion path against stand-ins."""
        import gzip
        from capture_store import CaptureStore
        from factory.landing import landing
        import promotion
        import run_common
        from test_promotion_records import paths

        brief_text = "# Approved rehearsal brief\nDo one verified slice.\n"
        host = Outage(
            self,
            baseline_files={
                "briefs/rehearsal.md": brief_text,
                "llm-dlc/tools/feature-loop.sh": "# fixture single-agent)\n",
                "hidden/note.txt": "must not be readable via brief_named\n",
            },
            initialize=False,
        )
        root = host.root
        with mock.patch.dict(os.environ, {"TMPDIR": "/tmp", "XDG_CACHE_HOME": str(root.parent)}):
            with places.scratch("renderer-") as scratch:
                self.assertEqual(Path(scratch).parent, root.parent / "in-the-loop/writer-tmp")
        qpath = root / queue_state.QUEUE
        qpath.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "name": "rehearsal-brief",
            "copy": "briefs/rehearsal.md",
            "source": "briefs/rehearsal.md",
            "state": "queued",
            "done": [],
        }
        qpath.write_text(json.dumps({"entries": [entry]}))

        def cli(*arguments):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = sync.run("writer", list(arguments))
            self.assertEqual(code, 0, err.getvalue() or out.getvalue())
            return json.loads(out.getvalue())

        cli("init", "--base", host.base, "--repository", "e2e-rehearsal")
        cli("activate", "--version", "1")

        # 1. Start a worker from the retained approved brief in a sibling workspace; verify visibility boundaries
        #    hold and an interrupted launch handoff launches the worker exactly once.
        approved = writer_runs.brief_at(host.authority, root, entry, 0)
        retained_brief = writer_runs.brief_file(host.authority, approved)
        self.assertEqual(retained_brief.read_text(), brief_text)
        self.assertEqual(retained_brief.name, hashlib.sha256(brief_text.encode()).hexdigest())
        # Mutating the checkout brief cannot change the retained approved bytes.
        (root / "briefs/rehearsal.md").write_text("# Unapproved later edit\n")
        worker_run = single_run.Run(root, "rehearsal-worker")
        self.assertEqual(
            single_run.brief_named(worker_run, str(retained_brief), "rehearsal-ws"), str(retained_brief.resolve())
        )
        for forbidden in (root / ".git/config", root / ".git/itl-writer-v1/events.sqlite"):
            with self.assertRaisesRegex(single_run.Problem, "repository metadata"):
                single_run.brief_named(worker_run, str(forbidden), "rehearsal-ws")

        start_args = [
            "start",
            "rehearsal-worker",
            "--workspace",
            "rehearsal-ws",
            "--brief",
            str(retained_brief),
            "--prompt",
            "Execute rehearsal brief",
            "--continue",
            "Continue rehearsal.",
            "--memory",
            "1G",
            "--leg-id",
            "rehearsal-leg-1",
            "--queue-leg",
        ]
        with (
            mock.patch.object(run_common, "nested_run_refusal", return_value=None),
            mock.patch.object(run_common, "loops_in", return_value=[]),
            mock.patch.object(single_run, "start_client", return_value=("claude", {"model": "fixture"})),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(single_run.main(start_args, root=root), 0)
            leg_id = json.loads(out.getvalue())["legCommand"]
            with host.authority.ledger() as ledger:
                leg_cmd = ledger.command(leg_id)
            launched = []

            def interrupted_spawn(*args):
                launched.append(args[0])
                raise OSError("interrupted launch handoff")

            with mock.patch.object(run_common, "detached", side_effect=interrupted_spawn):
                with self.assertRaisesRegex(OSError, "interrupted"):
                    writer_runs.drive(sync.services(), host.authority, leg_cmd)
                self.assertEqual(writer_runs.drive(sync.services(), host.authority, leg_cmd)["state"], "launch_unknown")
                writer_runs.started(host.authority, worker_run, leg_id, 424242)
                self.assertEqual(writer_runs.drive(sync.services(), host.authority, leg_cmd)["pid"], 424242)
            self.assertEqual(len(launched), 1)
        worker_ws = root.parent / f"{root.name}-rehearsal-ws"
        self.assertTrue(worker_ws.is_dir())
        # Confirm the worker can read the retained approved brief while normal checkout visibility still holds.
        self.assertEqual(retained_brief.read_text(), brief_text)
        (root / "only-on-integration.md").write_text("uncommitted integration file\n")
        with self.assertRaisesRegex(single_run.Problem, "is not in the workspace rehearsal-ws"):
            single_run.brief_named(worker_run, str(root / "only-on-integration.md"), "rehearsal-ws")
        writer_runs.ended(host.authority, worker_run, leg_id, 0)

        # 2. Worker commits through the Claude capture path with reviewed dropped types + an unreviewed future type.
        sid = "claude-rehearsal-session"
        claude_log = root.parent / f"{sid}.jsonl"
        ts = "2026-12-12T12:00:00Z"
        claude_rows = [
            {"type": "session-owner", "account" + "Uuid": "made-up", "organization" + "Uuid": "made-up"},
            {"type": "api-request-route", "provider": "fixture", "cred" + "ential": "fixture"},
            {"type": "api-request", "id": "req-1", "timestamp": ts, "params": {"body": "synthetic-wire-payload"}},
            {"type": "data-flow-records", "records": [{"marker": "synthetic-df-body"}]},
            {"type": "mode", "mode": "auto"},
            {"type": "permission-mode", "permissionMode": "auto"},
            {"type": "cost-state", "totalCostUSD": 0.42},
            {"type": "future-rehearsal-v1", "timestamp": ts, "body": "synthetic-future-rehearsal-body"},
            {"type": "ai-title", "aiTitle": "Rehearsal Claude session"},
            {"type": "user", "timestamp": ts, "message": {"role": "user", "content": "Implement the slice"}},
            {"type": "assistant", "timestamp": ts,
             "message": {"role": "assistant", "id": "m1", "model": "claude-fixture",
                         "content": [{"type": "thinking", "thinking": "synthetic-private-thought", "signature": "s"},
                                     {"type": "text", "text": "Implemented the slice"}]}},
            {"type": "system", "subtype": "compact_boundary", "timestamp": ts,
             "compactMetadata": {"trigger": "auto", "preTokens": 400000}},
        ]
        claude_log.write_text("\n".join(json.dumps(r) for r in claude_rows) + "\n")
        (worker_ws / "delivered.txt").write_text("rehearsal delivery\n")
        (worker_ws / "scratch.txt").write_text("keep outside commit\n")
        commit_out, commit_err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            for k, v in paths(worker_ws).items():
                stack.enter_context(mock.patch.object(sync, k, v))
            for k, v in {"running_session": sid, "own_transcript": True, "running_transcript": None}.items():
                stack.enter_context(mock.patch.object(sync, k, return_value=v))
            stack.enter_context(mock.patch.object(sync, "transcript_of", side_effect=lambda s: claude_log))
            stack.enter_context(
                mock.patch.object(sync, "session_transcripts", side_effect=AssertionError("walked unrelated sessions"))
            )
            stack.enter_context(
                mock.patch.object(sync, "all_manifests", side_effect=AssertionError("walked all historical manifests"))
            )
            stack.enter_context(contextlib.redirect_stdout(commit_out))
            stack.enter_context(contextlib.redirect_stderr(commit_err))
            self.assertEqual(
                sync.run("commit", ["--only", "delivered.txt", "-m", "Deliver rehearsal slice"]),
                0,
                commit_err.getvalue() or commit_out.getvalue(),
            )
        self.assertIn("future-rehearsal-v1", commit_err.getvalue())
        self.assertNotIn("synthetic-future-rehearsal-body", commit_err.getvalue())
        self.assertEqual((worker_ws / "scratch.txt").read_text(), "keep outside commit\n")

        # 3. Land the worker's scoped change onto the canonical line and verify cut content + private transfer.
        landed = landing.land(worker_run, "rehearsal-ws")
        self.assertEqual(landed["workspaceView"]["state"], "refreshed", landed)
        landed_sha = landed["commit"]
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(root), "rev-parse", LINE], text=True).strip(), landed_sha
        )
        self.assertEqual(host.authority.call("show", landed_sha + ":delivered.txt"), b"rehearsal delivery\n")
        receipt = host.authority.receipt(landed["submission"])
        (binding,) = receipt["evidence"]["bindings"]
        self.assertEqual(binding["session"], sid)
        restored_cut, plain = CaptureStore().restore(sid, binding["sha256"], binding["cutId"])
        self.assertEqual(hashlib.sha256(plain).hexdigest(), binding["sha256"])
        for forbidden_bytes in (b"api-request-route", b"made-up", b"synthetic-wire-payload", b"synthetic-df-body",
                                b"synthetic-future-rehearsal-body", b"synthetic-private-thought", b"session-owner"):
            self.assertNotIn(forbidden_bytes, plain)
        self.assertIn(b"compact_boundary", plain)
        self.assertIn(b"Rehearsal Claude session", plain)
        private = writer_effects.consume(sync.services(), host.authority, "private-transfer", 4)
        self.assertEqual([r["state"] for r in private], ["done"], private)

        # 4. Exercise queued publication against the stand-in bare remote and folder CDN.
        self.assertEqual(host.fixture.run_checkpoint("--rev", landed_sha)[0], 0)
        self.assertEqual(host.fixture.remote_ref("develop"), landed_sha)
        code, rel_out, rel_err = host.fixture.run_release("--rev", landed_sha, "--queue")
        self.assertEqual(code, 0, rel_err + rel_out)
        self.assertEqual(host.fixture.puts, [])
        with contextlib.redirect_stdout(io.StringIO()):
            pub = writer_effects.consume(sync.services(), host.authority, "public-transfer", 4)
            fin = writer_effects.consume(sync.services(), host.authority, "promotion-finalize", 4)
        self.assertEqual([r["state"] for r in pub], ["done"], pub)
        self.assertEqual([r["state"] for r in fin], ["done"], fin)
        served = host.fixture.cdn / "raw-traces" / sid / f"{binding['sha256']}.jsonl.gz"
        self.assertTrue(served.is_file())
        self.assertEqual(gzip.decompress(served.read_bytes()), plain)
        self.assertEqual(host.fixture.remote_ref("main"), landed_sha)
        tag = f"refs/tags/{promotion.tag_name(landed_sha)}"
        self.assertEqual(
            subprocess.check_output(
                ["git", "--git-dir", str(host.fixture.remote), "rev-parse", f"{tag}^{{commit}}"], text=True
            ).strip(),
            landed_sha,
        )


if __name__ == "__main__":
    unittest.main()
