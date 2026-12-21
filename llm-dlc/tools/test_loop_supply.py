"""A named prepared input can be visible before its producer finishes reporting."""
import itertools
import unittest
from unittest.mock import patch

from loop_review import encode, native, path_graph, supply_capture
import readiness


READY = "2026-12-03T12:00:00Z"


class PreparedInputs(unittest.TestCase):
    def setUp(self):
        self.facts = dict(first=dict(startedAt="2026-12-03T13:00:00+01:00"),
                          last=dict(startedAt="2026-12-03T12:00:00.000001Z"),
                          source=dict(purpose="resolve", status="passed", startedAt=READY,
                                      finishedAt="2026-12-03T12:00:00.000001Z"))
        self.nodes = {"job/" + k: dict(needs=[], gap=None, receiptSha256="a" * 64) for k in self.facts}
        link = dict(resolver="source", key="a" * 64, bundleSha256="b" * 64, outputSha256="c" * 64,
                    basis="output", receiptAt=READY, gap=None)
        self.rows = [dict(job=k, inputs=[dict(link)]) for k in ("first", "last")]
        self.data = dict(gates={r["job"]: dict(readiness=1) for r in self.rows}, supply=dict(consumers=self.rows))

    def test_clocks_across_missing_fields_and_ties(self):
        sources, uses = [], []
        for start, finish, ready, observed in itertools.product((None, -1, 0, 1), repeat=4):
            uses.append((len(sources), 0, ready, observed))
            sources.append((start, finish))
        findings = path_graph._handoffs(sources, uses)
        with patch.object(native, "library", return_value=None):
            self.assertEqual(findings, path_graph._handoffs(sources, uses))
        counts = path_graph._supply(self.nodes, self.data, self.facts)
        self.assertEqual(counts, dict(declared=2, consumers=2, resolvers=1, matched=2, early=1))

    def test_a_missing_clock_never_hides_an_impossible_use(self):
        self.facts["source"]["finishedAt"] = None
        self.facts["last"]["startedAt"] = "2026-12-03T11:59:59.999999Z"
        with self.assertRaisesRegex(ValueError, "clock contradicts use by last"):
            path_graph._supply(self.nodes, self.data, self.facts)
        self.assertEqual(self.nodes["job/first"]["needs"], [])
        self.facts["last"]["startedAt"] = READY
        self.assertEqual(path_graph._supply(self.nodes, self.data, self.facts)["matched"], 0)
        self.assertEqual(self.nodes["job/first"]["needs"], ["job/source"])
        self.assertEqual(self.nodes["job/first"]["gap"], "missing readiness clock")

    def test_no_untyped_counts_or_conflicting_commitments(self):
        for bad in (True, 1.0, -1, None):
            self.data["gates"]["last"]["readiness"] = bad
            with self.assertRaisesRegex(ValueError, "readiness count"):
                path_graph._supply(self.nodes, self.data, self.facts)
        self.data["gates"]["last"]["readiness"] = 1
        original = self.rows[0]["inputs"][0]
        for edit in (dict(key="d" * 64), dict(bundleSha256="e" * 64), dict(outputSha256="f" * 64),
                     dict(receiptAt=READY.replace("Z", "+00:00")), dict(basis="conclusion"), dict(gap=False),
                     dict(receiptAt=False), dict(receiptAt="2026-12-03T12:00:00.0000001Z"), dict(extra=0)):
            self.rows[1]["inputs"][0] = dict(original, **edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                path_graph._supply(self.nodes, self.data, self.facts)
        self.assertEqual(self.nodes["job/first"]["needs"], [])


class ResolutionCommand(unittest.TestCase):
    def test_incomplete_layouts_and_repeated_inputs_fail_before_projection(self):
        job = dict(id="consumer", needs=[dict(readiness="a" * 64)])
        supply = supply_capture.Supply()
        for laid in (False, {}, [None], [{}], [dict(key=False)], [dict(key="a" * 64)] * 2, [dict(key="b" * 64)]):
            with self.assertRaises(ValueError):
                supply.observe(job, dict(readiness=laid))
        with self.assertRaises(ValueError):
            supply.observe(dict(job, needs=job["needs"] * 2), {})
        self.assertEqual(supply.consumers, {})

    def test_only_the_requested_operation_and_receipt_in_one_literal_invocation(self):
        op = dict(schema=readiness.OPERATION, level="tests-run")
        key = readiness.key(op)
        path = f"verification/readiness/{key}.json"
        output = f"verification/readiness/receipts/{key}.json"
        prefix = "python3 jobs/readiness.py resolve"
        command = f"{prefix} {path} --receipt {output}"

        class Tree:
            sha = "a" * 40

            def read_many(self, paths):
                return {path: encode(op)} if path in paths else {}

        def collect(run, cwd=".", **change):
            supply = supply_capture.Supply()
            worker = dict(id="consumer", needs=[dict(readiness=key)])
            layout = dict(key=key, resolvedBy=dict(job="source"), receiptAt=READY, level=op["level"],
                          bundleDigest="b" * 64)
            supply.observe(worker, dict(readiness=[layout]))
            step = dict(phase="resolve", run=run, cwd=cwd)
            spec = dict(id="source", purpose="resolve", workload="resolution", steps=[step],
                        labels=dict(readiness=[key]), links=dict(paths=[path]))
            actual = dict(step, index=1, status="passed")
            actual.update(change)
            claim = dict(key=key, verdict="ready", level=op["level"], bundleDigest=layout["bundleDigest"])
            supply.observe(spec, dict(status="passed", fulfillment=dict(state="fulfilled"), steps=[actual],
                                      conclusion=dict(verdict="ready", readiness=[claim])))
            return supply.collect(Tree(), dict(revision=Tree.sha, jobs=[worker, spec]))["consumers"]

        expected = collect(command)
        self.assertEqual(expected[0]["inputs"][0]["basis"], "conclusion")
        self.assertEqual(collect(f"{prefix}  --receipt='{output}'\t{path}"), expected)
        for bad in (f"{prefix} {path}", f"{prefix} {output} --receipt {path}", command + " --store .",
                    command + " && true", command + "'", command.replace(" resolve", "\nresolve")):
            with self.subTest(command=bad), self.assertRaisesRegex(ValueError, "different operation"):
                collect(bad)
        with self.assertRaises(ValueError):
            collect(command, cwd="other")
        with self.assertRaises(ValueError):
            collect(command, status="skipped")
        with self.assertRaises(ValueError):
            collect(command, index=True)
