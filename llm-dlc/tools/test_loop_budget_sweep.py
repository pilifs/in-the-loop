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
    def test_cli_rechecks_a_time_assessment_without_treating_an_open_request_as_preserved(self):
        import io
        import sys

        def run(*args):
            with patch.object(sys, "argv", ["loop.py", *map(str, args)]), patch.object(sys, "addaudithook"), \
                    patch.object(sys, "stdout", io.StringIO()), patch.object(sys, "stderr", io.StringIO()):
                return loop.main()

        h = cohort()
        h["jobs"] = h["jobs"][:1]
        h["sourceGaps"] = 0
        with TemporaryDirectory() as directory:
            history, receipt, assessment = (Path(directory) / key for key in ("history", "receipt", "assessment"))
            files.save(history, h)
            self.assertEqual(run("diff", history, "--multiplier", 1, "--allow", "all", "--save", receipt,
                                 "--assessment", assessment, "--require", "in-scope", "--require", "covered"), 0)
            pin = digest(assessment.read_bytes())
            args = ["verify", history, receipt, "--expect-assessment", pin]
            self.assertEqual(run(*args, "--check"), 0)
            self.assertEqual(run(*args, "--require", "preserved"), 1)
            self.assertEqual(run(*args, "--require", "settled"), 1)
            with self.assertRaisesRegex(ValueError, "interpretation"):
                run(*args[:-1], "f" * 64)
            with self.assertRaisesRegex(ValueError, "select"):
                run("diff", history, "--sweep", "unopened", "--require", "consistent")

    def test_time_assessment_binds_the_interpretation_and_separates_open_requests(self):
        from loop_review import assessment, bundle

        h = cohort()
        h["jobs"] = h["jobs"][:1]
        h["inbox"] = {}
        h["jobs"][0]["stall"] = 30
        h["sourceGaps"] = 0

        def saved(policy):
            return files.receipt(files.review(h, digest(encode(h)), policy))

        base = saved(engine.DEFAULT)
        initial = assessment.replay(h, base)
        pin = digest(encode(initial))
        self.assertTrue(all(initial["checks"].values()))
        self.assertFalse(initial["executionAuthorized"])
        self.assertEqual(assessment.check(h, base, expected=pin, require=["preserved"]), (initial, ()))
        self.assertEqual(initial["receipt"], base)
        package, _ = bundle.seal(h, files.reproduce(base, h, base["historySha256"]), {})
        signed = package["body"]["review"]
        assessed = assessment.replay(package, signed)
        self.assertEqual(assessed["signedImportSha256"], digest(encode(package["body"])))
        self.assertTrue(assessed["checks"]["preserved"])
        with self.assertRaisesRegex(ValueError, "unsupported history"):
            assessment.replay(package["history"], signed)
        package["history"]["sourceGaps"] = 1
        with self.assertRaisesRegex(ValueError, "signed digest"):
            assessment.replay(package, signed)
        source = files.source_digest
        with patch.object(files, "source_digest", side_effect=lambda m:
                          "0" * 64 if m is files.rules else source(m)):
            self.assertEqual(saved(engine.DEFAULT), base)
            with self.assertRaisesRegex(ValueError, "interpretation"):
                assessment.check(h, base, expected=pin)
        with self.assertRaises(ValueError):
            assessment.replay(h, dict(base, summary=dict(base["summary"], total=2)))
        with self.assertRaises(ValueError):
            assessment.check(h, base, require=["authorized"])
        edited = saved(dict(engine.DEFAULT, multiplier=1, allow=["all"]))
        with self.assertRaises(ValueError):
            assessment.check(h, edited, expected=pin)
        current, unmet = assessment.check(h, edited, require=iter(assessment.QUESTIONS))
        self.assertEqual(unmet, ("settled", "preserved"))
        self.assertEqual(current["receipt"]["summary"]["open"], 1)
        self.assertFalse(assessment.replay(h, saved(dict(engine.DEFAULT, multiplier=1)))["checks"]["in-scope"])
        warning = assessment.replay(h, saved(dict(engine.DEFAULT, warning=1, allow=["test"])))
        self.assertTrue(warning["checks"]["settled"])
        self.assertFalse(warning["checks"]["preserved"])
        h["jobs"][0]["warning"] = None
        partial = assessment.replay(h, saved(engine.DEFAULT))
        self.assertTrue(partial["checks"]["consistent"])
        self.assertFalse(partial["checks"]["covered"])
        self.assertFalse(partial["checks"]["preserved"])
        h["jobs"][0]["warning"] = True
        self.assertFalse(assessment.replay(h, saved(engine.DEFAULT))["checks"]["consistent"])
        h["jobs"][0].update(timeout=-0., ceiling=0., warning=None, steps=[])
        zero = saved(dict(engine.DEFAULT, multiplier=1))
        self.assertEqual((zero["summary"]["preserved"], zero["summary"]["open"]), (1, 1))
        rejected = assessment.replay(h, zero)
        self.assertEqual(rejected["requestMismatches"], ["a"])
        self.assertFalse(rejected["checks"]["consistent"])
        self.assertFalse(rejected["checks"]["in-scope"])
        h["jobs"][0]["ceiling"] = -0.
        self.assertTrue(assessment.replay(h, saved(engine.DEFAULT))["checks"]["consistent"])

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

    def test_normalized_job_fields_cannot_be_reinterpreted_by_the_legacy_rule(self):
        from loop_review import gates, observation, projection

        for field, bad in (("sourceGaps", False), ("sourceGaps", -1), ("explicit", True),
                           ("explicit", "1s"), ("wall", False), ("wall", -1), ("estimate", False),
                           ("ceiling", True), ("timeout", True), ("ratio", True), ("warning", 0),
                           ("stall", True), ("status", "running"), ("invalid", 0),
                           ("step.wall", False), ("step.timeout", True)):
            h = cohort()
            h["jobs"] = h["jobs"][:1]
            job = h["jobs"][0]
            job.update(stall=30, explicit=1, timeout=1, steps=[dict(index=2, explicit=None, timeout=1, wall=1)])
            if field == "sourceGaps":
                h[field] = bad
            elif field.startswith("step."):
                job["steps"][0][field[5:]] = bad
            else:
                job[field] = bad
            sha = digest(encode(h))
            saved = files.receipt(files.complete(h, engine.review(h, sha, engine.DEFAULT)))
            reads = [lambda: files.load(files.Embedded(files.frame(h))),
                     lambda: files.reproduce(saved, h, sha), lambda: gates._time(saved, h)]
            if field != "sourceGaps":
                reads += [lambda: projection.project(job, 1, digest(b"opaque")), lambda: observation.check_budget(job)]
            for read in reads:
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    read()

        h = cohort()
        job = h["jobs"][0]
        job.update(explicit=0, timeout=0.0, warning=None, ratio=None, wall=None,
                   steps=[dict(index=2, explicit=0.0, timeout=0., wall=None)])
        sha = digest(encode(h))
        saved = files.receipt(files.complete(h, engine.review(h, sha, engine.DEFAULT)))
        checked = files.reproduce(saved, *files.load(files.Embedded(files.frame(h))))
        self.assertEqual(encode(files.receipt(checked)), encode(saved))

    def test_threshold_windows_share_the_starting_index_and_preserve_per_row_numeric_types(self):
        from loop_review import window

        def job(key, ceiling):
            return dict(id=key, purpose="test", estimate=301, explicit=None, ceiling=ceiling,
                        timeout=ceiling, ratio=1., status="passed", warning=False, wall=601,
                        stall=0., contextSha256=digest(key.encode()),
                        steps=[dict(index=7, explicit=None, timeout=ceiling, wall=601)])

        for a, b in ((601., 601), (601, 601.)):
            jobs = [job("a", a), job("b", b), dict(job("c", 601), purpose="build", status="failed"),
                    dict(job("d", 601), stall=None), dict(id="e", gap="missing receipt")]
            h = dict(schema=files.HISTORY, jobs=jobs, sourceGaps=1, revision="a" * 40)
            pair = h, digest(encode(h))
            for stalls in (False, True):
                with patch.object(native, "library", return_value=None):
                    expected = window.compare(pair, None, None, allowed=["test"], example=False, stalls=stalls)
                if native.library():
                    with patch.object(window, "cohort", side_effect=AssertionError):
                        actual = window.compare(pair, None, None, allowed=["test"], example=False, stalls=stalls)
                    self.assertEqual(encode(actual), encode(expected))
                group = expected[0]["first"]
                self.assertEqual(group["lower"], 1997)
                self.assertEqual(group["unknown"], 1)
                self.assertEqual(group["targets"], 0)
                self.assertEqual([type(j["steps"][0]["atNext"]) for j in group["jobs"][:2]], [type(a), type(b)])
                if stalls:
                    self.assertEqual(group["missingWindows"], 1)

    def test_room_windows_audit_actual_polls_missing_measurements_and_each_recovery(self):
        from loop_review import window

        h = Progress.recorded()
        h["jobs"][0]["steps"][0]["preview"]["polls"] = [295., 315., 320., 345.]
        h["jobs"][1]["steps"] = [dict(index=2, timeout=400, explicit=None, wall=None)]
        h["jobs"][2]["wall"] = 20
        h["jobs"][2]["steps"] = [dict(index=3, timeout=400, explicit=None, wall=20, stoppedFor=None,
                                      overranTimeout=False, journal=dict(schema="step-timeout/v1", lastPoll=-0.,
                                                                        samples=[], truncated=False))]
        files.validate_history(h)
        pair = h, digest(encode(h))
        reader, start, group = window._study(pair, ["all"], True)
        self.assertEqual(encode(group), encode(window.cohort(start, stalls=True)))
        self.assertEqual(group["missingClocks"], 1)
        self.assertEqual(group["violations"], 1)
        self.assertEqual([step["index"] for step in group["jobs"][0]["steps"]], [7, 12])
        for tick in (1000, 3150, 3151, 3999, 4000):
            window.validate(group, engine.review(*pair, window.policy(tick, ["all"])), tick)
        if reader.index is not None:
            result = reader.index.query({"Window": [[1000, 4000, 1000], 0, []]})
            result["hits"][0][1][0][1] += 1
            with self.assertRaisesRegex(ValueError, "boundary"):
                window._render(start, True, result)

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

    def test_detailed_reviews_preserve_v1_operand_types_gaps_and_receipts(self):
        from loop_review import timing

        history = cohort()
        jobs = history["jobs"]
        jobs[0].update(id='a"\u2603\n', estimate=75, timeout=300.0,
                       steps=[dict(index=i+1, timeout=300, explicit=x, wall=299.5)
                              for i, x in enumerate((None, 300., 400))])
        jobs[1].update(steps=[dict(index=1, timeout=None)])
        jobs.append(dict(jobs[0], id="g", timeout=299))
        sha = digest(encode(history))
        reader = timing.Review(history, sha)
        if native.library():
            self.assertIsNotNone(reader.index)
        for m, floor, warning, keep in itertools.product((2, 4, 4.), (300, 300.), (1., 2), ([], ["test"])):
            policy = dict(engine.DEFAULT, multiplier=m, floor=floor, warning=warning, keep=keep)
            original = engine.review(history, sha, policy)
            current = reader.review(policy)
            self.assertEqual(encode(current), encode(original))
            self.assertEqual(files.receipt(current), files.receipt(original))
        self.assertEqual(current["summary"]["violations"], 2)
        self.assertEqual(digest(encode(history)), sha)

    def test_clock_mismatch_on_a_link_withholds_both_arms_without_losing_the_inbox(self):
        from loop_review import rules

        history = cohort()
        job = history["jobs"][0]
        job.update(stall=10, steps=[
            dict(timeout=400, wall=410, explicit=None, index=i + 1, overranTimeout=i == 128, stoppedFor=None,
                 journal=dict(schema=rules.JOURNAL, lastPoll=1., samples=[], truncated=False))
            for i in range(130)])
        sha = digest(encode(history))
        with patch.object(native, "library", return_value=None):
            oracle = files.review(history, sha, engine.DEFAULT)
        sweep = budget_forks.Sweep(history, sha)
        self.assertEqual(encode(sweep.base), encode(oracle))
        self.assertEqual(sweep.base["summary"]["journals"], 129)
        self.assertEqual(sweep.compare([engine.DEFAULT]), [budget_forks.counts(oracle)])
        self.assertEqual(sweep.base["rows"][0]["violations"], ["step 129 stop decision differs from receipt"])

    def test_native_full_review_and_source_audit_skip_scalar_decisions_on_complete_inputs(self):
        from loop_review import impact, timing

        history = cohort()
        history["jobs"] = history["jobs"][:1]
        sha = digest(encode(history))
        expected = engine.review(history, sha, engine.DEFAULT)
        if native.library():
            with patch.object(engine, "baseline", side_effect=AssertionError), \
                    patch.object(engine, "compare", side_effect=AssertionError):
                reader = timing.Review(history, sha)
                self.assertEqual(encode(reader.review(engine.DEFAULT)), encode(expected))
                self.assertTrue(reader.review(dict(engine.DEFAULT, multiplier=1))["rows"][0]["open"])
                self.assertEqual(len(impact.baseline(history).rows), 1)
        for gap in ("", False, 0):
            history["jobs"][0]["gap"] = gap
            self.assertEqual(encode(timing.review(history, None, engine.DEFAULT)),
                             encode(engine.review(history, None, engine.DEFAULT)))
        job = history["jobs"][0]
        del job["gap"], job["status"]
        with self.assertRaises((ValueError, KeyError)):
            timing.review(history, None, dict(engine.DEFAULT, multiplier=1))
        job["status"] = "passed"
        for value in (-0., 2**53 + 1, "30s"):
            job = history["jobs"][0]
            job["explicit"] = value
            self.assertIsNone(timing.Review(history, None).index)
            self.assertEqual(encode(timing.review(history, None, engine.DEFAULT)),
                             encode(engine.review(history, None, engine.DEFAULT)))


class Progress(unittest.TestCase):
    def test_whole_clocks_reuse_only_existing_polls_in_a_mixed_sweep(self):
        from loop_review import stalls, projection

        h = self.recorded()
        job = h["jobs"][0]
        first, second = job["steps"]
        first["preview"] = dict(first["preview"], polls=[295., 315., 320., 345.])
        second["preview"] = dict(second["preview"], polls=None)
        files.validate_history(h)
        pin = digest(encode(h))
        numbered = projection.project(job, 1, digest(b"opaque"))
        self.assertEqual(numbered["steps"], job["steps"])
        self.assertIsNot(numbered["steps"][0]["preview"]["polls"], first["preview"]["polls"])
        edits = [dict(engine.DEFAULT, floor=1, multiplier=m) for m in (2.9, 2.95, 3.15, 3.2, 4.1, 4)]
        reader = budget_forks.Sweep(h, pin, progress=True)
        batch = reader.report(edits, None)
        reports = [stalls.compare(reader.review(policy)) for policy in edits]
        with patch.object(native, "library", return_value=None):
            for policy, report, choice in zip(edits, reports, batch["choices"], strict=True):
                obs = stalls.compare(files.review(h, pin, policy))
                self.assertEqual(encode(obs), encode(report))
                self.assertEqual(report["summary"], choice["progress"])
        missing, stop, skip, late, unchanged = [r["rows"][0]["steps"] for r in reports[:-1]]
        self.assertEqual((missing[0]["missingPoll"], missing[0]["missingAt"]), (1, 295.))
        self.assertEqual(missing[1]["state"], "blocked")
        self.assertEqual((stop[0]["state"], stop[0]["stopPoll"], stop[0]["samples"]), ("stop", 4, 2))
        self.assertEqual((skip[0]["missingPoll"], skip[0]["missingAt"]), (3, 320.))
        self.assertEqual((late[0]["state"], late[0]["samples"]), ("same", 1))
        self.assertEqual((unchanged[0]["state"], unchanged[0]["samples"]), ("same", 0))
        self.assertEqual(unchanged[1]["state"], "open")
        self.assertEqual(digest(encode(h)), pin)

    def test_extra_poll_before_a_sample_cannot_disappear_from_either_reader(self):
        from loop_review import projection

        h = self.recorded()
        job = h["jobs"][0]
        first = job["steps"][0]
        for polls in ([315., 345., 345.1], [315., 344.], [310., 315., 345.], [315., 314., 345.],
                      [315, 345.], [True, 315., 345.], [0.] * 16385, "315", [], False):
            first["preview"] = dict(first["preview"], polls=polls)
            for read in (lambda: files.validate_history(h), lambda: projection.project(job, 1, digest(b"opaque"))):
                with self.assertRaises(ValueError):
                    read()
                with patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                    read()

    def test_rehashed_receipts_and_embedded_pages_cannot_hide_malformed_evidence(self):
        from loop_review import gates, scope_exchange

        for damage in ("decision", "preview", "clock"):
            h = self.recorded()
            h["jobs"] = h["jobs"][:1]
            step = h["jobs"][0]["steps"][0]
            if damage == "decision":
                step["overranTimeout"] = 0
            elif damage == "preview":
                step["preview"] = dict(step["preview"], overranTimeout=1)
            else:
                step["preview"] = dict(step["preview"], polls=[310., 315., 345.])
            sha = digest(encode(h))
            # V1 itself compares by value, and a time-only review need
            # never consult the preview. Give the importer matching pins.
            saved = files.receipt(engine.review(h, sha, engine.DEFAULT))
            self.assertFalse(saved["summary"]["violations"])
            inputs = dict(proof=dict(historySha256=sha))
            page = dict(schema=scope_exchange.SCHEMA, history=h, inputs=inputs, answers=None,
                        scope=dict(evidenceSha256=digest(encode(inputs))))
            for read in (lambda: files.validate_history(h), lambda: files.reproduce(saved, h, sha, split=True),
                         lambda: gates._time(saved, h), lambda: scope_exchange.checked_page(page)):
                with self.subTest(damage=damage), self.assertRaises(ValueError):
                    read()
                with patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                    read()

    def test_step_positions_stay_distinct_even_without_clock_evidence(self):
        from loop_review import projection

        h = self.recorded()
        job = h["jobs"][2]
        for positions in ([True], [1.0], [0], [-1], [2, 2], [6, 5]):
            job["steps"] = [dict(job["steps"][0], index=i) for i in positions]
            for read in (lambda: files.validate_history(h), lambda: projection.project(job, 1, digest(b"opaque"))):
                with self.subTest(positions=positions), self.assertRaisesRegex(ValueError, "step order"):
                    read()

    def test_audit_checks_typed_receipt_details_and_accounts_for_each_skipped_position(self):
        from loop_review import audit_runner, demo, proposal

        review = proposal.verify(demo._read("correction"), expected=demo.REVIEW, selected=3)
        collection, _ = files.unpack(demo._read("complete"), demo.PINS["complete"])

        def audit():
            return audit_runner.audit(collection, review.summary, review.report)

        original = audit()
        self.assertEqual(digest(encode(original)), "511abb332ed8671b9cb882dea60828b2fbcf1ca5bc6921ddd878b74071c15587")
        i = next(i for i, row in enumerate(original["rows"]) if row["state"] == "matched")
        fact = collection["history"]["jobs"][i]
        detail = collection["evidence"].pop(fact["id"])
        self.assertEqual(audit()["rows"][i]["state"], "unknown")

        def read(**edits):
            collection["evidence"][fact["id"]] = dict(detail, **edits)
            return audit()["rows"][i]["state"]

        for key in ("completed", "spec", "roles", "positions", "skippedClean", "ratioPresent"):
            self.assertNotEqual(read(**{key: False}), "matched")
            for value in (1, "false", None):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "receipt detail"):
                    read(**{key: value})
        for change in (dict(skipped=False), dict(skipped=0.0), dict(skipped=-1),
                       dict(warnings=""), dict(warnings=[True]), dict(warnings=["short"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                read(**change)
        fact["steps"][0]["index"] = 2
        with self.assertRaisesRegex(ValueError, "skip count"):
            read()
        self.assertEqual(read(skipped=1), "unknown")
        self.assertEqual(read(positions=False), "unknown")

    def test_audit_cannot_bypass_an_unmeasured_request_or_extra_live_fields(self):
        from loop_review import audit_runner

        h = self.recorded()
        step = h["jobs"][0]["steps"][0]
        collection = dict(schema=audit_runner.SCHEMA, history=h)
        for clock, extra in (([310., 315., 345.], {}), ([315., 345.], {"other": False})):
            step["preview"] = dict(step["preview"], polls=clock)
            step["journal"] = dict(step["journal"], **extra)
            with self.assertRaises(ValueError):
                audit_runner.audit(collection, {}, {})
            with patch.object(native, "library", return_value=None), self.assertRaises(ValueError):
                audit_runner.audit(collection, {}, {})

    @staticmethod
    def recorded():
        from loop_review import rules
        job = cohort()["jobs"][0]
        job.update(stall=30, ceiling=900)
        first = job["steps"][0]
        live, earlier = rules.StepProgress(400, 900, 30), rules.StepProgress(300, 900, 30)
        for elapsed in (315., 345.):
            live.stop(elapsed, lambda: (None, 1))
            stop = earlier.stop(elapsed, lambda: (0., 1))
        first.update(index=7, wall=345., journal=live.journal(), overranTimeout=False, stoppedFor=None,
                     preview=dict(timeout=300, journal=earlier.journal(), overranTimeout=True, stoppedFor=stop))
        job["steps"] = [first, dict(first, index=12)]
        h = dict(schema=files.HISTORY, revision="a"*40, sourceGaps=0,
                 jobs=[job, dict(job, id="b", steps=[dict(first, preview=dict(timeout=300, journal=dict(truncated=True)))]),
                       dict(job, id="c", steps=[dict(index=2, explicit=None, timeout=400, wall=299)]),
                       dict(job, id="d", warning=True)])
        files.validate_history(h)
        return h

    def test_full_progress_rows_and_prepared_sweep_agree_on_strict_boundaries(self):
        from loop_review import progress, stalls
        from math import nextafter

        h = self.recorded()
        pin = digest(encode(h))
        reader = budget_forks.Sweep(h, pin, progress=True)
        proposals = [dict(engine.DEFAULT, multiplier=m, floor=1) for m in (
            3, nextafter(3.15, 0.), 3.15, 3.2, 2.9, 4.1, 4)]
        proposals += [dict(proposals[0], keepJobs=["a"]), dict(engine.DEFAULT, warning=1)]
        with patch.object(native, "library", return_value=None):
            baseline = [progress.compare(engine.review(h, pin, p)) for p in proposals]
        if native.library():
            self.assertIsNotNone(reader.index)
            with patch.object(progress, "compare", side_effect=AssertionError):
                reader.compare(proposals)
                stalls.compare(reader.review(proposals[1]))
        replies = reader.compare(proposals)
        self.assertEqual(replies, reader.compare(proposals[::-1])[::-1])
        for policy, answer, original in zip(proposals, replies, baseline, strict=True):
            self.assertEqual(encode(answer["progress"]), encode(original["summary"]))
            self.assertEqual(encode(stalls.compare(reader.review(policy))), encode(original))
        self.assertEqual(replies[0]["progress"]["firstStop"], "a")
        self.assertEqual(replies[0]["progress"]["firstOpen"], "b")
        self.assertEqual(replies[1]["progress"]["equivalent"], 1)
        self.assertEqual(replies[2]["progress"]["firstOpen"], "a")
        self.assertEqual(replies[3]["progress"]["short"], 4)
        self.assertEqual(baseline[0]["rows"][0]["steps"][1]["reason"], "Step 7 may change later work")
        self.assertEqual(reader.base["summary"]["violations"], 1)
        self.assertEqual(digest(encode(h)), pin)

    def test_progress_select_pins_the_clocks_and_reopens_every_decision(self):
        from loop_review import stalls

        h = self.recorded()
        pin = digest(encode(h))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policies"
            path.write_bytes(encode([{"multiplier": 3.1}, {"multiplier": 3.15}]))
            args = loop.parser().parse_args(["diff", "unused", "--sweep", str(path), "--progress"])
            batch = loop.proposal(args, h, pin)
            self.assertEqual(batch["schema"], "factory-stall-sweep/v1")
            args.select = 2
            args.expect_sweep = batch["sweepSha256"]
            selected = loop.proposal(args, h, pin)
            self.assertEqual(batch["choices"][1]["progress"], stalls.compare(selected)["summary"])
            args.progress = False
            with self.assertRaisesRegex(ValueError, "digest"):
                loop.proposal(args, h, pin)
            batch["choices"][1]["progress"]["firstOpen"] = None
            with patch.object(budget_forks.Sweep, "report", return_value=batch), self.assertRaisesRegex(
                    ValueError, "selected time policy"):
                budget_forks.choose(h, pin, None, path, 2, None, progress=True)

    def test_complete_preview_checked_even_behind_an_earlier_stop(self):
        from loop_review import stalls

        h = self.recorded()
        step = h["jobs"][0]["steps"][1]
        step["preview"] = dict(step["preview"], stoppedFor=None)
        with self.assertRaises(ValueError):
            files.validate_history(h)
        report = files.review(h, digest(encode(h)), dict(engine.DEFAULT, multiplier=3))
        with self.assertRaises(ValueError):
            stalls.compare(report)


class QuestionSweep(unittest.TestCase):
    def study(self):
        from loop_review import path_graph
        history = cohort()
        jobs = history["jobs"]
        jobs[3]["warning"] = False
        # A new request can be necessary even if all its stages retain an
        # explicit lower limit. Another job lacks only its warning.
        jobs[0]["steps"] = [jobs[0]["steps"][-1]]
        nodes = {"job/" + r["id"]: dict(kind="job", needs=[], status=r.get("status"), wall=r.get("wall"),
                                        gap=r.get("gap")) for r in reversed(jobs)}
        nodes["job/d"]["needs"] = ["job/a"]
        nodes["phase/edit"] = dict(kind="phase", needs=[], gap=None)
        node = lambda *needs: dict(case="x", id="/".join(needs), needs=list(needs), verdict="refuted")
        questions = [node("job/d"), node("job/b"), node("job/e", "phase/edit"), node("job/c", "job/a")]
        graph = dict(nodes=nodes, questions=questions, questionsTotal=5, reconstructed=1, branch=None)
        with patch.object(path_graph, "graph", return_value=(graph, {"phase/edit": {}})):
            return path_graph.Sweep(history, digest(encode(history)), {}, "pin", None)

    def test_all_siblings_bind_occurrences_gaps_and_phase_inputs_before_counting(self):
        study = self.study()
        policies = [dict(engine.DEFAULT, **edit) for edit in
                    [dict(warning=1), dict(multiplier=2, keepJobs=["b", "d", "e"], warning=1),
                     dict(multiplier=2), {}]]
        expected = [study.reference(files.complete(study.history, engine.review(study.history, study.sha, p)))
                    for p in policies]
        if native.library():
            self.assertIsNotNone(study.index)
            with patch.object(study, "reference", side_effect=AssertionError):
                self.assertEqual(study.compare(policies), expected)
            study.binding[0] = study.binding[1]
            with self.assertRaises(ValueError):
                study.compare(policies)
        else:
            self.assertEqual(study.compare(policies), expected)
        self.assertEqual([r["states"] for r in expected], ["AUBU", "BABB", "BBBB", "AABU"])
        self.assertEqual(expected[1]["changedSteps"], 0)
        self.assertEqual(expected[1]["questions"], dict(available=1, blocked=3, unknown=1, indirect=2,
                                                        publicationOnly=1, alreadyUnknown=1, blockedRefutations=3))

    def test_reordered_states_with_unchanged_counts_cannot_open_as_a_selected_edit(self):
        study = self.study()
        edits = files.Embedded(encode([dict(multiplier=2), {}]))
        batch = budget_forks.selection(study, None, edits, None, None)
        self.assertEqual(batch["coverage"]["linkedQuestions"], 4)
        self.assertEqual(batch["choices"][1]["states"], "AABU")
        selected = budget_forks.selection(study, None, edits, 2, batch["sweepSha256"])
        self.assertEqual(selected["policy"], engine.DEFAULT)
        batch["choices"][1]["states"] = "BAAU"
        with patch.object(study, "report", return_value=batch), self.assertRaisesRegex(ValueError, "full replay"):
            budget_forks.selection(study, None, edits, 2, None)
        with self.assertRaisesRegex(ValueError, "digest"):
            budget_forks.selection(study, None, edits, 1, "another history")
