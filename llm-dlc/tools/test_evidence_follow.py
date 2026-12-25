"""In-process worktree identity, live cursor and tag checks on synthetic sources."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import evidence_follow as reader


def row(number, source, kind, **data):
    return dict(id=f"{number:032x}", source=source, version=1, kind=kind, data=data)


class Follow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, HOME=temp.name, XDG_STATE_HOME=str(self.root / "state")))
        self.cli = self.root / "itl"
        self.cli.touch()
        self.output = self.root / "tags.json"
        self.worker = self.root / "worker"
        self.other = self.root / "integration"
        for worktree in (self.worker, self.other):
            (worktree / ".git").mkdir(parents=True)
            folder = reader._expected(worktree)
            folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            folder.mkdir(mode=0o700)
            (folder / "events").touch(mode=0o600)
            (folder / "tip").touch(mode=0o600)
        self.store = reader._expected(self.worker)
        self.path_probe = self.enterContext(patch.object(reader.subprocess, "run"))
        self.path_probe.return_value.returncode = 0
        self.path_probe.return_value.stdout = os.fsencode(self.store) + b"\n"
        self.sleep = self.enterContext(patch.object(reader.time, "sleep"))

    def follow(self, **options):
        return list(reader.follow(self.output, [self.worker], self.cli, **options))

    def test_live_append_is_observed_once_and_the_saved_cursor_resumes_offline(self):
        first = row(1, "native/claude", "PromptSubmitted", private="ignored")
        later = row(2, "native/codex", "ToolFinished", status="failed")
        via = []
        metadata = []

        def pages(*, after, at, offline):
            via.append((after, at, offline))
            if not after:
                # The next append raced with this pinned first page.
                (self.store / "events").write_text("advanced")
                yield dict(events=[first], head="a"*64, through="a"*64)
            elif after == "a"*64:
                yield dict(events=[], head="b"*64, through="c"*64)
                yield dict(events=[later], head="b"*64, through="b"*64)
            else:
                yield dict(events=[], head=after, through=after)

        options = dict(agent=lambda m: metadata.append(m) or ["review"], agent_version="a1")
        with patch.object(reader.Events, "pages", side_effect=pages):
            snapshots = self.follow(polls=4, interval=0.5, **options)
            self.assertEqual(len(snapshots), 2)
            self.assertEqual(via, [(None, None, None), ("a"*64, None, None)])
            self.assertEqual([m["kind"] for m in metadata], ["PromptSubmitted", "ToolFinished"])
            self.assertNotIn("ignored", self.output.read_text())
            self.assertEqual(self.sleep.call_count, 3)
            copy = self.root / "copy.json"
            shutil.copy(self.output, copy)
            offline = [(self.store.name, reader.Events(self.root), self.root / "snapshot", "b"*64)]
            replay = reader.evidence_tags.update(copy, offline, **options)
            self.assertNotIn("liveStores", replay)
            self.assertEqual(replay["tags"], snapshots[-1]["tags"])
            self.assertEqual(via[-1], ("b"*64, "b"*64, self.root / "snapshot"))
            self.assertEqual(len(metadata), 2)

    def test_replaced_journal_after_restart_and_during_read_never_moves_the_cursor(self):
        def replace_events():
            new = self.store / "new"
            shutil.copy(self.store / "events", new)
            new.replace(self.store / "events")

        def interrupted(**kwargs):
            yield dict(head="b"*64, through="b"*64, events=[])
            replace_events()

        with patch.object(reader.Events, "pages", return_value=[dict(head="a"*64, through="a"*64, events=[])]):
            self.follow(polls=1)
        before = self.output.read_bytes()
        with patch.object(reader.Events, "pages", side_effect=interrupted), self.assertRaisesRegex(ValueError, "identity"):
            self.follow(polls=1)
        with patch.object(reader.Events, "pages") as pages, self.assertRaisesRegex(ValueError, "replaced"):
            self.follow(polls=1)
        pages.assert_not_called()
        self.assertEqual(self.output.read_bytes(), before)

    def test_unknown_stream_unsafe_destination_and_invalid_poll_limits_stop_before_reading(self):
        self.path_probe.return_value.stdout = os.fsencode(reader._expected(self.other)) + b"\n"
        with patch.object(reader.Events, "pages", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "different worktree"):
                self.follow(polls=1)
            for location in (self.store, self.worker):
                with self.assertRaisesRegex(ValueError, "outside checkouts"):
                    list(reader.follow(location / "unsafe", [self.worker], self.cli, polls=1))
            for options in (dict(interval=0), dict(interval=float("nan")), dict(interval=True),
                            dict(interval=None), dict(polls=-1), dict(polls=0)):
                with self.assertRaises(reader.evidence_tags.TagError):
                    self.follow(**options)
        self.assertFalse(self.output.exists())
        self.sleep.assert_not_called()

    def test_workflow_tags_respect_sources_and_require_a_fresh_policy(self):
        rows = [row(1, "job-attempts/direct", "JobSubmissionAttempted"),
                row(2, "job-attempts/batch", "BatchSubmissionAttempted"),
                row(3, "jobs/direct", "JobSubmitted"),
                row(4, "native/agy", "ToolFinished", status="unknown"),
                row(5, "native/claude", "TurnFailed"),
                row(6, "native/codex", "TurnStopped"),
                row(7, "writer-state/r", "DeliveryStateObserved", state="blocked"),
                row(8, "writer-state/r", "DeliveryStateObserved", state=["private"]),
                row(9, "runner-attempts/j", "RunnerAttemptInterrupted"),
                row(10, "test-runs", "TestRunFinished", outcome="verified-retry"),
                row(11, "plan-attempts", "PlanOperationFinished", outcome="blocked"),
                row(12, "queue-lifecycle", "QueueTransitionRecorded"),
                row(13, "writer-review/r", "AcceptedReviewChecked", projection="java"),
                row(14, "other", "DeliveryStateObserved", state="retry"),
                row(15, "runner-admission/j", "JobAdmissionRefused"),
                row(16, "other", "JobAdmissionRefused")]
        with patch.object(reader.Events, "pages", return_value=[dict(head="a"*64, through="a"*64, events=rows)]):
            state, = self.follow(polls=1)
        self.assertEqual([tag["tag"] for tag in state["tags"]],
                         ["job-submission-attempted", "batch-submission-attempted",
                          "native-tool-unknown", "native-turn-failed", "native-turn-stopped",
                          "delivery-blocked", "runner-interrupted", "test-run-verified-retry",
                          "plan-operation-blocked", "queue-transition", "review-java", "admission-refused"])
        self.assertEqual(json.loads(self.output.read_bytes())["policy"]["builtin"], "v6")
        # Reusing a v5 cursor would miss earlier OpenCode and Pi observations.
        state.pop("sha256")
        state.pop("liveStores")
        state["policy"]["builtin"] = "v5"
        state["tags"] = []
        state["sha256"] = hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.output.write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "fresh file"):
            self.follow(polls=1)
        self.assertEqual(json.loads(self.output.read_bytes()), state)
