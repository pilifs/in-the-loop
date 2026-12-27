#!/usr/bin/env python3
"""Tests of jobs/script_inventory.py, and of the inventory it wrote (verification/scripts.json).

  python3 jobs/test_script_inventory.py

The two controls the cleanup must not break are read from the repository as it is: every script of
verification/triage/ is run by a committed job, and the merged-PR qualification test loads the campaign's own
audit.py and qualify.py by putting their folder on the import path.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import script_inventory as inventory  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402


def pending_scripts(root):
    """The worker's own script changes await the post-admission projection."""
    sys.path.append(str(HERE.parent / "llm-dlc/tools"))
    from factory.briefs import queue_state
    from factory.landing.writer_workspace import LINE, configured
    import run_common

    authority = configured(root)
    if not authority or authority.mode()["mode"] != "active" or queue_state.watcher_root(root).resolve() == root.resolve():
        return set()
    parents = run_common.working_parents(root)
    if not parents:
        return set()
    shared = parents[0]
    if len(parents) > 1:
        # A private deletion already committed before the branches split still awaits the same projection.
        bases = authority.call("merge-base", "--all", "--octopus", *parents).decode().split()
        if len(bases) != 1:
            return set()
        shared, = bases
    base = authority.call("merge-base", authority.ref(LINE), shared).decode().strip()
    pending = set(authority.changes(base, shared))
    for parent in parents:
        if parent != shared:
            pending.difference_update(authority.changes(shared, parent))
    return pending


def check_totals(case, document):
    case.assertEqual({row["class"] for row in document["scripts"]} - set(inventory.CLASSES), set())
    totals = document["totals"]
    case.assertEqual((totals["unit"], sum(totals["byClass"].values())), ("scripts", totals["of"]))


class TheInventoryAsCommitted(unittest.TestCase):
    def test_every_script_under_verification_has_a_row_and_no_row_is_of_a_script_that_is_gone(self):
        listed = {row["script"] for row in json.loads((ROOT / "verification/scripts.json").read_text())["scripts"]}
        there = set(inventory.scripts(inventory.tracked(ROOT)))
        pending = pending_scripts(ROOT) if there != listed else set()
        self.assertEqual(there - pending, listed - pending, "a script was added or removed under verification/: run `python3 jobs/script_inventory.py --write`, "
                                        "read its row, and commit verification/scripts.md and verification/scripts.json with the change")

    @cost("tool")
    def test_only_the_private_addition_can_await_the_writer_projection(self):
        sys.path.append(str(HERE.parent / "llm-dlc/tools"))
        import test_commit_writer
        from unittest import mock

        f = test_commit_writer.Writer()
        f.setUp()
        self.addCleanup(f.tearDown)
        self.addCleanup(f.doCleanups)
        private = f.root.parent / "private"
        f.jj("workspace", "add", "--colocate", "--name", "private", "-r", f.base, str(private))
        folder = private / "verification"
        folder.mkdir()
        (folder / "new.py").write_text("print(1)")
        (folder / "scripts.json").write_text('{"scripts": []}')
        subprocess.run(["jj", "commit", "-m", "Add a script"], cwd=private, check=True, capture_output=True)
        self.assertIn("verification/new.py", inventory.scripts(inventory.tracked(private)))
        self.assertFalse(pending_scripts(f.root))
        with mock.patch.object(sys.modules[__name__], "ROOT", private):
            self.test_every_script_under_verification_has_a_row_and_no_row_is_of_a_script_that_is_gone()
            (folder / "scripts.json").write_text('{"scripts": [{"script": "verification/unrelated.py"}]}')
            with self.assertRaises(AssertionError):
                self.test_every_script_under_verification_has_a_row_and_no_row_is_of_a_script_that_is_gone()

        # A review merge can share a private addition or deletion. A difference on one parent alone is unresolved.
        import run_common
        shared, = run_common.working_parents(private)
        (folder / "scripts.json").write_text('{"scripts": []}')
        (folder / "later.py").write_text("print(2)")
        subprocess.run(["jj", "commit", "-m", "Add a second script"], cwd=private, check=True, capture_output=True)
        later, = run_common.working_parents(private)
        with mock.patch.object(run_common, "working_parents", return_value=[later, shared]):
            pending = pending_scripts(private)
            self.assertIn("verification/new.py", pending)
            self.assertNotIn("verification/later.py", pending)
        with mock.patch.object(run_common, "working_parents", return_value=[shared, f.base]):
            self.assertFalse(pending_scripts(private))

    def test_every_row_has_one_of_the_classes_and_the_totals_add_up(self):
        check_totals(self, json.loads((ROOT / "verification/scripts.json").read_text()))


CAMPAIGN = ["verification/merged-pr-links/audit.py", "verification/merged-pr-links/qualify.py"]
QUALIFICATION = "verification/test_merged_pr_qualification.py"


def check_imports(case, root):
    callers = inventory.text_callers(root, [QUALIFICATION], CAMPAIGN)
    for name in CAMPAIGN:
        case.assertEqual(callers[name]["tests"], [QUALIFICATION], "missing import of " + name)
        case.assertEqual(inventory.classify(name, [], callers[name])[0], "supported campaign replay")


class TheTwoControls(unittest.TestCase):
    def test_every_script_of_the_triage_folder_is_run_by_a_committed_job(self):
        names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "verification/triage").glob("*.sh"))
        self.assertEqual(len(names), 5)
        ran = inventory.job_callers(ROOT, names)
        self.assertEqual([name for name in names if not ran[name]], [])
        # A script whose only callers are committed jobs stays where their commands find it: it is not an orphan.
        self.assertEqual(inventory.classify(names[0], ran[names[0]], {"tests": [], "code": [], "pages": [], "records": []})[0], "historical-only tool")
        # And that is what the committed inventory says of each, or better.
        rows = {row["script"]: row for row in json.loads((ROOT / "verification/scripts.json").read_text())["scripts"]}
        self.assertEqual([name for name in names if rows[name]["class"] == "orphan candidate" or not rows[name]["jobs"]], [])

    def test_a_test_that_puts_a_campaigns_folder_on_the_import_path_is_a_caller_of_what_it_imports(self):
        check_imports(self, ROOT)


class AClass(unittest.TestCase):
    def test_follows_from_who_calls(self):
        none = {"tests": [], "code": [], "pages": [], "records": []}
        self.assertEqual(inventory.classify("verification/x/tool.py", [], none)[0], "orphan candidate")
        self.assertEqual(inventory.classify("verification/x/tool.py", [], {**none, "pages": ["verification/x/README.md"]})[0], "supported campaign replay")
        # A run's record shows the script was used and keeps nothing usable: historical, never supported.
        for record in ("verification/findings.md", "llm-dlc/loops/some-brief-results.md"):
            kind, why = inventory.classify("verification/x/tool.py", [], {**none, "records": [record]})
            self.assertEqual((kind, "record" in why), ("historical-only tool", True), record)
        ran = [{"job": "20260101-000000-j", "status": "passed", "sourceCommit": "abc"}]
        self.assertEqual(inventory.classify("verification/x/tool.py", ran, none)[0], "historical-only tool")
        self.assertEqual(inventory.replay_check(ran, none), {"kind": "job", "by": "20260101-000000-j", "at": "abc"})
        self.assertEqual(inventory.replay_check(ran, {**none, "tests": ["verification/x/test_tool.py"]})["kind"], "test")
        self.assertEqual(inventory.replay_check([{**ran[0], "status": "failed"}], none)["kind"], "none")
        self.assertEqual(inventory.classify("verification/x/test_tool.py", [], none)[0], "test")
        self.assertEqual(inventory.classify("verification/pipeline.py", [], none)[0], "compatibility entry point")
        self.assertEqual(inventory.classify("verification/layout.py", [], none)[0], "shared runner code")

    def test_is_no_stronger_than_the_callers_that_give_it(self):
        row = lambda script, kind="supported campaign replay", **more: {
            "script": script, "class": kind, "why": "", "jobs": 0, "tests": [], "code": [], "pagesCount": 0, "recordsCount": 0, **more}
        rows = inventory.settle([
            row("v/used.py", pagesCount=1), row("v/helper.py", code=["v/used.py"]), row("v/deep.py", code=["v/helper.py"]),
            row("v/outside.py", code=["examples/tools/build.py"]),
            row("v/old.py", "historical-only tool", jobs=2), row("v/old_helper.py", code=["v/old.py"]), row("v/old_ran.py", code=["v/old.py"], jobs=1),
            row("v/lost.py", "orphan candidate"), row("v/lost_helper.py", code=["v/lost.py"]),
            row("v/ring_a.py", code=["v/ring_b.py"]), row("v/ring_b.py", code=["v/ring_a.py"]),
        ])
        self.assertEqual({r["script"][2:-3]: r["class"].split()[0] for r in rows}, {
            "used": "supported", "helper": "supported", "deep": "supported", "outside": "supported",
            "old": "historical-only", "old_helper": "historical-only", "old_ran": "historical-only",
            "lost": "orphan", "lost_helper": "orphan", "ring_a": "orphan", "ring_b": "orphan"})
        why = {r["script"][2:-3]: r["why"] for r in rows}
        self.assertEqual((why["old_helper"], why["lost_helper"]), ("nothing but historical tools call it: it stays with them", "only orphan candidates call it"))
        self.assertIn("committed jobs ran it", why["old_ran"])

    def test_a_page_names_a_script_on_one_line_and_a_program_may_build_its_path_from_parts(self):
        names = ["verification/x/audit.py", "verification/y/audit.py"]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            write = lambda path, text: ((root / path).parent.mkdir(parents=True, exist_ok=True), (root / path).write_text(text))
            write("docs/far.md", "The campaign x is described here.\n\nElsewhere, some audit.py reads a tree.\n")
            write("docs/near.md", "Run `audit.py` of the campaign `y` to check it.\n")
            write("verification/x/README.md", "`audit.py` checks this folder.\n")
            write("tools/builds.py", "import os\nTOOL = os.path.join('verification', 'y', 'audit.py')\n")
            write("llm-dlc/loops/a-brief-results.md", "The run used verification/x/audit.py once.\n")
            callers = inventory.text_callers(root, ["docs/far.md", "docs/near.md", "verification/x/README.md", "tools/builds.py",
                                                    "llm-dlc/loops/a-brief-results.md"], names)
        self.assertEqual(callers["verification/x/audit.py"], {"tests": [], "code": [], "pages": ["verification/x/README.md"],
                                                              "records": ["llm-dlc/loops/a-brief-results.md"]})
        self.assertEqual(callers["verification/y/audit.py"], {"tests": [], "code": ["tools/builds.py"], "pages": ["docs/near.md"], "records": []})

    def test_a_job_calls_a_script_by_its_path_or_from_the_folder_its_step_runs_in(self):
        names = ["verification/x/tool.py", "verification/y/tool.py"]
        with tempfile.TemporaryDirectory() as d:
            jobs = Path(d) / "verification/jobs"
            jobs.mkdir(parents=True)
            (Path(d) / "verification/results").mkdir()
            spec = lambda n, **step: (jobs / f"2026010{n}-000000-j.json").write_text(json.dumps({"id": f"2026010{n}-000000-j", "steps": [step]}))
            spec(1, run="python3 verification/x/tool.py --all")
            spec(2, run="python3 tool.py", cwd="verification/y")
            spec(3, run="cd verification/y && python3 tool.py")
            spec(4, run="python3 tool.py")                                   # which one? neither is claimed
            ran = inventory.job_callers(Path(d), names)
            self.assertEqual({name: [j["job"][:8] for j in rows] for name, rows in ran.items()},
                             {"verification/x/tool.py": ["20260101"], "verification/y/tool.py": ["20260102", "20260103"]})


class GitFixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.git("init", "-q", "-b", "fixture")
        self.parents = []

    def git(self, *args):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                                       cwd=self.root, env=env, text=True).strip()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def pin(self, worker=None):
        where = ("-C", str(worker)) if worker else ()
        self.git(*where, "add", "-A")
        parents = ["-p", self.git(*where, "rev-parse", "HEAD")] if worker else self.parents
        commit = self.git(*where, "commit-tree", self.git(*where, "write-tree"), *parents, "-m", "fixture")
        self.git(*where, "update-ref", "HEAD", commit)
        if not worker:
            self.parents = ["-p", commit]
        return commit


class PinnedCallers(GitFixture):
    script = "verification/boxes/box_reader.py"

    def setUp(self):
        super().setUp()
        self.write(self.script, 'raise AssertionError("historical program ran")\n')

    def lookup(self, rev, script=None, status=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = inventory.main(["--callers", script or self.script, "--at", rev, "--json"], root=self.root)
        self.assertEqual(code, status, out.getvalue())
        return json.loads(out.getvalue())

    @cost("tool")
    def test_all_records_follow_the_commit_even_with_a_sparse_and_dirty_checkout(self):
        records = [f"llm-dlc/loops/record-{i}.md" for i in range(7)]
        for path in records[:6]:
            self.write(path, self.script)
        first = self.pin()
        self.write(records[6], self.script)
        seven = self.pin()
        expected = self.lookup(seven)
        self.assertEqual(expected["classifierSha256"], hashlib.sha256(Path(inventory.__file__).read_bytes()).hexdigest())
        self.assertEqual(expected["records"], records)
        self.assertEqual(expected["counts"], dict(records=7, pages=0, jobs=0, code=0, tests=0))
        self.assertEqual(expected["class"], "historical-only tool")
        published, = inventory.inventory(self.root)["scripts"]
        self.assertEqual(published["records"], records[:6])
        self.assertEqual(published["recordsCount"], 7)
        self.assertIn(records[6], inventory.caller_report(expected))
        self.write(records[6], "The reference changed.")
        changed = self.pin()
        (self.root / records[6]).unlink()
        removed = self.pin()
        self.git("replace", seven, removed)
        self.git("sparse-checkout", "set", "--no-cone", "/llm-dlc/")
        self.assertFalse((self.root / self.script).exists())
        self.write(records[0], "staged")
        self.git("add", records[0])
        self.write(records[0], "dirty")
        self.write("verification/jobs/untracked.json", "not JSON")
        index = (self.root / ".git/index").read_bytes()
        for rev in [first, changed, removed, "HEAD"]:
            answer = self.lookup(rev)
            self.assertEqual(answer["records"], records[:6])
            self.assertEqual(answer["commit"], removed if rev == "HEAD" else rev)
        self.assertEqual(self.lookup(seven), expected)
        self.assertEqual((self.root / ".git/index").read_bytes(), index)
        self.assertEqual((self.root / records[0]).read_text(), "dirty")
        self.assertFalse((self.root / self.script).exists())

    @cost("tool")
    def test_jobs_modes_imports_and_indirect_support_match_the_inventory(self):
        runner = "verification/boxes/box-run"
        helper = "verification/boxes/box_helper.py"
        self.write(runner, "exit 9\n")
        self.write(helper, "import box_reader\n")
        self.write("tests/test_boxes.py", "sys.path.append('verification/boxes')\nimport box_helper\n")
        self.write("verification/jobs/day/box.json", json.dumps({"id": "box", "steps": [
            {"cwd": "verification/boxes", "run": "./box-run"}, {"run": "cd verification/boxes && ./box-run"}]}))
        self.write("verification/results/2026/12/27/index.json", json.dumps({"results": [
            {"id": "box", "status": "passed", "sourceCommit": "a" * 40}]}))
        plain = self.pin()
        (self.root / runner).chmod(0o755)
        executable = self.pin()
        self.assertEqual(self.lookup(plain, runner, 1)["state"], "missing")
        for row in inventory.inventory(self.root)["scripts"]:
            answer = self.lookup(executable, row["script"])
            self.assertEqual({k: answer[k] for k in row}, row)
        job = self.lookup(executable, runner)
        self.assertEqual(job["class"], "historical-only tool")
        self.assertEqual(job["jobReferences"], [{"job": "box", "status": "passed", "sourceCommit": "a" * 40}])
        self.assertEqual(job["replayCheck"], {"kind": "job", "by": "box", "at": "a" * 40})
        self.assertEqual(self.lookup(executable, helper)["tests"], ["tests/test_boxes.py"])
        self.assertEqual(self.lookup(executable)["class"], "supported campaign replay")
        (self.root / "tests/test_alias.py").symlink_to("test_boxes.py")
        self.assertEqual(self.lookup(self.pin(), helper)["tests"], ["tests/test_boxes.py"])
        (self.root / "tests/test_boxes.py").unlink()
        unused = self.lookup(self.pin())
        self.assertEqual((unused["code"], unused["class"]), ([helper], "orphan candidate"))
        self.write("llm-dlc/loops/history.md", helper)
        self.assertEqual(self.lookup(self.pin())["class"], "historical-only tool")
        self.write("docs/current.md", helper)
        supported = self.lookup(self.pin())
        self.assertEqual((supported["class"], supported["pages"]), ("supported campaign replay", []))
        (self.root / runner).rename(self.root / (runner + "-moved"))
        moved = self.pin()
        self.assertEqual(self.lookup(moved, runner, 1)["state"], "missing")
        self.assertEqual(self.lookup(moved, runner + "-moved")["jobs"], 0)

    @cost("tool")
    def test_an_incomplete_lookup_never_claims_zero_matches(self):
        first = self.pin()
        empty = self.lookup(first)
        self.assertEqual((empty["state"], empty["class"], sum(empty["counts"].values())), ("complete", "orphan candidate", 0))
        self.assertEqual(self.lookup(first, "verification/absent.py", 1)["state"], "missing")
        self.write("verification/jobs/broken.json", "partial")
        broken = self.pin()
        self.assertIn("broken.json", self.lookup(broken, status=2)["reason"])
        self.write("verification/jobs/broken.json", json.dumps({"id": "fixture", "steps": []}))
        self.write("verification/results/index.json", '{"results":[null]}')
        self.assertIn("index.json", self.lookup(self.pin(), status=2)["reason"])
        self.git("read-tree", first)
        self.git("update-index", "--add", "--cacheinfo", "100644," + "b" * 40 + ",docs/unavailable.md")
        missing = self.git("commit-tree", self.git("write-tree", "--missing-ok"), "-m", "missing page blob")
        self.assertIn("unavailable.md", self.lookup(missing, status=2)["reason"])
        for rev in ("unavailable", broken, missing):
            answer = self.lookup(rev, status=2)
            self.assertEqual(answer["state"], "incomplete")
            self.assertNotIn("counts", answer)
            self.assertNotIn("class", answer)
        self.assertEqual(self.lookup(first), empty)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            inventory.main(["--callers", self.script, "--at", first, "--write"], root=self.root)
        self.assertFalse((self.root / "verification/scripts.json").exists())


class ScriptWorkflow(GitFixture):
    """Prospective checks on tiny repositories only. TheInventoryAsCommitted still governs the checkout."""

    def setUp(self):
        self.top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = {key: str(self.top / folder) for key, folder in (
            ("HOME", "home"), ("XDG_STATE_HOME", "state"), ("XDG_DATA_HOME", "data"), ("XDG_CACHE_HOME", "cache"),
            ("XDG_CONFIG_HOME", "config"), ("ITL_ORIGINALS_HOME", "archive"), ("ITL_ORIGINALS_CACHE", "list-cache"),
            ("ITL_TRANSFERS_HOME", "transfers"), ("TMPDIR", "tmp"))}
        for path in env.values():
            Path(path).mkdir()
        env.update(PATH=os.environ["PATH"], LANG="C.UTF-8", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", ITL_ORIGINALS_OFF="1", ITL_LANDING_RELAY="off", ITL_HOOKS="off")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        super().setUp()
        sys.path.append(str(ROOT / "llm-dlc/tools"))
        self.write("jobs/script_inventory.py", 'raise AssertionError("target code ran")\n')
        self.triage = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "verification/triage").glob("*.sh"))
        self.assertEqual(len(self.triage), 5)
        self.jobs = []
        for i, name in enumerate(self.triage):
            self.write(name, "exit 9\n")
            job = f"20260101-00000{i}-triage"
            self.jobs.append(f"verification/jobs/{job}.json")
            self.write(self.jobs[-1], json.dumps({"id": job, "steps": [{"run": "sh " + name}]}))
        for name in CAMPAIGN:
            self.write(name, 'raise AssertionError("target code ran")\n')
        self.write(QUALIFICATION, (ROOT / QUALIFICATION).read_text())

    def current(self, root):
        """The worker needs tracked paths, modes, jobs and one import site. No snapshot or writer state."""
        tracked = inventory.tracked(root)
        discovered = set(inventory.scripts(tracked))
        triage = sorted(p.relative_to(root).as_posix() for p in (root / "verification/triage").glob("*.sh"))
        self.assertEqual(len(triage), 5, "missing script in verification/triage")
        for path in [*triage, *CAMPAIGN, QUALIFICATION]:
            self.assertIn(path, discovered, "missing script " + path)
            self.assertTrue((root / path).is_file(), "missing source " + path)
        jobs = {Path(p).stem for p in tracked if p.startswith("verification/jobs/") and p.endswith(".json")}
        callers = inventory.job_callers(root, triage)
        for name in triage:
            ran = callers[name]
            self.assertTrue(jobs.intersection(r["job"] for r in ran), "missing committed job for " + name)
            self.assertEqual(inventory.classify(name, ran, {"tests": [], "code": [], "pages": [], "records": []})[0],
                             "historical-only tool")
        check_imports(self, root)
        return discovered

    @cost("tool")
    def test_the_source_checks_reject_a_missing_script_job_caller_or_import_without_a_pair(self):
        self.pin()
        self.current(self.root)
        wrong = json.loads((self.root / self.jobs[0]).read_bytes())
        wrong["steps"][0]["run"] = "sh " + self.triage[1]
        lost = (self.root / QUALIFICATION).read_text().replace("import qualify\n", "")
        for path, replacement, reason in ((self.triage[0], None, "missing script"),
                                          (CAMPAIGN[1], None, "missing script"),
                                          (self.jobs[0], json.dumps(wrong), "missing committed job"),
                                          (QUALIFICATION, lost, "missing import")):
            with self.subTest(path=path):
                if replacement is None:
                    (self.root / path).unlink()
                else:
                    self.write(path, replacement)
                self.git("add", "-A")
                with self.assertRaisesRegex(AssertionError, reason):
                    self.current(self.root)
                self.git("restore", "--staged", "--worktree", "--", path)
        # A job left on disk but dropped from the index cannot supply a committed caller.
        self.git("rm", "--cached", "--", self.jobs[0])
        with self.assertRaisesRegex(AssertionError, "missing committed job"):
            self.current(self.root)
        self.git("add", self.jobs[0])
        self.current(self.root)

    def admission(self, writer, name, revision):
        from factory.landing.commit_writer import LINE

        request = writer.request("commit/" + name, writer.ref(LINE), revision)
        answer = writer.admit(request["attempt"], lambda row, _: {"changedPaths": row["paths"]})
        self.assertEqual(answer["state"], "accepted")
        self.assertEqual(answer["after"], revision)
        return answer

    def select(self, writer):
        """Relay only the disposable writer's admissions to its own empty ITL journal."""
        from engine.python import itl_work
        from factory.landing import landing_record, landing_relay

        for args in (("init",), ("kinds", "update", "--by", "service:fixture")):
            subprocess.run(["itl", "work", *args], cwd=self.root, timeout=5, check=True, capture_output=True)
        work = itl_work.Work(self.root, by=landing_relay.RECORDER, attempts=1, timeout=5)
        self.assertTrue(landing_relay.installed(work))
        self.assertEqual(work.value(landing_relay.CURSOR), (None, 0))
        records = landing_relay.suffix(writer.command, writer.ref(landing_record.CHAIN), None, False)
        landing_relay.publish(work, records, 0)
        self.assertEqual(list(work.events(consumer="script-inventory")), [])
        with writer.ledger() as ledger:
            self.assertEqual(ledger.lookup(consumer="script-inventory", deliveries=True), [])

        def selected(name):
            row, = work.events(kind="CommitLanded", item="landing/commit/" + name)
            self.assertEqual(row["recorded"]["by"], landing_relay.RECORDER)
            return row["event"]["data"]["line"]

        with self.assertRaises(ValueError):
            selected("unknown")
        return selected("source"), selected("integrated")

    def snapshots(self, source, current, reference, expected, added, caller):
        """Only the snapshot check needs the complete render, once per selected input."""
        page, data = "verification/scripts.md", "verification/scripts.json"
        frozen = inventory.inventory_at(self.root, source)
        self.assertEqual(frozen.commit, source)
        self.assertEqual(frozen.tree, self.git("rev-parse", source + "^{tree}"))
        self.assertEqual(set(frozen.outputs), {page, data})

        def check(pair):
            self.assertEqual(set(pair), set(frozen.outputs))
            for path, content in pair.items():
                self.assertEqual(hashlib.sha256(content).hexdigest(), frozen.digests[path], path)
            document = json.loads(pair[data])
            check_totals(self, document)
            self.assertEqual(document["totals"]["of"], len(document["scripts"]))

        check(reference)
        self.assertEqual(reference, frozen.outputs)
        latest = inventory.inventory_at(self.root, current)
        self.assertEqual(latest.commit, current)
        self.assertEqual(latest.tree, self.git("rev-parse", "HEAD^{tree}"))
        rows = {r["script"]: r for r in json.loads(latest.outputs[data])["scripts"]}
        self.assertEqual(set(rows), expected)
        self.assertEqual(rows[added]["code"], [caller])
        for script in CAMPAIGN:
            self.assertEqual(rows[script]["tests"], [QUALIFICATION])
        for script, job in zip(self.triage, self.jobs, strict=True):
            self.assertEqual((rows[script]["jobs"], rows[script]["lastJob"]), (1, Path(job).stem))
            self.assertNotEqual(rows[script]["class"], "orphan candidate")

        # Damage copies in memory only. Both intact pairs have valid bytes at their own inputs.
        missing = json.loads(reference[data])
        missing["scripts"].pop()
        wrong = json.loads(reference[data])
        wrong["totals"]["of"] += 1
        for damage in (missing, wrong):
            with self.assertRaises(AssertionError):
                check({page: reference[page], data: (json.dumps(damage, indent=1) + "\n").encode()})
        with self.assertRaises(AssertionError):
            check({page: latest.outputs[page], data: reference[data]})
        with self.assertRaises(AssertionError):
            check({data: reference[data]})
        with self.assertRaises(inventory.InventoryError):
            inventory.inventory_at(self.root, "0" * 40)
        check(reference)

    def workflow(self, with_pair):
        from factory.landing.commit_writer import Authority
        from factory.rules import landings
        import writer_projections

        declaration = ".itl/events/landings.toml"
        self.write(declaration, (ROOT / declaration).read_text())
        writer = Authority(self.root)
        writer.initialize(self.pin(), "fixture")
        moved, tool = "verification/move.py", "verification/tool"
        self.write(moved, "pass\n")
        self.write(tool, "exit 9\n")
        source = self.pin()
        self.admission(writer, "source", source)
        # Only the reference run produces a pair. The worker starts from a separate checkout.
        reference = writer_projections.script_outputs(writer, source, self.top / "reference")
        if with_pair:
            for name, contents in reference.items():
                (self.root / name).write_bytes(contents)
        start = self.pin() if with_pair else source
        worker, review = self.top / "worker", self.top / "review"
        self.git("worktree", "add", "-q", "--detach", str(worker), start)
        self.write("parallel.txt", "independent edit\n")
        line = self.pin()
        self.admission(writer, "parallel", line)
        added, renamed, caller = "verification/added.py", "verification/renamed.py", "client.py"
        expected = set(self.triage + CAMPAIGN + [QUALIFICATION, moved])
        self.assertEqual(self.current(worker), expected)
        tip = start
        for edit, paths, new, gone in (
            (lambda: (worker / added).write_text("pass\n"), [added], [added], []),
            (lambda: (worker / tool).chmod(0o755), [tool], [tool], []),
            (lambda: (worker / moved).rename(worker / renamed), [moved, renamed], [renamed], [moved]),
            (lambda: (worker / caller).write_text(f'path = "{added}"\n'), [caller], [], []),
        ):
            edit()
            previous, tip = tip, self.pin(worker)
            self.assertEqual(sorted(writer.changes(previous, tip)), sorted(paths))
            expected = (expected - set(gone)) | set(new)
            self.assertEqual(self.current(worker), expected)
            # Compare today's request decisions without scheduling or delivering any work.
            event = {"before": previous, "after": tip, "evidence": {"changedPaths": paths}}
            self.assertEqual(landings.wanted(writer, event)[1], {"script-inventory"} if new else set())
        tree = self.git("merge-tree", "--write-tree", line, tip)
        merged = self.git("commit-tree", tree, "-p", line, "-p", tip, "-m", "review")
        self.git("worktree", "add", "-q", "--detach", str(review), merged)
        self.assertEqual(self.git("-C", str(review), "show", "-s", "--format=%P", "HEAD").split(), [line, tip])
        self.assertCountEqual(writer.changes(line, merged), [added, tool, moved, renamed, caller])
        self.assertEqual(self.current(review), expected)
        admission = self.admission(writer, "integrated", merged)
        self.assertEqual(landings.wanted(writer, admission)[1], {"script-inventory"})
        old, current = self.select(writer)
        self.assertEqual((old, current), (source, merged))
        self.git("switch", "-q", "--detach", current)
        self.assertEqual(self.current(self.root), expected)
        self.assertEqual(inventory.text_callers(self.root, [caller], [added])[added]["code"], [caller])

        # Demonstrate the mismatch the old membership assertion sees, independently of the worker checks.
        listed = {row["script"] for row in json.loads(reference["verification/scripts.json"])["scripts"]}
        self.assertEqual(listed - expected, {moved})
        self.assertEqual(expected - listed, {added, tool, renamed})
        self.snapshots(old, current, reference, expected, added, caller)
        for root in (worker, review, self.root):
            self.assertEqual(self.git("-C", str(root), "status", "--porcelain"), "")
            for name, contents in reference.items():
                path = root / name
                self.assertEqual(path.read_bytes() if path.exists() else None, contents if with_pair else None)

    @cost("tool")
    @unittest.skipUnless(shutil.which("itl"), "needs the local ITL client")
    def test_worker_and_two_parent_review_with_an_older_snapshot(self):
        self.workflow(True)

    @cost("tool")
    @unittest.skipUnless(shutil.which("itl"), "needs the local ITL client")
    def test_worker_and_two_parent_review_without_a_snapshot(self):
        self.workflow(False)


if __name__ == "__main__":
    unittest.main()
