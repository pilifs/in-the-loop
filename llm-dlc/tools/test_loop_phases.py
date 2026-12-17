"""Evidence boundaries for launch changes, shared inputs and resumed work."""
import unittest

from loop_review import digest, encode, path_graph, phase_page, phase_replay, phases, proof_fork


class LaunchForks(unittest.TestCase):
    def test_changed_phase_never_inherits_the_finish_or_later_launch(self):
        request = dict(client="codex", model="gpt-example", effort="high")
        inputs = [dict(generation=g, stage=s, run=g + s, finish="done", invocation=request,
                       requested=request, briefSha256="old", contextSha256=g + s)
                  for g in ("one", "two") for s in phases.STAGES]
        for effort, brief in ((None, "edited"), ("medium", None)):
            rows, summary = phases.compare(inputs, "setup", effort, "one", brief)
            self.assertEqual(summary["counts"], dict(preserved=4, fresh=1, dependent=1))
            self.assertEqual([r["historicalFinish"] for r in rows], ["done", None, None, "done", "done", "done"])
            self.assertEqual(rows[2]["blockedBy"], "onesetup")
            self.assertNotIn("after", rows[2])
        _, same = phases.compare(inputs, "setup", None, "one", "old")
        self.assertEqual(same["finishes"], 6)

        # Losing the settings doesn't erase the bytes frozen for setup.
        missing = [dict(generation=r["generation"], stage=r["stage"], run=r["run"],
                        briefSha256="old", gap="no recorded invocation") for r in inputs[:3]]
        for replacement, expected in (("old", ["unknown"] * 3), ("edited", ["unknown", "fresh", "dependent"])):
            rows, counts = phases.compare(missing, "setup", None, "one", replacement)
            self.assertEqual([r["outcome"] for r in rows], expected)
            self.assertEqual((counts["finishes"], counts["invocations"]), (0, 0))
            self.assertNotIn("after", rows[1])
        self.assertEqual(rows[2]["blockedBy"], "onesetup")

    def test_shared_session_can_lose_a_publication_but_keep_its_worker(self):
        # A submits an observation, B starts, A returns to cite it. The two
        # reviews share context even though their generation digests differ.
        session = [dict(run=k, leg=i, commit="c", path="event") for k, i in (("a", 1), ("b", 1), ("a", 2))]
        rows = [dict(run="a", outcome="preserved", historicalFinish="done", after="same"),
                dict(run="b", outcome="fresh")]
        nodes = {"phase/"+k: dict(kind="phase", run=k, case=k, generation=k, stage="domain", needs=[], gap=None)
                 for k in ("a", "b")}
        markers = phase_replay.context(nodes, session)
        proof_fork._project(nodes, rows, markers)
        self.assertEqual((rows[0]["sessionBlock"]["leg"], rows[0]["blockedBy"]), (2, "b"))
        self.assertIsNone(rows[0]["historicalFinish"])
        self.assertNotIn("after", rows[0])

        nodes["job/test"] = dict(kind="job", needs=["phase/a"], gap=None, wall=3, status="passed")
        nodes["leg/a/2"]["needs"].append("job/test")
        q = dict(needs=["job/test", "leg/a/2"], verdict="established")
        base = dict(nodes=nodes, questions=[q], questionsTotal=1, reconstructed=2)
        order = path_graph.order(nodes)
        changed = path_graph.consequences(base, order, {"phase/b": {}})
        self.assertEqual(changed["blocked"], ["leg/a/2", "phase/b"])
        self.assertEqual(changed["summary"]["questions"]["publicationOnly"], 1)
        worker = path_graph.consequences(base, order, {"job/test": {}})
        self.assertEqual(worker["blocked"], ["job/test", "leg/a/2"])
        self.assertEqual(worker["summary"]["questions"]["publicationOnly"], 0)

    def test_shared_setup_blocks_another_generation_even_without_its_invocation(self):
        sha = "a"*64
        workers, jobs, rows = [], [], []
        # The consumer sorts first and has no recorded effort, but cites an exact setup receipt.
        for key, stage, role in (("a", "domain", "measurement"), ("z", "setup", "setup · test")):
            scope = dict(producer=key, generation=key, case=key)
            jobs.append(dict(id=key, scope=scope, gap=None, status="passed", wall=3, specSha256=sha,
                             manifestSha256=sha, receiptSha256=sha, sourceCommit="b"*40))
            workers.append(dict(job=key, role=role, receiptSha256=sha))
            rows.append(dict(run=key, stage=stage, generation=key, case=key, historicalFinish=None))
        rows[0].update(outcome="unknown", gap="missing", tasks=[dict(job="z", sha256=sha)])
        rows[1].update(outcome="fresh")
        q = dict(case="a", id="same", reviewSha256=sha, workers=workers, verdict="refuted")
        evidence = dict(jobs=jobs, jobsTotal=2, questions=[q], questionsTotal=1)
        summary = {}
        (path,), nodes = proof_fork._work(evidence, rows, summary)
        self.assertEqual(nodes["phase/a"]["needs"], ["job/z"])
        self.assertEqual(nodes["job/z"]["needs"], ["phase/z"])
        self.assertEqual((rows[0]["blockedBy"], rows[0]["gap"]), ("z", "missing"))
        self.assertEqual((path["state"], summary["questions"]["alreadyUnknown"]), ("blocked", 1))
        self.assertEqual(summary["jobs"]["blockedPasses"], 2)
        rows[0]["tasks"][0]["sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "unmatched collected pass"):
            proof_fork._work(evidence, rows, {})

    def test_unknown_predecessors_cannot_supply_settings_but_a_frozen_input_can_diverge(self):
        rows = [dict(run="first", generation="g", stage="generate", gap="missing"),
                dict(run="second", generation="g", stage="setup", briefSha256="known",
                     invocation={}, requested={}, contextSha256="context", finish="done"),
                dict(run="third", generation="g", stage="domain", gap="missing")]

        def unexpected(*args):
            self.fail("planned an invocation after a gap")

        for proof in (False, True):
            result, summary = phase_replay.compare(rows, "setup", "low", "g", None, unexpected, proof=proof)
            self.assertEqual(result[1]["outcome"], "unknown" if proof else "dependent")
            self.assertEqual(result[1]["blockedBy"], "first")
            self.assertEqual(summary["gaps"], {"missing": 2})
            self.assertIsNone(result[1]["historicalFinish"])
            self.assertNotIn("proposed", result[1])
            result, _ = phase_replay.compare(rows, "setup", None, "g", "edit", unexpected, proof=proof)
            self.assertTrue(result[1]["briefChanged"])
            self.assertNotIn("after", result[1])
            self.assertEqual(result[2]["blockedBy"], "second")
            self.assertEqual(result[2]["gap"], "missing")

    def test_an_import_cannot_give_itself_an_eligible_launch_or_a_proposed_answer(self):
        for field in ("briefChanged", "after", "before", "proposed", "outcome", "historicalFinish", "blockedBy"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "derived review"):
                proof_fork._check_launches([{"gap": "missing", field: False}])

    def test_first_session_entry_outranks_a_later_direct_edit_and_keeps_the_task_source(self):
        # B sorts before the setup on which it depends. A has an independent
        # edit but reads the shared session after B.
        rows = [dict(run=k, case=k, generation=k, stage="domain", jobs=[], historicalFinish="end",
                     outcome="preserved" if k == "b" else "fresh", after="proposed") for k in "abz"]
        rows[1]["tasks"] = [dict(job="task")]
        rows[2].update(stage="setup", jobs=[dict(id="task")])
        session = [dict(run=k, leg=1, commit="commit") for k in "ba"]
        nodes = {"job/task": dict(kind="job", needs=[])}
        markers = phase_replay.link(nodes, rows, session)
        causes = proof_fork._project(nodes, rows, markers)
        self.assertEqual(causes["phase/a"].source, "phase/z")
        self.assertEqual(causes["phase/a"].first, "phase/b")
        self.assertEqual(rows[1]["blockedBy"], "z")
        self.assertEqual(rows[0]["blockedBy"], "b")
        self.assertNotIn("sessionBlock", rows[1])
        self.assertEqual(rows[0]["sessionBlock"], dict(leg=1, commit="commit"))
        for r in rows[:2]:
            self.assertEqual(r["outcome"], "dependent")
            self.assertIsNone(r["historicalFinish"])
            self.assertNotIn("after", r)

    def test_sessions_require_ordered_legs_and_one_earlier_return(self):
        rows = [dict(run="a", stage="domain", case="c", generation="g", jobs=[])]
        first = dict(run="a", leg=1, commit="one")
        later = dict(run="a", leg=2, path="resume", commit="two")
        for session in ([later], [first, first], [dict(first, leg=True)], [dict(first, run="unknown")]):
            with self.assertRaisesRegex(ValueError, "session leg"):
                phase_replay.link({}, rows, session)
        with self.assertRaisesRegex(ValueError, "matching worker"):
            phase_replay.link({}, rows, [first, later])
        rows[0]["jobs"].append(dict(id="x", boundary=dict(leg=1, receiptPosition=3)))
        with self.assertRaisesRegex(ValueError, "late worker"):
            phase_replay.link({"job/x": dict(needs=[])}, rows, [first, later])

    def test_phase_page_is_independent_of_object_key_order(self):
        a = dict(rows=[], summary=dict(gaps={}, counts={}))
        b = dict(summary=dict(counts={}, gaps={}), rows=[])
        self.assertEqual(phase_page.render(a, digest(encode(a))), phase_page.render(b, digest(encode(b))))


class Survey(unittest.TestCase):
    def fixture(self, *, missing=False):
        generation, sha = digest(b"generation"), digest(b"receipt")
        base = f"case/assembly/{generation}"
        launches = []
        request = dict(client="agy", model="model", effort="high")
        for stage in phase_replay.STAGES:
            start = digest(encode([stage, stage, "start", None]))
            launch = dict(case="case", stage=stage, run=stage, generation=generation,
                          start=f"{base}/{start}.json", finish=None)
            if stage != "generate":
                launch.update(brief=f"{base}/brief.md", briefSha256=sha, planSha256=sha)
            if stage == "domain":
                launch.update(tasks=[dict(job="task", sha256=sha)])
            if missing:
                launch["gap"] = "no recorded invocation"
            else:
                launch.update(requested=request, invocation=request, contextSha256=sha, effortReceipt="effort",
                              choices=dict(low=dict(request, effort="low"), medium=request, high=request))
            launches.append(launch)

        def job(key, producer):
            scope = dict(case="case", generation=generation, producer=producer)
            return dict(id=key, scope=scope, gap=None, status="passed", wall=3, specSha256=sha,
                        manifestSha256=sha, receiptSha256=sha, sourceCommit="b"*40)

        workers = [dict(job="task", role="setup · test", receiptSha256=sha),
                   dict(job="test", role="measurement", receiptSha256=sha)]
        q = dict(case="case", id="q1", reviewSha256=sha, verdict="refuted", workers=workers)
        return dict(schema="factory-proof-inputs/v1", revision="1"*40, historySha256=sha,
                    questionEvidenceSha256=sha, launches=launches, **proof_fork.STUDY,
                    jobs=[job("task", "setup"), job("test", "domain")], jobsTotal=4, questions=[q], questionsTotal=3)

    def test_each_edit_is_independent_and_identity_choices_do_not_count(self):
        evidence = self.fixture()
        original = encode(evidence)
        report = proof_fork.survey(evidence, audit=True)
        self.assertEqual(encode(evidence), original)
        self.assertEqual(report["eligible"], 3)
        self.assertEqual(report["baseline"]["questions"]["total"], 3)
        self.assertEqual(report["baselineSha256"], digest(encode(proof_fork.review(evidence))))
        for row in report["rows"]:
            self.assertEqual(row["efforts"], ["low"])
            self.assertEqual(row["questions"], [0])
            self.assertEqual(row["counts"]["previouslyAvailable"], 1)
            self.assertEqual(row["counts"]["refutations"], 1)
        self.assertEqual(report["rows"][1]["jobs"], ["task", "test"])
        self.assertEqual(report["rows"][2]["jobs"], ["test"])
        self.assertEqual(report, proof_fork.survey(evidence))

    def test_missing_settings_are_visible_and_a_brief_only_cut_preserves_uncertainty(self):
        report = proof_fork.survey(self.fixture(missing=True))
        self.assertEqual(report["eligible"], 1)
        first, setup, last = report["rows"]
        self.assertIn("unavailable", first)
        self.assertNotIn("questions", last)
        self.assertEqual(setup["efforts"], [])
        self.assertEqual(setup["counts"]["alreadyUnknown"], 1)
        self.assertEqual(setup["counts"]["previouslyAvailable"], 0)
        self.assertEqual(setup["counts"]["passes"], 2)

    def test_reject_lost_links_in_either_or_both_graph_queries(self):
        from unittest.mock import patch

        with patch.object(proof_fork.Index, "sweep", return_value=[[], [], []]):
            with self.assertRaisesRegex(ValueError, "reverse dependencies"):
                proof_fork.survey(self.fixture())
        with patch.object(proof_fork.Index, "sweep", return_value=[[], [], []]), \
             patch.object(proof_fork.Index, "consumers", return_value={"phase/generate": []}):
            with self.assertRaisesRegex(ValueError, "full fork replay"):
                proof_fork.survey(self.fixture())

    def test_editing_one_known_input_does_not_erase_an_earlier_gap_in_the_same_generation(self):
        evidence = self.fixture()
        evidence["launches"][0] = self.fixture(missing=True)["launches"][0]
        row = proof_fork.survey(evidence)["rows"][1]
        self.assertEqual(row["counts"]["alreadyUnknown"], 1)
        for value in (row["briefSha256"], digest(b"other")):
            checked = proof_fork.review(evidence, stage="setup", generation=row["generation"],
                                        replacementBriefSha256=value)
            for item in checked["rows"][1:]:
                self.assertEqual(item["gap"], "preceding invocation unavailable")
                self.assertIsNone(item["historicalFinish"])
            q = checked["summary"]["questions"]
            self.assertEqual(q["available"], 0)
            self.assertEqual(q["alreadyUnknown"], q["blocked"])

    def test_worker_evidence_is_checked_before_counting_every_blocked_job(self):
        # The extra worker has a producer but no question or setup citation.
        # A receipt check only on cited passes would miss it.
        evidence = self.fixture()
        extra = dict(evidence["jobs"][1], id="trial", status="failed", wall=None)
        evidence["jobs"].append(extra)

        def review(**changes):
            evidence["jobs"][-1] = dict(extra, **changes)
            return proof_fork.review(evidence, stage="domain", effort="low")["summary"]["jobs"]

        self.assertEqual(review()["blockedSeconds"], 3)
        self.assertEqual(review(status="cancelled", wall=0.25)["blockedSeconds"], 3.25)
        self.assertEqual(review(wall=0)["blocked"], 2)
        for invalid in (dict(wall=-4), dict(wall=True), dict(wall=False), dict(wall="1"),
                        dict(status=None), dict(status="running"), dict(gap=False),
                        dict(gap="missing", status=None, receiptSha256=None, wall=0)):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "worker"):
                review(**invalid)
        evidence = self.fixture()
        evidence["jobs"][0].update(scope=None, wall=True)
        with self.assertRaisesRegex(ValueError, "worker"):
            proof_fork.review(evidence)

    def test_path_join_requires_the_same_typed_worker_observation(self):
        proof = self.fixture()
        jobs, gates = [], {}
        for job in proof["jobs"]:
            key = job["id"]
            job.update(attempt=None, purpose="test")
            sources = [dict(path="verification/" + path, sha256=job["receiptSha256"]) for path in
                       (f"jobs/{key}.json", f"results/{key}/result.json", "results/index.json")]
            jobs.append(dict(job, sources=sources))
            gates[key] = dict(needs=[], supersedes=None, readiness=0)
        proof["jobsTotal"] = len(jobs)
        sha = proof["historySha256"]
        history = dict(schema="factory-time-history/v1", revision=proof["revision"], jobs=jobs, sourceGaps=0)
        supply = dict(schema="factory-readiness-links/v1", revision=proof["revision"], historySha256=sha, consumers=[])
        data = dict(schema="factory-path-inputs/v1", proof=proof, supply=supply, gates=gates, versions={})

        def joint():
            return path_graph.graph(history, sha, data, None)

        self.assertEqual(joint()[0]["nodes"]["job/test"]["wall"], 3)
        jobs[1]["wall"] = 3.0
        with self.assertRaisesRegex(ValueError, "proof job differs"):
            joint()
        jobs[1]["wall"] = proof["jobs"][1]["wall"] = False
        with self.assertRaisesRegex(ValueError, "worker"):
            joint()

    def test_choice_records_cannot_substitute_equal_looking_values_of_another_type(self):
        evidence = self.fixture()
        launch = evidence["launches"][0]
        launch["invocation"] = dict(launch["invocation"], value=1)
        launch["choices"]["high"] = dict(launch["invocation"], value=True)
        with self.assertRaisesRegex(ValueError, "inconsistent invocation"):
            proof_fork.survey(evidence)

    def test_import_cannot_claim_an_impossible_inventory_or_attach_a_charge_to_an_unknown_invocation(self):
        for field, value in (("jobsTotal", True), ("questionsTotal", False), ("questionsTotal", 0)):
            with self.assertRaises(ValueError):
                proof_fork.survey(dict(self.fixture(), **{field: value}))
        evidence = self.fixture(missing=True)
        launch = evidence["launches"][0]
        launch["cost"] = dict(legs=4, reportedCents=1000)
        with self.assertRaisesRegex(ValueError, "unbound phase charge"):
            proof_fork.survey(evidence)

        # A recorded, priced invocation can still lack the worker handoff.
        evidence = self.fixture()
        launch = evidence["launches"][2]
        launch.pop("effortReceipt")
        launch.pop("tasks")
        gen = launch["generation"]
        key = digest(encode(["domain", "domain", "finish", None]))
        launch.update(gap="missing handoff", finish=f"case/assembly/{gen}/{key}.json", planRevision="a"*40,
                      cost=dict(legs=1, run="domain", stage="domain", baseCommit="a"*40, promptSha256=digest(b"p"),
                                planSha256=launch["planSha256"], reportedCents=45, reservedCents=50,
                                **launch["invocation"]))
        self.assertEqual(proof_fork.survey(evidence)["baseline"]["costs"]["reportedCents"], 45)
        launch["cost"]["planSha256"] = digest(b"other")
        with self.assertRaisesRegex(ValueError, "unbound phase charge"):
            proof_fork.survey(evidence)

    def test_survey_pins_the_whole_inventory_and_preserves_the_evidence_selection(self):
        import argparse
        from contextlib import redirect_stdout
        import io
        import shlex

        parser = argparse.ArgumentParser()
        proof_fork.arguments(parser)
        evidence = self.fixture()
        pin = digest(encode(proof_fork.survey(evidence)))
        flags = ["--evidence", "separate file.loop", digest(encode(evidence)), "--rev", evidence["revision"]]
        args = parser.parse_args(["--survey", "--check", "--expect", pin, *flags])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(proof_fork._survey(args, evidence), 1)
        suggestion = next(line for line in out.getvalue().splitlines() if "--generation" in line)
        self.assertEqual(shlex.split(suggestion)[:len(flags)], flags)
        with self.assertRaisesRegex(ValueError, "differs from the supplied pin"):
            proof_fork._survey(args, dict(evidence, questionsTotal=5))
        args.stage = "setup"
        with self.assertRaisesRegex(ValueError, "survey alone"):
            proof_fork._survey(args, evidence)
