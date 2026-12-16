"""Policy comparisons keep the original cohort, intent, gaps and unsupported results."""
import itertools
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import loop
from loop_review import budget_forks, digest, encode, engine, files, native


def cohort():
    first = dict(id="a", purpose="test", estimate=100, explicit=None, ceiling=500, timeout=400, ratio=1.5,
                 status="passed", warning=False, wall=360, contextSha256=digest(b"a"),
                 steps=[dict(index=i + 1, explicit=v, timeout=400 if v is None else v, wall=wall)
                        for i, (v, wall) in enumerate([(None, 301), (None, 400), (0, 5), (300, None)])])
    rows = [first, dict(first, id="b", warning=None), dict(first, id="c", ceiling=None),
            dict(first, id="d", warning=True), dict(first, id="e", purpose="build", status="failed"),
            dict(id="f", gap="no receipt")]
    inbox = {r["id"]: dict(otherAttention=int(r["id"] == "c"), conflicts=0) for r in rows}
    return dict(schema=files.HISTORY, jobs=rows, inbox=inbox, sourceGaps=1, revision="a" * 40)


class Budgets(unittest.TestCase):
    def test_all_policy_combinations_match_the_original_reader(self):
        history = cohort()
        sha = digest(encode(history))
        policies = [dict(engine.DEFAULT, multiplier=m, warning=w, keepJobs=jobs, keep=keep, allow=allow)
                    for m, w, jobs, keep, allow in itertools.product(
                        (1, 4, 7), (1.49, 1.5, 2), ([], ["a"], ["b", "c"]), ([], ["build"]), ([], ["all"], ["test"]))]
        index = budget_forks.Sweep(history, sha)
        if native.library():
            self.assertIsNotNone(index.index)
        expected = [budget_forks.counts(files.review(history, sha, p)) for p in policies]
        self.assertEqual(encode(index.compare(policies)), encode(expected))
        report = index.report(policies, None)
        self.assertEqual(report["coverage"], dict(total=6, plans=3, warnings=3, journals=0, sourceGaps=1,
                                                  violations=1, linked=6))
        self.assertEqual(report["choices"][0]["crossingPasses"], 2)
        self.assertEqual(report["choices"][0]["linkedChanges"], 0)
        self.assertEqual(report["choices"][0]["linkedOpen"], 6)
        self.assertEqual(digest(encode(history)), sha)

    def test_signed_zero_uses_original_request_identity(self):
        history = cohort()
        history["jobs"][0].update(explicit=0, timeout=-0.0, steps=[])
        sha = digest(encode(history))
        index = budget_forks.Sweep(history, sha)
        self.assertIsNone(index.index)
        self.assertEqual(index.compare([engine.DEFAULT]), [budget_forks.counts(files.review(history, sha, engine.DEFAULT))])

    def test_sweep_replaces_only_named_fields_and_selected_receipts_replay(self):
        history = cohort()
        sha = digest(encode(history))
        policy = dict(engine.DEFAULT, multiplier=1, allow=["all"], keepJobs=["a"], keep=["build"])
        parent = files.review(history, sha, policy)
        incoming = encode(parent)
        changes = [dict(), dict(keepJobs=[]), dict(allow=[], keep=[], keepJobs=[])]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policies"
            path.write_bytes(encode(changes))
            choose = lambda n, pin: budget_forks.choose(history, sha, parent, path, n, pin)
            sweep = choose(None, None)
            self.assertEqual(sweep["parentReportSha256"], digest(incoming))
            self.assertEqual([p["open"] for p in sweep["choices"]], [1, 2, 3])
            self.assertEqual([p["unexpected"] for p in sweep["choices"]], [0, 0, 3])
            selected = choose(2, sweep["sweepSha256"])
            direct = files.review(history, sha, dict(policy, keepJobs=[]), parent)
            self.assertEqual(encode(selected), encode(direct))
            self.assertEqual(encode(files.reproduce(files.receipt(selected), history, sha)), encode(direct))
            args = loop.parser().parse_args(["diff", "unused", "--reset", "keep-job"])
            self.assertEqual(encode(loop.proposal(args, history, sha, parent)), encode(direct))
            with self.assertRaisesRegex(ValueError, "select"):
                choose(0, None)
            path.write_bytes(encode(changes[::-1]))
            with self.assertRaisesRegex(ValueError, "digest"):
                choose(2, sweep["sweepSha256"])
            for invalid in (b'[{"allow":[],"allow":["all"]}]', b'[{"warning":true}]',
                            b'[{"keepJobs":["unknown"]}]', b'[{"keepJob":[]}]', b'[]', b'[1]'):
                path.write_bytes(invalid)
                with self.assertRaises(ValueError):
                    choose(None, None)
        self.assertEqual(encode(parent), incoming)

    def test_ordinary_replay_can_veto_a_faulty_interior_count(self):
        history = cohort()
        index = budget_forks.Sweep(history, digest(encode(history)))
        rows = index.compare([engine.DEFAULT] * 66)
        rows[63]["first"] = "spurious"
        with patch.object(index, "index", object()), patch.object(index, "compare", return_value=rows):
            with self.assertRaisesRegex(ValueError, "64 differs"):
                index.report([{}] * 66, None)
