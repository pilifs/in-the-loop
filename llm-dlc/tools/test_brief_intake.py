"""A small in-process queue and writer, with a single handover and failure cuts."""
from contextlib import nullcontext
import copy
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
from factory.landing import writer_ledger
from factory.briefs import writer_runs
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from factory.briefs import brief_queue as q
from factory.briefs import brief_intake as intake
from factory.briefs import brief_inbox as inbox
from factory.briefs import durable_brief as db
from factory.briefs import intake_delivery as delivery
from factory.briefs import queue_history
from factory.briefs import queue_state as state
from factory.landing import commit_writer
from factory.landing import writer_workspace
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Intake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Read once what every test starts from. Each gets files and options of its own."""
        patterns = "brief-kinds.json", "*template.md", "domain-prompt-*.md"
        cls.templates = tuple((path.name, path.read_bytes()) for path in (q.REPO / q.LOOPS).iterdir() if any(map(path.match, patterns)))
        cls.parser = q.queue_parser()

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        loops = self.root / q.LOOPS
        loops.mkdir(parents=True)
        for name, raw in self.templates:
            (loops / name).write_bytes(raw)
        self.file = self.root / inbox.INBOX / "manual/sample.md"
        self.file.parent.mkdir(parents=True)
        self.file.write_text("# Example\n\n## Stopping point\nA passing test.\n")
        self.commit = self.enterContext(patch.object(q, "commit"))
        # This temporary queue models its watcher even when the suite runs in a feature loop.
        self.loop = self.enterContext(patch.object(q.run_common, "enclosing_loop", return_value=None))
        self.verify_files = delivery.verify
        self.verify = self.enterContext(patch.object(delivery, "verify", return_value="a"*40))

    def parsed(self, *words):
        return copy.deepcopy(self.parser.parse_args(words))  # without --set, every parse gives the parser's own list

    def args(self, *options, name="sample", operation="preview"):
        return self.parsed("intake", operation, name, *options)

    def preview(self, args):
        return intake.prepare(q, self.root, state.read(self.root), args)[0]

    def approve(self, args):
        args.confirm = self.preview(args)["preview"]
        return delivery.apply(q, self.root, args, intake.prepare)

    def test_the_next_test_starts_from_the_templates_and_options_as_they_were(self):
        files = lambda test: {path.name: path.read_bytes() for path in (test.root / q.LOOPS).iterdir()}
        before = files(self)
        self.args().set.append("effort=high")
        self.args("--set", "effort=high", "--set", "cycles=3").set.clear()
        for path, damage in zip((self.root / q.LOOPS).iterdir(), (Path.unlink, lambda path: path.write_text("edited"))):
            damage(path)
        after = type(self)(self._testMethodName)
        self.addCleanup(after.doCleanups)
        with patch.object(q, "REPO", self.root), patch.object(q, "queue_parser", side_effect=AssertionError("built again")):
            after.setUp()
        self.assertEqual(files(after), before)
        self.assertLess({"brief-kinds.json", "review-agent-template.md", "domain-prompt-aspirational.md"}, set(before))
        self.assertEqual(after.args().set, [])

    def test_confirmed_admission_records_only_after_save_and_can_recover_from_receipt(self):
        import intake_events as observer
        import factory_events as events
        from unittest.mock import Mock

        rows = []
        def append(batch):
            entry, = q.read(self.root)["entries"]
            self.assertFalse(entry["intake"]["pending"])
            self.assertEqual(entry["intake"]["commit"], "a" * 40)
            rows.extend(batch)

        tree = Mock(sha="a" * 40)
        tree.regular_paths.side_effect = lambda paths: set(paths)
        tree.read_many.side_effect = lambda paths: {p: (self.root / p).read_bytes() for p in paths}
        tree.list_paths.side_effect = lambda prefix: [p.relative_to(self.root).as_posix()
                                                     for p in state.journal_files(self.root)]
        self.enterContext(patch.object(observer, "local_tree", return_value=tree))
        self.enterContext(patch.object(observer.Events, "append", side_effect=append))
        self.enterContext(patch.dict("os.environ", {"ITL_EVENT_CLI": "/fixture/itl", "ITL_EVENT_INPUT": "chosen",
                                                   "ITL_EVENT_INVOCATION": "invocation"}))
        self.file.with_suffix(".intake.md").write_text("private advice")
        args = self.args("--set", "first=private prompt {brief}", "--set", "effort=high", "--reason", "private reason")
        preview = self.preview(args)
        self.assertFalse(rows)
        self.commit.side_effect = RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            self.approve(args)
        self.assertFalse(rows)
        self.commit.side_effect = None
        receipt = delivery.finish(q, self.root, "sample")
        self.assertTrue(delivery.apply(q, self.root, args, intake.prepare)["alreadyAdmitted"])
        decision, confirmation = rows
        self.assertEqual((decision["kind"], confirmation["kind"]), ("BriefDecisionRecorded", "BriefAdmitted"))
        self.assertNotIn("private", str(rows))
        self.assertIsNone(confirmation["occurred"])
        self.assertEqual(confirmation["inputs"], [events.identity(decision["source"], decision["key"]),
                                                  "invocation", "chosen"])
        self.assertEqual(confirmation["data"]["origins"]["effort"], preview["origins"]["effort"])
        (self.root / q.KINDS).unlink()
        history = Mock(spec=["lookup"])
        admission = events.identity(confirmation["source"], confirmation["key"])
        history.lookup.return_value = {admission: dict(confirmation, id=admission)}
        group = events.Group(history)
        observer.restore(group, self.root, "sample", receipt)
        history.lookup.assert_called_once_with([admission])
        self.assertEqual(group.rows, rows)
        history.lookup.return_value = {}
        group = events.Group(history)
        observer.restore(group, self.root, "sample", receipt)
        self.assertEqual(group.rows[1]["inputs"], confirmation["inputs"][:1])
        with self.assertRaises(ValueError):
            observer.restore(events.Group(history), self.root, "sample", dict(receipt, copy="../outside.md"))
        with self.assertRaises(ValueError):
            observer.restore(events.Group(history), self.root, "sample", dict(receipt, admitted=False))

    def test_observer_failure_keeps_the_saved_admission_and_excludes_private_errors(self):
        from contextlib import redirect_stderr
        from io import StringIO
        output = StringIO()
        with patch.dict("os.environ", {"ITL_EVENT_CLI": "/fixture/itl"}), redirect_stderr(output), \
                patch("intake_events.record", side_effect=ValueError("private details")) as record:
            receipt = self.approve(self.args())
            self.assertTrue(delivery.finish(q, self.root, "sample")["alreadyAdmitted"])
        self.assertTrue(receipt["admitted"])
        record.assert_called_once()
        self.assertIn("import-brief", output.getvalue())
        self.assertNotIn("private details", output.getvalue())

    def test_historical_intake_show_needs_only_the_snapshot(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import json
        row = dict(source="intake", kind="BriefAdmitted", version=1, id="a", inputs=[],
                   data=dict(name="sample", commit="1"*40, revision=1))
        self.enterContext(patch.object(state, "watcher_root", side_effect=AssertionError("live queue")))
        for head in (None, "b"*64):
            options = ["--at", head] if head else []
            args = self.args("--history", "saved", "--itl", "/fixture/itl", *options, operation="show")
            output = StringIO()
            missing = dict(row, id="broken", data=dict(name="private", revision=1))
            with patch("intake_events.Events.read", return_value=[missing, row]) as read, \
                    redirect_stdout(output), redirect_stderr(StringIO()) as err:
                intake.cli(q, self.root, args)
            self.assertEqual(err.getvalue().strip(), "ITL history gap · skipped broken intake BriefAdmitted")
            read.assert_called_once_with(offline=Path("saved"), at=head,
                sources=("queue-journal", "intake", "brief-history"), source_prefixes="discovery/",
                kinds=("BriefDecisionRecorded", "BriefAdmitted", "BriefPhaseStarted",
                       "BriefHistoryObserved", "MergeObserved"))
            report, = json.loads(output.getvalue())["revisions"]
            self.assertEqual(report["admission"]["event"], "a")
            self.assertIsNone(report["decision"])
        with self.assertRaisesRegex(intake.Problem, "--at requires --history"):
            intake.cli(q, self.root, self.args("--at", "", operation="show"))

    def test_interactive_default_pins_the_actual_plan_and_private_note(self):
        self.file.with_suffix(".intake.md").write_text("private advice")
        args = self.args("--set", "client=codex", "--set", "model=gpt-6.3-astra", "--set", "effort=max")
        view = self.preview(args)
        self.assertEqual(view["origins"]["model"], "review override")
        self.assertIsNone(view["phases"]["setup"])
        self.assertNotIn("private advice", str(view))
        self.assertFalse((self.root / q.QUEUE).exists())
        self.assertFalse((self.root / view["copy"]).exists())
        self.loop.return_value = "feature-loop-intake-test"
        with patch.dict("os.environ", {q.run_common.NESTED_RUN_OK: ""}), self.assertRaisesRegex(q.Problem, "VF-045"):
            delivery.apply(q, self.root, args, intake.prepare)
        self.commit.assert_not_called()
        self.loop.return_value = None
        args.automatic = view["preview"]
        with self.assertRaisesRegex(q.Problem, "automatic"):
            delivery.apply(q, self.root, args, intake.prepare)
        args.automatic = None
        self.approve(args)
        self.assertTrue(delivery.apply(q, self.root, args, intake.prepare)["alreadyAdmitted"])
        self.commit.assert_called_once()
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertFalse(entry["intake"]["pending"])
        self.assertEqual(q.effective(data, entry), view["settings"])
        self.assertNotIn("private advice", (self.root / view["copy"]).read_text())
        self.assertNotIn(b"private advice", state.journal_bytes(self.root))
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        (self.root / q.KINDS).unlink()
        self.assertEqual(q.effective(q.read(self.root), entry), view["settings"])

    def test_a_fixed_session_must_exist_here_and_have_no_policy_stop(self):
        session = "11111111-2222-4333-8444-555555555555"
        args = self.args("--set", "client=agy", "--set", "model=gemini-4-neon", "--set", "session=" + session)
        with self.assertRaisesRegex(q.Problem, f"domain session unavailable. fixed agy session {session} is not present"):
            self.preview(args)
        kept = self.root / f"llm-dlc/loop-summaries/agent-sessions/{session}.json"
        kept.parent.mkdir(parents=True)
        kept.write_text(json.dumps({"client": "codex", "thread": session}))
        with self.assertRaisesRegex(q.Problem, "domain session unavailable"):  # another client's
            self.preview(args)
        kept.write_text(json.dumps({"client": "agy", "thread": session}))
        self.assertEqual(self.preview(args)["settings"]["session"], session)
        # A change to a queued brief does not pass the queue's own check of a new entry.
        self.approve(self.args("--set", "client=agy", "--set", "model=gemini-4-neon"))
        update = self.args("--set", "session=" + session, "--reason", "Continue it", operation="update")
        self.assertEqual(self.preview(update)["settings"]["session"], session)
        with patch.object(state, "flag_of", return_value={"entry": "earlier"}), \
                self.assertRaisesRegex(q.Problem, r"domain session unavailable.*policy stop \(earlier\)"):
            self.preview(update)

    def test_fixed_sessions_share_one_workspace_listing_only_when_needed(self):
        (self.root / ".jj").mkdir()
        domain = "11111111-2222-4333-8444-555555555555"
        review = "22222222-3333-4444-8555-666666666666"
        doc = db.build(brief_id="sample", body="Work", origins={}, root=self.root,
                       flat_settings={"session": domain, "review": "auto", "reviewSession": review})
        other = self.root / "worker"
        other.mkdir()
        with patch.object(q.run_common, "workspaces", return_value={"home": self.root, "worker": other}) as listing, \
                patch.object(q.single_run, "has_session") as present:
            present.side_effect = lambda folder, client, sid: folder == self.root
            intake.check_sessions(self.root, {}, doc)
            listing.assert_not_called()
            present.side_effect = lambda folder, client, sid: folder == other
            intake.check_sessions(self.root, {}, doc)
            listing.assert_called_once_with(self.root)
            present.side_effect = lambda folder, client, sid: folder == other and sid == domain
            with self.assertRaisesRegex(q.Problem, "review session unavailable"):
                intake.check_sessions(self.root, {}, doc)

    def test_early_setup_is_reviewed_pinned_and_changeable_before_the_foreground_run(self):
        with self.assertRaisesRegex(q.Problem, "enabled setup"):
            self.preview(self.args("--set", "earlySetup=yes"))
        args = self.args("--set", "setup=claude-opus-5-6", "--set", "earlySetup=yes")
        view = self.preview(args)
        self.assertEqual(view["phases"]["setup"]["earlySetup"], "yes")
        self.assertEqual(view["origins"]["earlySetup"], "review override")
        self.assertNotEqual(view["preview"], self.preview(self.args("--set", "setup=claude-opus-5-6"))["preview"])
        self.approve(args)
        data = q.read(self.root)
        row, = intake.listing(self.root, data, False)["queue"]
        self.assertEqual(row["earlySetup"], "yes")
        self.assertIn("preparation", row)
        first = intake.show(q, self.root, data, SimpleNamespace(target="sample", content=False))
        self.assertEqual(first["preparationQueue"], intake.early_setup.summary(data))
        self.assertEqual(first["settings"]["earlySetup"], "yes")
        update = self.args("--set", "earlySetup=no", "--reason", "Wait for other work", operation="update")
        self.assertEqual(self.preview(update)["changes"]["earlySetup"], {"from": "yes", "to": "no"})
        self.approve(update)
        entry, = q.read(self.root)["entries"]
        self.assertEqual(entry["durableBrief"]["pinnedSettings"]["earlySetup"], "no")
        self.assertEqual(entry["durableBrief"]["revision"], 2)
        self.assertEqual(entry["runs"], {})

    def test_prepared_setup_survives_domain_edit_and_rechecks_replacement_on_recovery(self):
        # The setup is separate from the foreground phase. A writer crash after
        # reservation must leave enough input to judge the same attempt on retry.
        self.approve(self.args("--set", "setup=claude-opus-5-6", "--set", "earlySetup=yes"))
        with q.locked(self.root) as data:
            entry, = data["entries"]
            prep = {"run": "sample-early", "state": "ready", "generation": "b" * 32,
                    "workspace": "early-setup-" + "b" * 32, "input": intake.early_setup.inputs(self.root, data, entry),
                    "prior": [{"run": "first-preparation", "state": "cancelled", "receipt": {"omitted": True}}]}
            state.update_entry(entry, preparation=prep)
        self.approve(self.args("--set", "effort=high", "--reason", "Domain tuning", operation="update"))
        self.assertEqual(q.read(self.root)["entries"][0]["preparation"], prep)
        replacement = self.root / "revised.md"
        replacement.write_text("# Revised setup needs\n")
        args = self.args("--body", str(replacement), "--reason", "Changed scope", operation="update")
        self.commit.side_effect = RuntimeError("interruption")
        with self.assertRaisesRegex(RuntimeError, "interruption"):
            self.approve(args)
        entry, = q.read(self.root)["entries"]
        self.assertTrue(entry["intake"]["pending"])
        self.assertEqual(entry["preparation"], prep)
        self.commit.side_effect = None
        delivery.finish(q, self.root, "sample")
        row, = intake.listing(self.root, q.read(self.root), False)["queue"]
        self.assertEqual(row["state"], "queued")
        self.assertEqual(row["preparation"]["state"], "stale")
        self.assertEqual(row["preparation"]["run"], prep["run"])
        report = intake.show(q, self.root, q.read(self.root), SimpleNamespace(target="sample", content=False))
        self.assertEqual(report["priorPreparations"], [{"run": "first-preparation", "state": "cancelled"}])

    def test_automatic_drop_cannot_authorize_early_work_by_its_own_text(self):
        folder = self.file.parent.parent / "auto"
        folder.mkdir()
        self.file.rename(folder / self.file.name)
        self.file = folder / self.file.name
        self.file.write_text("---\nqueue.earlySetup: yes\nqueue.setup: claude-opus-5-6\n---\n" + self.file.read_text())
        with patch.object(inbox, "QUIET_SECONDS", 0):
            args = self.args("--reason", "Explicit automatic submission")
            args.automatic = self.preview(args)["preview"]
            with self.assertRaisesRegex(q.Problem, "earlySetup"):
                delivery.apply(q, self.root, args, intake.prepare)
            self.assertEqual(q.read(self.root)["entries"], [])
            args = self.args("--set", "earlySetup=yes", "--reason", "Requested for this brief by the user")
            args.automatic = self.preview(args)["preview"]
            delivery.apply(q, self.root, args, intake.prepare)
        entry, = q.read(self.root)["entries"]
        self.assertEqual(entry["durableBrief"]["pinnedSettings"]["earlySetup"], "yes")

    def test_stale_review_of_notes_or_same_size_file_refuses_admission(self):
        self.file.with_suffix(".artifacts").mkdir()
        f = self.file.with_suffix(".artifacts") / "data.txt"
        f.write_text("one")
        args = self.args("--artifacts", "yes")
        for path in (f, self.file.with_suffix(".intake.md"), self.file):
            args.confirm = self.preview(args)["preview"]
            path.write_text("two")
            with self.assertRaisesRegex(q.Problem, "stale"):
                delivery.apply(q, self.root, args, intake.prepare)
        self.assertFalse((self.root / q.QUEUE).exists())
        self.commit.assert_not_called()

    def test_automatic_drop_wakes_once_beside_malformed_file(self):
        auto = self.file.parent.parent / "auto"
        auto.mkdir()
        (auto / "empty.md").touch()
        self.file.rename(auto / self.file.name)
        with patch.object(inbox, "QUIET_SECONDS", 0):
            self.assertEqual(len(q.watch_look(self.root)["flags"]["intake"]["submissions"]), 2)
            self.assertIsNone(inbox.notice(self.root))
            args = self.args("--reason", "Ready to execute as product work")
            args.automatic = self.preview(args)["preview"]
            delivery.apply(q, self.root, args, intake.prepare)
            self.assertEqual(len(inbox.inventory(self.root, q.read(self.root))), 1)
        self.assertEqual(len(q.read(self.root)["entries"]), 1)

    def test_an_automatic_draft_waits_for_its_own_files_alone(self):
        auto, now = self.file.parent.parent / "auto", time.time_ns() + 60 * 10**9
        for name in ("sample", "other"):
            (auto / f"{name}.artifacts").mkdir(parents=True)
            for file in (".md", ".intake.md", ".artifacts/data.txt"):
                (auto / (name + file)).write_text(name)
        # The warning ends every attempt that finds the draft ready, before anything is written.
        view = dict(preview="a" * 64, mode="auto", settings={"earlySetup": "no"}, origins={}, warnings=["made up"])
        args = self.args("--reason", "made up")
        args.automatic = view["preview"]
        self.enterContext(patch.object(inbox.time, "time_ns", return_value=now))
        ready, settling = "review these warnings", "still settling"
        for edited, said in (("other.md", ready), ("sample.md", settling), ("sample.intake.md", settling), ("sample.artifacts/data.txt", settling)):
            with self.subTest(edited), patch.object(inbox, "regular", side_effect=inbox.regular) as opened:
                os.utime(auto / edited, ns=(now, now))
                with self.assertRaisesRegex(q.Problem, said):
                    delivery.apply(q, self.root, args, lambda *_: (view, None, None, auto / "sample.md"))
                self.assertEqual({str(call.args[0].relative_to(auto)) for call in opened.call_args_list},
                                 {"sample.md", "sample.intake.md", "sample.artifacts/data.txt"})
                os.utime(auto / edited, ns=(0, 0))

    def notices(self, *times):
        """Which drafts a look names at each of TIMES, with the reminder clock standing still in between."""
        out = []
        for at in times:
            with patch.object(inbox.time, "time", return_value=at):
                said = inbox.notice(self.root) or {}
            out.append([Path(r["file"]).name for r in said.get("submissions", [])])
        return out

    def test_a_damaged_list_of_notices_costs_one_repeat_and_hides_no_draft(self):
        self.enterContext(patch.object(inbox, "QUIET_SECONDS", 0))
        self.enterContext(patch.object(db.os, "fsync"))     # some fifty small writes, and no power cut
        auto = self.file.parent.parent / "auto"
        auto.mkdir()
        manual, drop, broken, busy = self.file, auto / "drop.md", auto / "empty.md", auto / "busy.md"
        drop.write_text("# Drop\n")
        broken.touch()
        busy.write_text("# Still being written\n")
        os.utime(busy, (time.time() + 3600,) * 2)
        seen = inbox.private(self.root) / "seen.json"
        start = 1_800_000_000.0
        self.assertEqual(self.notices(start), [["sample.md", "drop.md", "empty.md"]])
        good = json.loads(seen.read_bytes())
        mine, theirs = (str(path.relative_to(self.root)) for path in (drop, manual))

        def row(value):
            return json.dumps({**good, mine: value}).encode()

        key = good[mine]["key"]
        whole = {"torn": json.dumps(good).encode()[:60], "empty": b"", "no text": b"\xff\xfe\x00{", "list": b"[]", "scalar": b"7",
                 "null": b"null", "nested": b"[" * 200_000}
        one = {"null row": row(None), "no time": row({"key": key}), "text time": row({"key": key, "at": "x"}),
               "no number": row({"key": key, "at": math.nan}), "endless": row({"key": key, "at": 10**400}), "no key": row({"at": start})}
        later = start + 100
        for name, content in (whole | one).items():
            with self.subTest(name):
                seen.write_bytes(content)
                names = ["drop.md"] if name in one else ["sample.md", "drop.md", "empty.md"]
                self.assertEqual(self.notices(later, later, later + 899, later + 900), [names, [], [], ["drop.md"]])
                rows = json.loads(seen.read_bytes())
                self.assertEqual(rows[mine]["at"], later + 900)
                if name in one:      # the rows beside the broken one keep their own time
                    self.assertEqual({k: v for k, v in rows.items() if k != mine}, {k: v for k, v in good.items() if k != mine})
        # A clock that was far ahead does not silence the reminder, and only a changed draft wakes again.
        seen.write_bytes(row({"key": key, "at": start * 2}))
        self.assertEqual(self.notices(later, later), [["drop.md"], []])
        manual.write_text("# Example, revised\n")
        self.assertEqual(self.notices(later, later), [["sample.md"], []])
        # No reminder reads the time of a manual draft, and a row without a real one is still replaced.
        rows = json.loads(seen.read_bytes())
        for value in ({"at": False}, {"at": None}, {}):
            seen.write_text(json.dumps({**rows, theirs: {"key": rows[theirs]["key"], **value}}))
            self.assertEqual(self.notices(later, later), [["sample.md"], []])
            self.assertEqual(json.loads(seen.read_bytes()), rows)
        # Nothing to say, and still repaired.
        for path in (manual, drop, broken, busy):
            path.unlink()
        seen.write_bytes(b"[]")
        self.assertEqual((self.notices(later), json.loads(seen.read_bytes())), ([[]], {}))

    def test_a_file_error_stays_visible_beside_the_drafts_and_resets_nothing(self):
        self.enterContext(patch.object(inbox, "QUIET_SECONDS", 0))
        self.file.with_suffix(".intake.md").write_text("private advice")
        inbox.notice(self.root)
        seen = inbox.private(self.root) / "seen.json"
        before, read = seen.read_bytes(), Path.read_bytes

        def denied(path):
            if path == seen:
                raise PermissionError(13, "Permission denied")
            return read(path)

        failures = {"read": patch.object(Path, "read_bytes", denied),
                    "write": patch.object(db, "write_atomic", side_effect=PermissionError(13, "Permission denied"))}
        for name, failure in failures.items():
            with self.subTest(name):
                if name == "write":
                    self.file.write_text("# Example, revised\n")
                with failure:
                    said = [q.watch_look(self.root)["flags"]["intake"] for _ in range(2)]
                self.assertEqual(said[0], said[1])
                self.assertIn("Permission denied", said[0]["problem"])
                self.assertEqual([Path(r["file"]).name for r in said[0]["submissions"]], ["sample.md"])
                self.assertNotIn("private advice", json.dumps(said))
                self.assertEqual(seen.read_bytes(), before)
        self.assertEqual(q.read(self.root)["entries"], [])
        self.commit.assert_not_called()
        # The queue itself is no list of notices: a damaged one still stops the look.
        (self.root / q.QUEUE).write_text("[]")
        self.assertIn("invalid existing queue", inbox.notice(self.root)["problem"])
        with self.assertRaisesRegex(q.Problem, "invalid existing queue"):
            q.watch_look(self.root)

    def test_files_in_the_old_inbox_are_counted_once_and_never_named(self):
        self.enterContext(patch.object(inbox, "QUIET_SECONDS", 0))
        look = lambda: (inbox.notice(self.root) or {}).get("leftBehind")
        listed = lambda: intake.listing(self.root, q.read(self.root), False).get("leftBehind")
        old = self.root / "briefs/inbox/manual"
        self.assertEqual((look(), listed()), (None, None))
        (old / "secret.artifacts").mkdir(parents=True)
        for folder in (old, old.parent / "auto"):
            folder.mkdir(exist_ok=True)
            (folder / ".gitkeep").touch()
        self.assertEqual((look(), listed()), (None, None))
        for path in ("secret.md", "secret.artifacts/plan.txt", "secret.artifacts/.gitkeep"):
            (old / path).write_text("private words")
        (old.parent / "secret-link").symlink_to(old, target_is_directory=True)
        said = look()
        self.assertEqual((said["folder"], said["files"]), ("briefs/inbox", 4))
        self.assertNotRegex(json.dumps(said), "secret|private|txt")
        self.assertEqual((look(), listed()), (None, said))    # a notice comes once, the list says it every time
        (old / "secret.md").unlink()
        self.file.unlink()
        self.file.parent.rmdir()
        self.file.parent.parent.rmdir()
        self.assertEqual(look()["files"], 3)    # also without the new inbox
        with patch.object(inbox.os, "walk", side_effect=lambda at, onerror: onerror(PermissionError(13, "Permission denied", "secret"))):
            self.assertEqual((look()["problem"], "secret" in json.dumps(listed())), ("can't be read: Permission denied", False))

    def test_add_refuses_a_draft_of_either_inbox(self):
        for folder in intake.brief_paths.INBOXES:
            draft = self.root / folder / "manual/other.md"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text("# Other\n")
            with self.assertRaisesRegex(q.Problem, "review submissions"):
                q.add(self.root, draft)
        self.assertFalse((self.root / q.QUEUE).exists())

    def drafts(self, **files):
        """Put drafts into the inbox: manual_alpha="text" for manual/alpha.md. Two underscores stand for a dash."""
        for name, text in files.items():
            mode, stem = name.split("_", 1)
            path = self.file.parent.parent / mode / (stem.replace("__", "-") + ".md")
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)

    def collisions(self):
        found = intake.listing(self.root, q.read(self.root), False).get("conflicts", [])
        return [(c["shared"], [f.removeprefix("planning/inbox/") for f in c["files"]]) for c in found]

    def test_a_listing_names_each_group_of_colliding_drafts_once(self):
        self.drafts(**{f"auto_step{n}": f"# Step {n}\n" for n in range(9)})
        before = intake.listing(self.root, q.read(self.root), False)
        self.assertEqual((len(before["inbox"]), "conflicts" in before), (10, False))
        long = "x" * 40
        self.drafts(auto_alpha="# One\n", auto_alpha__brief="# Two\n", manual_alpha="# Three\n",
                    **{f"manual_{long}__first": "# Four\n", f"manual_{long}__second": "# Five\n"},
                    manual_early="# Same\n", auto_late="# Same\n", auto_late__brief="# Same\n",
                    manual_twin="# Same twin\n", auto_twin="# Same twin\n", auto_other="# Same twin\n",
                    auto_early__brief="")
        self.file.with_name("early.intake.md").write_text("private advice")
        (self.file.parent.parent / "auto/late.intake.md").write_text("another secret")
        (self.file.parent.parent / "auto/alpha.artifacts").write_text("no folder")
        # The two late drafts share a queue name and the twins a file name. Another name would not let them in.
        wanted = [("text", ["manual/early.md", "auto/late-brief.md", "auto/late.md"]),
                  ("text", ["manual/twin.md", "auto/other.md", "auto/twin.md"]),
                  ("file name", ["manual/alpha.md", "auto/alpha.md"]),
                  ("queue name", ["manual/alpha.md", "auto/alpha-brief.md", "auto/alpha.md"]),
                  ("queue name", [f"manual/{long}-first.md", f"manual/{long}-second.md"])]
        files = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(self.collisions(), wanted)
        with patch.object(inbox, "QUIET_SECONDS", 0):      # the same while the files settle and afterwards
            self.assertEqual(self.collisions(), wanted)
        said = json.dumps(intake.listing(self.root, q.read(self.root), False))
        for private in ("private advice", "another secret", "Same", db.sha256_bytes(b"# Same\n")):
            self.assertNotIn(private, said)
        self.assertEqual(files, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_a_named_collision_is_refused_and_an_admitted_draft_leaves_the_groups(self):
        self.drafts(manual_alpha="# One\n", manual_alpha__brief="# Two\n", auto_alpha="# Three\n", auto_copy="# One\n")
        unrelated = self.preview(self.args())["preview"]
        self.assertEqual(self.collisions(), [("text", ["manual/alpha.md", "auto/copy.md"]), ("file name", ["manual/alpha.md", "auto/alpha.md"]),
                                             ("queue name", ["manual/alpha-brief.md", "manual/alpha.md", "auto/alpha.md"])])
        self.assertEqual(self.preview(self.args())["preview"], unrelated)
        self.commit.side_effect = RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            self.approve(self.args(name="manual/alpha.md"))
        left = [("queue name", ["manual/alpha-brief.md", "auto/alpha.md"])]
        self.assertEqual(self.collisions(), left)          # its receipt is still pending
        self.commit.side_effect = None
        delivery.finish(q, self.root, "alpha")
        self.assertEqual(self.collisions(), left)
        for draft, options, refusal in (("alpha-brief", (), "alpha already exists"), ("copy", ("--name", "other"), "already belongs"),
                                        ("auto/alpha.md", ("--name", "other"), "Rename it")):
            with self.subTest(draft), self.assertRaisesRegex(q.Problem, refusal):
                self.preview(self.args(*options, name=draft))
        self.assertEqual(self.preview(self.args("--name", "other", name="alpha-brief"))["name"], "other")

    def test_admission_crash_does_not_start_or_duplicate(self):
        args = self.args()
        self.commit.side_effect = RuntimeError("power cut")
        with self.assertRaisesRegex(RuntimeError, "power cut"):
            self.approve(args)
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertEqual(q.step(self.root, data, entry, {}, "domain-start", False)["waitingFor"], "intake")
        first = state.journal_bytes(self.root)
        self.commit.side_effect = None
        self.file.unlink()
        delivery.finish(q, self.root, "sample")
        self.assertEqual(first, state.journal_bytes(self.root))
        self.assertTrue(delivery.finish(q, self.root, "sample")["alreadyAdmitted"])

    def publish_to_git(self):
        def git(*words):
            return subprocess.check_output(["git", "-c", "user.name=Trial", "-c", "user.email=test@example.invalid",
                                            *words], cwd=self.root, stderr=subprocess.PIPE)

        git("init", "-q")
        line = SimpleNamespace(commit=None)

        def publish(root, paths, title, body):
            git("add", "--", *paths)
            parents = ["-p", line.commit] if line.commit else []
            line.commit = git("commit-tree", git("write-tree").decode().strip(), "-m", title, *parents).decode().strip()

        # Substitute the publishing service. Verify the real committed bytes and file inventory.
        reader = SimpleNamespace(Landed=lambda root: line,
                                 landed_bytes=lambda root, path, rev: git("show", f"{rev}:{path}"))
        self.commit.side_effect = publish
        self.verify.side_effect = lambda api, *args: self.verify_files(reader, *args)

    def check_receipts(self, *receipts):
        import intake_events

        reviewed = [row["definitionSha256"] for row in state.journal_rows(self.root) if "definitionSha256" in row]
        self.assertEqual(reviewed, [r["definitionSha256"] for r in receipts])
        self.assertEqual(self.commit.call_count, len(receipts))
        self.assertEqual(self.verify.call_count, len(receipts))
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), q.read(self.root))["differences"], [])
        for receipt in receipts:
            tree = intake_events.local_tree(self.root, receipt["commit"])
            group = intake_events.Group(None)
            intake_events.observe(group, tree, receipt["name"], receipt=receipt)
            self.assertEqual([row["kind"] for row in group.rows], ["BriefDecisionRecorded", "BriefAdmitted"])
            history = intake_events.Group(None)
            intake_events.observe(history, tree, receipt["name"])
            self.assertEqual(history.rows[-1]["data"]["copy"], receipt["copy"])

    @cost("tool")
    def test_resume_after_cutover_delivers_staged_bytes_once(self):
        self.enterContext(patch.object(intake, "ACCEPTED", "briefs/accepted"))    # approved before the switch
        self.publish_to_git()
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        item = folder / "input.txt"
        item.write_bytes(b"reviewed")
        args = self.args("--artifacts", "yes")
        original = self.preview(args)
        self.assertEqual(original["copy"], "briefs/accepted/sample.md")
        args.confirm = original["preview"]
        with patch.object(delivery.artifacts, "install", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                delivery.apply(q, self.root, args, intake.prepare)
        pending, = q.read(self.root)["entries"]
        held = delivery.stored(self.root, args.confirm).read_bytes()
        self.assertEqual(db.sha256_bytes(held), pending["intake"]["documentSha256"])
        self.assertTrue(pending["intake"]["pending"])
        self.commit.assert_not_called()
        self.file.unlink()
        item.unlink()
        folder.rmdir()
        with patch.object(intake, "ACCEPTED", "planning/accepted"):
            # An unrelated copy cannot complete the pending reservation.
            peer = self.root / "planning/accepted/sample.md"
            peer.parent.mkdir(parents=True)
            peer.write_bytes(held)
            with self.assertRaisesRegex(q.Problem, "already exists"):
                delivery.finish(q, self.root, "sample")
            peer.unlink()
            first = delivery.finish(q, self.root, "sample")
            self.assertEqual((self.root / first["copy"]).read_bytes(), held)
            self.assertEqual(first["definitionSha256"], original["definitionSha256"])
            self.assertEqual((self.root / "briefs/artifacts/sample/input.txt").read_bytes(), b"reviewed")
            self.assertEqual(delivery.apply(q, self.root, args, intake.prepare)["revision"], first["commit"])
        self.check_receipts(first)

    @cost("tool")
    def test_amend_after_cutover_keeps_both_approval_revisions(self):
        self.enterContext(patch.object(intake, "ACCEPTED", "briefs/accepted"))    # approved before the switch
        self.publish_to_git()
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        (folder / "input.txt").write_bytes(b"reviewed")
        first = self.approve(self.args("--artifacts", "yes"))
        original = q.read(self.root)["entries"][0]["durableBrief"]
        with patch.object(intake, "ACCEPTED", "planning/accepted"):
            update = self.args("--artifact-note", "See input.", "--reason", "Explain", operation="update")
            second = self.approve(update)
            self.assertEqual(second["copy"], first["copy"])
            self.assertNotEqual(second["definitionSha256"], first["definitionSha256"])
            self.assertEqual(delivery.apply(q, self.root, update, intake.prepare)["revision"], second["commit"])
            entry, = q.read(self.root)["entries"]
            self.assertEqual(entry["durableBrief"]["revision"], 2)
            self.assertEqual(entry["durableBrief"]["artifacts"]["router"], original["artifacts"]["router"])
            self.assertFalse((self.root / "planning/accepted/sample.md").exists())
            self.assertFalse((self.root / "planning/artifacts/sample").exists())
        self.check_receipts(first, second)

    @cost("tool")
    def test_new_destination_produces_one_pinned_history(self):
        self.publish_to_git()
        with patch.object(intake, "ACCEPTED", "planning/accepted"):
            other = self.file.with_name("later.md")
            other.write_text("# Another objective\n\n## Stopping point\nDone.\n")
            other.with_suffix(".artifacts").mkdir()
            (other.with_suffix(".artifacts") / "data").write_text("other")
            later = self.args("--artifacts", "yes", name="later")
            receipt = self.approve(later)
            self.assertEqual(receipt["copy"], "planning/accepted/later.md")
            self.assertEqual((self.root / "planning/artifacts/later/data").read_text(), "other")
            self.assertEqual(delivery.finish(q, self.root, "later")["revision"], receipt["commit"])
        self.check_receipts(receipt)
        # The name alone cannot confirm a receipt with the wrong path.
        import intake_events
        tree = intake_events.local_tree(self.root, receipt["commit"])
        other_copy = dict(receipt, copy="briefs/accepted/later.md")
        with self.assertRaisesRegex(ValueError, "no accepted"):
            intake_events.observe(intake_events.Group(None), tree, "later", receipt=other_copy)

    def test_only_one_inbox_and_a_changed_destination_needs_a_new_preview(self):
        self.enterContext(patch.object(intake, "ACCEPTED", "briefs/accepted"))    # approved before the switch
        other = self.root / "briefs/inbox/auto/ghost.md"
        other.parent.mkdir(parents=True)
        other.write_text("not watched")
        self.assertEqual(list(inbox.paths(self.root)), [("manual", self.file)])
        args = self.args()
        peer = self.root / "planning/accepted/sample.md"
        peer.parent.mkdir(parents=True)
        peer.write_text("a namesake")
        with self.assertRaisesRegex(q.Problem, "already exists"):    # before anything is reserved
            self.preview(args)
        peer.unlink()
        args.confirm = self.preview(args)["preview"]
        with patch.object(intake, "ACCEPTED", "planning/accepted"):
            with self.assertRaisesRegex(q.Problem, "stale"):
                delivery.apply(q, self.root, args, intake.prepare)
            paths = ["planning/accepted/sample.md", "planning/artifacts/sample/README.md"]
            with patch.object(q.run_common, "jj", return_value=SimpleNamespace(returncode=0, stdout="\n".join(paths))) as jj:
                self.assertEqual(q.changed(self.root, paths), paths)
                jj.assert_called_once()
                self.assertIn("snapshot.max-new-file-size=16MiB", jj.call_args.args)
        self.commit.assert_not_called()

    def test_an_imported_router_survives_disabling_attachments(self):
        incoming = self.file.with_suffix(".artifacts")
        incoming.mkdir()
        (incoming / "README.md").write_text("pinned")
        with patch.object(intake, "ACCEPTED", "planning/accepted"), \
             patch.object(intake.brief_paths, "artifact_base", return_value="briefs/artifacts"):
            self.approve(self.args("--artifacts", "yes"))
        self.approve(self.args("--artifacts", "no", "--reason", "hold", operation="update"))
        original = self.root / "briefs/artifacts/sample"
        peer = self.root / "planning/artifacts/sample"
        peer.parent.mkdir(parents=True)
        original.rename(peer)
        enable = self.args("--artifacts", "yes", "--reason", "restore", operation="update")
        with self.assertRaisesRegex(q.Problem, "pinned artifact folder"):
            self.preview(enable)
        peer.rename(original)
        self.approve(enable)
        entry, = q.read(self.root)["entries"]
        self.assertEqual(entry["copy"], "planning/accepted/sample.md")
        self.assertEqual(entry["durableBrief"]["artifacts"]["router"], "briefs/artifacts/sample/README.md")

    def test_update_moves_once_and_cannot_replay_over_another_revision(self):
        self.approve(self.args())
        other = self.file.with_name("other.md")
        other.write_text("# Another objective\n")
        self.approve(self.args(name="other"))
        stale = self.args("--set", "cycles=3", "--reason", "shorter", operation="update")
        stale.confirm = self.preview(stale)["preview"]
        args = self.args("--after", "other", "--set", "cycles=2", "--reason", "short experiment", operation="update")
        self.approve(args)
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, stale, intake.prepare)
        data = q.read(self.root)
        self.assertEqual([e["name"] for e in data["entries"]], ["other", "sample"])
        entry = data["entries"][1]
        self.assertEqual(entry["durableBrief"]["revision"], 2)
        self.assertEqual(q.effective(data, entry)["cycles"], "2")
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        self.file.rename(self.file.with_name("third.md"))
        with self.assertRaisesRegex(q.Problem, "already belongs"):
            self.preview(self.args(name="third"))

    def test_order_cannot_change_between_preview_and_confirmation(self):
        self.approve(self.args())
        self.file.with_name("beta.md").write_text("# Later work")
        self.file.with_name("gamma.md").write_text("# Expedited")
        args = self.args(name="beta")
        args.confirm = self.preview(args)["preview"]
        self.approve(self.args(name="gamma"))
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, args, intake.prepare)

    def test_writer_selection_replaced_and_launch_reservation_wins(self):
        # Exercise production custody and SQL generations without running a client or creating a repo.
        folder = self.root / "writer"
        authority = SimpleNamespace(directory=folder, lock=nullcontext,
                                    baseline=lambda: {"repository": "local"},
                                    ledger=lambda: writer_ledger.Ledger(folder / "ledger.sqlite"))
        self.enterContext(patch.object(writer_workspace, "configured", return_value=authority))
        self.approve(self.args())
        old = q.read(self.root)["entries"][0]["approvedBrief"]
        body = self.root / "new.md"
        body.write_text("# Revised instructions")
        self.approve(self.args("--body", str(body), "--reason", "New evidence", operation="update"))
        updated = q.read(self.root)["entries"][0]["approvedBrief"]
        self.assertNotEqual(old["digest"], updated["digest"])
        self.assertIn("Revised instructions", writer_runs.brief_file(authority, updated).read_text())
        self.assertIn("Example", writer_runs.brief_file(authority, old).read_text())
        with authority.ledger() as ledger:
            chosen = ledger.selected("brief/sample")
            self.assertEqual(chosen["generation"], 2)
            self.assertEqual(ledger.command(chosen["command"])["payload"], updated)
            with ledger.transaction():
                ledger.issue("local", "start", "ContinueRun", "run/sample",
                             {"entry": "sample", "memberGeneration": 0}, [])
                ledger.answer("start", "launching", {})
        with self.assertRaisesRegex(q.Problem, "launch reservation"):
            self.approve(self.args("--set", "cycles=4", "--reason", "later", operation="update"))
        self.assertEqual(q.read(self.root)["entries"][0]["approvedBrief"], updated)

    def test_open_ending_is_reviewed_pinned_and_only_changes_the_domain(self):
        self.file.write_text("# A brief\n")
        self.assertIn("queue.ending: open", " ".join(self.preview(self.args())["warnings"]))
        with self.assertRaisesRegex(q.Problem, "ending"):
            self.preview(self.args("--set", "ending=maybe"))
        front = "---\nqueue.ending: open\n---\n"
        self.file.write_text(front + "## Stopping point\nFINISH when it works.\n")
        warnings = " ".join(self.preview(self.args())["warnings"])
        for phrase in ("Stopping point", "finish when", "Direction and progress"):
            self.assertIn(phrase, warnings)
        direction = "## Direction and progress\nTry a more difficult case.\n"
        self.assertTrue(intake.ending_warnings(direction + "Done when it works.", "open"))
        self.file.write_text(front + direction)
        view = self.preview(self.args())
        self.assertEqual((view["endingLabel"], view["warnings"]), ("Ending: open (runs until held)", []))
        self.assertEqual(view["phases"]["domain"]["ending"], "open")
        self.approve(self.args())
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertEqual(entry["durableBrief"]["pinnedSettings"]["ending"], "open")
        decision, = (r for r in state.journal_rows(self.root) if r.get("action") == "add")
        self.assertEqual(decision["settings"]["ending"], "open")
        plan, origins = q.resolved(data, entry)
        record = q.ran_with(entry, plan, plan, origins, "domain")
        self.assertEqual((record["settings"]["ending"], record["from"]["ending"]), ("open", "front matter"))
        self.assertNotIn("ending", q.ran_with(entry, plan, plan, origins, "review")["settings"])
        with patch.object(Path, "home", return_value=self.root):
            for path in q.prompt_files(self.root, entry, plan):
                self.assertNotIn("stopping point", path.read_text().lower())
        self.approve(self.args("--set", "ending=bounded", "--reason", "Finite check", operation="update"))
        data = q.read(self.root)
        entry, = data["entries"]
        plan, origins = q.resolved(data, entry)
        self.assertEqual(plan["ending"], "bounded")
        self.assertNotIn("ending", q.ran_with(entry, plan, plan, origins, "domain")["settings"])

    def test_intake_takes_no_example_and_no_empty_section_for_the_authors_criteria(self):
        example = "Write it so:\n\n```md\n## Stopping point\n\nDone when it works.\n\n## Direction and progress\n\nOn.\n```\n"
        bounded, open_ = (lambda body: len(intake.ending_warnings(body, "bounded"))), (lambda body: len(intake.ending_warnings(body, "open")))
        for body, missing in ((example, 1), (example + "## Stopping point\n\nBoth pass.\n", 0), ("## Stopping point\n\n## After\n\nMore.\n", 1),
                              ("##\nStopping point\nBoth pass.\n", 1), ("### Stopping point\nBoth pass.\n", 1)):
            self.assertEqual(bounded(body), missing, body)
        for body, wrong in ((example, 1), (example + "## Direction and progress\nOn.\n", 0), ("## Direction and progress\n\n## After\nOn.\n", 1),
                            (example + "# Stopping point: none\n\n### Direction and progress\nOn.\n", 1)):
            self.assertEqual(open_(body), wrong, body)
        self.file.write_text("# A brief\n\n" + example + "### Real\n#### Too deep\n")
        self.assertEqual(self.preview(self.args())["headings"], ["A brief", "Real"])

    def test_verbatim_is_an_explicit_product_choice_with_two_inline_texts(self):
        first, cont = "  Work on {brief}.\n\n", "Continue {brief}.  "
        args = ("--set", "prompt=verbatim", "--set", "first="+first, "--set", "continue="+cont)
        with self.assertRaisesRegex(q.Problem, "inline continue"):
            self.preview(self.args(*args[:-2]))
        with self.assertRaisesRegex(q.Problem, "product"):
            self.preview(self.args(*args, "--set", "kind=pull-requests"))
        self.approve(self.args(*args))
        data = q.read(self.root)
        entry, = data["entries"]
        s = q.effective(data, entry)
        self.assertEqual((s["first"], s["continue"]), (first, cont))
        with patch.object(Path, "home", return_value=self.root):
            paths = q.prompt_files(self.root, entry, s)
        self.assertEqual([path.read_bytes() for path in paths],
                         [t.replace("{brief}", f"`{entry['copy']}`").encode() for t in (first, cont)])

    def stopped(self, review="none", *, interrupted=False):
        folder = self.root / "writer"
        self.authority = SimpleNamespace(directory=folder, lock=nullcontext, ref=lambda _: "c"*40,
            ancestor=lambda left, right: left == "a"*40, baseline=lambda: {"repository": "local"},
            ledger=lambda: writer_ledger.Ledger(folder / "events.sqlite"))
        self.enterContext(patch.object(writer_workspace, "configured", return_value=self.authority))
        self.approve(self.args("--set", "review=" + review))
        with q.locked(self.root) as data:
            entry, = data["entries"]
            plan, origins = q.resolved(data, entry)
            ran = q.ran_with(entry, plan, plan, origins, "domain")
            state.bind_run(entry, "domain", "sample")
            state.transition(entry, "phase-start", "queue", "fixture", phase="domain")
            state.transition(entry, "step-finished", "queue", "fixture", step="domain-start")
            state.run_settings(entry, "domain", ran)
        with self.authority.ledger() as ledger:
            ledger.issue("local", "launch", "ContinueRun", "run/sample",
                         dict(entry="sample", memberGeneration=0, run="sample", phase="domain", leg="1",
                              parent="a"*40, brief=entry["approvedBrief"]), [])
            end = ledger.fact("local", "AgentLegEnded", "run/sample", "launch",
                              dict(run="sample", memberGeneration=0, leg="1", status=130 if interrupted else 0, outcome="stopped" if interrupted else "clean"))
            ledger.answer("launch", "completed", end)
        self.run_record = q.single_run.Run(self.root, "sample")
        self.run_record.update(name="sample", queue=ran, session="sid", workspace="worker", folder=str(self.root),
                               memberGeneration=0, launchIntent="launch", endedLegReceipt=end["id"], startRevision="a"*40,
                               loop=dict(launchIntent="launch", ended=q.now(), status=end["status"]),
                               legs=[{}], stopAsked={"now": True, "leg": 1} if interrupted else None)
        self.enterContext(patch.object(q.run_common, "loops_in", return_value=[]))
        self.enterContext(patch.object(q.run_common, "workspaces", return_value={"worker": self.root}))
        self.parents = self.enterContext(patch.object(q.run_common, "working_parents", return_value=["b"*40]))
        self.clean = self.enterContext(patch.object(q, "_review_parents", return_value=["b"*40]))
        self.commit.reset_mock()
        return entry

    def test_restart_an_untouched_domain_with_a_new_verbatim_session(self):
        prior = self.stopped(interrupted=True)
        name = prior["name"]
        args = self.args("--restart-domain", "--set", "prompt=verbatim", "--set", "first=First {brief}.\n",
                         "--set", "continue=More {brief}.\n", "--reason", "Use the original instructions", operation="update")
        with self.assertRaisesRegex(q.Problem, "held"):
            self.preview(args)
        with q.locked(self.root) as data:
            state.transition(data, "hold", "watcher", "fixture", record=dict(since=q.now(), by="watcher", reason="fixture"))
        self.parents.return_value = self.clean.return_value = ["a"*40]
        self.authority.call = lambda *args: b""
        view = self.preview(args)
        run = view["domainRestart"]["run"]
        self.assertNotEqual(name, run)
        self.assertEqual(view["settings"]["session"], "new")
        self.assertEqual(view["domainLaunch"]["subagents"], "client defaults")
        self.clean.assert_not_called()
        self.run_record.update(stopAsked=None)
        with self.assertRaisesRegex(q.Problem, "explicit stop"):
            self.preview(args)
        self.run_record.update(stopAsked={"now": True, "leg": 1})
        args.confirm = view["preview"]
        self.clean.return_value = ["b"*40]
        with self.assertRaisesRegex(q.Problem, "workspace"):
            delivery.apply(q, self.root, args, intake.prepare)
        self.clean.return_value = ["a"*40]
        with patch.object(self.authority, "call", return_value=b"commit"):
            with self.assertRaisesRegex(q.Problem, "commits"):
                delivery.apply(q, self.root, args, intake.prepare)
        receipt = delivery.apply(q, self.root, args, intake.prepare)
        self.assertEqual(receipt["starts"], 0)
        self.assertTrue(delivery.apply(q, self.root, args, intake.prepare)["alreadyAdmitted"])
        data = q.read(self.root)
        entry, = data["entries"]
        self.assertTrue(data["hold"])
        self.assertEqual((entry["state"], entry["done"]), ("queued", []))
        self.assertEqual(entry["intake"]["domainRestart"]["domain"], name)
        self.assertEqual(entry["approvedBrief"]["revision"], prior["approvedBrief"]["revision"] + 1)
        self.assertEqual(self.run_record.read()["session"], "sid")
        self.assertTrue(writer_runs._out_of_turn(data, entry, self.run_record, "domain"))
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        plan = q.effective(data, entry)
        with (patch.object(q, "onto_line", return_value="worker"), patch.object(Path, "home", return_value=self.root),
              patch.object(q, "run_tool", return_value=dict(session="fresh")) as start):
            started = q.step(self.root, data, entry, plan, "domain-start", False)
        self.assertEqual(started["started"], run)
        self.assertNotIn("--session", start.call_args.args)
        self.assertNotIn("--fork", start.call_args.args)
        self.assertEqual(started["ranWith"]["settings"]["prompt"], "verbatim")

    def test_stopped_domain_can_add_review_and_hold_without_replacing_its_definition(self):
        prior = self.stopped()
        raw = (self.root / prior["copy"]).read_bytes()
        template = self.root / q.single_run.REVIEW_TEMPLATE
        pinned = template.read_text()
        args = self.args("--set", "review=auto", "--set", "holdAfter=yes", "--reason", "Second opinion", operation="update")
        view = self.preview(args)
        self.assertEqual(view["steps"][1:4], ["review-start", "final-start", "domain-land"])
        self.assertEqual(view["settings"]["reviewClient"], "agy")
        self.assertEqual(view["reviewAmendment"]["head"], "b"*40)
        self.clean.assert_not_called()
        args.confirm = view["preview"]
        self.commit.side_effect = RuntimeError("interrupted")
        with self.assertRaises(RuntimeError):
            delivery.apply(q, self.root, args, intake.prepare)
        pending, = q.read(self.root)["entries"]
        for step in ("review-start", "domain-land"):
            self.assertEqual(q.step(self.root, {}, pending, {}, step, True)["waitingFor"], "intake")
        self.commit.side_effect = None
        receipt = delivery.finish(q, self.root, "sample")
        self.assertTrue(receipt["settingsUpdated"])
        self.assertTrue(delivery.apply(q, self.root, args, intake.prepare)["alreadyUpdated"])
        self.assertNotIn(prior["copy"], self.commit.call_args.args[1])
        data = q.read(self.root)
        entry, = data["entries"]
        for k in ("approvedBrief", "durableBrief", "ranWith", "done", "runs"):
            self.assertEqual(prior[k], entry[k])
        self.assertEqual((self.root / entry["copy"]).read_bytes(), raw)
        self.assertEqual(q.effective(data, entry), view["settings"])
        amendments = [row for row in state.journal_rows(self.root) if "reviewAmendment" in row]
        amendment, = amendments
        self.assertNotIn("definitionSha256", amendment)
        self.assertEqual(amendment["reviewAmendment"]["request"], args.confirm)
        self.assertEqual(amendment["settings"]["holdAfter"], "yes")
        self.assertEqual(queue_history.replay(state.journal_rows(self.root), data)["differences"], [])
        template.write_text("drift")
        self.approve(self.args("--set", "reviewCycles=2", "--reason", "More review", operation="update"))
        data = q.read(self.root)
        entry, = data["entries"]
        latest = entry["intake"]["reviewAmendment"]
        self.assertEqual(latest["templateSha256"], db.sha256_bytes(pinned.encode()))
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, args, intake.prepare)
        retained = self.authority.directory / "run-inputs" / latest["templateSha256"]
        retained.write_text("tampered")
        with self.assertRaisesRegex(q.Problem, "pinned review template"):
            self.preview(self.args("--set", "reviewCycles=3", "--reason", "More review", operation="update"))
        probe = SimpleNamespace(
            queue_record=json.dumps(dict(entry="sample", definitionSha256=entry["approvedBrief"]["definitionSha256"],
                                         reviewAmendment=latest["request"])),
            brief=entry["copy"], domain_run="sample")
        with self.assertRaisesRegex(q.single_run.Problem, "retained run input"):
            q.single_run.phase_template(q.single_run.Run(self.root, "sample-review"), probe, "review", "unused")
        retained.write_text(pinned)
        with patch.object(q, "launch_review") as launch:
            plan = q.effective(data, entry)
            data["hold"] = {"reason": "paused"}
            self.assertTrue(q._start_review_step(self.root, data, entry, plan, True)["_held"])
            launch.assert_not_called()
            del data["hold"]
            def start(root, authority, run, *options):
                reviewer = q.single_run.Run(root, run)
                options = SimpleNamespace(queue_record=options[options.index("--queue-record") + 1],
                                          brief=entry["copy"], domain_run="sample")
                self.assertEqual(q.single_run.phase_template(reviewer, options, "review", "unused"), pinned)
                self.assertEqual(json.loads(options.queue_record)["reviewAmendment"], latest["request"])
                reviewer.update(session="reviewer")
                return dict(session="reviewer", model=plan["review"])
            launch.side_effect = start
            outcome = q._start_review_step(self.root, data, entry, plan, True)
            self.assertEqual(outcome["started"], "sample-review")
            launch.assert_called_once()
        with self.assertRaisesRegex(q.Problem, "already started"):
            self.preview(self.args("--set", "holdAfter=no", "--reason", "changed", operation="update"))
        self.commit.reset_mock()
        # Even another genuine amendment of this very entry has a different preview.
        earlier = pending["intake"]["reviewAmendment"]["journal"]
        self.assertNotEqual(earlier, latest["journal"])
        for paths in (["outside/decision.json"], earlier, prior["intake"]["journal"], [None]):
            with q.locked(self.root) as data:
                current, = data["entries"]
                bad = dict(latest, journal=paths)
                bad.pop("commit", None)
                state.update_entry(current, intake=dict(current["intake"], pending=True, reviewAmendment=bad))
            with self.assertRaisesRegex(q.Problem, "saved review decision"):
                delivery.finish(q, self.root, "sample")
            self.assertTrue(q.read(self.root)["entries"][0]["intake"]["pending"])
        self.commit.assert_not_called()

    def test_stopped_review_requires_unchanged_workspace_receipt_and_no_competing_launch(self):
        prior = self.stopped()
        args = self.args("--set", "review=auto", "--reason", "Second opinion", operation="update")
        args.confirm = self.preview(args)["preview"]
        self.clean.return_value = ["d"*40]
        with self.assertRaisesRegex(q.Problem, "stale"):
            delivery.apply(q, self.root, args, intake.prepare)
        self.clean.return_value = ["b"*40]
        with patch.object(q.single_run.Run, "running", return_value=True), self.assertRaisesRegex(q.Problem, "stopped"):
            delivery.apply(q, self.root, args, intake.prepare)
        with patch.object(self.authority, "ancestor", return_value=True), self.assertRaisesRegex(q.Problem, "unlanded"):
            delivery.apply(q, self.root, args, intake.prepare)
        receipt = self.run_record.read()["endedLegReceipt"]
        self.run_record.update(endedLegReceipt="other")
        with self.assertRaisesRegex(q.Problem, "completed domain"):
            delivery.apply(q, self.root, args, intake.prepare)
        self.run_record.update(endedLegReceipt=receipt)
        with self.authority.ledger() as ledger:
            ledger.issue("local", "reserve", "ContinueRun", "run/sample-review", {}, [])
            ledger.answer("reserve", "launching", {})
        with self.assertRaisesRegex(q.Problem, "reserved"):
            delivery.apply(q, self.root, args, intake.prepare)
        with self.authority.ledger() as ledger:
            ledger.answer("reserve", "cancelled", {})
            ledger.issue("local", "alternate", "ContinueRun", "run/other",
                         dict(entry="sample", memberGeneration=0, phase="final"), [])
        with self.assertRaisesRegex(q.Problem, "competing"):
            delivery.apply(q, self.root, args, intake.prepare)
        with self.authority.ledger() as ledger:
            ledger.answer("alternate", "cancelled", {})
            ledger.issue("local", "pending", "FinishRun", "finish/sample", {"leg": "launch"}, [], select=False)
        with self.assertRaisesRegex(q.Problem, "handover"):
            delivery.apply(q, self.root, args, intake.prepare)
        self.assertEqual(q.read(self.root)["entries"], [prior])
        self.commit.assert_not_called()

    def test_stopped_review_cannot_replace_pinned_prompts_or_waive_a_review(self):
        self.stopped(review="auto")
        for opts in (("--first",), ("--body", str(self.file)), ("--artifacts", "yes"),
                     ("--set", "client=claude"), ("--set", "review=none"),
                     ("--set", "reviewFirst=Read {brief}"), ("--set", "reviewCycles=foo")):
            with self.subTest(opts=opts), self.assertRaises(q.Problem):
                self.preview(self.args(*opts, "--reason", "a reason", operation="update"))
        self.approve(self.args("--set", "reviewCycles=2", "--reason", "More review", operation="update"))
        entry, = q.read(self.root)["entries"]
        self.assertNotIn("templateSha256", entry["intake"]["reviewAmendment"])

    def test_explicit_legacy_amendment_leaves_source_untouched(self):
        raw = self.file.read_bytes()
        old = self.root / "legacy.md"
        old.write_bytes(raw)
        q.add(self.root, old)
        self.approve(self.args("--set", "cycles=4", "--reason", "bound it", name="legacy", operation="update"))
        e, = q.read(self.root)["entries"]
        self.assertEqual(e["settingsBy"], "durable")
        self.assertEqual(old.read_bytes(), raw)
        self.assertEqual(e["settings"]["cycles"], "4")

    def test_attachment_router_at_launch_and_after_update(self):
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        (folder / "inputs.txt").write_text("source")
        self.approve(self.args("--artifacts", "yes", "--artifact-note", "See inputs."))
        self.approve(self.args("--set", "cycles=1", "--reason", "one cycle", operation="update"))
        data = q.read(self.root)
        e, = data["entries"]
        s, origins = q.resolved(data, e)
        ran = q.ran_with(e, s, s, origins, "domain")
        self.assertIn("inputs.txt", ran["artifacts"]["pins"])
        self.assertTrue((self.root / ran["artifacts"]["router"]).is_file())
        self.assertIn("See inputs.", db.read_admitted(self.root/e["copy"], ran["definitionSha256"])["body"])
        self.approve(self.args("--artifacts", "no", "--reason", "unneeded", operation="update"))
        self.assertFalse(q.read(self.root)["entries"][0]["durableBrief"]["artifacts"]["enabled"])
        self.approve(self.args("--artifacts", "yes", "--reason", "restore", operation="update"))
        self.assertTrue(q.read(self.root)["entries"][0]["durableBrief"]["artifacts"]["enabled"])
        # A single scoped snapshot must include files larger than jj's usual 1 MiB,
        # including when updating an existing durable brief stored under llm-dlc/loops/.
        files = [e["copy"], ran["artifacts"]["router"]]
        with patch.object(q.run_common, "jj", return_value=SimpleNamespace(returncode=0, stdout="\n".join(files))) as jj:
            self.assertEqual(q.changed(self.root, files), files)
            self.assertIn("snapshot.max-new-file-size=16MiB", jj.call_args.args)
            jj.assert_called_once()
        legacy_files = ["llm-dlc/loops/legacy.md", ran["artifacts"]["router"]]
        with patch.object(q.run_common, "jj", return_value=SimpleNamespace(returncode=0, stdout="\n".join(legacy_files))) as jj:
            self.assertEqual(q.changed(self.root, legacy_files), legacy_files)
            self.assertIn("snapshot.max-new-file-size=16MiB", jj.call_args.args)
            jj.assert_called_once()
        # Re-enabling after inbox cleanup reuses committed artifacts; diverging inbox fails clearly.
        self.approve(self.args("--artifacts", "no", "--reason", "disable again", operation="update"))
        import shutil
        shutil.rmtree(folder)
        accepted = self.root / "planning/artifacts/sample/inputs.txt"
        accepted.write_text("edited")
        with self.assertRaisesRegex(q.Problem, "successor submission"):
            self.preview(self.args("--artifacts", "yes", "--reason", "reuse", operation="update"))
        accepted.write_text("source")
        self.approve(self.args("--artifacts", "yes", "--reason", "reuse committed", operation="update"))
        self.assertTrue(q.read(self.root)["entries"][0]["durableBrief"]["artifacts"]["enabled"])
        self.approve(self.args("--artifacts", "no", "--reason", "disable third", operation="update"))
        folder.mkdir()
        (folder / "inputs.txt").write_text("changed")
        with self.assertRaisesRegex(q.Problem, "successor submission"):
            self.preview(self.args("--artifacts", "yes", "--reason", "diverged", operation="update"))

    def test_pending_intake_blocks_remove_and_hold_and_cleans_staging(self):
        folder = self.file.with_suffix(".artifacts")
        folder.mkdir()
        (folder / "guide.txt").write_text("Guidance")
        args = self.args("--artifacts", "yes")
        self.commit.side_effect = RuntimeError("cut")
        with self.assertRaisesRegex(RuntimeError, "cut"):
            self.approve(args)
        data = q.read(self.root)
        req = data["entries"][0]["intake"]["request"]
        self.assertTrue(delivery.stored(self.root, req).is_file())
        with self.assertRaisesRegex(q.Problem, "request identity"):
            delivery.stored(self.root, "../wrong")
        stage = inbox.private(self.root) / req
        extra = stage / "other.txt"
        extra.write_text("Keep this file")
        self.assertTrue((stage / "planning/artifacts/sample/guide.txt").is_file())
        # Inventory keeps admission pending visible even inside the settling window.
        rows = inbox.inventory(self.root, data)
        self.assertEqual(rows[0]["status"], "admission pending")
        self.assertTrue(q.describe(self.root)["queue"][0]["pendingAdmission"])
        with self.assertRaisesRegex(q.Problem, "pending intake"):
            q.cli_remove(self.root, self.parsed("remove", "sample"))
        with self.assertRaisesRegex(q.Problem, "pending intake"):
            q.cmd_hold_entry(self.root, "sample", "wait")
        self.commit.side_effect = None
        delivery.finish(q, self.root, "sample")
        self.assertFalse(delivery.stored(self.root, req).exists())
        self.assertFalse((stage / "planning").exists())
        self.assertEqual(extra.read_text(), "Keep this file")

    def test_a_wrong_comparison_index_is_refused_with_the_brief_or_its_new_text(self):
        from factory.briefs import project_register

        body = "# Example\n\n## Comparison index\n\n| table |\n\n## Stopping point\nDone.\n"
        self.file.write_text(body)
        kind = ("--set", "kind=pull-requests", "--set", "setup=none")
        check = self.enterContext(patch.object(project_register, "index_check", return_value=(["P2: another decision"], [])))
        with self.assertRaisesRegex(q.Problem, "no case could be registered. P2: another decision"):
            self.preview(self.args(*kind))
        # Another kind of brief registers nothing, so its table is not read.
        self.assertFalse(any("index" in w for w in self.preview(self.args("--set", "kind=product"))["warnings"]))
        check.return_value = ([], ["P3"])
        self.assertTrue(any("can't be checked here yet for P3" in w for w in self.preview(self.args(*kind))["warnings"]))
        self.approve(self.args(*kind))
        # A brief that is already queued can still be moved or set up otherwise. Its owner is told each time.
        check.return_value = (["P2: another decision"], [])
        view = self.preview(self.args("--set", "review=none", "--reason", "other review", operation="update"))
        self.assertTrue(any("P2: another decision" in w for w in view["warnings"]))
        new = self.root / "new.md"
        new.write_text(body + "\nMore.\n")
        with self.assertRaisesRegex(q.Problem, "P2: another decision"):
            self.preview(self.args("--body", str(new), "--reason", "new text", operation="update"))

    def test_authored_crlf_front_matter_utf8_warnings_and_review_auto_origins(self):
        self.file.write_bytes(b"--- \r\nqueue.kind : product\r\n\r\n---\r\n# Title\r\n\r\n## Stopping point\r\nDone.\r\n")
        view = self.preview(self.args("--set", "review=auto"))
        self.assertEqual(view["origins"]["review"], "opposing family (review override)")
        final = view["phases"]["final"]
        self.assertEqual((final["model"], final["session"], final["cycles"]),
                         (view["phases"]["domain"]["model"], "original domain session", "1"))
        self.assertIsNone(self.preview(self.args("--set", "review=none"))["phases"]["final"])
        admitted = self.approve(self.args())
        self.assertNotIn("queue.kind", db.strip_for_body((self.root / admitted["copy"]).read_text()))
        self.assertFalse((self.root / view["copy"]).read_text().split("---\n", 2)[2].lstrip().startswith("---"))
        # Replacement body with CRLF queue.* front matter must be rejected, not leaked into prose.
        bad_body = self.root / "bad.md"
        bad_body.write_bytes(b"---\r\nqueue.cycles: 5\r\n---\r\n# Body\r\n")
        with self.assertRaisesRegex(q.Problem, "change settings with --set"):
            self.preview(self.args("--body", str(bad_body), "--reason", "replace", operation="update"))
        # Invalid UTF-8 raises Problem cleanly.
        bad_utf8 = self.root / "bad-utf8.md"
        bad_utf8.write_bytes(b"\xff\xfe# broken")
        with self.assertRaisesRegex(q.Problem, "UTF-8"):
            self.preview(self.args("--body", str(bad_utf8), "--reason", "bad encoding", operation="update"))
        # Replacing body updates self-commissioning warnings and review=auto keeps opposing family origin.
        warn_body = self.root / "warn.md"
        warn_body.write_text("# Run\nRun `brief_queue.py add foo.md` now.\n\n## Stopping point\nDone.\n")
        warn_view = self.preview(self.args("--body", str(warn_body), "--reason", "add warning", operation="update"))
        self.assertTrue(any("queue or start" in w for w in warn_view["warnings"]))
        self.approve(self.args("--set", "review=none", "--reason", "skip review", operation="update"))
        self.approve(self.args("--set", "review=auto", "--reason", "restore opposing", operation="update"))
        data = q.read(self.root)
        _, origins = q.resolved(data, data["entries"][0])
        self.assertTrue(origins["review"].startswith("opposing family"))


class Restart(unittest.TestCase):
    # guards: esc-f91b548c6a884e33ad0fe8d28f57a6bf
    @cost("tool")
    def test_a_stopped_session_with_a_commit_that_is_prepared_or_landed_is_not_started_anew(self):
        """The writer's refs and Git's answer are real. Only the checks before the question for commits are stand-ins."""
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        who = {f"GIT_{role}_{what}": "made-up" for role in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}
        alone = who | dict(PATH=os.environ["PATH"], HOME=str(root), GIT_CONFIG_NOSYSTEM="1")  # an inherited GIT_DIR would lead to another repository
        git = lambda *args: subprocess.check_output(["git", *args], cwd=root, env=alone)
        git("init", "-q")
        tree = git("write-tree").decode().strip()
        made = lambda session, *parent: git("commit-tree", tree, *parent, "-m", f"Work\n\nLLM-Trace: {session} sha256:0").decode().strip()
        base = made("sid")  # its own earlier commit, which the launch already had
        own, other = (made(session, "-p", base) for session in ("sid", "another"))
        line, prepared = writer_workspace.LINE, commit_writer.PREFIX + "prepared/one"
        authority = SimpleNamespace(call=git, ref=lambda name: git("rev-parse", name).decode().strip(), ancestor=lambda *_: True)
        origin = dict(workspace="worker", base=base)
        run = Mock(folder=root, **{"read.return_value": dict(session="sid", launchIntent="launch")})
        run.name = "sample"
        api = SimpleNamespace(position=lambda _: (None, None), _review_run_name=lambda entry, phase: phase, single_run=Mock(**{"Run.return_value": run}))
        entry = dict(name="sample", state="domain", done=["domain-start"], runs=dict(domain="sample"), intake=dict(commit="one"), approvedBrief="one")
        args = SimpleNamespace(body=None, artifacts=None, artifact_note=None)
        for change in (patch.object(intake.settings, "effective", return_value=dict(kind="product")), patch.object(state, "transition"),
                       patch.object(writer_workspace, "configured", return_value=authority),
                       patch.object(writer_runs, "amendment_origin", return_value=origin),
                       patch.object(q.run_common, "workspaces", return_value=dict(worker=root)),
                       patch.object(q.run_common, "loops_in", return_value=[]), patch.object(q.run_common, "working_parents", return_value=[base])):
            self.enterContext(change)
        for on_line, waiting, refused in ((base, base, False), (base, other, False), (other, base, False), (base, own, True), (own, base, True)):
            with self.subTest(on_line=on_line, waiting=waiting):
                git("update-ref", line, on_line)
                git("update-ref", prepared, waiting)
                with self.assertRaisesRegex(q.Problem, "session has commits") if refused else nullcontext():
                    self.assertEqual(intake.restart_domain(api, root, dict(hold=True), args, entry, {}, False)["command"], "launch")


if __name__ == "__main__":
    unittest.main()
