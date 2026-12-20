"""Ordered history imports, independent of any domain or external tool."""
import json
import os
import subprocess
import unittest
from unittest.mock import Mock, patch

from itl_events import Events, event, identity


class Deadlines(unittest.TestCase):
    def test_a_lost_completion_reply_cannot_start_the_next_handler(self):
        row = event("guide", "one", "Edited", {})
        effect, follow = Mock(return_value={}), Mock()
        writes = []

        def run(args, *, input, timeout, **kwargs):
            self.assertEqual(timeout, 0.75)
            self.assertEqual(args[3:], ["--launch", "step", "head"])
            item, = json.loads(input)
            writes.append(item["kind"])
            if item["kind"] == "Completed":
                raise subprocess.TimeoutExpired(args, timeout, stderr=b"private")
            fresh = [identity(item["source"], item["key"])]
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps({"added": fresh}))

        env = dict(ITL_EVENT_CLI="/private/itl", ITL_EVENT_INVOCATION="step", ITL_EVENT_START="head")
        with patch.dict(os.environ, env):
            history, _ = Events.launched(timeout=0.75)
        history.subscribe("guide", "Edited", "count", effect).then("index", follow)
        with patch("subprocess.run", side_effect=run), self.assertRaises(TimeoutError) as caught:
            history.emit(row)
        self.assertNotIn("private", str(caught.exception))
        self.assertEqual(writes, ["Edited", "Requested", "Completed"])
        effect.assert_called_once()
        follow.assert_not_called()

    def test_only_an_explicit_positive_limit_bounds_a_cli_read(self):
        for bad in (0, -1, False, float("inf"), float("nan"), "5"):
            with self.assertRaises(ValueError):
                Events(timeout=bad)
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=b"[]")) as run:
            Events().read()
            Events(timeout=2).lookup(["one"])
        self.assertEqual([call.kwargs["timeout"] for call in run.call_args_list], [None, 2])


class Snapshots(unittest.TestCase):
    def test_offline_reads_keep_the_executable_relative_to_the_configured_root(self):
        result = subprocess.CompletedProcess([], 0, stdout=b"{}")
        with patch.dict(os.environ, PATH="bin::/usr/bin"), patch("subprocess.run", return_value=result) as run:
            history = Events("old-worktree")
            history.contributions("a" * 40, offline="copy")
            args, options = run.call_args
            self.assertEqual(args[0][:4], ["itl", "why", "a" * 40, "--json"])
            self.assertEqual(args[0][-2:], ["--offline", os.path.abspath("copy")])
            self.assertIsNone(options.get("cwd"))
            self.assertEqual(options["env"]["PATH"], f"{history.root}/bin:{history.root}/:/usr/bin")
            self.assertEqual(os.environ["PATH"], "bin::/usr/bin")
            unusual = Events("work:tree")
            unusual.inspect("example", offline="copy")
            self.assertEqual(run.call_args.kwargs["cwd"], unusual.root)
            self.assertNotIn("env", run.call_args.kwargs)
            Events(history.root, "bin/itl").inspect("example", offline="copy")
            self.assertEqual(run.call_args.args[0][0], str(history.root / "bin/itl"))
            history.inspect("--offline")
            self.assertEqual(run.call_args.kwargs["cwd"], history.root)


class Batches(unittest.TestCase):
    def setUp(self):
        self.groups = []
        self.history = Events()
        self.history._call = self.record

    def record(self, command, *, raw):
        self.assertEqual(command, "append")
        self.assertLessEqual(len(raw), 8 * 1024 * 1024)
        rows = json.loads(raw)
        self.groups.append([r["key"] for r in rows])
        return {"added": self.groups[-1]}

    def test_closing_records_stay_together_after_a_full_group(self):
        rows = (event("docs", str(i), "Page", {}) for i in range(4094))
        closing = [event("docs", name, "Complete", {}) for name in ("book", "catalog")]
        added = self.history.append_batches(rows, final=closing)
        self.assertEqual(list(map(len, self.groups)), [4094, 2])
        self.assertEqual(added, [*map(str, range(4094)), "book", "catalog"])
        self.assertEqual(self.history.append_batches([]), [])
        with self.assertRaisesRegex(ValueError, "closing"):
            self.history.append_batches(closing, final=closing * 2048)
        self.assertEqual(len(self.groups), 2)

    def test_mutable_rows_are_frozen_as_they_arrive(self):
        def stream():
            row = event("docs", "0", "Page", {})
            for i in range(5):
                row["key"] = str(i)
                yield row
        for write in (self.history.append_batches, self.history.append, self.history.emit_many):
            self.assertEqual(write(stream()), list("01234"))

    def test_handlers_and_followups_see_the_payload_at_yield_and_subscriptions_at_entry(self):
        stored = {}
        def record(command, *, raw):
            fresh = {}
            for row in json.loads(raw):
                ident = identity(row["source"], row["key"])
                if ident not in stored:
                    fresh[ident] = row
            stored.update(fresh)
            return {"added": list(fresh)}
        self.history._call = record
        seen = []
        late = Mock(return_value={})
        def render(row, token):
            seen.append((row["kind"], row["data"]["page"][0]))
            return row["data"]
        step = self.history.subscribe("docs", "Page", "render", render)
        step.then("index", render)

        def pages():
            data = {"page": [0]}
            for number in (1, 2):
                data["page"][0] = number
                yield event("docs", str(number), "Page", data)
                step.then("index", late)
                self.history.subscribe("docs", "Page", "extra", late)
            data.clear()

        ids = self.history.emit_many(pages())
        self.assertEqual([stored[i]["data"] for i in ids], [{"page": [1]}, {"page": [2]}])
        self.assertEqual(seen, [("Page", 1), ("Completed", 1), ("Page", 2), ("Completed", 2)])
        self.assertEqual(self.history.emit_many(pages()), [])
        late.assert_not_called()
        self.history.emit(event("docs", "3", "Page", {"page": [3]}))
        self.assertEqual(late.call_count, 2)

    def test_atomic_writes_stop_at_the_group_limit_before_contacting_the_recorder(self):
        def overflow(count, text):
            for i in range(count):
                yield event("docs", str(i), "Page", {"text": text})
            self.fail("read past the first oversized row")
        for write in (self.history.append, self.history.emit_many):
            with self.assertRaisesRegex(ValueError, "4095"):
                write(overflow(4096, ""))
            with self.assertRaisesRegex(ValueError, "8 MiB"):
                write(overflow(9, "🌲" * 240000))
        self.assertEqual(self.groups, [])
        self.history.emit_many([])
        self.history.append([])  # An explicit empty append still reconciles a pending write.
        self.assertEqual(self.groups, [[]])

    def test_import_counts_utf8_bytes_including_the_last_append(self):
        text = "🌲" * 240000
        rows = [event("docs", str(i), "Page", {"text": text}) for i in range(18)]
        self.history.append_batches(rows[:16], final=rows[16:])
        self.assertEqual(list(map(len, self.groups)), [8, 8, 2])
        self.assertEqual(self.groups[-1], ["16", "17"])
