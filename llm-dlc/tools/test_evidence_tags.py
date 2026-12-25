"""Synthetic offline tag projections. No client, repository or live state."""
import json
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch

import evidence_tags as tags


def event(number, source, kind, **data):
    return dict(id=f"{number:032x}", source=source, version=1, kind=kind, data=data)


class Snapshot:
    """The real changes reader rejects unknown and later cursors."""

    def __init__(self, *groups):
        self.groups = {f"{i:064x}": group for i, group in enumerate(groups, 1)}
        self.calls = []

    def at(self, folder, stream="worker", group=None):
        return (stream, self, folder / stream, f"{group or len(self.groups):064x}")

    def pages(self, *, offline, at, after):
        self.calls.append((offline, at, after))
        heads = list(self.groups)
        start = heads.index(after) + 1 if after else 0
        stop = heads.index(at) + 1
        if start > stop:
            raise ValueError("cursor is later than selected revision")
        if start == stop:
            yield dict(head=at, through=at, events=[])
        for head in heads[start:stop]:
            yield dict(head=at, through=head, events=self.groups[head])


class Tags(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "tags.json"
        self.reuse = event(1, "jobs/direct", "JobResolved", file_action="reuse")
        self.blocked = event(2, "java/case", "PlanCheckBlocked")
        self.history = Snapshot([self.reuse], [], [self.blocked])
        self.first = self.history.at(self.folder, group=1)
        self.last = self.history.at(self.folder)

    def test_copy_advance_reopen_and_rebuild_keep_colliding_stream_ids_separate(self):
        second = Snapshot([event(1, "claude-stream", "ToolFinished", status="failed")],
                          [event(2, "agent-client/agy", "TurnObservationInterrupted")])
        original = tags.update(self.path, [self.first, second.at(self.folder, "watcher", 1)])
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(original["tags"][0]["event"], original["tags"][1]["event"])
        new = self.folder / "next.json"
        shutil.copy(self.path, new)
        later = [second.at(self.folder, "watcher"), self.history.at(self.folder / "relocated")]
        advanced = tags.update(new, later)
        self.assertEqual(json.loads(self.path.read_bytes()), original)
        self.assertEqual(self.history.calls[-1], (later[1][2], later[1][3], self.first[3]))
        self.assertEqual([(r["stream"], r["tag"]) for r in advanced["tags"]],
                         [("watcher", "tool-failed"), ("watcher", "turn-interrupted"),
                          ("worker", "job-reuse"), ("worker", "plan-blocked")])
        with patch.object(tags.os, "replace", side_effect=AssertionError):
            self.assertEqual(tags.update(new, later), advanced)
        self.assertEqual(tags.update(self.folder / "fresh.json", later), advanced)

    def test_opencode_and_pi_streams_distinguish_tool_failures_from_cancellation(self):
        for source in ("opencode-stream", "pi-stream"):
            with self.subTest(source=source):
                history = Snapshot(
                    [event(1, source, "ToolFinished", status="failed"),
                     event(2, source, "ToolFinished", status="cancelled", exit=130),
                     event(3, source, "ToolFinished", exit=2)],
                    [event(4, source, "ToolCaptureFailed"),
                     event(5, source, "ToolFinished", status="completed", exit=0),
                     event(6, source, "ToolFinished", exit=True),
                     event(7, source, "ToolStarted", status="failed"),
                     event(8, source + "-other", "ToolFinished", status="failed"),
                     dict(event(9, source, "ToolFinished", status="failed"), version=2)])
                path = self.folder / (source + ".json")
                tags.update(path, [history.at(self.folder, group=1)])
                state = tags.update(path, [history.at(self.folder)])
                self.assertEqual([(t["event"], t["origin"], t["tag"]) for t in state["tags"]],
                                 [(f"{i:032x}", "builtin", label) for i, label in enumerate(
                                     ("tool-failed", "tool-cancelled", "tool-failed", "capture-failed"), 1)])
                self.assertEqual(state, tags.update(self.folder / (source + "-fresh.json"), [history.at(self.folder)]))

    def test_rule_callback_and_standin_are_isolated_from_each_other_and_private_data(self):
        rule = self.folder / "rules.json"
        rule.write_text(json.dumps({"schema": "itl-tag-rules/v1", "rules": [
            dict(kind="JobResolved", tag="matched", data={"stored": True}),
            dict(kind="JobResolved", tag="wrong-type", data={"stored": 1})]}))
        self.reuse["data"].update(stored=True, secret="sample", itlTags=["needs-check", "needs-check"])
        received = []

        def callback(stream, row):
            row["data"]["itlTags"].clear()
            return [stream]

        def standin(metadata):
            received.append(metadata)
            return ["review"]

        options = dict(callback=callback, agent=standin, callback_version="local.v1", agent_version="fixture.v1")
        result = tags.update(self.path, [self.first], rules=rule, **options)
        self.assertEqual([(t["tag"], t["origin"], t["advisory"]) for t in result["tags"]],
                         [("needs-check", "declared", True), ("job-reuse", "builtin", False),
                          ("matched", "rule:1", False), ("worker", "callback", False), ("review", "agent", True)])
        self.assertEqual(received, [{"category": "job-reuse", "kind": "JobResolved"}])
        self.assertEqual(len(self.reuse["data"]["itlTags"]), 2)
        self.assertNotIn("sample", self.path.read_text())
        with self.assertRaises(ValueError):
            tags.update(self.path, [self.first], rules=rule, **dict(options, agent_version="fixture.v2"))
        rule.write_text(rule.read_text().replace("matched", "new"))
        with self.assertRaises(ValueError):
            tags.update(self.path, [self.first], rules=rule, **options)
        self.assertEqual(json.loads(self.path.read_bytes()), result)

    def test_loop_tags_are_bounded_replayable_and_isolate_agent_metadata(self):
        def loop(i, kind, **data):
            return event(i, "feature-loop", kind, reason="private text", **data)

        events = [loop(1, "CycleDecision", cycle=1, decision="stop", basis="timeout", committed=False),
                  loop(2, "CompactionPolicy", cycle=0, client="agy", outcome="skipped-auto"),
                  loop(3, "LoopTurnResult", outcome="failed", steps=9, turnUsd=5),
                  loop(4, "CycleDecision", cycle=1, decision="stop", basis="count", committed=True),
                  loop(5, "CompactionPolicy", cycle=0, client="codex", outcome="skipped-auto"),
                  loop(6, "LoopTurnResult", outcome=["private text"]),
                  event(7, "other", "LoopTurnResult", outcome="failed"),
                  loop(8, "CompactionPolicy", cycle=1, client="claude", outcome="failed"),
                  loop(9, "CycleDecision", cycle=2, decision="not-asked", basis="count", committed=True)]
        history = Snapshot(events[:2], events[2:])
        received = []
        options = dict(agent=lambda data: received.append(data) or [], agent_version="fixture.v1")
        tags.update(self.path, [history.at(self.folder, group=1)], **options)
        later = [history.at(self.folder)]
        state = tags.update(self.path, later, **options)
        self.assertEqual([tag["tag"] for tag in state["tags"]],
                         ["cycle-timeout-stop", "compaction-skipped-auto", "loop-turn-failed",
                          "compaction-failed", "cycle-not-asked"])
        self.assertEqual(received[0], {"category": "cycle-timeout-stop", "kind": "CycleDecision"})
        self.assertEqual(received[2], {"category": "loop-turn-failed", "kind": "LoopTurnResult"})
        self.assertNotIn("private text", json.dumps([received, state]))
        self.assertEqual(state, tags.update(self.folder / "replay.json", later, **options))

        # A cursor without the loop rules marker cannot be reused.
        import hashlib
        state.pop("sha256")
        state["policy"].pop("loop")
        state["sha256"] = hashlib.sha256(tags._encode(state)).hexdigest()
        self.path.write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "fresh file"):
            tags.update(self.path, later, **options)
        self.assertEqual(json.loads(self.path.read_bytes()), state)

    def test_invalid_declarations_warn_without_leaking_data_or_disabling_other_rules(self):
        self.reuse["data"]["itlTags"] = ["unsafe label"]
        self.blocked["data"]["itlTags"] = ["overflow"] * 9
        result = tags.update(self.path, [self.last])
        self.assertEqual([t["tag"] for t in result["tags"]],
                         ["invalid-declaration", "job-reuse", "invalid-declaration", "plan-blocked"])
        self.assertNotIn("unsafe label", self.path.read_text())

    def test_incomplete_second_stream_late_failure_and_failed_replace_leave_both_cursors(self):
        first = [self.first, self.history.at(self.folder, "watcher", 1)]
        later = [self.last, self.history.at(self.folder, "watcher")]
        tags.update(self.path, first)
        before = self.path.read_bytes()
        pages = self.history.pages

        def interrupted(*, offline, **opts):
            if offline.name == "worker":
                yield from pages(offline=offline, **opts)
            else:
                yield next(pages(offline=offline, **opts))

        with patch.object(self.history, "pages", interrupted), self.assertRaises(ValueError):
            tags.update(self.path, later)

        def failed(**opts):
            yield from pages(**opts)
            raise TimeoutError()

        with patch.object(self.history, "pages", failed), self.assertRaises(TimeoutError):
            tags.update(self.path, later)
        with patch.object(tags.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            tags.update(self.path, later)
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), before)

    def test_rewind_scope_corruption_and_linked_or_exposed_outputs_are_refused(self):
        result = tags.update(self.path, [self.last])
        for roster in ([self.first], [self.last, self.last], [self.history.at(self.folder, "other")]):
            with self.assertRaises(ValueError):
                tags.update(self.path, roster)
        link = self.folder / "alias.json"
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            tags.update(link, [self.last])
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            tags.update(self.path, [self.last])
        self.path.chmod(0o600)
        self.assertEqual(json.loads(self.path.read_bytes()), result)
        result["tags"].clear()
        self.path.write_text(json.dumps(result))
        with self.assertRaises(ValueError):
            tags.update(self.path, [self.last])

    def test_bad_policy_or_standin_response_never_publishes(self):
        bad = self.folder / "rules.json"
        bad.write_text('{"schema":"itl-tag-rules/v1","rules":[],"rules":[]}')
        for options in (dict(rules=bad), dict(callback=lambda *_: []),
                        dict(agent=lambda _: ["too many"] * 9, agent_version="v1")):
            with self.assertRaises(ValueError):
                tags.update(self.path, [self.first], **options)
            self.assertFalse(self.path.exists())
