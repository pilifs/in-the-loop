"""Ordered history imports, independent of any domain or external tool."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from itl_events import Events, LaunchUnavailable, OccurrenceConflict, event, identity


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


class PageStream(unittest.TestCase):
    first = b'{"head":"b","through":"a","events":[]}\n'
    last = b'{"head":"b","through":"b","events":[]}\n'

    def reader(self, output, *, finished=True, status=0, stderr=b"", **options):
        def pipe(data):
            read, write = os.pipe()
            os.write(write, data)
            if finished:
                os.close(write)
            else:
                self.addCleanup(os.close, write)
            return self.enterContext(os.fdopen(read, "rb"))

        process = Mock(stdout=pipe(output), stderr=pipe(stderr), returncode=None)
        process.wait.return_value = status
        self.enterContext(patch("subprocess.Popen", return_value=nullcontext(process)))
        return Events(timeout=1).pages(**options), process

    def test_source_selection_on_an_older_cli_can_only_fall_back_before_output(self):
        usage = b"itl: expected events changes [--stream] [--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]"
        rejected = subprocess.CompletedProcess([], 2, stderr=usage, stdout=b"")
        rows = [{"source": s} for s in ("docs", "docs-old", "test/c", "other")]
        original = dict(head="b", through="b", events=rows)
        selected = dict(original, events=[rows[0], rows[2]])
        options = dict(sources="docs", source_prefixes=["test/", "test/c"])
        ok = subprocess.CompletedProcess([], 0, stdout=json.dumps(original).encode())
        with patch("subprocess.run", side_effect=[rejected, ok]) as run:
            self.assertEqual(Events().changes("a", at="b", **options), selected)
            self.assertEqual(run.call_args.args[0], ["itl", "events", "changes", "--groups", "32",
                                                     "--after", "a", "--at", "b"])
        pages, _ = self.reader(b"", status=2, stderr=usage, **options)
        with patch.object(Events, "pages", return_value=(p for p in [original])) as fallback:
            self.assertEqual(list(pages), [selected])
            fallback.assert_called_once()
        for partial in [self.first, b"{"]:
            pages, _ = self.reader(partial, status=2, stderr=usage, **options)
            with patch.object(Events, "pages", side_effect=AssertionError("retried")), self.assertRaises(ValueError):
                list(pages)

    def test_only_a_complete_last_page_and_clean_exit_finish_the_read(self):
        for suffix, status in [(b"", 0), (self.last[:-1], 0), (self.last, 2),
                               (self.last + self.last, 0), (self.last.replace(b"b", b"c"), 0)]:
            pages, _ = self.reader(self.first + suffix, status=status)
            self.assertEqual(next(pages), json.loads(self.first))
            with self.assertRaises(ValueError):
                next(pages)

    def test_kind_filters_rebuild_one_complete_selection_with_older_readers(self):
        usage = (b"itl: expected events changes [--stream] [--source NAME] [--source-prefix TEXT] "
                 b"[--after HEAD] [--at HEAD] [--groups N] [--offline DIRECTORY]")
        rows = [{"source": source, "kind": kind} for source, kind in
                (("docs", "Edited"), ("docs", "Read"), ("manual/a", "Built"), ("other", "Edited"))]
        page = dict(head="b", through="b", events=rows)
        options = dict(sources="docs", source_prefixes="manual/", kinds=iter(["Edited", "Built"]))
        rejected = subprocess.CompletedProcess([], 2, stderr=usage, stdout=b"")
        ok = subprocess.CompletedProcess([], 0, stdout=json.dumps(page).encode())
        with patch("subprocess.run", side_effect=[rejected, ok]):
            self.assertEqual(Events().changes(**options)["events"], [rows[0], rows[2]])
        pages, _ = self.reader(b"", status=2, stderr=usage, kinds="Edited")
        with patch.object(Events, "pages", return_value=(p for p in [page])):
            self.assertEqual(next(pages)["events"], [rows[0], rows[3]])
        self.reader(json.dumps(dict(page, through="a")).encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            Events().read(kinds="Edited")

    def test_closing_or_timing_out_on_a_partial_page_stops_the_producer(self):
        for close in (True, False):
            pages, process = self.reader(self.first + b'{"private"', finished=False)
            with patch("time.monotonic", side_effect=[0, 0, 10, 12]):
                self.assertEqual(next(pages), json.loads(self.first))
                if close:
                    pages.close()
                else:
                    with self.assertRaisesRegex(TimeoutError, "^ITL page timed out$"):
                        next(pages)
            process.kill.assert_called_once()


class Snapshots(unittest.TestCase):
    def test_provenance_pins_the_whole_report_instead_of_one_local_head(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'{"schema":"itl-provenance/v2"}')
        with patch("subprocess.run", return_value=result) as run:
            history = Events("worktree")
            self.assertEqual(history.provenance(tools=True)["schema"], "itl-provenance/v2")
            self.assertEqual(run.call_args.args[0], ["itl", "why", "HEAD", "--json=v2", "--tools"])
            history.provenance("a" * 40, as_of="saved.json")
            self.assertEqual(run.call_args.args[0], ["itl", "why", "a" * 40, "--json=v2", "--as-of", os.path.abspath("saved.json")])
            self.assertEqual(run.call_args.kwargs["cwd"], history.root)
            with self.assertRaises(ValueError):
                history.provenance("--at")
            history.job_provenance("job-17", as_of="job.json")
            self.assertEqual(run.call_args.args[0], ["itl", "why", "--job", "job-17", "--json=v2", "--as-of",
                                                     os.path.abspath("job.json")])
            with self.assertRaises(ValueError):
                history.job_provenance("--at")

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

    def test_only_a_definite_append_refusal_identifies_a_conflict(self):
        history = Events()
        row = event("docs", "one", "Edited", {})
        ref = identity("docs", "one")
        legacy = b"itl: conflicting occurrence " + ref.encode() + b"\n"
        for status, msg in [(5, b"itl: duplicate " + ref.encode()), (2, legacy)]:
            refusal = subprocess.CompletedProcess([], status, stdout=b"", stderr=msg)
            with patch("subprocess.run", return_value=refusal), self.assertRaises(OccurrenceConflict) as e:
                history.append([row])
            self.assertEqual(e.exception.ident, ref)
        for status, out, msg in [(2, b"", b"nested: " + legacy), (2, b"", legacy + b"storage failure"),
                                 (5, b"{", legacy), (5, b"", legacy[:-2]), (1, b"", legacy)]:
            refusal = subprocess.CompletedProcess([], status, stdout=out, stderr=msg)
            with patch("subprocess.run", return_value=refusal), self.assertRaises(ValueError) as e:
                history.append([row])
            self.assertNotIsInstance(e.exception, OccurrenceConflict)

    def test_one_open_writer_raises_what_append_raises_and_an_older_itl_gets_single_appends(self):
        ref = identity("docs", "one")
        current = f"""
import json, signal, sys
assert sys.argv[1:] == ["events", "append", "--stream", "--launch", "step", "head"]
# More than fits in either pipe, in both directions. Bound the wait if the client blocks on its write.
signal.alarm(5)
sys.stderr.write("warning" * 50000 + "\\n")
sys.stderr.flush()
signal.alarm(0)
for line in sys.stdin:
    key = json.loads(line)[0]["key"]
    if key == "warn":
        for i in range(2000): print(f"itl: warning: slow disk {{i:04d}} " + "x" * 40, file=sys.stderr)
        sys.stderr.flush()
    if key == "bad": print("123", flush=True); continue
    if key == "partial": print(json.dumps({{"error": "partial"}}), flush=True); continue
    if key == "end": sys.exit("itl: other commands kept the history busy")
    if key == "hang": sys.stdin.read()
    print(json.dumps({{"conflict": {{"error": "conflicting occurrence {ref}", "status": 5}},
                       "launch": {{"error": "launch unavailable in this journal", "status": 4}}}}.get(key, {{"added": [key]}})), flush=True)
"""
        older = """
import json, sys
if "--stream" in sys.argv: print("itl: expected events append [--launch INVOCATION HEAD]", file=sys.stderr); sys.exit(2)
print(json.dumps({"added": ["single", *(row["key"] for row in json.load(sys.stdin))]}))
"""
        with tempfile.TemporaryDirectory() as folder:
            def client(text, **options):
                path = os.path.join(folder, "itl")
                with open(path, "w") as file:
                    file.write(f"#!{sys.executable}\n{text}")
                os.chmod(path, 0o700)
                history = Events(folder, path, **options)
                history._launch = "step", "head"
                return history
            row = lambda key: [event("docs", key, "Edited", {})]  # noqa: E731
            with client(current, timeout=5).writer() as append:
                self.assertEqual(append([event("docs", "first", "Edited", {"data": "x" * 500000})]), ["first"])
                self.assertEqual([append(row(key)) for key in ("a", "b", "warn")], [["a"], ["b"], ["warn"]])
                process = append.process
                with self.assertRaises(OccurrenceConflict) as conflict:
                    append(row("conflict"))
                self.assertEqual(conflict.exception.ident, ref)
                self.assertRaises(LaunchUnavailable, append, row("launch"))
                self.assertIs(append.process, process)
                with self.assertRaisesRegex(ValueError, "kept the history busy") as ended:
                    append(row("end"))
                self.assertNotIn("slow disk", str(ended.exception))
                self.assertEqual(append(row("c")), ["c"])
                for key in ("bad", "partial"):
                    with self.assertRaisesRegex(ValueError, "unreadable answer"):
                        append(row(key))
                    self.assertIsNone(append.process)
                self.assertEqual(append(row("e")), ["e"])
                process = append.process
            self.assertEqual(process.returncode, 0)
            with client(current, timeout=0.3).writer() as append:
                self.assertRaisesRegex(TimeoutError, "outcome unknown", append, row("hang"))
                append.history.timeout = 5  # a busy computer needs longer to start the next one
                self.assertEqual(append(row("d")), ["d"])
            # The first batch does not fit into the pipe, so the older one has ended before all of it was written.
            with client(older).writer() as append:
                self.assertEqual([append(row(key)) for key in ("a" * 100_000, "b")], [["single", "a" * 100_000], ["single", "b"]])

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


class Reactions(unittest.TestCase):
    def setUp(self):
        self.groups = []
        self.history = Events()
        self.history._call = self.record

    def record(self, command, *, raw):
        self.assertEqual(command, "append")
        rows = json.loads(raw)
        self.groups.append(rows)
        return {"added": [identity(r["source"], r["key"]) for r in rows]}

    def test_invalid_settings_cannot_replace_a_handler_or_start_a_batch(self):
        count = Mock(return_value={})
        wrong = Mock()
        self.history.subscribe("docs", "Build", "count", count)
        for version in (True, 1.0, "1", 0, -1, 2**32):
            with self.assertRaises(ValueError):
                self.history.subscribe("docs", "Build", "count", wrong, version=version)
        for label in (None, " ", "x\n", "a\x80", "🌲" * 257):
            for source, kind in [(label, "Build"), ("docs", label)]:
                with self.assertRaises(ValueError):
                    self.history.subscribe(source, kind, "count", wrong)
        self.history.subscribe("🌲" * 256, "Build", "count", wrong, version=2**32 - 1)
        row = event("docs", "1", "Build", {})
        for limit in (0, True, 1.5, "2", 257):
            with self.assertRaises(ValueError):
                self.history.emit_many([row], reaction_batch_size=limit)
        self.assertFalse(self.groups)
        self.history.emit(row)
        count.assert_called_once()
        wrong.assert_not_called()

    def test_grouped_results_are_frozen_and_visible_before_their_followups(self):
        data = {}
        seen = []
        def count(row, request):
            data["page"] = row["key"]
            return data
        def index(row, request):
            seen.append(row["data"]["page"])
            return {}
        self.history.subscribe("docs", "Build", "count", count).then("index", index)
        rows = [event("docs", str(i), "Build", {}) for i in range(5)]
        self.history.emit_many(rows, reaction_batch_size=3)
        self.assertEqual(seen, list("01234"))
        self.assertEqual(list(map(len, self.groups)), [5] + [3] * 4 + [2] * 4)
        for start in (1, 5):
            requests, results, children, done = self.groups[start:start + 4]
            for chain in zip(requests, results, children, done):
                self.assertEqual([r["kind"] for r in chain], ["Requested", "Completed"] * 2)
                for row, following in zip(chain, chain[1:]):
                    self.assertEqual(following["inputs"], [identity(row["source"], row["key"])])

    def test_an_unknown_group_outcome_stops_followups_and_new_requests(self):
        def lose_reply(*args, **kwargs):
            saved = self.record(*args, **kwargs)
            if len(self.groups) == 3:
                raise TimeoutError()
            return saved
        self.history._call = lose_reply
        count, index = Mock(return_value={}), Mock()
        self.history.subscribe("docs", "Build", "count", count).then("index", index)
        rows = [event("docs", str(i), "Build", {}) for i in range(5)]
        with self.assertRaises(TimeoutError):
            self.history.emit_many(rows, reaction_batch_size=2)
        self.assertEqual(list(map(len, self.groups)), [5, 2, 2])
        self.assertEqual(count.call_count, 2)
        index.assert_not_called()
