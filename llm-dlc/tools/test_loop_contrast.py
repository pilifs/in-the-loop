"""Independent signed comparisons, including a new reply behind an old program identity."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import loop
from loop_review import contrast, demo, digest, encode, engine, exchange, files, implementation, native
from loop_review import paths, proposal, review_reference, rules, scope_exchange, scope_review
from test_loop_review import history, original_budget


class Comparison(unittest.TestCase):
    def test_one_typed_answer_can_change_the_next_call_without_changing_a_limit(self):
        before = ([[0], [1], [2]], [600, 0.0, 5.0])
        after = ([[0], [1], [2]], [600.0, -0.0, 5.0])
        diff = contrast.calls(before, after)
        self.assertEqual(diff["identical"], 1)
        self.assertEqual(diff["representation"]["first"]["positions"], [0, 0])
        self.assertEqual(diff["changed"]["first"]["positions"], [1, 1])
        self.assertEqual(encode(diff["changed"]["first"]["after"]), b"-0.0")
        follow = contrast.calls(([[600, None]], [600]), ([[600.0, None]], [600.0]))
        self.assertEqual(follow["beforeOnly"]["first"]["positions"], [0, None])
        self.assertEqual(follow["afterOnly"]["first"]["positions"], [None, 0])
        self.assertEqual(contrast.calls(before, (after[0], None))["unresolved"]["count"], 3)
        self.assertIsNone(contrast.calls(before, None))

    def test_the_repair_can_be_compared_with_its_earlier_attempt_without_running_it(self):
        raw = demo._read("correction")
        with patch.object(implementation, "answer", side_effect=AssertionError("executed a program")):
            parent = proposal.verify(raw, selected=1, expected=demo.REVIEW, trace=True)
            result = proposal._peer(parent, raw, demo.REVIEW, 3)
            self.assertTrue(result["ok"])
            self.assertFalse(result["before"]["accepted"])
            self.assertEqual(result["rounds"]["step"]["changed"]["first"]["input"], (14392.0, 91.0))
            self.assertEqual(result["jobs"]["requests"]["changed"]["count"], 0)
            self.assertIsNone(result["questions"])
            for n in (True, 1.0, 0, 4):
                with self.assertRaises(ValueError):
                    proposal._peer(parent, raw, demo.REVIEW, n)
            with self.assertRaises(ValueError):
                proposal._peer(parent, raw, digest(b"wrong"), 3)


class SignedPage(unittest.TestCase):
    def setUp(self):
        h = history()
        sha = digest(encode(h))
        data = dict(proof=dict(historySha256=sha))
        intent = files.receipt(files.review(h, sha, dict(engine.DEFAULT, multiplier=2, allow=["all"])))
        question = dict(case="a/b/owner/project/123", id="first", needs=["job/one"], verdict="established")
        graph = dict(nodes={"job/one": dict(kind="job", needs=[], wall=1, status="passed", gap=None)},
                     questions=[question], questionsTotal=2, branch=None)
        self.enterContext(patch("loop_review.path_graph.graph", return_value=(graph, {})))
        self.enterContext(patch("runner_time.budget", original_budget))
        self.enterContext(patch("runner_time.warning", lambda _, p, r: rules.warn(r)))
        study = paths.Scope(h, sha, data, digest(encode(data)), intent, None)
        report, _ = study.select(target=[], selected="rule")
        page = scope_exchange.render(h, data, report, digest(encode(report)), None)
        scope = report["scope"]["proposal"]
        program, _ = proposal.build(dict(choices=proposal.BASE, rules=proposal._source(rules).decode()))
        self.plan = dict(page=dict(schema=scope_exchange.SCHEMA, history=h, inputs=data, scope=scope, answers=None),
                         pageSha256=digest(page), scope=scope, candidates=[program])
        self.base = self.signed()
        self.reader = proposal.verify(self.base, selected=1, expected=digest(self.base), trace=True)
        self.replay = contrast.Replay(self.reader) if native.library() else None

    def signed(self, change=None):
        def respond(program, attempt, q):
            answer = dict(implementation.answer(q), code=attempt["code"])
            if change == "budget":
                for i, k in enumerate(q["calls"]):
                    if k[:3] == ("budget", "legacy", 100):
                        answer["calls"][i] = 301
            if change == "step" and q["steps"]:
                for i, k in enumerate(q["steps"]):
                    if k[0] == 400:
                        answer["steps"][i] = 302
            if change == "warning" and q["kind"] == "warning":
                answer["calls"][0] = not answer["calls"][0]
            return dict(status="returned", exit=0, answers=answer, elapsedNs=1)

        cases, _ = scope_review.prepare(self.plan)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "signed"
            with exchange.journal(path, scope_review.FRAME) as (_, publish):
                publish(self.plan)
                proposal.attempts(cases, publish, respond)
            return path.read_bytes()

    def compare(self, raw):
        return proposal._peer(self.reader, raw, digest(raw), 1, self.replay)

    def test_a_repeated_report_needs_the_new_signature_and_the_final_confirmation(self):
        other = self.signed()
        self.assertNotEqual(other, self.base)
        prefix = other.splitlines(keepends=True)
        for n in range(1, 8):
            result = self.compare(b"".join(prefix[:n]))
            self.assertFalse(result["ok"])
            self.assertIsNone(result["jobs"])
            self.assertIsNone(result["sameReport"])
            if n == 2:
                self.assertGreater(result["rounds"]["budget"]["unresolved"]["count"], 0)
            if n == 7:
                self.assertGreater(result["rounds"]["warning"]["identical"], 0)
        with patch.object(scope_review.Comparison, "encoded", autospec=True,
                          side_effect=scope_review.Comparison.encoded) as compute:
            result = self.compare(other)
            self.assertEqual(compute.call_count, int(not native.library()))
        self.assertTrue(result["ok"] and result["sameReport"])
        self.assertNotEqual(result["before"]["witness"], result["after"]["witness"])
        run = proposal.comparisons(self.base, digest(self.base), 1)
        reply = run(other, digest(other), 1)
        reply["before"]["attempt"]["rounds"].clear()
        self.assertEqual(encode(run(other, digest(other), 1, audit=True)), encode(result))
        with self.assertRaises(ValueError):
            self.compare(b"".join(prefix[:-1]) + self.base.splitlines(keepends=True)[-1])

    def test_every_answer_can_force_a_new_path_under_the_same_program(self):
        for kind in proposal.KINDS:
            with self.subTest(kind=kind):
                raw = self.signed(kind)
                current = proposal.verify(raw, selected=1, expected=digest(raw), trace=True)
                result = self.compare(raw)
                self.assertEqual(encode(result), encode(contrast.compare(self.reader, current)))
                self.assertTrue(result["sameProgram"] and result["conflict"])
                self.assertFalse(result["ok"])
                self.assertEqual(result["rounds"][kind]["changed"]["count"], 1)
                if kind != "warning":
                    root = result["questions"]["support"]["changed"]["first"]
                    self.assertEqual(root["afterRoute"], ["job/one"])
                    self.assertEqual(root["request"]["call"]["kind"], kind)
                    self.assertEqual(result["jobs"]["warnings"]["beforeOnly"]["count"], 1)
                self.assertTrue(self.compare(self.base)["ok"])

    def test_a_different_page_a_false_report_and_a_lossy_reply_do_not_pass_the_shortcut(self):
        events = [json.loads(line)["body"]["event"] for line in self.base.splitlines()]
        for bad in ("page", "scope", "program", "report", "integer", "extra"):
            frames = json.loads(encode(events))
            if bad == "page":
                frames[0]["page"]["history"]["jobs"][0]["estimate"] = 100.5
            elif bad == "scope":
                frames[0]["scope"]["preview"]["jobs"] = False
            elif bad == "program":
                frames[0]["candidates"][0]["sources"]["choices"] += "\n"
            elif bad == "report":
                frames[-1]["reportSha256"] = digest(b"false")
            elif bad == "integer":
                frames[2]["answers"]["calls"][0] = 2**53 + 1
            else:
                frames.append(frames[-1])
            with self.subTest(bad=bad), TemporaryDirectory() as tmp:
                path = Path(tmp) / "signed"
                with exchange.journal(path, scope_review.FRAME) as (_, publish):
                    for frame in frames:
                        publish(frame)
                with self.assertRaises(ValueError):
                    self.compare(path.read_bytes())

    def test_a_rejected_reference_does_not_change_the_next_comparison(self):
        other = self.signed("step")
        reference = review_reference.detach(other)
        request = dict(sha256=digest(other), attempt=1, reference=reference.decode())
        rows = [dict(request, sha256=digest(b"wrong")), dict(request, reference="/not/a/file"), request]
        with TemporaryDirectory() as tmp:
            path, peer = Path(tmp) / "before", Path(tmp) / "after"
            path.write_bytes(self.base)
            peer.write_bytes(reference)
            args = ["loop", "review", str(path), "--expect", digest(self.base), "--attempt", "1"]
            feed = BytesIO(b"".join(encode(dict(review=r)) + b"\n" for r in rows))
            output = BytesIO()
            with patch.object(sys, "argv", args + ["--forks"]), patch.object(sys, "stdin", buffer=feed), \
                    patch.object(sys, "addaudithook") as install, patch.object(sys, "stdout", buffer=output):
                self.assertEqual(loop.main(), 0)
                install.assert_called_once_with(loop.offline)
            ready, bad, missing, last = map(json.loads, output.getvalue().splitlines())
            self.assertEqual([r["kind"] for r in (ready, bad, missing, last)],
                             ["ready", "refused", "refused", "reviewComparison"])
            expected = encode(self.compare(other))
            self.assertEqual(encode(last["comparison"]), expected)
            output = StringIO()
            with patch.object(sys, "argv", args + ["--compare", str(peer), digest(other), "1", "--json"]), \
                    patch.object(sys, "addaudithook") as install, redirect_stdout(output):
                self.assertEqual(loop.main(), 1)
                install.assert_called_once_with(loop.offline)
            self.assertEqual(output.getvalue().encode(), expected + b"\n")
