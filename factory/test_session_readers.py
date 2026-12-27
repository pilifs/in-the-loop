"""Offline parity against hand-written legacy rows. Only a disposable tree is enumerated."""
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.briefs import tool_time
from factory.landing import writer_trace
from factory.services.session_history import Incomplete, digest, encode, restore
from factory.test_session_history import Example, FIRST, MAIN, OLD, REPO, REVISION, SECOND, TAIL, exchange, ref
from factory.test_session_views import Views, accepted, pending_tail
from viewer_export import readers, wire
from viewer_export.records_engine import HistoryRecords
from viewer_snapshot import traces
import cost_inventory


class Tree:
    """The current Git pin is fixed. No Git process or host state is available."""

    sha = REVISION
    repo_root = None

    def __init__(self, root):
        self.root = root

    def list_paths(self, *roots):
        return sorted(p.relative_to(self.root).as_posix() for prefix in roots
                      for p in (self.root / prefix).rglob("*") if p.is_file())

    def read_many(self, paths):
        return {p: (self.root / p).read_bytes() for p in paths if (self.root / p).is_file()}


def legacy(tree, state):
    """Independently spell out the three visible sessions, token counts, links and receipts."""
    facts = []
    for sid, day, fresh, output, commits in [("old", 20, 3, 1, [OLD]), ("main", 21, 11, 2, [FIRST]),
                                             ("neighbor", 21, 13, 1, [])]:
        body = exchange(day, "blue", fresh, output)
        sha = digest(body)
        log = dict(sha256=sha, lines=2, bytes=len(body), gzip_bytes=len(gzip.compress(body, mtime=0)))
        facts.append(dict(schema="itl-publication/v1", session=sid, digest="sha256:" + sha, disposition="public",
                          url=f"https://terminalvalue.net/raw-traces/{sid}/{sha}.jsonl.gz"))
        date = f"2026-12-{day}"
        manifest = dict(session_id=sid, title="Counting " + sid, status="ended", client={"tool": "codex"},
                        started=date + "T10:00:00Z", ended=date + "T10:00:02Z", log=log, logs={sha: log},
                        commits=[dict(commit_id=c, log_sha256=sha) for c in commits], redaction_policy=1)
        counts = dict(input_tokens=fresh, output_tokens=output, tool_calls=0, api_calls=1, peak_context_tokens=fresh)
        metrics = dict(session_id=sid, source=dict(log_sha256=sha, redaction_policy=1), totals=counts,
                       by_day=[dict(date=date, **counts)], by_effort=[dict(effort="high", **counts)],
                       by_model=[dict(model="blue", **counts)], time=dict(elapsed_ms=2000, agent_ms=2000, model_ms=1000))
        path = tree.root / "llm-dlc" / "traces" / sid
        path.mkdir(parents=True)
        for name, doc in (("manifest", manifest), ("metrics", metrics)):
            (path / (name + ".json")).write_bytes(encode(doc))
    (state / "facts").mkdir(parents=True)
    (state / "facts" / "publications.jsonl").write_bytes(b"".join(encode(f) + b"\n" for f in facts))
    return readers.read_sessions_bundle(tree, state_root=state)


def records(bundle):
    return {"session": dict(bundle["sessions"]), "usage-day": dict(bundle["usageDays"]),
            "trace-archive": dict([bundle["archive"]])}


def audit_records(audit):
    return {kind: {key: r["data"] for (k, key), r in audit.rows.items() if k == kind}
            for kind in ("session", "usage-day", "trace-archive")}


class SessionReaders(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git = Tree(self.root / "tree")
        self.data = Example()

    def test_legacy_and_pinned_offline_history_agree_without_any_generated_file(self):
        baseline = legacy(self.git, self.root / "state")
        self.assertEqual(len(list(traces.metadata(self.git))), 6)
        for path in self.git.list_paths(*traces.ROOTS):
            (self.git.root / path).unlink()
        self.assertEqual(self.git.list_paths(*traces.ROOTS), [])
        source = self.data.open()
        offline = restore(source.export(), source.pin, lambda: self.data.current)
        view = Views(offline, accepted)
        with patch.object(self.git, "list_paths", side_effect=AssertionError), \
             patch.object(readers, "_load_publication_facts", side_effect=AssertionError):
            bundle = readers.read_sessions_bundle(self.git, history=view, repository=REPO)
            self.assertEqual(records(bundle), records(baseline))
            audit = traces.collect_history(self.git, REPO, view)
            self.assertEqual(audit_records(audit), records(baseline))
            self.assertEqual(audit.coverage["session"], "complete")
            self.assertEqual(writer_trace.lookup(None, OLD, history=view)["bindings"][0]["session"], "old")
        self.assertEqual(self.git.list_paths(*traces.ROOTS), [])

    def test_records_delta_matches_audit_after_append_correction_reprice_and_withdrawal(self):
        view = Views(self.data.open(), accepted)
        batch = HistoryRecords(self.git, REPO, view)
        neighbor = batch.read()["session"]["neighbor"]
        for step in ("append", "correct", "reprice", "withdraw", "duplicate"):
            if step == "append":
                self.data.advance(20, MAIN + TAIL, SECOND)
            elif step == "correct":
                self.data.advance(30, MAIN + exchange(23, "green", 5, 4), REVISION, revise=True)
                self.data.deny(ref(21), "held")
            elif step == "reprice":
                self.data.pricing["models"]["green"] = self.data.pricing["models"]["blue"]
            elif step == "withdraw":
                self.data.withdraw(30)
            view = Views(self.data.open(), accepted, view)
            old, batch = batch, HistoryRecords(self.git, REPO, view, batch)
            rows = batch.read()
            self.assertEqual(batch.work["sessionRowsRead"], int(step in ("append", "correct", "reprice")))
            self.assertEqual(rows["session"]["neighbor"], neighbor)
            self.assertEqual(rows, HistoryRecords(self.git, REPO, view).read())
            self.assertEqual(rows, audit_records(traces.collect_history(self.git, REPO, view)))
            self.assertEqual("issue" in batch.invalidated, step != "duplicate")
            if step == "append":
                self.assertEqual(rows["usage-day"]["2026-12-22|green|high"]["tokens"]["input"], 7)
                self.assertNotIn("2026-12-21|green|high", rows["usage-day"])
            elif step == "withdraw":
                with self.assertRaisesRegex(Incomplete, "stale"):
                    old.read()
                self.assertNotIn("main", rows["session"])
                self.assertEqual(set(rows["usage-day"]), {"2026-12-20|blue|high", "2026-12-21|blue|high"})
                self.assertEqual(rows["trace-archive"]["archive"]["sessions"], 2)
                self.assertNotIn("raw-traces/main", str(rows))
        self.assertNotIn(ref(501), str(rows))

    def test_an_old_range_keeps_the_exact_reference_without_its_historical_address(self):
        earlier = Tree(self.root / "older")
        earlier.sha = OLD
        log = dict(sha256=digest(exchange(20, "blue", 3, 1)), url="https://example.invalid/expired")
        for directory in traces.ROOTS:
            path = earlier.root / directory / "old" / "manifest.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(encode(dict(log=log)))
            history = Views(Example(directory.replace("/", "-")).open(), accepted)
            self.assertEqual(writer_trace.check_historical_links(earlier, REPO, history), 1)
            self.assertNotIn("expired", str(history.trace(OLD)))
            for wrong in (dict(log=dict(log, withdrawn=True)), dict(session_id="another", log=log)):
                path.write_bytes(encode(wrong))
                with self.assertRaises(ValueError):
                    writer_trace.check_historical_links(earlier, REPO, history)
            path.unlink()
            with self.assertRaises(ValueError):
                writer_trace.check_historical_links(earlier, REPO, history)
        self.assertEqual(self.git.list_paths(*traces.ROOTS), [])

    def test_incomplete_or_wrong_boundary_never_becomes_a_complete_empty_export(self):
        pending_tail(self.data)
        view = Views(self.data.open(), accepted)
        self.assertEqual(HistoryRecords(self.git, REPO, view).coverage, "partial")
        self.assertEqual(traces.collect_history(self.git, REPO, view).coverage["usage-day"], "partial")
        with self.assertRaises(wire.ValidationError):
            readers.read_sessions_bundle(self.git, repository=REPO)
        with self.assertRaises(wire.ValidationError):
            readers.read_sessions_bundle(self.git, repository=ref(17), history=view)
        with self.assertRaises(wire.ValidationError):
            readers.read_sessions_bundle(self.git, repository=REPO, history=view, ledger_path=self.root)
        self.git.sha = FIRST
        with self.assertRaises(wire.ValidationError):
            HistoryRecords(self.git, REPO, view)

    def test_time_cost_and_trace_lookup_use_only_current_approved_inputs(self):
        # A tool result with a measured duration and a unique synthetic test file.
        rows = [json.loads(line) for line in MAIN.splitlines()]
        rows[1]["message"]["content"].append(dict(type="tool_use", name="Bash", id="sample",
            input=dict(command="python3 test_shapes.py"),
            codexResult=dict(content="Ran 2 tests in 0.012s", end="2026-12-21T10:00:03Z")))
        body = b"".join(encode(row) + b"\n" for row in rows)
        self.data.advance(20, body, SECOND)
        view = Views(self.data.open(), accepted)
        self.assertEqual(tool_time.discover(self.root, history=view), {"main": "count"})
        entries = tool_time.load_entries(self.root, "main", False, history=view)
        self.assertEqual(tool_time.session_time("main", entries)["model_ms"], 1000)
        self.assertEqual(tool_time.history_report(view)["tool_ms"], 1000)
        self.assertEqual(tool_time.history_report(view, until="2026-12-20")["sessions"], 0)
        self.assertEqual(cost_inventory.session_evidence(self.root, history=view),
                         ([], [dict(file="test_shapes.py", test=None, ran=2, seconds=0.012,
                                    source="log:" + digest(body))], []))
        self.assertEqual(writer_trace.lookup(None, SECOND, history=view)["madeBy"], [])
        self.data.withdraw(20)
        gone = Views(self.data.open(), accepted, view)
        self.assertEqual(cost_inventory.session_evidence(self.root, history=gone), ([], [], []))
        with self.assertRaisesRegex(Incomplete, "missing"):
            tool_time.load_entries(self.root, "main", False, history=gone)
        with self.assertRaises(ValueError):
            tool_time.load_entries(self.root, "main", True, history=gone)

    def test_raw_title_rechecked_even_when_omitted_summary_and_escaped_json_are_clear(self):
        self.data.pages[ref(11)]["title"] = "Grüne Zahlen"
        def permit(sid, kind, raw):
            return kind != "summary"

        old = Views(self.data.open(), permit)
        prior = HistoryRecords(self.git, REPO, old)
        def narrowed(sid, kind, raw):
            return permit(sid, kind, raw) and "Grüne".encode() not in raw

        new = Views(self.data.open(), narrowed, old)
        current = HistoryRecords(self.git, REPO, new, prior)
        self.assertNotIn("Grüne", str(current.read()))
        self.assertEqual(current.read(), HistoryRecords(self.git, REPO, Views(self.data.open(), narrowed)).read())

    def test_a_new_pending_session_or_an_unknown_token_count_is_never_complete(self):
        prior = HistoryRecords(self.git, REPO, Views(self.data.open(), accepted))
        self.data.rows[2]["visibility"] = "pending"
        pending = Views(self.data.open(), accepted)
        update = HistoryRecords(self.git, REPO, pending, prior)
        self.assertEqual(update.coverage, "partial")
        self.assertEqual(update.work["sessionRowsRead"], 0)
        self.assertEqual(update.invalidated, {"session", "usage-day", "trace-archive"})
        self.assertEqual(traces.collect_history(self.git, REPO, pending).coverage["session"], "partial")
        self.data.rows[2]["visibility"] = "private"
        self.data.deny(ref(11), "pending")
        self.data.events = self.data.events[:5]
        batch = HistoryRecords(self.git, REPO, Views(self.data.open(), accepted))
        self.assertEqual((batch.coverage, set(batch.read()["session"])), ("partial", {"neighbor", "old"}))
        bundle = readers.read_sessions_bundle(self.git, history=Views(self.data.open(), accepted), repository=REPO)
        self.assertEqual(bundle["coverage"], "partial")
        counts = dict(api_calls=1, tool_calls=0, input_tokens=None, output_tokens=1, cache_read_tokens=0, cache_write_tokens=0)
        with self.assertRaises(wire.ValidationError):
            readers._exact_usage([dict(counts, date="2026-12-20", model="blue", effort="high",
                                       missing_counts=dict(input_tokens=1))])
