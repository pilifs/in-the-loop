"""Two workers, two landing orders and a projection rebuilt solely from its frozen inputs."""
import gzip
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import cost_observations as observations, test_costs as costs  # noqa: E402


class CostPublication(unittest.TestCase):
    def test_outer_run_reports_counts_after_unlock_and_never_replays_a_failure(self):
        from contextlib import redirect_stderr
        from io import StringIO
        import os
        from unittest.mock import Mock, patch
        from build.checks import cost_events, default_run
        from itl_events import identity
        locked = []
        history = Mock()
        written = []

        def hold(root):
            locked.append(True)
            return Mock(close=locked.pop)

        def run(*args, evidence=None, **kwargs):
            self.assertEqual(locked, [True])
            evidence.update(id="b"*32, scope="unit-selection", result="failed/incomplete", treeVerified=False,
                            attempts=[dict(number=1), dict(number=2)], host="private", suites=[
                                dict(target="private", executed=3, failed=1, skipped=2, errors=0)])
            return 1

        def append(rows):
            self.assertFalse(locked)
            written.extend(rows)
            if len(written) > 1:
                raise TimeoutError("private")

        env = dict(ITL_EVENT_ATTEMPTS="1", ITL_EVENT_CLI="/unused", ITL_EVENT_INPUT="selection",
                   ITL_EVENT_INVOCATION="turn", ITL_EVENT_START="", ITL_UNDER_TEST="")
        history.append.side_effect = append
        with (patch.dict(os.environ, env), patch.object(cost_events, "destination", return_value=history),
              patch.object(costs, "run_tier", side_effect=run) as tier, patch.object(costs, "join_kill_order"),
              patch.object(default_run, "lock", side_effect=hold), redirect_stderr(StringIO()) as err):
            self.assertEqual(costs.main(["run", "--tier", "unit", "--only", "python"]), 1)
            tier.assert_called_once()
            with patch.dict(os.environ, ITL_UNDER_TEST="1"):
                self.assertEqual(costs.main(["run", "--tier", "unit", "--only", "python"]), 1)
        start, end = written
        self.assertEqual(start["inputs"], ["turn", "selection"])
        self.assertEqual(end["inputs"], [identity(start["source"], start["key"]), "turn", "selection"])
        self.assertEqual([end["data"][k] for k in ("targets", "executed", "skipped", "retries", "failed")],
                         [1, 3, 2, 1, 1])
        self.assertIn("ITL test result gap", err.getvalue())
        self.assertNotIn("private", json.dumps(written) + err.getvalue())

    def test_cost_history_reads_one_revision_without_estimating(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from build.checks import cost_events

        head = "a" * 64
        row = dict(source="test-costs", version=1, kind="CostEstimateRequested", id="request", inputs=[], data={})
        timing = dict(row, source="test-costs/timing", kind="TestTimingObserved", id="timing")
        pages = [{"events": [timing]}, {"events": []}, {"events": [dict(row, source="other"), row]}]

        def interrupted(**kwargs):
            yield pages[0]
            raise ValueError("incomplete stream")

        out, err = StringIO(), StringIO()
        with (patch.object(costs, "write_estimate", side_effect=AssertionError("estimate")),
              patch.object(cost_events.Events, "pages", return_value=iter(pages)) as read,
              redirect_stdout(out), redirect_stderr(err)):
            self.assertEqual(costs.main(["history", "--json", "--at", head, "--offline", "saved"]), 0)
            sources = ("test-costs", "test-costs/timing")
            read.assert_called_once_with(offline=Path("saved"), at=head, sources=sources)
            read.side_effect = interrupted
            self.assertEqual(costs.main(["history", "--at", head]), 1)
            read.assert_called_with(offline=None, at=head, sources=sources)
        self.assertEqual(json.loads(out.getvalue()), [timing, row])
        self.assertIn("incomplete stream", err.getvalue())

    def test_cost_history_selects_the_executable_for_local_and_offline_reads(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from build.checks import cost_events

        for value in (None, "", "itl", "./my-itl", "/fixture/itl"):
            for offline in (None, Path("copy")):
                args = ["history", "--json"]
                if offline:
                    args += ["--offline", str(offline)]
                if value is not None:
                    args += ["--itl", value]
                with (self.subTest(value=value, offline=offline), redirect_stdout(StringIO()),
                      patch.object(cost_events.Events, "pages", autospec=True, return_value=[]) as pages):
                    if value == "":
                        with self.assertRaises(SystemExit) as refused, redirect_stderr(StringIO()) as reason:
                            costs.main(args)
                        self.assertEqual(refused.exception.code, 2)
                        self.assertIn("--itl must not be empty", reason.getvalue())
                        pages.assert_not_called()
                        continue
                    self.assertEqual(costs.main(args), 0)
                    self.assertEqual(pages.call_args.args[0].executable, "itl" if value is None else value)
                    self.assertEqual(pages.call_args.kwargs["offline"], offline)

    def test_repeated_estimates_reuse_measurements_and_publish_only_after_replacement(self):
        import hashlib
        import os
        from unittest.mock import patch
        from build.checks import cost_events, cost_inventory
        from itl_events import identity

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        dest = root / "inventory.json"
        test = root / "test_sum.py"
        test.write_text("import unittest\nclass Sample(unittest.TestCase):\n    def test_sum(self): pass\n")
        base = root / observations.BASELINE
        base.parent.mkdir(parents=True)
        empty = {"rust": {}, "python": {}}
        base.write_bytes(gzip.compress(json.dumps(dict(read={}, evidence=empty, exceptions=empty)).encode()))
        (root / "python.jsonl").write_text(json.dumps(dict(
            name="Sample.test_sum", file=test.name, status="passed", wall_s=.4, error="private")) + "\n")

        class History:
            rows = {}
            written = []

            def lookup(self, ids):
                return {i: dict(self.rows[i], id=i, offset=1, recorded_ms=3) for i in ids if i in self.rows}

            def append_batches(self, rows):
                self.append(rows)

            def append(self, batch):
                for row in batch:
                    self.written.append(row["kind"])
                    ident = identity(row["source"], row["key"])
                    self.rows.setdefault(ident, row)
                    if self.rows[ident] != row:
                        raise ValueError("inconsistent observation")

        history = History()
        self.enterContext(patch.dict(os.environ, {"ITL_EVENT_CLI": "/unused"}, clear=True))
        self.enterContext(patch.object(cost_events, "destination", return_value=history))
        for _ in range(2):
            self.assertEqual(observations.collect_raw(root, root, "one", "a"*40, "private", cost_inventory), 1)
        timing, = history.rows
        self.assertEqual(history.rows[timing]["kind"], "TestTimingObserved")
        observations.observation(root, attempt="two", tree="a"*40, profile="unittest", language="python",
                                 file=test.name, name="Sample.test_sum", scope="run alone", seconds=0,
                                 outcome="skipped", producer="private")
        before = costs.estimate(root)
        self.assertEqual(len(history.rows), 1)
        for _ in range(2):
            self.assertEqual(costs.write_estimate(root, dest), before)
        self.assertEqual(history.written.count("TestTimingObserved"), 2)  # the two collections
        with patch.object(Path, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                costs.write_estimate(root, dest)
        self.assertNotIn("private", json.dumps(history.rows))
        rows = cost_events.observations(history.rows.values())
        self.assertEqual([r["kind"] for r in rows], ["TestTimingObserved", "CostEstimateRequested", "CostsEstimated",
                                                     "CostEstimateRequested", "CostsEstimated", "CostEstimateRequested"])
        for request, result in [(rows[1], rows[2]), (rows[3], rows[4])]:
            self.assertEqual(result["inputs"], [identity(request["source"], request["key"]), timing])
            self.assertEqual(result["data"]["inventorySha256"], hashlib.sha256(dest.read_bytes()).hexdigest())
            self.assertEqual(result["data"]["python"]["unit"], 1)

        refs = [f"{i:032x}" for i in range(30_000)]
        with patch.object(cost_events, "timings", return_value=refs):
            for _ in range(2):
                cost_events.completed(history, "large", (), before, dest.read_bytes())
        summary = history.rows[identity(cost_events.SOURCE, "large/inventory")]
        self.assertEqual(summary["data"]["timingCount"], len(refs))
        parts = [history.rows[key] for key in summary["inputs"][1:]]
        self.assertEqual([i for part in parts for i in part["inputs"]], refs)
        self.assertEqual(len(parts), 8)
        self.assertTrue(all(len(json.dumps(r)) < 1024 * 1024 for r in [*parts, summary]))

    def test_large_estimate_compares_complete_timings_before_reusing_ids(self):
        from unittest.mock import Mock
        from build.checks import cost_events
        from itl_events import Events, identity

        stored, sent = {}, []
        def call(command, *, raw):
            self.assertEqual(command, "append")
            batch = json.loads(raw)
            self.assertLessEqual(len(batch), 4095)
            sent.append(len(batch))
            for row in batch:
                ref = identity(row["source"], row["key"])
                if json.dumps(stored.setdefault(ref, row), sort_keys=True) != json.dumps(row, sort_keys=True):
                    raise ValueError("conflicting occurrence")
            return {"added": []}

        history = Events()
        history._call = call
        history.lookup = Mock(side_effect=lambda ids: {i: stored[i] for i in ids if i in stored})
        def samples(n):
            for i in range(n):
                test = dict(attempt=str(i), tree="tree", language="rust", profile="test", file="t", name="sample")
                yield dict(identity=test, value=1.0, scope="run alone", outcome="passed"), str(i)

        first = cost_events.timings(history, samples(4097), reuse=True)
        self.assertEqual(sent, [4095, 2])
        self.assertEqual([len(args[0]) for args, _ in history.lookup.call_args_list], [4096, 1])
        sent.clear()
        second = cost_events.timings(history, samples(4098), reuse=True)
        self.assertEqual(first, second[:-1])
        self.assertEqual(sent, [1])
        self.assertEqual(cost_events.timings(history, samples(2), reuse=True), first[:2])
        self.assertEqual(sent, [1])
        stored[first[0]]["data"]["seconds"] = 1
        with self.assertRaisesRegex(ValueError, "conflicting occurrence"):
            cost_events.timings(history, samples(1), reuse=True)
        history.lookup.side_effect = ValueError("read limit")
        with self.assertRaisesRegex(ValueError, "conflicting occurrence"):
            cost_events.timings(history, samples(1), reuse=True)

    def test_either_order_preserves_samples_outcomes_and_exact_exception_identities(self):
        outputs = []
        for order in (("a", "b"), ("b", "a")):
            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            (root / "lib/src").mkdir(parents=True)
            (root / "lib/src/main.rs").write_text("")
            (root / "lib/tests").mkdir()
            (root / "lib/tests/limits.rs").write_text(
                '#[test]\nfn existing() {}\n#[test]\n#[ignore = "cost:proof: expensive; proxy: none yet"]\n'
                'fn authorized() {}\n#[test]\n#[ignore = "cost:proof: expensive; proxy: none yet"]\nfn renamed() {}\n')
            frozen = {"read": {}, "exceptions": {"rust": [
                {"file": "lib/tests/limits.rs", "name": name, "ignored": "cost:proof: expensive; proxy: none yet"}
                for name in ("authorized", "old_name")], "python": []}, "evidence": {"rust": {}, "python": {}}}
            base = root / observations.BASELINE
            base.parent.mkdir(parents=True)
            base.write_bytes(gzip.compress(json.dumps(frozen).encode(), mtime=0))
            def deliver(worker):
                source = root / f"test_{worker}.py"
                source.write_text(f"import unittest\nclass Added(unittest.TestCase):\n    def test_{worker}(self): pass\n")
                args = dict(tree="a" * 40, profile="debug", language="rust", file="lib/tests/limits.rs",
                            name="existing", scope="run alone", producer=worker)
                if worker == "b":
                    observations.observation(root, attempt="b.1", seconds=.3, outcome="failed", **args)
                return observations.observation(root, attempt=worker + ".2", seconds=.1 if worker == "a" else .2,
                                                outcome="passed", **args)
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(deliver, order))
            deliver("a")
            doc = costs.estimate(root, previous={"rust": [{"file": "lib/tests/limits.rs", "name": "renamed",
                                  "ignored": "proxy: none yet"}]})
            rows = {r["name"]: r for r in doc["rust"]}
            self.assertEqual((rows["existing"]["cost"]["seconds"], rows["existing"]["cost"]["runs"]), (.2, 3))
            self.assertNotIn("unlisted", rows["authorized"])
            self.assertIn("unlisted", rows["renamed"])
            self.assertEqual(len(doc["python"]), 2)
            self.assertEqual(sorted(r["outcome"] for r, _ in observations.events(root)), ["failed", "passed", "passed"])
            outputs.append(costs.dumps(doc))
        self.assertEqual(*outputs)

    def test_atomic_redelivery_and_integrity_failure_keep_both_payloads(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        args = dict(attempt="same", tree="b"*40, profile="debug", language="rust", file="test.rs",
                    name="x", scope="at most", outcome="passed", producer="worker")
        with ThreadPoolExecutor(4) as pool:
            paths = list(pool.map(lambda _: observations.observation(root, seconds=2, **args), range(8)))
        self.assertEqual(len(set(paths)), 1)
        with self.assertRaisesRegex(ValueError, "different bytes"):
            observations.observation(root, seconds=3, **args)
        self.assertEqual(json.loads(paths[0].read_bytes())["value"], 2)
        alternative, = paths[0].parent.glob("*.conflict-*")
        self.assertEqual(json.loads(alternative.read_bytes())["value"], 3)


if __name__ == "__main__":
    unittest.main()
