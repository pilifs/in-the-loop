"""Question identity, partial evidence and the boundary between two attempts."""
import unittest
from unittest import mock

from loop_review import digest, encode, engine, impact, implementation, native, question_scope


def fact(name, **edits):
    fields = dict(id=name, purpose="test", estimate=100, explicit=None, ceiling=900, timeout=400,
                  contextSha256=digest(encode(name)), status="passed", ratio=3.125, warning=True,
                  steps=[dict(index=2, timeout=400, explicit=None, wall=403)])
    return dict(fields, **edits)


def history(*jobs):
    return dict(jobs=list(jobs), sourceGaps=0, revision="a" * 40)


def answer(q):
    # Independent, deterministic stand-in. A wrong control answer is a
    # reported difference and never authorizes another call.
    calls = [True if key[0] == "warning" else 400 for key in q["calls"]]
    return dict(schema=implementation.ANSWERS, questionsSha256=digest(encode(q)), calls=calls,
                steps=[limit for limit, _ in q["steps"]], code=dict(rules="b" * 64, choices="c" * 64))


class ConditionalCalls(unittest.TestCase):
    def test_only_matching_occurrences_use_a_shared_warning_and_rejected_edits_leave_no_cursor(self):
        cohort = history(fact("a"), fact("b", estimate=100.0), fact("c", estimate=100.0),
                         fact("d", ceiling=None, ratio=3.5), dict(id="e", gap="missing receipt"))
        policy = question_scope.ExactRule(engine.DEFAULT, {"test": [100]})

        def run():
            questions = []
            compare = impact.fit(cohort, None, None, policy)

            def respond(q):
                questions.append(encode(q))
                reply = answer(q)
                for i, key in enumerate(q["calls"]):
                    if key[0] == "budget" and encode(key[2]) == b"100.0":
                        reply["calls"][i] = 400.0
                for i, pair in enumerate(q["steps"]):
                    if encode(pair) == b"[400.0,null]":
                        reply["steps"][i] = 399.0
                return reply

            def stale(q):
                result = respond(q)
                if q["steps"]:
                    result["questionsSha256"] = digest(b"another candidate")
                return result

            with self.assertRaisesRegex(ValueError, "another set"):
                compare(stale)
            self.assertEqual(len(questions), 2)
            report, replies = compare(respond)
            self.assertEqual(questions[:2], questions[2:4])
            self.assertIn(b"[400,null]", questions[3])
            self.assertIn(b"[400.0,null]", questions[3])
            self.assertEqual(questions[4].count(b'["warning","test",3.125]'), 1)
            self.assertIn(b'["warning","test",3.5]', questions[4])
            self.assertEqual([r["after"].get("warning") for r in report["rows"]], [True, None, None, True, None])
            self.assertEqual(report["impact"]["withheldWarnings"], 2)
            self.assertEqual(report["rows"][-1]["outcome"], "unknown")
            self.assertEqual(report["rows"][-1]["reason"], "missing receipt")
            return questions, encode((report, replies))

        result = run()
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(run(), result)

    def test_signed_zero_is_a_worker_change_even_when_the_limits_compare_equal(self):
        item = fact("a", explicit=0, timeout=-0.0, steps=[])
        calls = []

        def respond(q):
            calls.extend(q["calls"])
            reply = answer(q)
            for i, key in enumerate(q["calls"]):
                if key[0] == "budget" and key[3] == 0:
                    reply["calls"][i] = 0
            return reply

        report, _ = impact.compare(history(item), None, None, {}, respond)
        row, = report["rows"]
        self.assertTrue(row["open"])
        self.assertFalse(any(k[0] == "warning" and k[2] == item["ratio"] for k in calls))
        self.assertIsNone(row["after"]["warning"])

    def test_a_lossy_integer_cannot_admit_a_warning_and_step_order_is_bound(self):
        n = 2 ** 54
        job = fact("a", estimate=n // 4, ceiling=n * 2, timeout=n,
                   steps=[dict(index=3, explicit=None, wall=1, timeout=n)])
        compare = impact.prepare(history(job), None, None, {})
        for stop in (1, 2):
            questions = []

            def respond(q):
                questions.append(q)
                result = answer(q)
                if len(questions) == 1:
                    result["calls"] = [n + (stop == 1)] * len(q["calls"])
                if len(questions) == 2:
                    result["steps"] = [n + 1] * len(q["steps"])
                return result

            with self.assertRaisesRegex(ValueError, "represented exactly"):
                compare(respond)
            self.assertEqual(len(questions), stop)

        lost = fact("b", estimate=n + 1, ceiling=n * 8, timeout=(n + 1) * 4, steps=[])
        with self.assertRaisesRegex(ValueError, "represented exactly"):
            impact.baseline(history(lost))
        step, = job["steps"]
        for index in (True, 3, 2, 4.0):
            with self.assertRaisesRegex(ValueError, "step indices"):
                impact.baseline(history(dict(job, steps=[step, dict(step, index=index)])))


class CandidateScope(unittest.TestCase):
    def setUp(self):
        from loop_review import rules

        self.source = rules.time_v1.__loader__.get_data(rules.time_v1.__file__).decode()

    def test_checked_journal_is_one_revision_and_still_allows_rule_edits(self):
        from loop_review import ROOT, combination, proposal

        source = (ROOT / "jobs/timeout_policy.py").read_text()
        self.assertFalse(impact.check_scope(self.source))
        self.assertTrue(impact.check_scope(source))
        self.assertTrue(impact.check_scope(source.replace("DEFAULT_WARNING = 2", "DEFAULT_WARNING = 7")
                                          .replace("def journal(self):", 'def journal(self):\n        """Export."""')))
        for old, new in (("row.copy()", "row"), ("2 ** 53", "2 ** 54"), ("> 512", ">= 512"),
                         ("type(size) is not int", "not isinstance(size, int)"),
                         ("elapsed > self.ceiling", "elapsed >= self.ceiling")):
            mutated = source.replace(old, new)
            self.assertNotEqual(mutated, source)
            with self.assertRaises(ValueError):
                impact.check_scope(mutated)
        with self.assertRaisesRegex(ValueError, "unknown combined"):
            combination.prepare(dict(budget={}, warning={}), policy=mutated)
        # Isolate the registration format from edits to the checkout's
        # own budget and warning functions.
        with mock.patch.object(proposal, "CHECKED_RULES", digest(source.encode())):
            for text in (self.source, source):
                candidate, _ = proposal.build(dict(choices=proposal.BASE, rules=text))
                registered = combination.registration({}, [(candidate, None)])
                self.assertEqual(registered.get("rules", self.source), text)

    def test_old_program_needs_matching_typed_answers_to_retain_the_checked_journal(self):
        from loop_review import ROOT, proposal, review_patch, runner_case

        current = (ROOT / "jobs/timeout_policy.py").read_bytes()
        old = dict(choices=proposal.BASE.encode(), rules=self.source.encode())
        code = {k: digest(v) for k, v in old.items()}
        reply = dict(calls=[1], steps=[], questionsSha256=digest(b"request"), code=code)

        def check(value, rounds):
            def answer(program, item, questions):
                return dict(status="returned", answers=dict(reply, calls=[value], code=item["code"]))

            with mock.patch.object(proposal, "CHECKED_RULES", digest(current)), \
                    mock.patch.object(runner_case, "replay", side_effect=lambda case, ask: ask({})), \
                    mock.patch.object(review_patch.exchange, "response", side_effect=answer):
                return review_patch._retain_journal(current, old, {}, rounds)

        sources, details = check(1, [reply])
        self.assertEqual(sources, dict(old, rules=current))
        self.assertIn(digest(current), details)
        self.assertEqual(old["rules"].decode(), self.source)
        for value, rounds in ((True, [reply]), (1., [reply]), (1, []), (1, [reply, reply])):
            with self.assertRaises(ValueError):
                check(value, rounds)
        for changed in (dict(reply, code=dict(code, choices=digest(b"other"))),
                        dict(reply, code=dict(code, rules=digest(b"other"))),
                        dict(reply, questionsSha256=digest(b"other"))):
            with self.assertRaises(ValueError):
                check(1, [changed])

    def test_docstrings_and_private_helpers_change_only_the_identity_of_a_candidate(self):
        from loop_review import proposal

        original, base = proposal.build(dict(rules=self.source, choices=proposal.BASE))
        self.assertEqual(original["programSha256"], digest(base))
        annotated = self.source.replace("Runner time decisions.", "Decision helpers.").replace(
            "A monotone clock", "A recorded clock").replace("def journal(self):", 'def journal(self):\n        """Export."""')
        helper = "\n\ndef _warn(ratio, limit=2):\n    return ratio is not None and ratio > limit\n"
        factored = annotated.replace("ratio is not None and ratio > threshold", "_warn(ratio, threshold)") + helper
        variants = [self.source, annotated, annotated + helper, factored, self.source.replace("DEFAULT_FLOOR = 300", "DEFAULT_FLOOR = 0")]
        pins = set()
        for source in variants:
            candidate, program = proposal.build(dict(rules=source, choices=proposal.BASE))
            self.assertEqual(candidate["programSha256"], digest(program))
            self.assertEqual(candidate["sources"]["rules"], source)
            self.assertIn(source.encode(), program)
            pins.add(digest(program))
        self.assertEqual(len(pins), len(variants))

    def test_a_rule_still_needs_the_same_entry_points_and_observation_logic(self):
        edits = {
            "removed rule": self.source[:self.source.index("def warn(")] + self.source[self.source.index("class StepProgress:"):],
            "duplicate rule": self.source + "\ndef warn(*args): return True\n",
            "existing helper": self.source + "\ndef _seconds(value): return True\n",
            "duplicate helper": self.source + "\ndef _new(x): return x\ndef _new(y): return y\n",
            "existing name": self.source + "\ndef min(*a): return 0\n",
            "helper default": self.source + "\ndef _helper(x=f()): return x\n",
            "helper annotation": self.source + "\ndef _helper(x: f()): return x\n",
            "helper decorator": self.source + "\n@wrapper\ndef _helper(x): return x\n",
            "rule decorator": self.source.replace("def warn(", "@wrapper\ndef warn("),
            "rule default": self.source.replace("threshold=DEFAULT_WARNING", "threshold=f()"),
            "rule signature": self.source.replace("step_limit(limit, spec)", "step_limit(limit, spec, new=0)"),
            "boolean default": self.source.replace("DEFAULT_WARNING = 2", "DEFAULT_WARNING = True"),
            "duplicate default": self.source.replace("DEFAULT_WARNING = 2", "DEFAULT_WARNING = 2\nDEFAULT_WARNING = 3"),
            "parser": self.source.replace("return float(value)", "return 1"),
            "poll": self.source.replace("elapsed > self.ceiling", "elapsed >= self.ceiling"),
            "observation": self.source.replace("0.01 *", "0.02 *"),
            "schema": self.source.replace("step-timeout/v1", "step-timeout/v2"),
            "journal": self.source.replace('"samples": self.samples', '"samples": []'),
            "replay": self.source.replace("step.poll(last)", "None"),
            "import": self.source + "\nimport os\n",
        }
        for label, edit in edits.items():
            with self.subTest(label=label):
                self.assertNotEqual(self.source, edit)
                with self.assertRaises(ValueError):
                    impact.check_scope(edit)
