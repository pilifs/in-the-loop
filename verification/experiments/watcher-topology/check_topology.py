#!/usr/bin/env python3
"""Fast isolated verification checks for the Q170 multi-parent watcher topology study.

Replaces os.environ with a strict allowlist plus disposable scratch paths before
importing or invoking repository modules, verifies non-optional scratch-cache
quick-test selection (`python-case-seconds.json`), and checks metric
classification, multi-parent structured folding, changed-test selector parity,
prototype cut-off recovery, Q130 flat + sharded job gaps, reader failures, and
`results.json` integrity.
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_study  # noqa: E402

_SCRATCH = run_study.create_scratch_root("q170-check-topology-")
atexit.register(lambda: shutil.rmtree(_SCRATCH, ignore_errors=True))
_ISOLATION_AUDIT = run_study.isolate_process_environment(_SCRATCH)
run_study._bootstrap_imports()


class TopologyStudyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.arena = run_study.StudyArena(_SCRATCH / "arena")

    def test_01_allowlist_isolation_and_tmpdir_honoring(self) -> None:
        self.assertTrue(_ISOLATION_AUDIT["outsideTmp"])
        self.assertTrue(_ISOLATION_AUDIT["outsideCheckout"])
        self.assertTrue(_ISOLATION_AUDIT["liveHomeUntouched"])
        for var in (
            "HOME",
            "XDG_CONFIG_HOME",
            "XDG_STATE_HOME",
            "XDG_CACHE_HOME",
            "XDG_DATA_HOME",
            "TMPDIR",
            "ITL_ORIGINALS_HOME",
            "ITL_ORIGINALS_CACHE",
            "ITL_TRANSFERS_HOME",
            "ITL_TEST_RUNS",
            "GIT_CONFIG_GLOBAL",
            "JJ_CONFIG",
        ):
            self.assertTrue(Path(os.environ[var]).resolve().is_relative_to(_SCRATCH), var)
        self.assertTrue(os.environ["ITL_ORIGINALS_STORE"].startswith(f"dir:{_SCRATCH}"))
        self.assertEqual(os.environ["VERIFY_MACHINE_CONFIG"], "")

        # Verify create_scratch_root honors an existing non-/tmp, non-checkout TMPDIR.
        custom_tmp = _SCRATCH / "custom-tmpdir"
        custom_tmp.mkdir(mode=0o700, exist_ok=True)
        with mock.patch.dict(os.environ, {"TMPDIR": str(custom_tmp)}):
            honored = run_study.create_scratch_root("q170-honored-")
            try:
                self.assertEqual(honored.parent, custom_tmp.resolve())
            finally:
                shutil.rmtree(honored, ignore_errors=True)

        caps = run_study.inspect_execution_caps(1.25)
        self.assertIn("requiredInlineProbeSettings", caps)
        self.assertIn("observedRuntimeEnvironment", caps)
        self.assertEqual(caps["requiredInlineProbeSettings"]["requiredCgroupMemoryMaxBytes"], 4 * 1024**3)
        self.assertIsInstance(caps["observedRuntimeEnvironment"]["cgroupFourGiBCapActive"], bool)

    def test_02_scratch_cache_timing_file_required_and_skips_slow_rows(self) -> None:
        """Enforce rules.md scratch-cache rule deterministically without relying on host checkout state."""
        box = self.arena.instantiate("dryrun-selection")
        root = box["root"]
        base_with_two_tests = run_study.make_commit_on(
            root,
            self.arena.base_sha,
            "Register one fast and one slow unit test",
            writes={
                "checks/test_slice.py": (
                    "import unittest\n"
                    "import dep_input\n\n"
                    "class SliceCheck(unittest.TestCase):\n"
                    "    def test_baseline(self):\n"
                    "        self.assertEqual(dep_input.FEATURE_VALUE, 4)\n\n"
                    "    def test_heavy_case(self):\n"
                    "        self.assertGreater(dep_input.FEATURE_VALUE, 0)\n"
                ),
                "lib/tests/costs.json": json.dumps(
                    {
                        "rust": [],
                        "python": [
                            {
                                "file": "checks/test_slice.py",
                                "name": "SliceCheck.test_baseline",
                                "tier": "unit",
                                "cost": {},
                            },
                            {
                                "file": "checks/test_slice.py",
                                "name": "SliceCheck.test_heavy_case",
                                "tier": "unit",
                                "cost": {},
                            },
                        ],
                    },
                    indent=2,
                )
                + "\n",
            },
        )
        changed_dep = run_study.make_commit_on(
            root,
            base_with_two_tests,
            "Modify dependency without editing test_slice.py",
            writes={"checks/dep_input.py": "FEATURE_VALUE = 5\n"},
        )
        run_study.jj_run(root, "new", changed_dep)

        # 1. Unseeded scratch cache has no timing history, so the 2.5s slow test is NOT filtered out.
        unseeded_cache = _SCRATCH / "unseeded-quick-cache"
        (unseeded_cache / "in-the-loop").mkdir(mode=0o700, parents=True, exist_ok=True)
        unseeded_done = subprocess.run(
            [
                sys.executable,
                "lib/tools/test_costs.py",
                "run",
                "--changed",
                "--from",
                base_with_two_tests,
                "--dry-run",
            ],
            cwd=root,
            env={**os.environ, "XDG_CACHE_HOME": str(unseeded_cache)},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(unseeded_done.returncode, 0, unseeded_done.stderr + unseeded_done.stdout)
        self.assertNotIn("ITL_TESTS_LEFT_OUT", unseeded_done.stdout)

        # 2. Seeded scratch cache containing ONLY python-case-seconds.json leaves the >0.2s test out for --slow.
        seeded_cache = _SCRATCH / "seeded-quick-cache"
        itl_cache = seeded_cache / "in-the-loop"
        itl_cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        timing_file = itl_cache / "python-case-seconds.json"
        timing_file.write_text(
            json.dumps(
                {
                    "checks/test_slice.py": {
                        "SliceCheck.test_baseline": [0.01, 0.01, 0.01],
                        "SliceCheck.test_heavy_case": [2.5, 2.5, 2.5],
                    }
                }
            )
            + "\n"
        )
        self.assertTrue(timing_file.is_file(), "python-case-seconds.json must exist before quick run")
        self.assertEqual([p.name for p in itl_cache.iterdir()], ["python-case-seconds.json"])

        seeded_done = subprocess.run(
            [
                sys.executable,
                "lib/tools/test_costs.py",
                "run",
                "--changed",
                "--from",
                base_with_two_tests,
                "--dry-run",
            ],
            cwd=root,
            env={**os.environ, "XDG_CACHE_HOME": str(seeded_cache)},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(seeded_done.returncode, 0, seeded_done.stderr + seeded_done.stdout)
        self.assertIn("1 tests that take over 0.2 s are left for --slow", seeded_done.stdout)
        self.assertIn("ITL_TESTS_LEFT_OUT=SliceCheck.test_heavy_case", seeded_done.stdout)
        self.assertIn("checks/test_slice.py", seeded_done.stdout)
        self.assertNotIn("tier=proof", (seeded_done.stdout + seeded_done.stderr).lower())

    def test_03_three_arm_burst_denominators_causal_links_and_tree_parity(self) -> None:
        def prep(box: dict[str, Path]):
            root = box["root"]
            tip = self.arena.base_sha
            h1 = run_study.make_commit_on(
                root,
                tip,
                "Check burst 1",
                writes={"verification/check_b1.py": "#!/usr/bin/env python3\nX = 1\n"},
            )
            h2 = run_study.make_commit_on(
                root,
                tip,
                "Check burst 2",
                writes={"verification/check_b2.py": "#!/usr/bin/env python3\nX = 2\n"},
            )
            return [
                run_study.ProducerMember("b1", h1, tip),
                run_study.ProducerMember("b2", h2, tip),
            ], {}

        comp = run_study.compare_three_arms(
            self.arena, "unit_burst2", "2-head overlapping burst check", prep, cache_modes=("cold",)
        )
        cold = comp["results"]["cold"]
        self.assertTrue(cold["parity"]["arm2_vs_arm3_post_landing_tree_equal"])
        self.assertTrue(cold["parity"]["arm1_vs_arm2_final_tree_equal"])
        self.assertTrue(cold["parity"]["arm1_vs_arm3_final_tree_equal"])
        self.assertTrue(cold["parity"]["arm2_vs_arm3_final_tree_equal"])
        self.assertTrue(cold["parity"]["publishedViewsEqual"])
        self.assertTrue(cold["parity"]["expectedDispositionsMatched"])

        # Verify descriptor-classified admission vs projection commits and causal `because` counts [1, 1] / [2] / [1]!
        self.assertEqual(cold["arm1"]["metrics"]["admission_commits_on_line"], 2)
        self.assertEqual(cold["arm1"]["metrics"]["projection_commits_on_line"], 2)
        self.assertEqual(cold["arm1"]["metrics"]["projection_causal_because_counts"], [1, 1])

        self.assertEqual(cold["arm2"]["metrics"]["admission_commits_on_line"], 2)
        self.assertEqual(cold["arm2"]["metrics"]["projection_commits_on_line"], 1)
        self.assertEqual(cold["arm2"]["metrics"]["projection_causal_because_counts"], [2])

        self.assertEqual(cold["arm3"]["metrics"]["admission_commits_on_line"], 1)
        self.assertEqual(cold["arm3"]["metrics"]["projection_commits_on_line"], 1)
        self.assertEqual(cold["arm3"]["metrics"]["projection_causal_because_counts"], [1])

        self.assertTrue(cold["arm3"]["dispositions"]["b1"]["lookup"])
        self.assertTrue(cold["arm3"]["dispositions"]["b2"]["lookup"])

    def test_04_structured_one_sided_fold_ordered_parents_and_conflict_isolation(self) -> None:
        from factory.briefs import durable_brief

        # 1. Verify old == common_base structured fold on queue.jsonl and durable-brief + ordered merge parents [old, A, B].
        def prep_fold(box: dict[str, Path]):
            root = box["root"]
            c0 = self.arena.base_sha
            q_base = (root / "llm-dlc/loops/queue.jsonl").read_text()
            b_base = durable_brief.parse((root / "briefs/accepted/study-brief.md").read_text())
            line_now = run_study.make_commit_on(root, c0, "Line unrelated", writes={"src/fold_line.txt": "1\n"})
            b1, _ = durable_brief.add_review_notes(b_base, "r-one", "Note 1", "2026-12-27T06:00:01Z")
            b2, _ = durable_brief.add_review_notes(b_base, "r-two", "Note 2", "2026-12-27T06:00:02Z")
            ha = run_study.make_commit_on(
                root,
                c0,
                "Head A",
                writes={
                    "llm-dlc/loops/queue.jsonl": q_base + '{"time":"2026-12-27T06:00:01Z","event":"q","entry":"a"}\n',
                    "briefs/accepted/study-brief.md": b1["raw"],
                },
            )
            hb = run_study.make_commit_on(
                root,
                ha,
                "Head B child of A",
                writes={
                    "llm-dlc/loops/queue.jsonl": q_base
                    + '{"time":"2026-12-27T06:00:01Z","event":"q","entry":"a"}\n'
                    + '{"time":"2026-12-27T06:00:02Z","event":"q","entry":"b"}\n',
                    "briefs/accepted/study-brief.md": b2["raw"],
                },
            )
            # Also test two independent heads from c0 where old == c0 for queue.jsonl and brief!
            hc = run_study.make_commit_on(
                root,
                c0,
                "Head C sibling",
                writes={
                    "llm-dlc/loops/queue.jsonl": q_base + '{"time":"2026-12-27T06:00:03Z","event":"q","entry":"c"}\n',
                },
            )
            return [
                run_study.ProducerMember("ha", ha, c0),
                run_study.ProducerMember("hb", hb, ha, depends_on=["ha"]),
                run_study.ProducerMember("hc", hc, c0),
                run_study.ProducerMember("ha-dup", ha, c0, expected_disposition=("reused-prior-receipt", "deduplicated-in-batch")),
            ], {"expectedParents": [line_now, ha, hb, hc], "_initialLine": line_now}

        fold_comp = run_study.compare_three_arms(
            self.arena, "unit_fold", "Structured fold when old == base + ordered parents", prep_fold, run_projections=False
        )
        fcold = fold_comp["results"]["cold"]
        self.assertTrue(fcold["parity"]["expectedDispositionsMatched"], fcold["parity"])
        self.assertTrue(fcold["parity"]["arm1_vs_arm3_final_tree_equal"])
        self.assertEqual(fcold["arm3"]["admitted_merge_parents"], fold_comp["input"]["expectedParents"])
        self.assertEqual(fcold["arm2"]["dispositions"]["ha-dup"]["state"], "reused-prior-receipt")
        self.assertEqual(fcold["arm3"]["dispositions"]["ha-dup"]["state"], "deduplicated-in-batch")

        # 2. Conflict + dependant isolation.
        def prep_iso(box: dict[str, Path]):
            root = box["root"]
            c0 = self.arena.base_sha
            l1 = run_study.make_commit_on(root, c0, "Line edit", writes={"src/shared.py": "VALUE = 'line'\n"})
            clean = run_study.make_commit_on(root, c0, "Clean", writes={"src/ok.py": "OK = 1\n"})
            bad = run_study.make_commit_on(root, c0, "Bad", writes={"src/shared.py": "VALUE = 'bad'\n"})
            dep = run_study.make_commit_on(root, bad, "Dep", writes={"src/dep.py": "DEP = 1\n"})
            return [
                run_study.ProducerMember("clean", clean, c0, expected_disposition="accepted"),
                run_study.ProducerMember("bad", bad, c0, expected_disposition="refused"),
                run_study.ProducerMember("dep", dep, bad, depends_on=["bad"], expected_disposition="isolated-dependant"),
            ], {"_initialLine": l1}

        comp = run_study.compare_three_arms(
            self.arena, "unit_isolation", "Conflict + dependant isolation", prep_iso, run_projections=False
        )
        cold = comp["results"]["cold"]
        self.assertTrue(cold["parity"]["expectedDispositionsMatched"])
        self.assertGreaterEqual(cold["arm3"]["metrics"]["rebuilds"], 1)
        self.assertTrue(cold["parity"]["arm1_vs_arm3_final_tree_equal"])

    def test_05_q130_flat_and_sharded_jobs_selector_revert_and_prototype_cutoff(self) -> None:
        from factory.landing import commit_writer
        from factory.landing.commit_writer import Authority, JOURNAL, LINE
        from factory.landing import writer_workspace
        from factory.services import pair_evidence, writer_gc
        import time

        # 1. Q130 flat + date-sharded second-parent job announcement gap.
        q130 = run_study.measure_second_parent_job_gap(self.arena)
        expected_jobs = ["20261227-120000-q170-flat-job", "20261227-120001-q170-sharded-job"]
        self.assertEqual(q130["fastForwardSingleParentControl"]["missedJobs"], [])
        self.assertEqual(q130["twoParentMergeArm1And2"]["missedJobs"], expected_jobs)
        self.assertEqual(q130["multiParentMergeArm3"]["missedJobs"], expected_jobs)

        # 2. Real changed-test selector on touched-then-reverted dependency & rename endpoints.
        sel = run_study.audit_changed_test_selector(self.arena)
        self.assertIn("checks/test_slice.py", sel["touchedThenRevertedInput"]["sequentialPerStepUnionTests"])
        self.assertEqual(sel["touchedThenRevertedInput"]["multiparentNetEndpointTests"], [])
        self.assertIn("checks/test_slice.py", sel["touchedThenRevertedInput"]["multiparentPerParentUnionTests"])
        self.assertTrue(sel["renamedDependencyEndpoints"]["bothRenameEndpointsPresentInBatch"])
        self.assertTrue(sel["renamedDependencyEndpoints"]["equalSelection"])

        # 3. Direct Pairs receipts, writer_gc failure, and prototype interrupted batch transaction recovery.
        seed = self.arena.instantiate("fast-audit")
        with run_study.bind_box_context(seed) as (svc, _):
            Authority(seed["root"]).initialize(self.arena.base_sha, "fast-audit")
            c0 = Authority(seed["root"]).ref(LINE)
            l1 = run_study.make_commit_on(seed["root"], c0, "Line", writes={"src/fa_l.txt": "1\n"})
            writer_workspace.land_candidate(svc, Authority(seed["root"]), l1)
            h1 = run_study.make_commit_on(seed["root"], c0, "H1", writes={"src/fa_1.txt": "1\n"})
            h2 = run_study.make_commit_on(seed["root"], c0, "H2", writes={"src/fa_2.txt": "2\n"})
        members = [run_study.ProducerMember("h1", h1, c0), run_study.ProducerMember("h2", h2, c0)]
        b2 = self.arena.fork_prepared_box(seed, "fa-arm2")
        b3_alias = self.arena.fork_prepared_box(seed, "fa-arm3a")
        b3_noalias = self.arena.fork_prepared_box(seed, "fa-arm3n")
        b3_cut = self.arena.fork_prepared_box(seed, "fa-arm3-cut")
        _ = run_study.run_sequential_arm(b2, members, coalesce_projections=True, cache_mode="cold", run_projections=False)
        _ = run_study.run_multiparent_arm(b3_alias, members, cache_mode="cold", run_projections=False, write_member_aliases=True)
        _ = run_study.run_multiparent_arm(b3_noalias, members, cache_mode="cold", run_projections=False, write_member_aliases=False)

        for box, expected_state in ((b2, "accepted"), (b3_noalias, "indirect"), (b3_alias, "unknown")):
            with run_study.bind_box_context(box):
                auth = Authority(box["root"])
                ln, jr = pair_evidence.position(auth)
                self.assertEqual(pair_evidence.inclusion(auth, h1, ln, jr).state, expected_state)
                self.assertEqual(pair_evidence.inclusion(auth, h2, ln, jr).state, expected_state)

        with run_study.bind_box_context(b3_alias):
            auth3 = Authority(b3_alias["root"])
            with auth3.ledger() as ld:
                auth3.reconcile(ld)
            auth3.set_mode("paused")
            with auth3.ledger() as ld, self.assertRaises(Exception):
                writer_gc.select(auth3, ld, keep_days=0, now=time.time() + 864000)

        with run_study.bind_box_context(b3_cut) as (svc, _), mock.patch.object(commit_writer, "LEFT_OVER", 0):
            auth_c = Authority(b3_cut["root"])
            old_tip = auth_c.ref(LINE)
            cand = run_study._build_multiparent_candidate(auth_c, svc, old_tip, [h1, h2], ["Cut batch"])
            usual = Authority.command

            def half_kill(self_auth, *args, data=None, **kw):
                if args[0] != "update-ref" or JOURNAL not in (data or b"").decode():
                    return usual(self_auth, *args, data=data, **kw)
                changes = [ln.split() for ln in data.decode().splitlines() if ln.startswith(("create ", "update "))]
                for _, name, new_oid, *_ in changes[:2]:
                    usual(self_auth, "update-ref", name, new_oid)
                raise RuntimeError("cut mid-batch")

            with mock.patch.object(Authority, "command", half_kill), contextlib.suppress(RuntimeError):
                run_study._admit_multiparent_atomic(auth_c, svc, old_tip, cand, members, [], write_member_aliases=True)
            self.assertTrue((auth_c.directory / "step.json").is_file())
            with contextlib.redirect_stderr(io.StringIO()), auth_c.lock():
                pass
            self.assertEqual(auth_c.ref(LINE), cand)
            self.assertIsNotNone(run_study.batch_member_lookup(auth_c, f"land-candidate/{h1}"))
            self.assertIsNotNone(run_study.batch_member_lookup(auth_c, f"land-candidate/{h2}"))
            self.assertEqual(auth_c.read(auth_c.ref(JOURNAL))[0]["after"], cand)

    def test_06_saved_results_json_integrity(self) -> None:
        results_path = HERE / "results.json"
        self.assertTrue(results_path.is_file(), "results.json must exist")
        doc = json.loads(results_path.read_text())
        self.assertEqual(doc["schema"], "itl-watcher-topology-study/v1")
        self.assertEqual(doc["question"], "Q170")
        self.assertEqual(doc["studyBaseRevision"], "1fa29ed1da80d02498c9d7a94112c11c6bb689f0")
        self.assertTrue(doc["withinInlineProbeBudget300s"], f"studyElapsedSeconds={doc.get('studyElapsedSeconds')} exceeded 300s")
        self.assertLessEqual(doc["studyElapsedSeconds"], 300.0)
        self.assertIn("requiredInlineProbeSettings", doc["executionCaps"])
        self.assertIn("observedRuntimeEnvironment", doc["executionCaps"])
        self.assertEqual(doc["recommendation"]["decision"], "retain-current-two-parent-writer")
        self.assertEqual(len(doc["scenarios"]), 14)
        self.assertGreaterEqual(len(doc["requiredContractsBeforeAnyMultiParentImplementation"]), 6)
        self.assertTrue(doc["workloadModel24h"]["hypotheticalLowClustering24hMix"]["hypothetical"])

        for scen in doc["scenarios"]:
            for cm, block in scen["results"].items():
                self.assertTrue(
                    block["parity"]["expectedDispositionsMatched"],
                    f"{scen['scenario']} ({cm}) mismatched dispositions: {block['parity']}",
                )
                self.assertTrue(block["parity"]["arm1_vs_arm3_final_tree_equal"], scen["scenario"])
                self.assertTrue(block["parity"]["arm2_vs_arm3_post_landing_tree_equal"], scen["scenario"])

        by_id = {s["scenario"]: s for s in doc["scenarios"]}
        s01 = by_id["S01_singleton"]["results"]["cold"]
        self.assertEqual(s01["arm1"]["metrics"]["admission_commits_on_line"], 1)
        self.assertEqual(s01["arm1"]["metrics"]["projection_commits_on_line"], 1)
        s03 = by_id["S03_burst_3_overlapping"]["results"]["cold"]
        self.assertEqual(s03["arm1"]["metrics"]["projection_causal_because_counts"], [1, 1, 1])
        self.assertEqual(s03["arm2"]["metrics"]["projection_causal_because_counts"], [3])
        self.assertEqual(s03["arm3"]["metrics"]["projection_causal_because_counts"], [1])


if __name__ == "__main__":
    unittest.main()
