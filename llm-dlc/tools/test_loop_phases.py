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
