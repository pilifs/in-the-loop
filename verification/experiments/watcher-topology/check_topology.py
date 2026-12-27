#!/usr/bin/env python3
"""Fast isolated verification checks for the Q170 multi-parent watcher topology study.

Isolates HOME, XDG_*, TMPDIR, ITL_ORIGINALS_HOME, ITL_ORIGINALS_CACHE,
ITL_ORIGINALS_STORE, and Git/jj config to a disposable folder under
~/.cache/in-the-loop/ before importing or running any repository checks, and
enforces the python-case-seconds.json scratch-cache timing rule before any
--dry-run test selection check.
"""
from __future__ import annotations

import atexit
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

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

    def test_01_isolation_before_first_check(self) -> None:
        self.assertTrue(_ISOLATION_AUDIT["outsideTmp"])
        self.assertTrue(_ISOLATION_AUDIT["outsideCheckout"])
        self.assertTrue(_ISOLATION_AUDIT["liveHomeUntouched"])
        for var in (
            "HOME",
            "XDG_CONFIG_HOME",
            "XDG_STATE_HOME",
            "XDG_CACHE_HOME",
            "TMPDIR",
            "ITL_ORIGINALS_HOME",
            "ITL_ORIGINALS_CACHE",
        ):
            self.assertTrue(Path(os.environ[var]).resolve().is_relative_to(_SCRATCH), var)
        self.assertTrue(os.environ["ITL_ORIGINALS_STORE"].startswith(f"dir:{_SCRATCH}"))

    def test_02_scratch_cache_quick_test_dry_run_has_no_slow_tests(self) -> None:
        """Enforce rules.md scratch-cache rule: copy ONLY python-case-seconds.json and inspect --dry-run."""
        scratch_cache = _SCRATCH / "quick-selection-cache"
        itl_cache = scratch_cache / "in-the-loop"
        itl_cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        if run_study.HOST_CASE_SECONDS.is_file():
            shutil.copyfile(run_study.HOST_CASE_SECONDS, itl_cache / "python-case-seconds.json")
            self.assertEqual([p.name for p in itl_cache.iterdir()], ["python-case-seconds.json"])
        box = self.arena.instantiate("dryrun-selection")
        env = {**os.environ, "XDG_CACHE_HOME": str(scratch_cache)}
        done = subprocess.run(
            [
                sys.executable,
                "lib/tools/test_costs.py",
                "run",
                "--changed",
                "--from",
                self.arena.base_sha,
                "--dry-run",
            ],
            cwd=box["root"],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        combined = (done.stdout + "\n" + done.stderr).lower()
        self.assertNotIn("tier=proof", combined)
        self.assertNotIn("--slow", combined)

    def test_03_three_arm_burst_coalescing_and_tree_parity(self) -> None:
        from factory.landing.commit_writer import Authority, LINE

        def prep(box: dict[str, Path]):
            root = box["root"]
            tip = Authority(root).ref(LINE)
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
        # Arm 2 coalesces redundant renders compared to Arm 1 while keeping 2 standard 2-parent admissions.
        self.assertLess(
            cold["arm2"]["metrics"]["renderer_invocations_total"],
            cold["arm1"]["metrics"]["renderer_invocations_total"],
        )
        self.assertEqual(cold["arm2"]["metrics"]["admission_commits_on_line"], 2)
        self.assertEqual(cold["arm3"]["metrics"]["admission_commits_on_line"], 1)
        self.assertTrue(cold["arm3"]["dispositions"]["b1"]["lookup"])
        self.assertTrue(cold["arm3"]["dispositions"]["b2"]["lookup"])

    def test_04_authored_conflict_and_dependant_isolation(self) -> None:
        from factory.landing.commit_writer import Authority, LINE
        from factory.landing import writer_workspace

        def prep(box: dict[str, Path]):
            root = box["root"]
            c0 = Authority(root).ref(LINE)
            with run_study.bind_box_context(box) as (svc, _):
                l1 = run_study.make_commit_on(root, c0, "Line edit", writes={"src/shared.py": "VALUE = 'line'\n"})
                writer_workspace.land_candidate(svc, Authority(root), l1)
                writer_workspace.refresh(Authority(root))
            clean = run_study.make_commit_on(root, c0, "Clean", writes={"src/ok.py": "OK = 1\n"})
            bad = run_study.make_commit_on(root, c0, "Bad", writes={"src/shared.py": "VALUE = 'bad'\n"})
            dep = run_study.make_commit_on(root, bad, "Dep", writes={"src/dep.py": "DEP = 1\n"})
            return [
                run_study.ProducerMember("clean", clean, c0),
                run_study.ProducerMember("bad", bad, c0),
                run_study.ProducerMember("dep", dep, bad, depends_on=["bad"]),
            ], {}

        comp = run_study.compare_three_arms(self.arena, "unit_isolation", "Conflict + dependant isolation", prep)
        cold = comp["results"]["cold"]
        for arm in ("arm1", "arm2", "arm3"):
            disp = {k: v["state"] for k, v in cold[arm]["dispositions"].items()}
            self.assertEqual(
                disp,
                {"clean": "accepted", "bad": "refused", "dep": "isolated-dependant"},
                arm,
            )
        # Arm 3 had to rebuild after the failed multi-parent merge attempt.
        self.assertGreaterEqual(cold["arm3"]["metrics"]["rebuilds"], 1)
        self.assertTrue(cold["parity"]["arm1_vs_arm3_final_tree_equal"])

    def test_05_q130_second_parent_job_gap_and_reader_incompatibilities(self) -> None:
        from factory.landing.commit_writer import Authority, LINE
        from factory.landing import writer_workspace
        from factory.services import pair_evidence, writer_gc
        import time

        q130 = run_study.measure_second_parent_job_gap(self.arena)
        self.assertEqual(q130["fastForwardSingleParentControl"]["missedJobs"], [])
        self.assertEqual(
            q130["twoParentMergeArm1And2"]["missedJobs"],
            ["20261227-120000-q170-second-parent"],
        )
        self.assertEqual(
            q130["multiParentMergeArm3"]["missedJobs"],
            ["20261227-120000-q170-second-parent"],
        )

        # Direct fast check of pair_evidence.inclusion, Core Integration v1 parent rule, and writer_gc ref check.
        seed = self.arena.instantiate("fast-audit")
        with run_study.bind_box_context(seed) as (svc, _):
            Authority(seed["root"]).initialize(self.arena.base_sha, "fast-audit")
            c0 = Authority(seed["root"]).ref(LINE)
            l1 = run_study.make_commit_on(seed["root"], c0, "Line", writes={"src/fa_l.txt": "1\n"})
            writer_workspace.land_candidate(svc, Authority(seed["root"]), l1)
            writer_workspace.refresh(Authority(seed["root"]))
            h1 = run_study.make_commit_on(seed["root"], c0, "H1", writes={"src/fa_1.txt": "1\n"})
            h2 = run_study.make_commit_on(seed["root"], c0, "H2", writes={"src/fa_2.txt": "2\n"})
        members = [run_study.ProducerMember("h1", h1, c0), run_study.ProducerMember("h2", h2, c0)]
        b2 = self.arena.fork_prepared_box(seed, "fa-arm2")
        b3_alias = self.arena.fork_prepared_box(seed, "fa-arm3a")
        b3_noalias = self.arena.fork_prepared_box(seed, "fa-arm3n")
        out2 = run_study.run_sequential_arm(b2, members, coalesce_projections=True, cache_mode="cold")
        out3a = run_study.run_multiparent_arm(b3_alias, members, cache_mode="cold", write_member_aliases=True)
        _ = run_study.run_multiparent_arm(b3_noalias, members, cache_mode="cold", write_member_aliases=False)

        for box, expected_state in ((b2, "accepted"), (b3_noalias, "indirect"), (b3_alias, "unknown")):
            with run_study.bind_box_context(box):
                auth = Authority(box["root"])
                ln, jr = pair_evidence.position(auth)
                self.assertEqual(pair_evidence.inclusion(auth, h1, ln, jr).state, expected_state)
                self.assertEqual(pair_evidence.inclusion(auth, h2, ln, jr).state, expected_state)

        p2 = run_study.git_run(b2["root"], "show", "-s", "--format=%P", out2.member_dispositions["h2"]["after"]).split()
        p3 = run_study.git_run(b3_alias["root"], "show", "-s", "--format=%P", out3a.post_landing_line).split()
        self.assertEqual(len(p2), 2)
        self.assertEqual(len(p3), 3)

        with run_study.bind_box_context(b3_alias):
            auth3 = Authority(b3_alias["root"])
            with auth3.ledger() as ld:
                auth3.reconcile(ld)
            auth3.set_mode("paused")
            with auth3.ledger() as ld, self.assertRaises(Exception):
                writer_gc.select(auth3, ld, keep_days=0, now=time.time() + 864000)

    def test_06_saved_results_json_integrity(self) -> None:
        results_path = HERE / "results.json"
        self.assertTrue(results_path.is_file(), "results.json must exist")
        doc = json.loads(results_path.read_text())
        self.assertEqual(doc["schema"], "itl-watcher-topology-study/v1")
        self.assertEqual(doc["question"], "Q170")
        self.assertEqual(doc["studyBaseRevision"], "1fa29ed1da80d02498c9d7a94112c11c6bb689f0")
        self.assertEqual(doc["recommendation"]["decision"], "retain-current-two-parent-writer")
        self.assertEqual(len(doc["scenarios"]), 14)
        self.assertGreaterEqual(len(doc["requiredContractsBeforeAnyMultiParentImplementation"]), 6)
        by_id = {s["scenario"]: s for s in doc["scenarios"]}
        s10 = by_id["S10_structured_rule_merges_clean"]["results"]["cold"]
        self.assertTrue(s10["parity"]["arm1_vs_arm3_final_tree_equal"])
        for arm in ("arm1", "arm2", "arm3"):
            self.assertEqual(
                {k: v["state"] for k, v in s10[arm]["dispositions"].items()},
                {"structured-p1": "accepted", "structured-p2": "accepted"},
                arm,
            )
        s12 = by_id["S12_conflict_and_dependant_isolation"]["results"]["cold"]
        self.assertTrue(s12["parity"]["arm1_vs_arm3_final_tree_equal"])
        for arm in ("arm1", "arm2", "arm3"):
            self.assertEqual(
                {k: v["state"] for k, v in s12[arm]["dispositions"].items()},
                {
                    "c1-clean": "accepted",
                    "c2-authored-conflict": "refused",
                    "c3-dependant-of-c2": "isolated-dependant",
                    "c4-generated-conflict": "accepted",
                },
                arm,
            )


if __name__ == "__main__":
    unittest.main()
