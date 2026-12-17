"""Check resource edits through the checkout and source-only script interfaces."""
from random import Random
from unittest import TestCase, mock

from loop_review import admission, capacity, capacity_simulation, encode, files, native, reservations, workers


def cohort(charges=(1, 1, 1), cpus=3):
    jobs, inputs = [], {}
    for i, rate in enumerate(charges):
        key = "abc"[i]
        at = "2026-12-15T00:00:0" + str(int(i != 0)) + "Z"
        jobs.append(dict(id=key, purpose="test", status="passed", admittedAt=at, startedAt=at,
                         finishedAt="2026-12-15T00:00:03Z", runnerCommit="a" * 40, runnerDigest="b" * 64))
        worker = dict(group="0" * 64, workers=3, cpus=cpus, memoryBudgetBytes=3 << 30, isolation="none",
                      jobCpus=rate, jobMemoryBytes=1 << 30)
        inputs[key] = dict(worker=worker, attemptNumber=1)
    return dict(schema=admission.HISTORY, inputs=inputs,
                history=dict(schema=files.HISTORY, jobs=jobs, sourceGaps=0, revision="a" * 40))


class ReservationTests(TestCase):
    def test_tolerance_on_total_keeps_a_feasible_start(self):
        data = cohort()
        cap = 1.999999999
        self.assertFalse(capacity.gate.exceeded(2, 0, cap, 1))
        plan = dict(cpus=cap)
        review = reservations.Review(data, "pin", [])
        result = review.report(**plan, audit=True)
        self.assertEqual([result["summary"][k] for k in ("minimum", "minimumPasses", "extraUnexpected")], [1, 1, 1])
        self.assertEqual(result["ties"][0]["members"], ["b", "c"])
        self.assertNotEqual(result["readerSha256"], review.base["readerSha256"])
        self.assertEqual(review.sweep([plan]), [result["summary"]])
        # The original ceiling can itself be on the boundary when only
        # the slot count changes. The separate minima need not coincide.
        data = cohort((1, 1, .5), cpus=cap)
        for i in (0, 2):
            data["history"]["jobs"][i].update(purpose="build", status="failed")
        review = reservations.Review(data, "pin", ["build"])
        bound = review.report(workers=2, audit=True)["ties"][0]
        self.assertEqual((bound["extra"], bound["passes"], bound["unexpected"]), (1, 0, 0))
        # Covering the protected member leaves a fractional ceiling intact.
        fork = review.offer(review.report(workers=2, cpus=cap))
        self.assertEqual(fork["report"]["policy"]["workers"], 3)
        self.assertEqual(fork["receipt"]["reportSha256"], reservations.digest(encode(fork["report"])))

    def test_released_and_missing_clocks_never_invent_a_valid_order(self):
        data = cohort()
        a, b, _ = data["history"]["jobs"]
        for i, fact in enumerate([a, b], 1):
            data["inputs"][fact["id"]]["worker"]["assignment"] = workers.slots.assignment(
                "a" * 32, i, list(range(1, i)), False)
        a["admittedAt"] = a["startedAt"] = "2026-12-15T00:00:02Z"
        b["admittedAt"] = None
        for slots in (False, True):
            with self.assertRaisesRegex(ValueError, "claim order"):
                reservations.Review(data, "pin", [], slots_only=slots)
        b["startedAt"] = None
        review = reservations.Review(data, "pin", [])
        self.assertEqual(review.report(workers=2, audit=True)["summary"]["preserved"], 2)
        b["finishedAt"] = "2026-12-15T00:00:01Z"
        with self.assertRaisesRegex(ValueError, "claim order"):
            reservations.Review(data, "pin", [])
        data = cohort()
        data["inputs"]["b"]["worker"]["capacity"] = {}
        with self.assertRaisesRegex(ValueError, "no corresponding worker assignment"):
            reservations.Review(data, "pin", [])

    def test_slots_already_over_budget_are_never_counted_twice(self):
        for slots in (False, True):
            data = cohort()
            review = reservations.Review(data, "pin", [], slots_only=slots)
            result = review.report(workers=1, audit=True)
            self.assertEqual((result["summary"]["minimum"], result["ties"]), (2, []))
            self.assertEqual(review.sweep([dict(workers=2)])[0]["minimum"], 1)
            result["rows"][0]["violations"].append("edited")
            result["rows"][1]["peers"].clear()
            (result if slots else result["policy"])["allow"].append("all")
            again = review.report(workers=1, audit=True)
            self.assertEqual(again["rows"][0]["violations"], [])
            self.assertEqual(again["rows"][1]["peers"], ["a"])
            self.assertEqual(again["summary"]["unexpected"], 2)

    def test_no_source_never_invents_a_limit_or_erases_an_observation(self):
        data = cohort()
        data["capacityVersions"] = {}
        data["inputs"]["b"]["worker"].update(workers=1 << 65, memoryBudgetBytes=1 << 65)
        review = reservations.Review(data, "pin", [], require_source=True)
        report = review.report(audit=True)
        self.assertEqual(report["summary"]["unknown"], 3)
        self.assertEqual(report["rows"][1]["proposed"]["workers"], 1 << 65)
        self.assertEqual(review.sweep([dict(workers=1 << 66)])[0]["unknown"], 3)
        data["inputs"]["a"]["worker"] = None
        self.assertEqual(reservations.Review(data, "pin", [], slots_only=True).report(workers=1)["summary"]["total"], 3)
        for invalid in (dict(workers=True), dict(memoryGiB=1e-12), dict(cpus=float("inf")), dict(cpus=0)):
            with self.assertRaises(ValueError):
                review.sweep([{}, invalid])

    def test_capacity_checks_sources_and_typed_versions_before_pricing(self):
        from test_loop_gates import sources

        data = cohort(charges=(1,))
        fact = data["history"]["jobs"][0]
        fact["sources"] = sources("a")
        version = dict(gate="legacy", digests=["b" * 64])
        data["capacityVersions"] = {"a" * 40: version}

        def read():
            return reservations.Review(data, "pin", [], require_source=True).report()["summary"]

        self.assertEqual(read()["matched"], 1)
        for invalid in ("c" + "b" * 64, [False], ["z" * 64], ["b" * 64] * 2):
            version["digests"] = invalid
            with self.assertRaisesRegex(ValueError, "runner inventory"):
                read()
        version["digests"] = ["b" * 64]
        refs = fact["sources"]
        for bad in ([], refs[:-1], refs + [dict(refs[-1], sha256="a" * 64)]):
            fact["sources"] = bad
            with self.assertRaises(ValueError):
                read()
        fact["sources"] = refs[:-1]
        data["history"]["sourceGaps"] = 1
        self.assertEqual(read()["sourceGaps"], 1)

    def test_exact_reservations_and_partial_clocks_share_one_projection(self):
        rng = Random(723)
        for _ in range(4):
            history, policy, expected, claims, clocks = capacity_simulation._sample(rng)
            edits = [dict(workers=policy["workers"], cpus=policy["cpus"], memoryGiB=policy["memoryGiB"]),
                     dict(cpus=1.999999999), dict(workers=2), {}, dict(cpus=5.0, memoryGiB=4)]
            for inputs in (claims, clocks):
                data = dict(history=history, inputs=inputs, schema=admission.HISTORY)
                review = reservations.Review(data, "pin", policy["allow"])
                with mock.patch.object(native, "library", return_value=None):
                    scalar = reservations.Review(data, "pin", policy["allow"])
                self.assertEqual(encode(review.sweep(iter(edits))), encode(scalar.sweep(edits)))
                for edit in edits:
                    result = review.view(**edit)
                    self.assertEqual(encode(result), encode(scalar.view(**edit)))
                    if inputs is claims and edit == edits[0]:
                        self.assertEqual({r["id"]: set(r["exceeded"]) for r in result["rows"]}, expected)

    def test_protection_charges_all_peers_but_preserves_only_confirmed_decisions(self):
        data = cohort()
        data["history"]["jobs"][2].update(purpose="build")
        review = reservations.Review(data, "pin", ["test"])
        plans = [dict(workers=1, cpus=1, memoryGiB=1), {}, dict(cpus=4), dict(workers=1)]
        protected = review.protect(iter(plans))
        for w in protected["witnesses"]:
            self.assertEqual((w["id"], w["together"]), ("c", ["b", "c"]))
        for trial, plan in zip(protected["trials"], plans, strict=True):
            parent = review.view(**plan)
            fork = review.offer(parent)
            child = fork["report"] if fork else parent
            self.assertEqual(trial["summary"], parent["summary"])
            after = trial["covered"]
            self.assertEqual(after["summary"], child["summary"])
            self.assertEqual((after["preservedOutside"], after["unknownOutside"]), (1, 0))
            self.assertEqual(after["raised"], [r["resource"] for r in fork["reasons"]] if fork else [])
        original = encode(protected)
        protected["witnesses"][0]["together"].clear()
        self.assertEqual(encode(review.protect(plans)), original)
        with mock.patch.object(native, "library", return_value=None):
            self.assertEqual(encode(reservations.Review(data, "pin", ["test"]).protect(plans)), original)
        for allow in ([], ["all"], ["test", "build"]):
            with self.assertRaises(ValueError):
                reservations.Review(data, "pin", allow).protect(plans)
        data["inputs"]["c"].pop("worker")
        review = reservations.Review(data, "pin", ["resolve"])
        covered = review.protect([{}])["trials"][0]["covered"]
        self.assertEqual((covered["preservedOutside"], covered["unknownOutside"]), (2, 1))
        data["history"]["sourceGaps"] = 1
        with self.assertRaises(ValueError):
            reservations.Review(data, "pin", ["resolve"]).protect(plans)

    def test_returned_memory_always_covers_integral_byte_pressure(self):
        data = cohort()
        for item in data["inputs"].values():
            item["worker"].update(memoryBudgetBytes=1 << 56, jobMemoryBytes=(1 << 53) + 3)
        review = reservations.Review(data, "pin", ["resolve"])
        plan = dict(memoryGiB=2)
        child = review.offer(review.report(**plan))["report"]
        size = child["policy"]["memoryGiB"] * capacity.GiB
        self.assertGreaterEqual(size, 3 * ((1 << 53) + 3))
        after = review.protect([plan])["trials"][0]["covered"]
        self.assertEqual(after["summary"], child["summary"])
        self.assertEqual(after["unknownOutside"], 3)

    def test_paired_sweep_checks_the_proposal_and_keeps_unknowns_outside_scope(self):
        import io
        import json
        from types import SimpleNamespace
        from loop_review import capacity_cli

        data = cohort()
        for item in data["inputs"].values():
            item["worker"]["workers"] = 4
        args = SimpleNamespace(sweep=files.Embedded(b'[{"workers":2},{}]'), expect=None,
                               require_source=False, require_preserved=False, protect_others=True, check=True)
        review = reservations.Review(data, "pin", ["resolve"])
        with mock.patch("sys.stdout") as stream:
            stream.buffer = io.BytesIO()
            self.assertEqual(capacity_cli._sweep(args, review), 0)
            result = json.loads(stream.buffer.getvalue())
            self.assertEqual([r["covered"]["unknownOutside"] for r in result["trials"]], [3, 0])
            args.expect = result["sweepSha256"]
            args.require_preserved = True
            stream.buffer = io.BytesIO()
            self.assertEqual(capacity_cli._sweep(args, review), 1)
            self.assertEqual(json.loads(stream.buffer.getvalue()), result)
            args.sweep = files.Embedded(b'[{},{"workers":2}]')
            stream.buffer = io.BytesIO()
            with self.assertRaisesRegex(ValueError, "pin"):
                capacity_cli._sweep(args, review)
            self.assertFalse(stream.buffer.getvalue())

    def test_sweep_commits_order_and_rejects_partial_results(self):
        import io
        import json
        from types import SimpleNamespace
        from loop_review import capacity_cli, digest

        review = reservations.Review(cohort(), "pin", [])
        args = SimpleNamespace(sweep=files.Embedded(b'[{},{"workers":2}]'), expect=None,
                               require_source=False, require_preserved=False, protect_others=False, check=True)
        with mock.patch("sys.stdout") as stream:
            stream.buffer = io.BytesIO()
            self.assertEqual(capacity_cli._sweep(args, review), 1)
            result = json.loads(stream.buffer.getvalue())
            args.expect = result.pop("sweepSha256")
            self.assertEqual(args.expect, digest(encode(result)))
            self.assertEqual([r["summary"]["minimum"] for r in result["trials"]], [0, 1])
            for bad in (b'[{"workers":2},{}]', b'[{},{"cpus":0}]', b'[{"workers":1,"workers":2}]',
                        b'[{"allow":["test"]}]', b'[]'):
                stream.buffer = io.BytesIO()
                args.sweep = files.Embedded(bad)
                with self.assertRaises(ValueError):
                    capacity_cli._sweep(args, review)
                self.assertFalse(stream.buffer.getvalue())

    def test_a_release_before_an_undated_claim_still_binds_the_next_admission(self):
        data = cohort()
        for n, f in enumerate(data["history"]["jobs"], 1):
            data["inputs"][f["id"]]["worker"]["assignment"] = workers.slots.assignment(
                "a" * 32, n, [2] if n == 3 else [], False)
        a, b, c = data["history"]["jobs"]
        a["finishedAt"] = "2026-12-15T00:00:10Z"
        b.update(admittedAt=None, startedAt="2026-12-15T00:00:12Z", finishedAt="2026-12-15T00:00:14Z")
        c.update(admittedAt="2026-12-15T00:00:05Z", startedAt="2026-12-15T00:00:05Z", finishedAt="2026-12-15T00:00:17Z")
        for slots in (True, False):
            for start in (None, "2026-12-15T00:00:12Z"):
                b["startedAt"] = start
                with self.assertRaisesRegex(ValueError, "claim order at c"):
                    reservations.Review(data, "pin", [], slots_only=slots)
                with mock.patch.object(native, "library", return_value=None):
                    with self.assertRaisesRegex(ValueError, "claim order at c"):
                        reservations.Review(data, "pin", [], slots_only=slots)
        a["finishedAt"] = c["admittedAt"]
        for slots in (True, False):
            result = reservations.Review(data, "pin", [], slots_only=slots).view(workers=2, audit=True)
            self.assertEqual(result["summary"]["preserved"], 3)
            self.assertEqual(result["rows"][1]["peers"], ["b"])

    def test_intact_observations_remain_reviewable_with_unresolved_sources(self):
        data = cohort()
        data["history"].update(sourceGaps=2)
        data["history"]["jobs"].append(dict(id="d", invalid=True, gap="divergent copies", sources=[]))
        raw = encode(data)
        for slots in (True, False):
            review = reservations.Review(data, "pin", ["test"], slots_only=slots)
            report = review.report(workers=2, audit=True)
            counts = report["summary"]
            self.assertEqual((counts["minimum"], counts["total"], counts["sourceGaps"]), (1, 4, 2))
            self.assertEqual((report["rows"][-1]["id"], report["rows"][-1]["reason"]),
                             ("d", "unreconciled job evidence"))
            self.assertEqual(review.sweep([dict(workers=2)]), [counts])
            self.assertIn("subsetSha256", report)
            self.assertEqual(encode(data), raw)
        data["history"]["jobs"].pop()
        review = reservations.Review(data, "pin", ["resolve"])
        self.assertIsNone(review.offer(review.view(workers=2)))
        baseline = review.view(audit=True)
        self.assertEqual(baseline["summary"]["preserved"], 3)
        self.assertFalse(review.coverage(baseline)["ok"])
        data["inputs"].pop("b")
        with self.assertRaisesRegex(ValueError, "reconciled"):
            reservations.Review(data, "pin", [])
        for gaps in (False, 1.0, -1):
            data = cohort()
            data["history"]["sourceGaps"] = gaps
            with self.assertRaisesRegex(ValueError, "reconciled"):
                reservations.Review(data, "pin", [], slots_only=True)

    def test_native_projection_and_independent_scalar_audit_use_different_paths(self):
        data = cohort()
        if native.library():
            with mock.patch.object(workers, "_prepare", side_effect=AssertionError("unexpected scalar projection")):
                for slots in (True, False):
                    review = reservations.Review(data, "pin", [], slots_only=slots)
                    self.assertEqual(review.view(workers=2)["summary"]["minimum"], 1)
            with mock.patch.object(workers, "_prepare", wraps=workers._prepare) as prepare:
                review.view(workers=2, audit=True)
                prepare.assert_called_once()
        for slots in (True, False):
            with mock.patch.object(native, "library", return_value=None):
                review = reservations.Review(data, "pin", [], slots_only=slots)
                self.assertEqual(review.view(workers=2)["summary"]["minimum"], 1)

    def test_a_counterproposal_requires_its_own_unchanged_parent_and_scope(self):
        from loop_review import capacity_fork, digest

        data = cohort()
        review = reservations.Review(data, digest(encode(data)), ["resolve"])
        parent = review.report(workers=1)
        self.assertEqual(review.offer(parent)["report"]["policy"]["workers"], 3)
        self.assertFalse(review.coverage(parent)["ok"])
        with self.assertRaisesRegex(ValueError, "differs from replay"):
            review.coverage(dict(parent, rows=review.report()["rows"]))
        other = cohort()
        other["history"]["sourceGaps"] = 1
        partial = reservations.Review(other, digest(encode(other)), ["resolve"])
        gap = partial.report(workers=1)
        self.assertFalse(capacity_fork.coverage(partial.report())["ok"])
        self.assertIsNone(partial.offer(gap))
        with self.assertRaisesRegex(ValueError, "complete capacity review"):
            _ = partial.context
        for compare in (review.coverage, review.offer, lambda r: capacity_fork.offer(review.context, r)):
            with self.assertRaisesRegex(ValueError, "different review"):
                compare(gap)
        with self.assertRaisesRegex(ValueError, "different scope"):
            reservations.Review(data, review.sha, ["test"]).offer(parent)
        parent["rows"][0]["required"]["workers"] += 1
        for compare in (review.offer, lambda r: capacity_fork.offer(review.context, r)):
            with self.assertRaisesRegex(ValueError, "parent differs"):
                compare(parent)

    def test_real_runner_reservations_keep_a_missing_charge_in_the_counterproposal(self):
        import pipeline
        from loop_review import admission_capture

        runner = pipeline.Runner.__new__(pipeline.Runner)
        runner.instance, runner.sequence = "a" * 32, 0
        runner.running, runner.threads = {}, []
        runner.runner = dict(workers=4, cpus=8, memory=12 << 30, memory_floor=1 << 30)
        runner.claim = mock.Mock(return_value=True)
        runner.moment = mock.Mock()
        data = cohort()
        del data["inputs"]["a"]
        data["history"]["jobs"].pop(0)
        with mock.patch.object(pipeline, "threading"), mock.patch.object(pipeline, "mem_available", return_value=16 << 30):
            # Record real runner entries. No claim, thread or host measurement leaves the test.
            for key, cores in (("a", 3), ("b", 2), ("c", 1)):
                probes = []
                self.assertIsNone(runner.fits(cores, 2 << 30, probes=probes))
                job = dict(id=key, purpose="test", workload="generic", environment={"network": "none"})
                self.assertTrue(runner.start(job, "fixture", "b" * 40, dict(cpus=cores), 2 << 30, probes=probes))
                if key == "a":
                    continue
                entry = runner.running[key]
                local = dict(backend="local", host="test", pid=7, workers=4, cpus=8, memoryBudgetBytes=12 << 30,
                             assignment=entry["assignment"], capacity=entry["capacity"])
                receipt = dict(runner=local, attempt=dict(number=1), limits=dict(cpus=cores, memoryLimitBytes=1 << 30))
                data["inputs"][key] = admission_capture.project(job, receipt)
        comparison = reservations.Review(data, "pin", ["resolve"])
        parent = comparison.report(cpus=4, audit=True)
        self.assertEqual(parent["rows"][1]["peers"], ["b"])
        self.assertEqual(parent["rows"][1]["required"], dict(workers=3, cpus=6, memoryBytes=6 << 30))
        child = comparison.offer(parent)["report"]
        self.assertEqual(child["policy"]["cpus"], 6)
        self.assertTrue(comparison.coverage(child)["ok"])

    def test_absent_and_null_workers_have_the_same_unknown_position(self):
        data = cohort()
        for slots in (True, False):
            data["inputs"]["a"] = {}
            expected = reservations.Review(data, "pin", [], slots_only=slots).report(workers=2, audit=True)
            data["inputs"]["a"]["worker"] = None
            report = reservations.Review(data, "pin", [], slots_only=slots).report(workers=2, audit=True)
            self.assertEqual(encode(report), encode(expected))
            self.assertEqual(report["rows"][0]["outcome"], "unknown")
            for value in (False, 0, [], {}):
                data["inputs"]["a"]["worker"] = value
                with self.assertRaisesRegex(ValueError, "worker observation"):
                    reservations.Review(data, "pin", [], slots_only=slots)

    def test_admission_order_never_relies_on_a_truncated_clock(self):
        data = cohort()
        for slots in (True, False):
            for field in ("admittedAt", "startedAt", "finishedAt"):
                data = cohort()
                fact = data["history"]["jobs"][0]
                fact[field] = fact[field].replace("Z", ".0000001Z")
                with self.assertRaisesRegex(ValueError, "microsecond"):
                    reservations.Review(data, "pin", [], slots_only=slots)
                fact[field] = fact[field].replace("1Z", "0Z")
                reservations.Review(data, "pin", [], slots_only=slots).view(workers=2, audit=True)

    def test_preparing_a_valid_table_needs_no_python_gate_or_second_projection(self):
        if not native.library():
            return
        data = cohort((1.0, 1, 1.0))
        for slots in (True, False):
            with (mock.patch.object(capacity, "compare", side_effect=AssertionError("source gate")),
                  mock.patch.object(capacity, "_total", side_effect=AssertionError("source sum")),
                  mock.patch.object(workers, "_decision", side_effect=AssertionError("source slots")),
                  mock.patch.object(native, "Prepared", wraps=native.Prepared) as prepared):
                study = reservations.Review(data, "pin", ["test"], slots_only=slots)
                self.assertIsNotNone(study.table)
                self.assertEqual(study.view(workers=2)["summary"]["minimum"], 1)
                self.assertEqual(prepared.call_count, 1)
                self.assertEqual(list(prepared.call_args.args[0]), ["Admissions"])
            result = study.view(workers=2, audit=True)
            if not slots:
                self.assertEqual(encode(capacity.compare(study.context, result["policy"])), encode(result))
