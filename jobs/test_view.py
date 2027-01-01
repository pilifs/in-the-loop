#!/usr/bin/env python3
"""Tests of the lifecycle view (`jobs/pipeline.py view`, itl-job-lifecycle/v1): every job with one state and its
reason, read by the keepers in place of lines of text. Each in a throwaway repository.

  python3 jobs/test_view.py
"""

import contextlib
import io
import json
import shutil
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import test_formats  # noqa: E402
from test_formats import DESCRIPTION, Repo  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

del test_formats   # its tests are its own: only the helper is used here


class TheRunnersOwnCode(unittest.TestCase):
    @cost("tool")
    def test_an_edit_under_way_in_any_file_of_it_is_not_a_landing(self):
        import pipeline
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True, capture_output=True)
            mine = ["jobs/pipeline.py", *(f"llm-dlc/tools/{name}" for name in pipeline.RUNNER_TOOLS)]
            for rel in (*mine, "jobs/test_helper.py", "llm-dlc/tools/another.py"):
                (Path(tmp) / rel).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / rel).write_text("1\n")
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "The code")
            (Path(tmp) / "llm-dlc/tools/another.py").write_text("2\n")
            self.assertIs(pipeline.code_committed(tmp), True)
            for rel in mine:
                (Path(tmp) / rel).write_text("2\n")
                self.assertIs(pipeline.code_committed(tmp), False, rel)
                (Path(tmp) / rel).write_text("1\n")
            for old, new in (("test_helper.py", "helper.py"), ("pipeline.py", "test_pipeline.py")):
                git("mv", f"jobs/{old}", f"jobs/{new}")
                self.assertIs(pipeline.code_committed(tmp), False, (old, new))
                git("mv", f"jobs/{new}", f"jobs/{old}")
            self.assertIs(pipeline.code_committed(tmp), True)


class CollectorAncestry(unittest.TestCase):
    def test_interrupted_output_install_retries_without_a_false_local_edit(self):
        import pipeline
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root, state = Path(tmp) / "checkout", Path(tmp) / "state"
            root.mkdir()
            script, target = root / "script", root / "target"
            script.write_bytes(b"old")
            script.chmod(0o751)
            target.write_bytes(b"old")
            (root / "link").symlink_to("target")
            src = state / "results/trial"
            (src / "outputs").mkdir(parents=True)
            outputs = []
            for name in ("script", "new", "link"):
                (src / "outputs" / name).write_bytes(b"complete")
                outputs.append(dict(path=name, change="added" if name == "new" else "modified"))
            (src / "result.json").write_text(json.dumps(dict(id="trial", status="passed", sourceCommit="a" * 40,
                                                            outputs=outputs, attention=[], summary="done")))
            args = SimpleNamespace(ids=["trial"], json=False, keep_staged=True)
            config = {"runner": dict(state_dir=state, disk_mode="off", keep_workdirs="always")}
            with (mock.patch.dict(os.environ, ITL_EVENT_CLI=""), mock.patch.object(pipeline, "ROOT", root),
                  mock.patch.object(pipeline, "originals", return_value=None), contextlib.redirect_stdout(None),
                  mock.patch.object(pipeline, "show", side_effect=lambda _, name: None if name == "new" else b"old"),
                  mock.patch.object(pipeline, "collected_not_committed", return_value=[]),
                  mock.patch.object(pipeline, "write_index"), mock.patch.object(pipeline, "regenerate", return_value=[]),
                  mock.patch.object(pipeline.held_back, "generated", return_value=[])):
                with mock.patch.object(Path, "replace", side_effect=InterruptedError), self.assertRaises(InterruptedError):
                    pipeline.collect_locked(args, config, [])
                self.assertEqual(script.read_bytes(), b"old")
                self.assertEqual(pipeline.collect_locked(args, config, []), 0)
            self.assertEqual((script.read_bytes(), script.stat().st_mode & 0o777), (b"complete", 0o751))
            self.assertEqual((root / "new").stat().st_mode, target.stat().st_mode)
            self.assertTrue((root / "link").is_symlink())
            self.assertEqual(target.read_bytes(), b"old")
            receipt = json.loads((pipeline.layout.find_result(root, "trial") / "result.json").read_text())["collected"]
            self.assertEqual((receipt["applied"], receipt["conflicts"]), (["script", "new"], ["link"]))

    def test_released_claim_does_not_hide_a_finished_job_or_mask_a_broken_state_directory(self):
        import pipeline
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            gone, held = directory / "finished", directory / "running"
            held.write_text('{"pid": 42}')
            with mock.patch.object(Path, "iterdir", return_value=iter([gone, held])):
                self.assertEqual(pipeline.live_claims(directory), {"running": {"pid": 42}})
            with mock.patch.object(Path, "read_text", side_effect=PermissionError("unreadable")):
                with self.assertRaises(PermissionError):
                    pipeline.live_claims(directory)
            gone.symlink_to(directory / "missing")
            with self.assertRaises(FileNotFoundError):
                pipeline.live_claims(directory)


    def test_wait_for_collection_requires_admission_even_after_a_successful_finish(self):
        import pipeline
        import io
        from contextlib import redirect_stdout
        from types import SimpleNamespace
        args = SimpleNamespace(collected=["one"], timeout=0, json=True)
        def observe(state, idle=False, **result):
            view = dict(idle=idle, jobs=[dict(id="one", state=state, result=result)])
            with (mock.patch.object(pipeline, "view_of", return_value=view),
                  mock.patch.object(pipeline, "request_collection", return_value=True) as ask,
                  redirect_stdout(io.StringIO()) as text):
                code = pipeline.wait_for_collection(args)
            self.assertEqual(ask.called, state == "finished" and idle is not None)
            return code, json.loads(text.getvalue())
        for where in ("staged", "staged-elsewhere"):
            code, doc = observe("finished", where=where, status="passed", finishedAt=pipeline.iso(pipeline.now()))
            self.assertEqual((code, doc["outcome"]), (3, "timeout"))
            self.assertTrue(doc["jobs"][0]["windowEndsBy"])
        self.assertEqual(observe("held")[0], 5)
        self.assertEqual(observe("superseded")[0], 5)
        self.assertEqual(observe("finished", idle=None)[0], 4)
        self.assertEqual(observe("recorded-elsewhere", admission="pending-collection")[0], 3)
        self.assertEqual(observe("recorded-elsewhere", admission="canonical", status="failed")[0], 0)
        with mock.patch.object(pipeline.layout, "find_result", return_value=Path("fixture")):
            with mock.patch.object(pipeline, "admitted_receipts", return_value={}):
                self.assertEqual(observe("collected", status="passed")[0], 3)
            with mock.patch.object(pipeline, "admitted_receipts", return_value={"one": b'{"id":"one","status":"passed"}'}):
                self.assertEqual(observe("collected", status="passed")[0], 0)
                self.assertEqual(observe("collected", status="failed")[0], 4)

    def test_reversing_scratch_heads_cannot_replace_the_admitted_receipt(self):
        import pipeline
        job = "20261209-010203-fixture"
        admitted, sibling = "b"*40, "a"*40
        raw = {admitted:json.dumps({"id":job,"status":"passed","outputs":[]}).encode(),
               sibling:json.dumps({"id":job,"status":"failed","outputs":[]}).encode()}
        cached = {admitted:{job},sibling:{job}}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pipeline,"ROOT",Path(tmp)), \
                mock.patch.object(pipeline,"canonical_result_tip",return_value=admitted), \
                mock.patch.dict(pipeline._RECORDED,cached,clear=True), \
                mock.patch.object(pipeline,"show",side_effect=lambda sha,path:raw[sha]):
            for heads in ([sibling,admitted],[admitted,sibling]):
                listed = subprocess.CompletedProcess([],0,"\n".join(heads),"")
                with mock.patch.object(pipeline,"run_quiet",return_value=listed):
                    choice = pipeline.recorded_on_heads()[job]
                result = pipeline.corroborate_result(job,choice,admitted)
                self.assertEqual((choice,result["admission"],result["status"]),(admitted,"canonical","passed"))
            other = pipeline.corroborate_result(job,sibling,admitted)
            self.assertEqual(other["admission"],"pending-collection")
            self.assertNotEqual(result["receiptSha256"],other["receiptSha256"])
            raw[sibling]=json.dumps({"id":"different","status":"passed"}).encode()
            self.assertIn("does not identify",pipeline.corroborate_result(job,sibling,admitted)["problem"])

    def test_jj_root_commit_is_never_returned_as_default_queue_or_recorded_head(self):
        import pipeline
        valid, sibling = "a" * 40, "b" * 40
        zero = pipeline.JJ_ROOT_COMMIT
        seen_revsets = []

        def fake_jj(cmd, cwd=None):
            revset = cmd[cmd.index("-r") + 1]
            seen_revsets.append(revset)
            if revset.startswith("@-"):
                return subprocess.CompletedProcess(cmd, 0, zero + "\n", "")
            if revset.startswith("parents(working_copies())"):
                return subprocess.CompletedProcess(cmd, 0, f"{zero}\n{sibling}\n{valid}\n", "")
            if revset.startswith("visible_heads()"):
                return subprocess.CompletedProcess(cmd, 0, f"{zero} zzzzzzzz\n{sibling} bbbbbbbb\n", "")
            raise AssertionError(f"unexpected revset {revset}")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".jj").mkdir()
            with mock.patch.object(pipeline, "ROOT", root), \
                    mock.patch.object(pipeline.shutil, "which", return_value="/usr/bin/jj"), \
                    mock.patch.object(pipeline, "run_quiet", side_effect=fake_jj), \
                    mock.patch.object(pipeline, "git", return_value=subprocess.CompletedProcess([], 0, valid + "\n", "")), \
                    mock.patch.object(pipeline, "canonical_result_tip", return_value=None), \
                    mock.patch.dict(pipeline._RECORDED, {sibling: {"20261215-000000-a"}}, clear=True):
                self.assertEqual(pipeline.default_rev(), valid)
                self.assertEqual(pipeline.queue_revs(), [valid, sibling])
                self.assertEqual(pipeline.recorded_on_heads(), {"20261215-000000-a": sibling})
        self.assertEqual(seen_revsets, [
            "@- ~ root()",
            "@- ~ root()",
            "parents(working_copies()) ~ root()",
            "visible_heads() ~ root()",
        ])


class ResultsTreeCache(unittest.TestCase):
    def setUp(self):
        import pipeline
        self.p = pipeline
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = self.root / "verification/.state"
        (self.state / "results").mkdir(parents=True)
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.enterContext(mock.patch.object(pipeline, "repo_store", return_value=None))
        self.enterContext(mock.patch.object(pipeline, "workspace_elsewhere", return_value=None))
        for name in ("_RECORDED", "_CHANGE_OF", "_RESULT_TREE"):
            self.enterContext(mock.patch.object(pipeline, name, {}, create=True))
        self.canonical = "f" * 40
        self.other = "b" * 40
        self.jobs = ["20261220-001122-flat", "20261220-001123-sharded"]
        self.trees = {self.canonical: "1"*40, self.other: "1"*40}
        self.visible = [self.other]
        self.enterContext(mock.patch.object(pipeline, "canonical_result_tip", side_effect=lambda: self.canonical))
        self.enterContext(mock.patch.object(pipeline, "run_quiet", side_effect=lambda *a, **k:
                          subprocess.CompletedProcess([], 0, "\n".join(self.visible), "")))
        self.listings = []
        self.enterContext(mock.patch.object(pipeline, "git", side_effect=self.list_tree))
        self.lookup = self.enterContext(mock.patch.object(pipeline.subprocess, "run", side_effect=self.tree_ids))

    def list_tree(self, *args, **kwargs):
        self.assertEqual(args[0], "ls-tree")
        self.listings.append(args[3])
        paths = [self.p.layout.result_rel(job, shape) + "/result.json"
                 for job, shape in zip(self.jobs, ("flat", "shards"))]
        return subprocess.CompletedProcess([], 0, "\n".join(paths), "")

    def tree_ids(self, cmd, **kwargs):
        self.assertEqual(cmd[:2], ["git", "cat-file"])
        result = "".join(f"tree {self.trees[line.split(':')[0]]}\n" for line in kwargs["input"].splitlines())
        return subprocess.CompletedProcess(cmd, 0, result, "")

    def cold_process(self):
        self.p._RECORDED.clear()
        self.p._RESULT_TREE.clear()

    def test_runner_recognises_both_layouts_and_recomputes_ownership_on_each_scan(self):
        old = self.state / "recorded-heads-cache.json"
        old.write_bytes(b"old cache")
        runner = mock.Mock(state=self.state, told_elsewhere=set(self.jobs))
        self.assertEqual(self.p.Runner.done_ids(runner), set(self.jobs))
        self.assertEqual(self.listings, [self.canonical])
        self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
        self.canonical, self.visible = self.other, [self.canonical]
        self.cold_process()
        self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.other))
        self.assertEqual(len(self.listings), 1)
        self.assertEqual(old.read_bytes(), b"old cache")
        self.assertEqual(json.loads(self.p._recorded_cache_path().read_text()), {"1"*40: self.jobs})
        for i in range(20):
            head = f"{i + 10:040x}"
            self.visible = [head]
            self.trees[head] = "1"*40
            self.assertEqual(self.p.Runner.done_ids(runner), set(self.jobs))
        self.assertEqual(len(self.listings), 1)
        self.assertEqual(set(self.p._RECORDED), {head, self.canonical})
        self.assertEqual(set(self.p._RESULT_TREE), {head, self.canonical})

    def test_keep_visible_trees_at_capacity_without_rewriting_on_the_next_warm_read(self):
        cache = self.p._recorded_cache_path()
        cache.write_text(json.dumps({"1"*40: self.jobs, "2"*40: [], "3"*40: []}))
        self.trees[self.other] = "4"*40
        with mock.patch.object(self.p, "_RECORDED_CACHE_LIMIT", 3):
            self.p.recorded_on_heads()
            saved = json.loads(cache.read_text())
            self.assertEqual(len(saved), 3)
            self.assertIn("1"*40, saved)
            self.assertIn("4"*40, saved)
            self.cold_process()
            with mock.patch.object(self.p, "_save_recorded_cache") as save:
                self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
                save.assert_not_called()
            self.assertEqual(self.listings, [self.other])
            self.visible += ["c"*40, "d"*40]
            self.trees.update({"c"*40: "5"*40, "d"*40: "6"*40})
            self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
            self.assertEqual(len(json.loads(cache.read_text())), 3)
            self.assertIn("d"*40, self.p._RECORDED)

    def test_successive_evictions_keep_the_last_visible_tree_and_then_reuse_it(self):
        cache = self.p._recorded_cache_path()
        cache.write_text(json.dumps({"1"*40: self.jobs, "2"*40: [], "3"*40: []}))
        with mock.patch.object(self.p, "_RECORDED_CACHE_LIMIT", 3):
            for tree, retained in (("4", "2"), ("5", "4"), ("6", "5")):
                self.cold_process()
                self.trees[self.other] = tree*40
                self.p.recorded_on_heads()
                self.assertEqual(list(json.loads(cache.read_text())), ["1"*40, tree*40, retained*40])

            # A returning tree needs neither a fresh listing nor a rewrite.
            self.cold_process()
            self.listings.clear()
            self.trees[self.other] = "5"*40
            with mock.patch.object(self.p, "_save_recorded_cache") as save:
                self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
                save.assert_not_called()
            self.assertEqual(self.listings, [])

    def test_failed_cache_save_preserves_the_previous_cache_and_unrelated_files(self):
        cache = self.p._recorded_cache_path()
        cache.write_bytes(b"previous")
        other = cache.with_name(f".{cache.name}.{os.getpid()}.tmp")
        other.write_bytes(b"another save")
        with mock.patch.object(self.p.os, "replace", side_effect=OSError("disk full")) as replace:
            self.p._save_recorded_cache(cache, {"1"*40: self.jobs})
        replace.assert_called_once()
        self.assertEqual(cache.read_bytes(), b"previous")
        self.assertEqual(other.read_bytes(), b"another save")
        self.assertEqual(list(cache.parent.glob("*.tmp")), [other])

    def test_unavailable_or_partial_tree_lookup_falls_back_and_failed_listings_are_retried(self):
        self.lookup.side_effect = [OSError("unavailable"), subprocess.CompletedProcess([], 0, "bad\n", "")]
        self.visible = []
        self.p.git.side_effect = [subprocess.CompletedProcess([], 1, "", "missing")]
        self.assertEqual(self.p.recorded_on_heads(), {})
        self.assertNotIn(self.canonical, self.p._RECORDED)
        self.p.git.side_effect = self.list_tree
        self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
        self.assertFalse(self.p._recorded_cache_path().exists())
        self.cold_process()
        self.lookup.side_effect = self.tree_ids
        self.p._recorded_cache_path().write_text(json.dumps({"1"*40: [{}]}))
        self.assertEqual(self.p.recorded_on_heads(), dict.fromkeys(self.jobs, self.canonical))
        self.assertEqual(self.listings, [self.canonical, self.canonical])


class View(unittest.TestCase):
    def repo(self, **runner):
        repo = Repo(**runner)
        self.addCleanup(repo.close)
        return repo

    def view(self, repo, *args, check=True):
        proc = repo.pipeline("view", "--rev", "HEAD", *args, check=check)
        return json.loads(proc.stdout), proc.returncode


class AJobsSubmissionTime(View):
    """An id is stable, so the time it begins with is when its request was first written: when the job was submitted
    is said beside it (the pin job `20261201-170000-...` was submitted at 19:33Z on 2026-12-02)."""

    def check_dates(self, today, reused, submitted, view, status, report, listed):
        made = f"{reused[:4]}-{reused[4:6]}-{reused[6:8]}"
        rows = {j["id"]: j for j in view["jobs"]}
        self.assertEqual(rows[reused]["submittedAt"], "2031-12-02T19:33:10+00:00")
        self.assertEqual(rows[today]["submittedAt"], submitted)
        self.assertEqual(list(rows[reused])[:2], ["id", "submittedAt"])
        self.assertIn(f"{reused}  Made again from an earlier request  (submitted 2031-12-02 19:33Z, under an id of {made})", status)
        self.assertNotIn("Submitted when its id says  (submitted", status)
        self.assertIn(f"), submitted 2031-12-02 19:33Z, under an id of {made}\n", report)
        self.assertRegex(report, rf"`{today}` Submitted when its id says: .*\), submitted \d{{4}}-\d\d-\d\d \d\d:\d\dZ?\n")
        self.assertEqual({r["id"]: r["submittedAt"] for r in listed["results"]},
                         {today: submitted, reused: "2031-12-02T19:33:10+00:00"})

    def test_mock_submission_dates(self):
        from types import SimpleNamespace
        import pipeline

        today, reused = "20311202-090000-first", "20311201-090000-second"
        at = "2031-12-02T09:00:00+00:00"
        jobs, receipts = [], []
        for ident, title, when in ((today, "Submitted when its id says", at),
                                   (reused, "Made again from an earlier request", "2031-12-02T19:33:10+00:00")):
            spec = dict(title=title, submitted={"at": when})
            jobs.append({**pipeline.submission_fields(ident, spec), **spec, "state": "queued"})
            receipts.append(dict(id=ident, title=title, job={"spec": spec}, status="passed", summary="done",
                                 steps=[], attention=[], outputs=[], operationalReasons=[], sourceCommit="a" * 40, finishedAt=when))
        view = dict(jobs=jobs, snapshot={"revision": "a" * 40})
        status = "\n".join(pipeline.legacy_rows(view)["pending"])

        def render(fmt):
            out = io.StringIO()
            with mock.patch.object(pipeline, "load_results", return_value=receipts), contextlib.redirect_stdout(out):
                self.assertEqual(pipeline.cmd_report(SimpleNamespace(format=fmt, ids=[])), 0)
            return out.getvalue()

        self.check_dates(today, reused, at, view, status, render("markdown"), json.loads(render("json")))
        self.assertEqual(pipeline.submitted_note(today, None), "")
        self.assertEqual(pipeline.submitted_note(today, {"at": "2031-12-01T23:30:00-03:00"}), "submitted 2031-12-02 02:30Z")

    @cost("tool")
    def test_is_beside_its_id_in_the_view_the_status_and_the_report(self):
        repo = self.repo()
        today = repo.submit2("Submitted when its id says", "build", "--run", "true")
        reused = repo.submit2("Made again from an earlier request", "build", "--run", "true")
        job = repo.job(reused)
        job["submitted"]["at"] = "2031-12-02T19:33:10+00:00"
        repo.job_path(reused).write_text(json.dumps(job, indent=2) + "\n")
        revision = repo.commit("jobs")
        # Compare against the submitted revision, even if collection changes the working files.
        original = subprocess.check_output(["git", "show", f"{revision}:{repo.job_rel(today)}"], cwd=repo.dir)
        view, _ = self.view(repo)
        status = repo.pipeline("status", "--rev", "HEAD").stdout
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        self.check_dates(today, reused, json.loads(original)["submitted"]["at"], view, status,
                         repo.pipeline("report").stdout, json.loads(repo.pipeline("report", "--format", "json").stdout))


class EveryJobHasOneStateAndItsReason(View):
    def test_mock_domain_landings(self):
        import brief_source

        from factory.base import brief_record

        def reported(phase, status):
            rev = "a" * 40
            doc = dict(schema=brief_record.DELIVERY_SCHEMA, briefId="first",
                       results=dict(status=status, resultRevision=rev),
                       runs=[dict(phase=phase, status="established", landedRevision=rev)])
            text = f"{brief_record.DEL_START}\n```json\n{json.dumps(doc)}\n```\n{brief_record.DEL_END}"
            return brief_source.recorded(text, "first")

        self.assertIsNone(reported("setup", "completed"))
        self.assertIsNone(reported("domain", "failed"))
        self.assertEqual(reported("domain", "completed-with-caveats"), "a" * 40)

        # One landing is on another branch. The merge is the first tree containing both.
        history = {"before": (), "submitted": ("before",), "partial": ("submitted",),
                   "unrelated": ("before",), "merge": ("partial", "unrelated"), "later": ("merge",)}

        def ancestor(earlier, later):
            return earlier == later or any(ancestor(earlier, parent) for parent in history[later])

        def results(commit):
            self.assertNotEqual(commit, "before")
            return None if commit == "submitted" else ("submitted", "unrelated")

        def choose(changes):
            return brief_source.first_ready(changes, "submitted", results, ancestor)

        self.assertIsNone(choose(["before", "submitted", "partial"]))
        self.assertEqual(choose(["before", "submitted", "partial", "merge", "later"]), "merge")

    # guards: esc-762ebb99263b49c9a03e3739974064a1
    @cost("tool")
    def test_both_job_formats_wait_for_all_domain_landings_and_share_one_frozen_source(self):
        import pipeline
        sys.path.append(str(HERE.parent / "llm-dlc/tools"))
        from factory.briefs import durable_brief, queue_settings

        repo = self.repo()
        state = repo.dir / "verification/.state"
        runner = pipeline.Runner({"runner": {"state_dir": state}}, isolation="none")
        runner.done_ids = set  # No completed jobs, no scan of other workspaces.
        folder = repo.dir / "briefs/accepted"
        folder.mkdir(parents=True)
        names = ["first", "second"]
        settings = dict(queue_settings.DEFAULTS, kind="product", setup="none", proofMode="single-parent",
                        prompt="aspirational-product")

        def record(name, revision, status="completed", phase="domain"):
            doc = durable_brief.build(brief_id=name, body="# Sample\n", flat_settings=settings,
                                      origins={k: "entry" for k in settings})
            doc["delivery"]["results"].update(status=status, resultRevision=revision)
            doc["delivery"]["runs"] = [dict(phase=phase, runId=name, status="established", landedRevision=revision)]
            (folder / f"{name}.md").write_text(durable_brief.render(doc))

        files = repo.dir / "verification/jobs"
        files.mkdir(exist_ok=True)
        ids = set()
        for suffix, fields in (("old", {"schema": "verification-job/v1", "capabilities": ["B11"]}),
                               ("new", {"schema": "itl-job/v2", "purpose": "verify"})):
            ident = f"20261224-010000-{suffix}"
            ids.add(ident)
            job = dict(fields, id=ident, title="test", description=DESCRIPTION, links={"afterBriefs": names}, priority=-1,
                       steps=[{"name": "stand-in", "run": "true"}], resources={"cpus": 1, "memory": "256M", "duration": "1m"})
            pipeline.stamp_format(job)
            self.assertEqual(job["format"], 13)
            self.assertFalse(pipeline.validate(job, "job.schema.json"))
            self.assertTrue(pipeline.job_problems(dict(job, links={"afterBriefs": ["../bad"]})))
            self.assertTrue(pipeline.job_problems(dict(job, revision="HEAD")))
            (files / (ident + ".json")).write_text(json.dumps(job))

        def pending(rev):
            return runner.pending([rev], ids)

        with mock.patch.object(pipeline, "ROOT", repo.dir):
            jobs = repo.commit("queue")
            self.assertEqual(pending(jobs), [])
            self.assertEqual(set(runner.held), ids)
            view, code = self.view(repo)
            self.assertEqual(code, 0)
            self.assertEqual({(j["state"], j["source"]) for j in view["jobs"]}, {("waiting", None)})
            record("second", jobs, status="completed-with-caveats")
            partial = repo.commit("second landed first")
            self.assertEqual(pending(partial), [])
            for revision, status, phase in ((partial, "completed", "setup"), (partial, "failed", "domain"),
                                            ("f" * 40, "completed", "domain")):
                record("first", revision, status=status, phase=phase)
                self.assertEqual(pending(repo.commit("still waiting")), [])
            record("first", partial)
            self.assertEqual(pending(jobs), [])  # the working copy cannot release them
            ready = repo.commit("both landed")
            self.assertEqual(len(pending(ready)), 2)
            # The proof work can enter the queue's history through a merge.
            merged = subprocess.check_output(
                ["git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                 "commit-tree", ready + "^{tree}", "-p", jobs, "-p", ready, "-m", "merge"],
                cwd=repo.dir, text=True).strip()
            self.assertEqual({source for _, _, source in pending(merged)}, {merged})
            (repo.dir / "checker").write_text("later edits")
            later = repo.commit("unrelated change")
            self.assertEqual({source for _, _, source in pending(later)}, {ready})
            self.assertEqual(runner.pending([later], ids, 0), [])

    def test_project_job_checks_its_frozen_inputs_before_starting(self):
        import project_inputs
        repo = self.repo()
        case = Path("verification/projects/fixture")
        adapter = case / "adapters/observer.py"
        root = repo.dir
        (root / adapter).parent.mkdir(parents=True)
        (root / adapter).write_text("value = 1\n")
        for name in ("comparison.json", "handoff.json"):
            (root / case / name).write_text("{}")
        (root / case / "plan.json").write_text(json.dumps({"route": {"kind": "public-comparison", "asset": str(case)}}))
        tools = root / "llm-dlc/tools"
        tools.mkdir(parents=True, exist_ok=True)
        for name in ("project_worker.py", "project_evidence.py", "project_reuse.py", "case_helpers.py"):
            (tools / name).write_text("print('worker started')\n")
        rows = project_inputs.checkout(root, root / case)
        key = project_inputs.work_key(rows)
        for title, change in (("Unchanged registration", "unchanged"), ("Changed adapter", "changed"),
                              ("Missing registered adapter", "missing")):
            if change == "changed":
                (root / adapter).write_text("value = 2\n")
            if change == "missing":
                (root / adapter).unlink()
            ident = repo.submit2(title, "test", "--run", f"python3 llm-dlc/tools/project_worker.py {case} {key}")
            path = repo.job_path(ident)
            job = repo.job(ident)
            job["projectWork"] = {"directory": str(case), "key": key, "inputs": dict(rows)}
            job["format"] = 6
            path.write_text(json.dumps(job))
            repo.commit(title)
        view, _ = self.view(repo)
        states = {j["title"]: (j["state"], j["why"]) for j in view["jobs"]}
        self.assertEqual(states["Unchanged registration"], ("queued", None))
        for title, reason in (("Changed adapter", "changed"), ("Missing registered adapter", "missing")):
            self.assertEqual(states[title][0], "invalid")
            self.assertIn(f"{reason} registered project input: {adapter}", states[title][1])
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("run", "--rev", "HEAD")
        view, _ = self.view(repo)
        self.assertEqual({j["title"]: len(j["attempts"]) for j in view["jobs"]},
                         {"Unchanged registration": 1, "Changed adapter": 0, "Missing registered adapter": 0})

    @cost("tool")
    def test_project_refusal_survives_runner_polls_and_exit_until_the_reader_changes(self):
        import project_inputs
        repo = self.repo()
        case = Path("verification/projects/example")
        (repo.dir / case).mkdir(parents=True)
        for path in ("comparison.json", "handoff.json"):
            (repo.dir / case / path).write_text("{}")
        plan = {"route": {"kind": "public-comparison", "asset": str(case)}}
        (repo.dir / case / "plan.json").write_text(json.dumps(plan))
        tools = repo.dir / "llm-dlc/tools"
        tools.mkdir(parents=True)
        for name in ("project_worker.py", "project_evidence.py", "project_reuse.py", "case_helpers.py"):
            (tools / name).write_text("print('worker started')\n")
        inputs = project_inputs.checkout(repo.dir, repo.dir / case)
        key = project_inputs.work_key(inputs)
        name = repo.submit2("Ready on the worker", "test", "--run", f"python3 llm-dlc/tools/project_worker.py {case} {key}")
        job = repo.job(name)
        job.update(projectWork=dict(directory=str(case), key=key, inputs=dict(inputs)), format=6)
        repo.job_path(name).write_text(json.dumps(job))
        repo.commit("registered job")

        # Two readers of the same frozen commit, with one repository lock.
        parent = Path(self.enterContext(tempfile.TemporaryDirectory()))
        worker = parent / "worker"
        shutil.copytree(repo.dir, worker)
        store = parent / "store"
        store.mkdir()
        env = {"VERIFY_REPO_STORE": str(store)}
        reader = repo.dir / "jobs/project_inputs.py"
        original = reader.read_bytes()
        reader.write_bytes(original + b"\nold_inputs = inputs\ndef inputs(*a, **kw): return old_inputs(*a, **kw)[:-1]\n")
        # Force two polls between scans, then inspect the exited runner from
        # the side workspace. No sleep or scheduling race in the test.
        drive = """import json,sys,pipeline as p
polls = []
def poll(self):
    jobs = json.loads((self.state / 'scheduling.json').read_bytes())['jobs']
    polls.append(jobs)
    if len(polls) == 2:
        self.stopping = True
p.Runner.wait_for_worker = poll
p.main(['run', '--rev', 'HEAD', '--watch'])
assert len(polls) == 2 and polls[0] and polls[1] == polls[0]
"""
        output = subprocess.run([sys.executable, "-c", drive], cwd=repo.dir / "jobs", text=True,
                                capture_output=True, env=dict(os.environ, VERIFY_REPO=str(repo.dir), **env), timeout=8)
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertIn("unrecognized registered project input:", output.stdout)
        self.assertFalse((repo.dir / "verification/.state/attempts" / name).exists())

        def wait():
            script = ("import pathlib,sys,pipeline as p; root=pathlib.Path(sys.argv.pop(1)); p.starting_checkout=lambda: root; "
                      "sys.exit(p.main())")
            return subprocess.run([sys.executable, "-c", script, str(repo.dir), "wait", "--rev", "HEAD",
                                   "--collected", name, "--timeout", "0", "--json"], cwd=worker / "jobs",
                                  env=dict(os.environ, VERIFY_REPO=str(worker), **env), text=True, capture_output=True)

        refusal = wait()
        self.assertEqual(refusal.returncode, 5, refusal.stderr + refusal.stdout)
        self.assertIn("last runner refused", refusal.stdout)
        reader.write_bytes(original)
        self.assertEqual(wait().returncode, 3)
        repo.pipeline("run", "--rev", "HEAD", env=env)
        row, = self.view(repo)[0]["jobs"]
        self.assertEqual((row["state"], len(row["attempts"])), ("finished", 1))

    def test_from_a_file_nobody_committed_to_a_collected_result(self):
        repo = self.repo()
        passes = repo.submit2("Passes", "build", "--case", "C1", "--run", "true")
        big = repo.submit2("Asks for more than the runner allows a job", "build", "--memory", "64G", "--run", "true")
        behind = repo.submit2("Needs the big one", "build", "--needs", big, "--run", "true")
        nobody = repo.submit2("Needs a job nobody submitted", "build", "--needs", "20200101-000000-never-submitted", "--run", "true")
        corrupt = repo.dir / "verification/jobs" / "20200102-000000-not-json.json"
        corrupt.write_text("{ this is not JSON")
        repo.commit("jobs")
        later = repo.submit2("Written and not committed", "build", "--run", "true")
        view, code = self.view(repo)
        states = {job["id"]: (job["state"], job["why"]) for job in view["jobs"]}
        self.assertEqual(code, 0)
        self.assertEqual(states[passes], ("queued", None))
        self.assertEqual(states[big][0], "unschedulable")
        # It waits for a job that cannot run here, so it is not going to start either, and the reason goes back to why.
        self.assertEqual(states[behind][0], "blocked")
        self.assertIn(f"{big} cannot run here (unschedulable: needs 64.0 GiB", states[behind][1])
        self.assertEqual(states[nobody][0], "blocked")
        self.assertEqual(states[later][0], "uncommitted")
        head = repo.git("rev-parse", "HEAD")
        self.assertEqual(states["20200102-000000-not-json"][0], "invalid")
        self.assertIn(f"verification/jobs/20200102-000000-not-json.json at {head[:12]}: not JSON", states["20200102-000000-not-json"][1])
        # Every aggregate has its denominator, and the states add up to it.
        totals = view["totals"]
        self.assertEqual((totals["unit"], totals["of"], sum(totals["byState"].values())), ("jobs", len(view["jobs"]), len(view["jobs"])))
        self.assertEqual(view["snapshot"]["revision"], head)
        self.assertEqual(view["snapshot"]["views"]["queue"], "available")
        self.assertIs(view["idle"], False)                    # one job could start
        # Asking for some rows keeps the whole queue's totals, and says how many rows are shown of how many.
        some, _ = self.view(repo, "--state", "blocked", "--state", "invalid")
        self.assertEqual((sorted(j["state"] for j in some["jobs"]), some["shown"], some["totals"]["of"]),
                         (["blocked", "blocked", "invalid"], {"of": totals["of"], "rows": 3}, totals["of"]))
        self.assertEqual([j["id"] for j in self.view(repo, "--case", "C1")[0]["jobs"]], [passes])
        # The lines of before, for whoever reads them: what will not start says so, as an unrunnable job always did.
        legacy = json.loads(repo.pipeline("status", "--rev", "HEAD", "--json").stdout)
        self.assertEqual(sum("; cannot run here:" in row for row in legacy["pending"]), 3)
        self.assertEqual(legacy["not committed"], [later])
        self.assertIn("not a job: verification/jobs/20200102-000000-not-json.json", repo.pipeline("status", "--rev", "HEAD").stdout)
        # Run and collected: finished, then collected, each with its result's questions apart; then nothing is left to do.
        repo.pipeline("run", "--rev", "HEAD")
        job, = self.view(repo, passes)[0]["jobs"]
        self.assertEqual((job["state"], job["result"]["where"], job["result"]["fulfillment"]["state"], len(job["attempts"])),
                         ("finished", "staged", "fulfilled", 1))
        self.assertEqual((job["attempts"][0]["state"], job["attempts"][0]["capture"]), ("finished", "off"))
        repo.pipeline("collect")
        view, _ = self.view(repo)
        job = next(j for j in view["jobs"] if j["id"] == passes)
        self.assertEqual((job["state"], job["result"]["where"], job["result"]["status"]), ("collected", "collected", "passed"))
        self.assertNotIn("execution", job["result"])           # from the index: the receipt is opened when the job is asked for
        self.assertIs(view["idle"], True)                      # what is left cannot start: nobody waits for it

    def test_a_receipt_of_before_the_blocks_were_kept_gets_them_derived(self):
        repo = self.repo()
        job_id = repo.submit("An old receipt", "--run", "true")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        repo.pipeline("collect")
        receipt = repo.collected(job_id) / "result.json"
        old = {k: v for k, v in json.loads(receipt.read_text()).items() if k not in ("execution", "fulfillment", "timing", "declared", "preparationSeconds")}
        receipt.write_text(json.dumps(old))
        job, = self.view(repo, job_id)[0]["jobs"]
        result = job["result"]
        self.assertEqual((result["execution"]["derived"], result["fulfillment"]["state"], result["timing"]["preparation"]["state"]),
                         (True, "fulfilled", "derived"))
        self.assertNotIn("steps", job)
        import pipeline
        with (mock.patch.object(pipeline, "ROOT", repo.dir),
              mock.patch.object(Path, "read_text", return_value=json.dumps(old)) as read):
            detail = pipeline.collected_detail(job_id, receipt.parent, with_steps=True)
            read.assert_called_once()
            self.assertEqual((detail["result"], detail["steps"]), (result, old["steps"]))
            with self.assertRaisesRegex(ValueError, "expected a receipt"):
                pipeline.collected_detail("another-job", receipt.parent, with_steps=True)
            read.return_value = json.dumps({**old, "steps": [{}]})
            with self.assertRaisesRegex(ValueError, "invalid receipt steps"):
                pipeline.collected_detail(job_id, receipt.parent, with_steps=True)

    def test_what_a_runner_at_work_holds_back_is_deferred_with_its_reason(self):
        repo = self.repo(workers=1)
        looks = repo.submit2("Looks at the queue from inside the run", "build", "--output", "seen.json", "--priority", "5",
                             "--run", "sleep 2; python3 \"$VERIFY_RUNNER_ROOT/jobs/pipeline.py\" view --rev HEAD > seen.json")
        held = repo.submit2("Has to wait for a worker", "build", "--run", "true")
        repo.commit("jobs")
        repo.pipeline("run", "--rev", "HEAD")
        seen = json.loads((repo.dir / "verification/.state/results" / looks / "outputs/seen.json").read_text())
        states = {job["id"]: job for job in seen["jobs"]}
        self.assertEqual((states[looks]["state"], states[looks]["claim"]["alive"]), ("running", True))
        self.assertEqual((states[held]["state"], states[held]["why"]), ("deferred", "all workers busy"))
        self.assertEqual((seen["runner"]["atWork"], seen["idle"]), (True, False))
        after, _ = self.view(repo)
        self.assertEqual((after["runner"]["atWork"], {j["id"]: j["state"] for j in after["jobs"]}[held]), (False, "finished"))


class StagingOutage(unittest.TestCase):
    """No subprocess or queue. Observe admission with two temporary workspace roots and one lock."""

    def setUp(self):
        import pipeline
        self.pipe = pipeline
        self.store = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.old, self.here = self.store / "old", self.store / "here"
        self.results = self.old / "verification/.state/results"
        self.results.mkdir(parents=True)
        self.lock = self.store / "verification-runner.lock"
        self.lock.write_text(f"pid 1, {self.old}\n")
        self.jobs = [{"id": "original"}, {"id": "again", "supersedes": "original"}, {"id": "other"}]
        self.collected = {}
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.enterContext(mock.patch.object(os, "fsync"))
        self.enterContext(mock.patch.multiple(
            pipeline, ROOT=self.here, repo_store=lambda: self.store, recorded_on_heads=lambda: self.collected,
            load_priorities=lambda rev: {}, rehearsal_hold=lambda *a: None,
            queued_jobs=lambda revs, needs_source, broken: [(j, j["id"] + ".json", "rev" if needs_source(j["id"]) else None)
                                                            for j in self.jobs]))

    @contextlib.contextmanager
    def runner(self, root):
        state = root / "verification/.state"
        with mock.patch.object(self.pipe, "ROOT", root), self.pipe.take_repo_lock(state) as lock:
            runner = self.pipe.Runner({"runner": {"state_dir": state}}, "none")
            runner.shared_lock = lock
            yield runner

    def selected(self, runner):
        return sorted(job["id"] for job, _, _ in runner.pending(["rev"]))

    def stage(self, job):
        path = self.results / job / "result.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"id": job, "status": "passed"}))
        return path

    def test_unseen_work_holds_all_until_a_running_watcher_can_read_it(self):
        path = self.stage("again")
        hidden = self.results.rename(self.old / "hidden")
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), [])
            self.assertEqual(set(runner.staging_holds.values()), {str(self.old)})
            hidden.rename(self.results)
            path.write_text("{")
            self.assertEqual(self.selected(runner), ["other"])
            self.assertEqual(set(runner.staging_holds), {"again", "original"})
            self.stage("again")
            self.assertEqual(self.selected(runner), ["other"])
            self.assertFalse(runner.staging_holds)
            self.assertEqual(runner.staged_away["again"]["root"], str(self.old))

    def test_claim_needs_a_durable_reservation_and_an_older_writer_invalidates_it(self):
        with self.runner(self.old) as runner:
            with mock.patch.object(self.pipe.staged_workspaces, "write", side_effect=OSError("full")):
                self.assertFalse(runner.claim("again"))
            self.assertFalse((runner.state / "claims/again").exists())
            self.assertIn("again", self.selected(runner))
            self.assertTrue(runner.claim("again"))
            self.stage("again")
        hidden = self.results.rename(self.old / "hidden")
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), ["other"])
        hidden.rename(self.results)
        with self.runner(self.old):
            pass
        # A checkout without an index ran here, and could have staged work outside the old list.
        self.lock.write_text(f"pid 999999999, {self.old}\n")
        self.stage("other")
        hidden = self.results.rename(self.old / "hidden")
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), [])
            hidden.rename(self.results)
            self.assertEqual(self.selected(runner), [])
            self.assertEqual(set(runner.staged_away), {"again", "other"})

    def test_an_older_runner_can_change_the_jobs_in_more_than_the_last_workspace(self):
        self.stage("again")
        with self.runner(self.old):
            pass
        # Old code added work here, then took the lock in yet another workspace.
        self.stage("other")
        middle = self.store / "middle"
        (middle / "verification/.state/results").mkdir(parents=True)
        self.lock.write_text(f"pid 123456, {middle}\n")
        (self.store / self.pipe.STAGED_ELSEWHERE).write_text(json.dumps({"roots": [str(self.old)]}))
        hidden = self.results.rename(self.old / "hidden")
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), [])
            hidden.rename(self.results)
            self.assertEqual(self.selected(runner), [])
            self.assertEqual(set(runner.staged_away), {"again", "other"})

    def test_a_complete_empty_list_stays_empty_when_a_workspace_goes_away(self):
        (self.results / "note").write_text("not a job directory")
        with self.runner(self.old) as runner:
            self.assertFalse(runner.done_ids())
            self.assertFalse(runner.staging_missing)
        self.old.rename(self.store / "away")
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), ["again", "original", "other"])
            self.assertFalse(runner.staging_holds)

    def test_reading_the_owners_own_staging_area_also_fails_closed(self):
        path = self.stage("again")
        (self.results / ".gitkeep").touch()
        with self.runner(self.old) as runner:
            path.write_text("[]")
            self.assertEqual(self.selected(runner), ["other"])
            self.assertEqual(runner.staging_holds["again"], str(self.old))
            hidden = self.results.rename(self.old / "hidden")
            self.assertEqual(self.selected(runner), [])
            hidden.rename(self.results)
            self.stage("again")
            self.assertEqual(self.selected(runner), ["other"])
            self.assertFalse(runner.staging_holds)

    def test_wait_still_follows_a_local_job_while_a_different_one_is_unreadable(self):
        from types import SimpleNamespace
        p = self.pipe
        state = self.here / "verification/.state"
        (state / "results").mkdir(parents=True)
        missing = {"workspaces": [], "jobs": {"again": str(self.old)}}
        view = {"idle": None, "runner": {"pid": 20}, "stagingUnreadable": missing,
                "snapshot": {"views": {"queue": "available", "live": "available", "staging": "unavailable"}},
                "jobs": [{"id": "again", "state": "held", "stagingWorkspace": str(self.old), "why": str(self.old)},
                         {"id": "other", "state": "running"}]}
        args = SimpleNamespace(timeout=3, json=True, collected=None, batch=None)
        document = {"batch": "test", "rows": {"one": {"current": "other", "history": []}}}

        def wait(expected, sleeps):
            with (mock.patch.object(p.time, "monotonic", side_effect=[0, 1, 4]),
                  mock.patch.object(p.time, "sleep") as pause,
                  contextlib.redirect_stdout(io.StringIO()) as out):
                self.assertEqual(p.cmd_wait(args), expected)
            self.assertEqual(pause.call_count, sleeps)
            return json.loads(out.getvalue())["outcome"]

        with (mock.patch.object(p, "runner_pid", return_value=20),
              mock.patch.object(p, "load_config", return_value={"runner": {"state_dir": state}}),
              mock.patch.object(p, "workspace_elsewhere", return_value={"pid": None, "unreadable": missing}),
              mock.patch.object(p.batch, "read_map", return_value=document),
              mock.patch.object(p, "view_of", return_value=view)):
            self.assertEqual(wait(3, 1), "timeout")
            args.collected = ["other"]
            self.assertEqual(wait(3, 1), "timeout")
            args.collected = ["again"]
            self.assertEqual(wait(4, 0), "unknown")
            args.collected, args.batch = None, "test"
            self.assertEqual(wait(3, 1), "timeout")
            document["rows"]["one"]["current"] = "again"
            self.assertEqual(wait(4, 0), "unknown")
            document["rows"]["one"]["current"] = "other"
            view["snapshot"]["views"]["queue"] = "unavailable"
            self.assertEqual(wait(4, 0), "unknown")

    def test_bad_pointers_are_preserved_until_repaired(self):
        self.stage("again")
        index = self.store / self.pipe.STAGED_ELSEWHERE
        index.write_text("{")
        before = self.lock.read_bytes()
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), [])
            self.assertEqual((self.lock.read_bytes(), index.read_text()), (before, "{"))
            index.write_text('{"roots":[]}')
            self.assertEqual(self.selected(runner), ["other"])
            self.assertEqual(self.pipe.carried_workspaces(self.store), [self.old])

    def test_only_a_person_can_give_up_one_unreadable_inactive_workspace(self):
        from types import SimpleNamespace

        def retire(root, person=True, why="operator accepted retry"):
            with mock.patch.object(self.pipe, "person_at_terminal", return_value=person):
                return self.pipe.cmd_forget_staged(SimpleNamespace(workspace=str(root), reason=why))

        self.stage("again")
        with self.runner(self.old):
            hidden = self.results.rename(self.old / "hidden")
            with self.assertRaisesRegex(SystemExit, "still owns"):
                retire(self.old)
        with self.runner(self.here) as runner:
            self.assertEqual(self.selected(runner), ["other"])
            self.assertEqual(retire(self.old, person=False), 1)
            with self.assertRaisesRegex(SystemExit, "reason"):
                retire(self.old, why=" ")
            with self.assertRaisesRegex(SystemExit, "no such"):
                retire(self.store / "absent")
            hidden.rename(self.results)
            with self.assertRaisesRegex(SystemExit, "Collect"):
                retire(self.old)
            hidden = self.results.rename(self.old / "hidden")
            self.assertEqual(self.selected(runner), ["other"])
            self.assertEqual(retire(self.old), 0)
            self.assertEqual(self.selected(runner), ["again", "original", "other"])
            decision = json.loads((self.store / self.pipe.staged_workspaces.HISTORY).read_text())
            self.assertEqual((decision["root"], decision["reason"]), (str(self.old), "operator accepted retry"))
            self.assertTrue((hidden / "again/result.json").is_file())


class ARunnerInAnotherWorkspace(View):
    """A repository has one runner (VF-051), and an agent that submits from a workspace is not where it is: the
    watcher's runner, in the default workspace, runs its jobs. The lock all workspaces share names that runner."""

    # guards: esc-04167980bf0e4baeba4cc34a0bf9c079
    def test_losing_and_recovering_access_does_not_forget_a_staged_job(self):
        import pipeline
        store = Path(self.enterContext(tempfile.TemporaryDirectory()))
        previous, here = store / "previous", store / "here"
        results = previous / "verification/.state/results"
        (results / "waiting").mkdir(parents=True)
        (results / "waiting/result.json").write_text(json.dumps({"id": "waiting", "status": "passed"}))
        (store / "verification-runner.lock").write_text(f"pid 1, {previous}\n")
        state = here / "verification/.state"
        jobs = [({"id": name}, name + ".json", "rev") for name in ("waiting", "fresh")]
        listing = Path.iterdir

        def unreadable(path):
            if path == results:
                raise PermissionError("temporary outage")
            return listing(path)

        def restart():
            runner = pipeline.Runner({"runner": {"state_dir": state}}, "none")
            with pipeline.take_repo_lock(state):
                return [job["id"] for job, _, _ in runner.pending(["rev"])]

        with (mock.patch.object(pipeline, "ROOT", here), mock.patch.object(pipeline, "repo_store", return_value=store),
              mock.patch.object(pipeline, "recorded_on_heads", return_value={}), mock.patch.object(pipeline, "queued_jobs", return_value=jobs),
              mock.patch.object(pipeline, "load_priorities", return_value={}), contextlib.redirect_stdout(None)):
            self.assertEqual(restart(), ["fresh"])
            with mock.patch.object(Path, "iterdir", unreadable):
                for _ in range(2):
                    self.assertEqual(restart(), ["fresh"])
                    self.assertEqual(pipeline.carried_workspaces(store), [previous])
            self.assertEqual(restart(), ["fresh"])
            self.assertEqual(pipeline.workspace_elsewhere()["finished"]["waiting"]["status"], "passed")
            self.assertEqual(pipeline.attempts.of(state, "waiting"), [])

    def test_staged_job_across_two_restarts_and_collection_by_its_owner(self):
        import pipeline
        from types import SimpleNamespace

        store = Path(self.enterContext(tempfile.TemporaryDirectory()))
        owner, other = store / "first", store / "second"
        local = owner / "verification/.state"
        remote = other / "verification/.state"
        known = {}
        jobs = [({"id": "original"}, "original.json", "rev"),
                ({"id": "waiting", "supersedes": "original"}, "waiting.json", "rev"),
                ({"id": "fresh"}, "fresh.json", "rev")]

        def stage(state, name):
            attempt = pipeline.attempts.begin(state, name, "rev", "fixture").finished("passed")
            path = state / "results" / name / "result.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(id=name, status="passed", sourceCommit="rev", summary="stand-in",
                                            attempt={"id": attempt.id, "number": attempt.number}, outputs=[], attention=[])))
            return attempt.id

        def restart(expected):
            runner = pipeline.Runner({"runner": {"state_dir": remote}}, "none")
            with mock.patch.object(pipeline, "ROOT", other), pipeline.take_repo_lock(remote):
                selected = runner.pending(["rev"])
                self.assertEqual([job["id"] for job, _, _ in selected], expected)
                for job, _, _ in selected:
                    stage(remote, job["id"])
                self.assertEqual(runner.pending(["rev"]), [])
            self.assertEqual(pipeline.attempts.of(remote, "waiting"), [])
            self.assertEqual(pipeline.attempts.of(remote, "original"), [])
            self.assertEqual(len(pipeline.attempts.of(remote, "fresh")), 1)

        # Only the two temporary roots share this lock. They share no state directory.
        with (mock.patch.dict(os.environ, ITL_EVENT_CLI=""), mock.patch.object(os, "fsync"),
              mock.patch.object(pipeline, "ROOT", owner), mock.patch.object(pipeline, "repo_store", return_value=store),
              mock.patch.object(pipeline, "recorded_on_heads", return_value=known),
              mock.patch.object(pipeline, "queued_jobs", return_value=jobs), mock.patch.object(pipeline, "load_priorities", return_value={}),
              mock.patch.object(pipeline, "rehearsal_hold", return_value=None), contextlib.redirect_stdout(None)):
            with pipeline.take_repo_lock(local):
                attempt = stage(local, "waiting")
            restart(["fresh"])
            self.assertEqual(pipeline.carried_workspaces(store), [owner])
            restart([])
            self.assertEqual(pipeline.carried_workspaces(store), [owner])
            config = {"runner": dict(state_dir=local, disk_mode="off", keep_workdirs="always")}
            args = SimpleNamespace(ids=["waiting"], json=True)
            with (mock.patch.object(pipeline, "originals", return_value=None), mock.patch.object(pipeline, "write_index"),
                  mock.patch.object(pipeline, "admitted_receipts", return_value={}),
                  mock.patch.object(pipeline.held_back, "generated", return_value=[]),
                  mock.patch.object(pipeline.held_back, "jobs", return_value=[])):
                self.assertEqual(pipeline.collect_locked(args, config, []), 0)
            result = pipeline.layout.find_result(owner, "waiting") / "result.json"
            self.assertEqual(json.loads(result.read_text())["attempt"]["id"], attempt)
            self.assertFalse((local / "results/waiting").exists())
            known["waiting"] = "a" * 40  # That checkout's collection is now recorded on a head.
            with mock.patch.object(pipeline, "show", lambda rev, path: result.read_bytes() if owner / path == result else None):
                restart([])
            self.assertFalse((store / pipeline.STAGED_ELSEWHERE).exists())
            self.assertEqual([a.id for a in pipeline.attempts.of(local, "waiting")], [attempt])
            self.assertEqual(list(pipeline.layout.results(owner)), ["waiting"])
            self.assertEqual(pipeline.layout.results(other), {})

    def another_workspace(self, claimed=(), staged=None):
        d = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="another-workspace-")))
        store, root = d / "store", d / "default"
        (root / "verification/.state/claims").mkdir(parents=True)
        (root / "verification/.state/results").mkdir()
        store.mkdir()
        for job_id in claimed:
            (root / "verification/.state/claims" / job_id).write_text("{}")
        for job_id, status in (staged or {}).items():
            (root / "verification/.state/results" / job_id).mkdir(parents=True)
            (root / "verification/.state/results" / job_id / "result.json").write_text(json.dumps({"id": job_id, "status": status, "summary": f"{status}: a stand-in"}))
        # A process that reads as a runner: the name of the pipeline's file is in its command line.
        runner = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "pipeline.py", "run"])
        self.addCleanup(lambda: (runner.kill(), runner.wait()))
        (store / "verification-runner.lock").write_text(f"pid {runner.pid}, {root}\n")
        return {"VERIFY_REPO_STORE": str(store)}, runner, root

    @cost("tool")
    def test_a_job_its_runner_claimed_is_running_and_one_it_has_not_is_queued_with_the_runner_named(self):
        repo = self.repo()
        claimed = repo.submit2("Claimed by the runner of the default workspace", "build", "--run", "true")
        not_yet = repo.submit2("Committed a moment ago", "build", "--run", "true")
        needs = repo.submit2("Needs the one that is running there", "build", "--needs", claimed, "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(claimed=[claimed])
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual({k: view["runner"][k] for k in ("pid", "atWork", "elsewhere")}, {"pid": None, "atWork": False, "elsewhere": {"pid": runner.pid, "root": str(root), "running": [claimed]}})
        self.assertEqual((jobs[claimed]["state"], jobs[claimed]["claim"]["where"], jobs[claimed]["claim"]["root"]), ("running", "another-workspace", str(root)))
        self.assertIn(f"claimed by the runner of {root} (pid {runner.pid})", jobs[claimed]["why"])
        self.assertEqual(jobs[not_yet]["state"], "queued")
        self.assertIn("has not claimed it", jobs[not_yet]["why"])
        self.assertEqual(jobs[needs]["state"], "waiting")                 # on a job that is running, wherever it runs
        self.assertIs(view["idle"], False)
        self.assertIn(f"{claimed}  Claimed by the runner of the default workspace  (in the runner of {root}, pid {runner.pid})",
                      repo.pipeline("status", "--rev", "HEAD", env=env).stdout)
        waited = json.loads(repo.pipeline("wait", "--json", "--timeout", "0", env=env).stdout)
        self.assertEqual((waited["outcome"], waited["runner"]["elsewhere"]["pid"]), ("no-runner", runner.pid))
        self.assertIn(f"no runner is at work here (the runner of {root}, pid {runner.pid}, is", repo.pipeline("wait", "--timeout", "0", env=env).stdout)

    @cost("tool")
    def test_a_lock_nobody_holds_any_more_or_this_workspaces_own_names_no_runner_elsewhere(self):
        repo = self.repo()
        job = repo.submit2("Waits for a runner", "build", "--run", "true")
        repo.commit("job")
        env, runner, root = self.another_workspace(claimed=[job])
        runner.kill()
        runner.wait()
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        self.assertEqual((view["runner"]["elsewhere"], view["jobs"][0]["state"], view["jobs"][0]["why"]), (None, "queued", None))
        # The lock names this workspace: its runner is the one `runner.pid` is about, not one elsewhere.
        mine = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "pipeline.py", "run"])
        self.addCleanup(lambda: (mine.kill(), mine.wait()))
        Path(env["VERIFY_REPO_STORE"], "verification-runner.lock").write_text(f"pid {mine.pid}, {repo.dir}\n")
        self.assertIsNone(json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["runner"]["elsewhere"])

    @cost("tool")
    def test_a_job_that_ended_there_and_waits_for_its_collect_is_finished_not_queued_again(self):
        repo = self.repo()
        ended = repo.submit2("Ran in the default workspace", "build", "--run", "true")
        stopped = repo.submit2("Was stopped there", "build", "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(staged={ended: "passed", stopped: "cancelled"})
        for at_work in (True, False):       # whether or not its runner is still at work: the result is there either way
            view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
            jobs = {job["id"]: job for job in view["jobs"]}
            self.assertEqual((jobs[ended]["state"], jobs[ended]["result"]), ("finished", {
                "where": "staged-elsewhere", "root": str(root), "status": "passed", "summary": "passed: a stand-in", "finishedAt": None}), at_work)
            self.assertIn(f"staged in the workspace {root}", jobs[ended]["why"])
            self.assertEqual(jobs[stopped]["state"], "queued", at_work)          # a cancelled job runs again
            self.assertIs(view["idle"], False)
            self.assertIn(f"[passed, staged in {root}: its collect brings it]", repo.pipeline("status", "--rev", "HEAD", env=env).stdout)
            runner.kill()
            runner.wait()
        self.assertIsNone(view["runner"]["elsewhere"])


    @cost("tool")
    def test_a_runner_started_here_does_not_run_again_what_waits_for_a_collect_there_and_keeps_the_way_to_it(self):
        repo = self.repo()
        original = repo.submit2("First request", "build", "--run", "true")
        repo.commit("original request")
        ended = Path(repo.pipeline("resubmit", original).stdout.split("wrote ")[1].split(",")[0]).stem
        fresh = repo.submit2("Not run anywhere yet", "build", "--run", "true")
        repo.commit("jobs")
        env, runner, root = self.another_workspace(staged={ended: "passed"})
        jobs = {job["id"]: job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"]}
        self.assertEqual(jobs[original]["state"], "superseded")
        runner.kill()        # that workspace's runner has ended; its result is staged there, and nobody collected it
        runner.wait()
        out = repo.pipeline("run", "--rev", "HEAD", env=env).stdout
        self.assertIn(f"{fresh}: passed", out)
        self.assertNotIn(f"{original}: started", out)
        self.assertNotIn(f"{ended}: started", out)
        self.assertIn(f"note  {ended}: its result is staged in the workspace {root} and not collected there yet; not run again", out)
        self.assertFalse((repo.dir / "verification/.state/results" / ended).exists())
        # The lock names this workspace now, and the way to the other one is kept beside it: the job still reads finished, there.
        store = Path(env["VERIFY_REPO_STORE"])
        self.assertIn(str(repo.dir), (store / "verification-runner.lock").read_text())
        self.assertEqual(json.loads((store / "verification-staged.json").read_text()), {"roots": [str(root)]})
        jobs = {job["id"]: job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"]}
        self.assertEqual((jobs[ended]["state"], jobs[ended]["result"]["where"], jobs[ended]["result"]["root"]), ("finished", "staged-elsewhere", str(root)))
        self.assertEqual((jobs[original]["state"], jobs[original]["closedBy"]), ("superseded", ended))
        self.assertEqual(jobs[fresh]["state"], "finished")
        # Once it is collected there, the next runner here keeps no way to a workspace that holds nothing.
        shutil.rmtree(root / "verification/.state/results" / ended)
        repo.pipeline("run", "--rev", "HEAD", env=env)
        self.assertFalse((store / "verification-staged.json").exists())


class WhatTheKeepersRead(View):
    # C5
    def test_a_file_that_is_no_job_or_names_a_revision_nobody_has_is_one_invalid_row_and_the_others_run(self):
        repo = self.repo()
        good = repo.submit2("Runs", "build", "--run", "true")
        lost = repo.submit2("Names a revision that is not here", "build", "--run", "true")
        path = repo.job_path(lost)
        path.write_text(json.dumps({**json.loads(path.read_text()), "source": {"revision": "0" * 40}}))
        a_list = lost[:16] + "a-list-and-no-job"
        (path.parent / f"{a_list}.json").write_text("[]\n")
        repo.commit("jobs, two of them wrong")
        view, code = self.view(repo)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual((code, jobs[good]["state"], jobs[lost]["state"], jobs[a_list]["state"], view["idle"]), (0, "queued", "invalid", "invalid", False))
        self.assertIn(f"its revision '{'0' * 40}' is not a commit of this repository", jobs[lost]["why"])
        self.assertIn("not a job: a JSON list where an object is expected", jobs[a_list]["why"])
        self.assertIn(f"{good}: passed", repo.pipeline("run", "--rev", "HEAD").stdout)       # the runner goes on with what is a job

    # C3
    def test_results_a_collect_wrote_and_no_commit_followed_are_named_again_until_a_commit_holds_them(self):
        repo = self.repo(after_collect=["echo regenerated >> hook.log"])
        job = repo.submit2("Leaves a file", "build", "--output", "made.txt", "--run", "echo made > made.txt")
        other = repo.submit2("Exits early", "build", "--run", "exit 2")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        first = json.loads(repo.pipeline("collect", "--json", job).stdout)
        self.assertEqual(([row["id"] for row in first["collected"]], first["uncommitted"]), ([job], []))
        # Whoever was to commit after it was stopped. Nothing is staged any more, and what is owed is still said.
        view, _ = self.view(repo)
        self.assertEqual(view["collectedNotCommitted"], [job])
        self.assertIn(f"collected, and in no commit yet: {job}", repo.pipeline("status", "--rev", "HEAD").stdout)
        again = json.loads(repo.pipeline("collect", "--json", job).stdout)
        self.assertEqual((again["collected"], [(row["id"], row["status"], row["applied"]) for row in again["uncommitted"]]), ([], [(job, "passed", ["made.txt"])]))
        self.assertEqual(first["commit"]["summary"], "Job results · 1 passed")
        self.assertEqual(again["commit"]["summary"], first["commit"]["summary"])
        self.assertIn(f"written into the working copy by an earlier collect that no commit followed, and are recorded with this one: {job}", again["commit"]["body"])
        self.assertEqual(((repo.dir / "hook.log").read_text(), [h["exitCode"] for h in again["hooks"]]), ("regenerated\nregenerated\n", [0]))   # run again: it may never have run
        both = json.loads(repo.pipeline("collect", "--json").stdout)
        self.assertEqual([row["id"] for row in both["collected"]], [other])
        self.assertEqual([row["id"] for row in both["uncommitted"]], [job])
        self.assertEqual(both["commit"]["summary"], "Job results · 1 passed, 1 failed")
        repo.commit("the results")
        view, _ = self.view(repo)
        self.assertEqual(view["collectedNotCommitted"], [])
        last = json.loads(repo.pipeline("collect", "--json").stdout)
        self.assertEqual((last["uncommitted"], last["commit"]), ([], None))

    def test_wait_and_collect_say_what_happened_as_data_and_a_hook_that_failed_stays_visible(self):
        repo = self.repo(after_collect=["echo regenerating; exit 3"])
        self.assertEqual(json.loads(repo.pipeline("collect", "--json").stdout)["collected"], [])     # nothing to collect, as data too
        waited = repo.pipeline("wait", "--json", "--timeout", "0")
        self.assertEqual((json.loads(waited.stdout)["outcome"], waited.returncode), ("no-runner", 0))
        wrote = repo.submit2("Writes a file", "build", "--output", "made.txt", "--run", "echo made > made.txt")
        failed = repo.submit2("Fails", "build", "--run", "exit 2")
        repo.commit("jobs")
        repo.pipeline("run", "--rev", "HEAD")
        waited = json.loads(repo.pipeline("wait", "--json", "--timeout", "0").stdout)
        self.assertEqual((waited["schema"], waited["outcome"], sorted(waited["finished"])), ("itl-job-wait/v1", "finished", sorted([wrote, failed])))
        said = json.loads(repo.pipeline("collect", "--json").stdout)
        rows = {row["id"]: row for row in said["collected"]}
        self.assertEqual((said["schema"], rows[wrote]["status"], rows[wrote]["applied"], rows[wrote]["fulfillment"]),
                         ("itl-job-collect/v1", "passed", ["made.txt"], "fulfilled"))
        self.assertEqual((rows[failed]["status"], rows[failed]["fulfillment"]), ("failed", "unfulfilled"))
        self.assertEqual(said["commit"]["summary"], "Job results · 1 passed, 1 failed")
        self.assertIn("Outputs applied for 1 of the 2 job(s)", said["commit"]["body"])
        # The job passed and its output is applied; the hook after it failed, and that is a fact of its own.
        hook, = said["hooks"]
        self.assertEqual((hook["command"], hook["exitCode"]), ("echo regenerating; exit 3", 3))
        self.assertIn("regenerating", hook["output"])
        view, _ = self.view(repo)
        self.assertEqual(view["lastCollect"]["hooks"][0]["exitCode"], 3)
        self.assertIn("the last collect's hook failed, and nothing has run it since: echo regenerating; exit 3: exit 3",
                      repo.pipeline("status", "--rev", "HEAD").stdout)
        # The text of before is still what a collect prints without --json.
        again = repo.submit2("Another", "build", "--run", "true")
        repo.commit("job")
        repo.pipeline("run", "--rev", "HEAD")
        text = repo.pipeline("collect").stdout
        self.assertIn(f"{again}: passed: applied 0, conflicts 0, kept 0", text)
        self.assertIn("For the commit message", text)


class AQueueThatCouldNotBeRead(View):
    def test_is_unknown_and_never_idle(self):
        repo = self.repo()
        repo.submit2("Waits to run", "build", "--run", "true")
        repo.commit("job")
        (repo.dir / ".git/HEAD").write_text("not a ref\n")       # git can no longer say what the queue's commit is
        proc = repo.pipeline("view", check=False)
        view = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 4)
        self.assertIsNone(view["idle"])
        self.assertTrue(view["snapshot"]["views"]["queue"].startswith("unavailable: "))
        self.assertEqual(view["jobs"], [])
        status = repo.pipeline("status", check=False)
        self.assertIn("NOT READ, so what follows is not the whole queue: queue: unavailable", status.stdout)
        self.assertEqual(json.loads(repo.pipeline("status", "--json", check=False).stdout)["unknown"][0][:18], "queue: unavailable")


class AFieldOfAnotherType(unittest.TestCase):
    def queue(self, files, tmp):
        """A runner on a queue of two commits that both hold these files, {name: job}. Its Git reads are stand-ins."""
        import pipeline
        paths = {f"verification/jobs/20261225-000000-{name}.json": json.dumps(job).encode() for name, job in files.items()}
        listing = lambda rev: {path: "0" * 40 for path in paths}
        for name, stand_in in (("_job_listing", listing), ("show_many", lambda rev, wanted, blobs: {path: paths[path] for path in wanted}),
                               ("_batch_last_commits", lambda rev, wanted: {path: (rev, "Queue work") for path in wanted}),
                               ("resolve", lambda revision: revision), ("load_priorities", lambda rev: {})):
            self.enterContext(mock.patch.object(pipeline, name, stand_in))
        self.enterContext(mock.patch.object(pipeline.Runner, "done_ids", return_value=set()))
        return pipeline, pipeline.Runner({"runner": {"state_dir": Path(tmp)}}, "none")

    def test_invalid_siblings_have_local_reasons_and_an_unread_queue_has_no_count(self):
        with mock.patch.object(sys, "path", [*sys.path, str(HERE.parent / "llm-dlc/tools")]):
            from factory.briefs import queue_keeping
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        valid, malformed, absent = ["20261225-000000-" + name for name in "abc"]
        files = {"a": {"id": valid}, "b": [], "c": {"id": absent, "schema": "itl-job/v2", "source": {"revision": "0" * 40}}}
        pipeline, runner = self.queue(files, root)

        def resolve(revision):
            if revision == "0" * 40:
                raise RuntimeError("missing")
            return revision

        with (mock.patch.object(pipeline, "resolve", resolve), contextlib.redirect_stdout(None)):
            pending = runner.pending(["1" * 40], wanted={valid, malformed, absent})
        self.assertEqual([job["id"] for job, _, _ in pending], [valid])
        self.assertEqual(runner.told_broken, {
            malformed: "not a job: a JSON list where an object is expected",
            absent: f"its revision '{'0' * 40}' is not a commit of this repository",
        })

        config = {"runner": {"machine_name": "fixture", "state_dir": root, "fetch_allow": []}}
        facts = dict(collected_index={}, recorded_on_heads={}, runner_pid=None, workspace_elsewhere=None,
                     runner_record={}, format_read={"level": 1, "handsOver": False}, drain_mark=None, permits_now=None,
                     load_priorities={}, originals=None, repo_store=None, validate=[], project_problems=[], plan=None,
                     format_needed=(1, []), disk_view={}, job_format={"level": 1}, code_digest="fixture")
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(pipeline, "ROOT", root))
            stack.enter_context(mock.patch.object(pipeline, "resolve", resolve))
            for name, value in facts.items():
                stack.enter_context(mock.patch.object(pipeline, name, return_value=value))
            view = pipeline.lifecycle_view(config, ["1" * 40])
        self.assertIs(view["idle"], False)
        self.assertEqual([(row["id"], row["state"]) for row in view["jobs"]],
                         [(valid, "queued"), (malformed, "invalid"), (absent, "invalid")])
        for row in view["jobs"][1:]:
            self.assertIn(runner.told_broken[row["id"]], row["reason"])
        self.assertEqual(queue_keeping.runnable_jobs(view), [valid])

        # Even a reader that exits zero cannot certify an empty queue without a revision.
        with (mock.patch.multiple(pipeline, load_config=lambda _: config, queue_revs=lambda: [],
                                  runner_pid=lambda _: None, runner_elsewhere=lambda: None,
                                  drain_mark=lambda _: None, disk_view=lambda *_: {})):
            unknown = pipeline.view_of(None)
        self.assertIsNone(unknown["idle"])
        self.assertIn("unavailable", unknown["snapshot"]["views"]["queue"])
        reply = mock.Mock(returncode=0, stdout=json.dumps(unknown))
        with mock.patch.object(queue_keeping.run_common.subprocess, "run", return_value=reply):
            status = queue_keeping.queue(root)
        self.assertIsNone(status)
        self.assertIsNone(queue_keeping.left(status))
        self.assertEqual(queue_keeping.proposals(root, status), [])

    def test_that_file_is_one_row_and_the_runner_says_it_once_and_takes_up_the_other_jobs(self):
        ids = {name: f"20261225-000000-{name}" for name in "abc"}
        for wrong, said in (({"id": 7}, "id is 7 where a text is expected"), ({"id": None}, "id is null where a text is expected"),
                            ({"id": ["a"]}, 'id is ["a"] where a text is expected'), ({}, "id is missing"), ({"id": ""}, "id is missing"),
                            ({"id": ids["b"], "priority": "high"}, 'priority is "high" where a whole number is expected'),
                            ({"id": ids["b"], "submitted": {"at": 5}}, "submitted/at is 5 where a text is expected"),
                            ({"id": ids["b"], "supersedes": [ids["a"]]}, f'supersedes is ["{ids["a"]}"] where a text is expected')):
            with self.subTest(said), tempfile.TemporaryDirectory() as tmp:
                pipeline, runner = self.queue({"a": {"id": ids["a"]}, "b": wrong, "c": {"id": ids["c"]}}, tmp)
                out, problems, two = io.StringIO(), [], ["1" * 40, "2" * 40]    # both commits hold the file
                with contextlib.redirect_stdout(out):
                    for _ in range(2):
                        found = runner.pending(two, wanted=set(ids.values()))
                        self.assertEqual([job["id"] for job, _, _ in found], [ids["a"], ids["c"]])
                row = {"path": f"verification/jobs/{ids['b']}.json", "revision": two[0], "id": ids["b"], "problem": f"not a job: its {said}"}
                self.assertEqual(out.getvalue(), f"{ids['b']}: invalid, not run: {row['path']} at {two[0][:12]}: {row['problem']}\n")
                seen = [job["id"] for job, _, _ in pipeline.queued_jobs(two, diagnostics=problems)]
                self.assertEqual((seen, pipeline.invalid_files(problems, seen)), ([ids["a"], ids["c"]], [row]))
                self.assertEqual(pipeline.invalid_files(problems, [ids["b"]]), [])    # another commit has it as a job

    def test_every_field_of_both_formats_has_its_type_checked(self):
        import pipeline

        def fields(schema, place=()):
            for form in schema.get("oneOf", [schema]):
                if place:
                    yield place, form.get("type") == "boolean"
                for name, field in form.get("properties", {}).items():
                    yield from fields(field, (*place, name))
                if isinstance(form.get("additionalProperties"), dict):
                    yield from fields(form["additionalProperties"], (*place, "any"))
                if "items" in form:
                    yield from fields(form["items"], (*place, 0))
        checked = 0
        for schema in (HERE / "schema/job.schema.json", HERE.parent / "verification/schema/job.schema.json"):
            for place, truth in fields(json.loads(schema.read_text())):
                job = 7 if truth else True
                for step in reversed(place):
                    job = [job] if step == 0 else {step: job}
                self.assertIn(f"{'/'.join(map(str, place))} is {7 if truth else 'true'} where ", pipeline.wrong_type(job) or "", place)
                checked += 1
        self.assertGreater(checked, 100)
        for fine in ({}, {"priority": 1.0}, {"a word of a later format": [None]}, {"steps": [{"expectExit": [0, 1]}, {"expectExit": 3}]}):
            self.assertIsNone(pipeline.wrong_type(fine), fine)


class ClosedByALaterJob(unittest.TestCase):
    """A job that never ran is closed once a later one that asked again for its work has passed."""

    def test_a_chain_of_requests_closes_a_job_only_when_it_reaches_a_pass(self):
        import scheduling
        later = {"a-old": None, "a-mid": "a-old", "a-new": "a-mid", "b-old": None, "b-new": "b-old", "c-old": None, "c-new": "c-old"}
        known = scheduling.Known({i: {"id": i, **({"supersedes": of} if of else {})} for i, of in later.items()},
                                 {"a-new": "passed", "b-new": "failed"})
        self.assertEqual({i: known.closed_by(i) for i in later},
                         {"a-old": "a-new", "a-mid": "a-new", "a-new": None, "b-old": None, "b-new": None, "c-old": None, "c-new": None})
        away = scheduling.Known(known.specs, {}, staged_away={"a-new": {"status": "passed"}, "b-new": {"status": "failed"}})
        self.assertEqual(away.closed_by("a-old"), "a-new")
        self.assertIsNone(away.closed_by("b-old"))
        self.assertEqual(away.outcome("a-old")["state"], "pending")  # no usable outputs here yet

    def test_status_counts_what_is_closed_and_lists_it_when_asked(self):
        import contextlib
        import io
        import pipeline
        job = lambda i, state, **more: {"id": i, "title": i, "state": state, "why": "a stand-in reason", "plan": None, "source": "0" * 40, **more}
        view = {"jobs": [job("old", "superseded"), job("alone", "waiting"), job("new", "collected", result={"status": "passed"})],
                "snapshot": {"revision": "0" * 40, "views": {}}, "priorities": {"uncommittedChanges": False}, "lastCollect": None}
        for every in (False, True):
            with mock.patch.object(pipeline, "view_of", return_value=view), mock.patch.object(pipeline, "proposed_sources", return_value=[]), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                pipeline.cmd_status(mock.Mock(json=False, all=every, ids=[]))
            self.assertIn("pending: 1\n  alone", out.getvalue())
            self.assertIn("superseded: 1\n  old" if every else "superseded: 1  (--all lists them)", out.getvalue())


@cost("tool")
class ClosedInTheQueue(View):
    def test_no_runner_starts_a_job_whose_work_a_later_one_did_unless_it_is_named(self):
        repo = self.repo(workers=1, poll_seconds=60)
        old = repo.submit2("Asked for first", "build", "--run", "true")
        repo.commit("a job")
        new = Path(repo.pipeline("resubmit", old).stdout.split("wrote ")[1].split(",")[0]).stem
        repo.pipeline("prioritize", new, "--priority", "10", "--reason", "Run the replacement first")
        repo.commit("the same work again")
        state = lambda: {j["id"]: (j["state"], (j["result"] or {}).get("status")) for j in self.view(repo)[0]["jobs"]}
        self.assertEqual(state(), {old: ("queued", None), new: ("queued", None)})
        # Both are queued. The replacement frees the only slot before the next scan.
        repo.pipeline("run", "--rev", "HEAD")
        self.assertEqual(state(), {old: ("superseded", None), new: ("finished", "passed")})
        repo.pipeline("collect")
        self.assertEqual(state(), {old: ("superseded", None), new: ("collected", "passed")})
        repo.pipeline("run", "--rev", "HEAD")
        self.assertEqual(state()[old], ("superseded", None))
        view = self.view(repo)[0]
        self.assertTrue(view["idle"])
        closed = next(j for j in view["jobs"] if j["id"] == old)
        self.assertEqual(closed["closedBy"], new)
        reason, = closed["operationalReasons"]
        self.assertEqual((reason["level"], reason["successor"]), ("cleared", new))
        repo.pipeline("run", "--rev", "HEAD", old)
        repo.pipeline("collect")
        self.assertEqual(state()[old], ("collected", "passed"))


MANIFEST = {"schema": "itl-job-batch/v1", "batch": "replays", "title": "A withheld task and a job of a newer line", "created": "2026-12-03T09:00:00+00:00",
            "submitted": {"by": "the view's tests"},
            "template": {"title": "Replay {row}", "description": DESCRIPTION, "purpose": "build", "resources": {"cpus": 1, "memory": "256M", "duration": "1m"},
                         "steps": [{"name": "case", "run": "true", "phase": "build"}]}}
KEY = "0d" * 32


class HeldWork(View):
    """VF-097 items 17, 19 and 20, and the waits of 2026-12-02 that kept a finished run's cycle open: a job that will
    not start as things are says why, and whoever waits for it is told at once."""

    another_workspace = ARunnerInAnotherWorkspace.another_workspace       # the stand-in for the watcher's runner, without that class's tests

    def batch(self, repo, rows):
        (repo.dir / "batch.json").write_text(json.dumps({**MANIFEST, "rows": rows}))
        repo.pipeline("submit", "--manifest", "batch.json")
        repo.commit("the batch")
        return json.loads((repo.dir / "verification/batches/replays.json").read_text())["rows"]

    def withheld(self, repo):
        receipts = repo.dir / "verification/.state/readiness/receipts"
        receipts.mkdir(parents=True, exist_ok=True)
        (receipts / f"{KEY}.json").write_text(json.dumps({"schema": "itl-readiness-receipt/v1", "key": KEY, "state": "withheld", "stage": "fetch", "outcome": "absent",
                                                          "why": "g:parent:1.0-SNAPSHOT: no such file"}))

    def test_a_job_of_a_newer_format_than_the_runner_reads_is_held_and_a_wait_on_it_returns_at_once_with_each_reason(self):
        """The replay job of VF-097 items 1 and 2 named `resources.disk`, which the watcher's runner, a line behind,
        did not know: `view` said `queued` and nothing else, and a wait on its batch stayed open for two hours."""
        repo = self.repo()
        self.withheld(repo)
        rows = self.batch(repo, [{"row": "withheld", "override": {"needs": [{"readiness": KEY}], "environment": {"network": "none"}}},
                                 {"row": "newer", "override": {"resources": {"cpus": 1, "memory": "256M", "duration": "1m", "disk": "1G"}}}])
        newer, kept = rows["newer"]["current"], rows["withheld"]["current"]
        # A word that came before the levels were stated is known by itself: the job stays one a runner of that line reads.
        self.assertEqual(("format" in repo.job(newer), "format" in repo.job(kept)), (False, False))
        env, runner, root = self.another_workspace()          # the watcher's runner, of a line that records nothing of its code
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual((jobs[newer]["state"], jobs[newer]["heldFor"]), ("held", {"kind": "job-format", "needs": 2, "fields": ["resources.disk"], "runnerReads": 1}))
        self.assertIn(f"it needs job format level 2 (resources.disk), and the runner at work in {root} (pid {runner.pid}), which records no code version", jobs[newer]["why"])
        self.assertIn("the runner at work does not hand over", jobs[newer]["why"])       # a line of before the handover: someone restarts it
        self.assertIn("`resubmit ID --drop FIELD`", jobs[newer]["why"])
        self.assertEqual((view["runner"]["reads"]["level"], view["runner"]["reads"]["recorded"], view["runner"]["thisCheckout"]["formatLevel"]), (1, False, json.loads((HERE / "schema/job-format.json").read_text())["level"]))
        self.assertEqual(jobs[kept]["state"], "blocked")
        # A held job keeps no queue busy: nothing here can start, and the view says the queue is idle.
        self.assertIs(view["idle"], True)
        status = repo.pipeline("status", "--rev", "HEAD", env=env).stdout
        self.assertIn("; held: it needs job format level 2 (resources.disk)", status)
        self.assertIn(f"job format: the runner at work in {root}", status)
        # The wait returns at once, exit 5, with why each row will not start.
        waited = repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "600", env=env, check=False)
        self.assertEqual(waited.returncode, 5, waited.stdout + waited.stderr)
        self.assertIn("batch replays: held: ", waited.stdout)
        self.assertIn(f"  newer: {newer} is held: it needs job format level 2 (resources.disk)", waited.stdout)
        self.assertIn(f"  withheld: {kept} will not start (blocked): readiness 0d0d0d0d0d0d was withheld at the fetch stage (absent): g:parent:1.0-SNAPSHOT: no such file", waited.stdout)
        said = json.loads(repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "600", "--json", env=env, check=False).stdout)
        self.assertEqual((said["outcome"], said["held"], said["unsettled"]), ("held", ["newer"], ["newer"]))
        # A runner that records its code and reads the level is no reason to hold it: the job is queued for it.
        (root / "verification/.state/runner.json").write_text(json.dumps({"pid": runner.pid, "code": {"digest": "d" * 64, "commit": None, "formatLevel": 3}}))
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        self.assertEqual(({job["id"]: job["state"] for job in view["jobs"]}[newer], view["runner"]["reads"]["recorded"], view["idle"]), ("queued", True, False))
        # A runner without a record whose checkout's schema knows the word reads it: the line that added `resources.disk`
        # landed a day before the levels were stated, and its runner is not to be taken for one that cannot read the job.
        (root / "verification/.state/runner.json").unlink()
        (root / "jobs/schema").mkdir(parents=True)
        (root / "jobs/schema/job.schema.json").write_text(json.dumps({"properties": {"resources": {"properties": {"disk": {}}}}}))
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        self.assertEqual(({job["id"]: job["state"] for job in view["jobs"]}[newer], view["runner"]["reads"]["level"]), ("queued", 2))
        (root / "jobs/schema/job.schema.json").write_text(json.dumps({"properties": {"resources": {"properties": {}}}}))
        # What the runner itself published about a job it read is its word, whatever is on record of its level.
        (root / "verification/.state/scheduling.json").write_text(json.dumps({"pid": runner.pid, "jobs": {newer: {"state": "deferred", "why": "no room: 2 of 2 workers busy"}}}))
        row = next(job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"] if job["id"] == newer)
        self.assertEqual((row["state"], row["why"]), ("deferred", f"no room: 2 of 2 workers busy (said by the runner of {root}, pid {runner.pid})"))
        (root / "verification/.state/scheduling.json").unlink()
        # A runner that hands over, in a checkout whose code reads the level by now: the job only waits for that, and
        # a wait on it stays open, since nothing is asked of anyone.
        (root / "verification/.state/runner.json").write_text(json.dumps({"pid": runner.pid, "handover": "landed", "code": {"digest": "d" * 64, "commit": None, "formatLevel": 1}}))
        (root / "jobs/schema/job-format.json").write_text(json.dumps({"schema": "itl-job-format/v1", "level": 3, "introduced": {"resources.disk": 2, "format": 3}}))
        row = next(job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"] if job["id"] == newer)
        self.assertEqual(row["state"], "deferred")
        self.assertIn("its checkout's code now reads level 3, and it hands over to that code once nothing is running", row["why"])
        self.assertEqual(repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "0", env=env, check=False).returncode, 3)
        (root / "jobs/schema/job-format.json").unlink()
        (root / "verification/.state/runner.json").write_text(json.dumps({"pid": runner.pid, "code": {"digest": "d" * 64, "commit": None, "formatLevel": 1}}))
        # Asked for again without the word, the same work runs now: the row is the new job, which needs no level.
        refused = repo.pipeline("resubmit", newer, "--drop", "steps", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--drop steps: `steps` is part of what the job is", refused.stderr)
        self.assertIn("has no such word", repo.pipeline("resubmit", newer, "--drop", "resources.fetch", check=False).stderr)
        repo.pipeline("resubmit", newer, "--drop", "resources.disk")
        repo.commit("asked for again without the reservation")
        again = json.loads((repo.dir / "verification/batches/replays.json").read_text())["rows"]["newer"]["current"]
        job = repo.job(again)
        self.assertEqual((job["supersedes"], "disk" in job["resources"], "format" in job, job["batch"]["work"]), (newer, False, False, repo.job(newer)["batch"]["work"]))
        view = json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)
        self.assertEqual({job["id"]: job["state"] for job in view["jobs"]}[again], "queued")

    def test_a_runner_elsewhere_that_refused_a_job_is_quoted_and_a_drained_queue_holds_a_wait_no_longer(self):
        repo = self.repo()
        rows = self.batch(repo, [{"row": "plain"}])
        plain = rows["plain"]["current"]
        env, runner, root = self.another_workspace()
        (root / "verification/.state/scheduling.json").write_text(json.dumps({"pid": runner.pid, "jobs": {plain: {"state": "invalid", "why": "resources: Additional properties are not allowed"}}}))
        row = next(job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"] if job["id"] == plain)
        self.assertEqual((row["state"], row["why"]), ("invalid", f"resources: Additional properties are not allowed (said by the runner of {root}, pid {runner.pid})"))
        (root / "verification/.state/scheduling.json").unlink()
        repo.pipeline("drain", "--reason", "the disk is being enlarged", env=env)
        waited = repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "600", env=env, check=False)
        self.assertEqual(waited.returncode, 5, waited.stdout + waited.stderr)
        self.assertIn(f"  plain: {plain} is held: ", waited.stdout)
        self.assertIn("the disk is being enlarged", waited.stdout)

    def test_a_wait_does_not_call_a_batch_settled_while_its_result_is_staged_where_nobody_here_can_read_it(self):
        """VF-097 item 19, reproduced: `wait --batch` printed `settled: 1 finished` for a pin job asked for again, and
        the lock composed right after found none of its outputs. The job had ended 20 s before, in the watcher's
        workspace, and was not collected yet: `finished` there, and in no commit."""
        repo = self.repo()
        rows = self.batch(repo, [{"row": "pin"}])
        pin = rows["pin"]["current"]
        env, runner, root = self.another_workspace(staged={pin: "passed"})
        row = next(job for job in json.loads(repo.pipeline("view", "--rev", "HEAD", env=env).stdout)["jobs"] if job["id"] == pin)
        self.assertEqual((row["state"], row["result"]["where"]), ("finished", "staged-elsewhere"))
        waited = repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "0", env=env, check=False)
        self.assertEqual(waited.returncode, 3, waited.stdout)
        self.assertIn("batch replays: timeout: 1 finished; not settled: pin", waited.stdout)
        self.assertTrue((Path(env["VERIFY_REPO_STORE"]) / "verification-collect-through").is_file())
        self.assertIn(f"  pin: {pin} has finished and is not collected yet (staged in {root})", waited.stdout)
        self.assertIn("not collected yet: its outputs are in no commit", repo.pipeline("batch", "replays", "--rev", "HEAD", env=env).stdout)
        receipt = repo.pipeline("wait", "--collected", pin, "--rev", "HEAD", "--timeout", "0",
                                "--json", env=env, check=False)
        self.assertEqual(receipt.returncode, 3, receipt.stderr)
        self.assertEqual(json.loads(receipt.stdout)["jobs"][0]["state"], "finished")
        # Staged in this workspace's own state, its outputs can be read here, and the batch is settled.
        results = repo.dir / "verification/.state/results" / pin
        results.mkdir(parents=True)
        (results / "result.json").write_text(json.dumps({"id": pin, "status": "passed", "summary": "passed: a stand-in"}))
        self.assertEqual(repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "0", check=False).returncode, 0)

    def test_a_resolver_whose_result_another_head_records_has_ended_for_the_job_that_waits_for_its_receipt(self):
        """Two landed-tests jobs read `waiting: resolution job ... has not finished` for a day on the run's line while
        their resolvers had failed and been collected on the watcher's: the status of a result on another head was
        never read."""
        repo = self.repo()
        self.withheld(repo)
        resolver = repo.submit2("Resolve readiness 0d0d", "resolve", "--label", f"readiness:{KEY}", "--run", "true")
        rows = self.batch(repo, [{"row": "task", "override": {"needs": [{"readiness": KEY}], "environment": {"network": "none"}}}])
        main = repo.git("rev-parse", "HEAD")
        # The watcher's line: the resolver's result, collected and committed on a head this checkout is not on.
        folder = repo.dir / "verification/results" / resolver
        folder.mkdir(parents=True)
        (folder / "result.json").write_text(json.dumps({"id": resolver, "status": "failed", "summary": "failed: step 1 (resolve) exited 1"}))
        repo.commit("the watcher collected the resolver's result")
        repo.git("branch", "watcher", "HEAD")
        repo.git("update-ref", "HEAD", main)
        shutil.rmtree(repo.dir / "verification/results")
        repo.git("reset", "-q")
        view = json.loads(repo.pipeline("view", "--rev", "HEAD").stdout)
        jobs = {job["id"]: job for job in view["jobs"]}
        self.assertEqual(jobs[resolver]["state"], "recorded-elsewhere")
        self.assertEqual(jobs[rows["task"]["current"]]["state"], "blocked")
        self.assertIn("readiness 0d0d0d0d0d0d was withheld at the fetch stage (absent)", jobs[rows["task"]["current"]]["why"])
        self.assertEqual(repo.pipeline("wait", "--batch", "replays", "--rev", "HEAD", "--timeout", "600", check=False).returncode, 0)


class TheReasonUnderItsName(View):
    """A reader of the view asked a blocked job's row for its `reason` and got None, while `status` named the
    withheld readiness on the job's line (the campaigns of 2026-12-03): the row said it under `why` alone, and for a
    job that is running here, or finished and not collected, it said nothing where `status` did. Every row carries
    its reason as `reason`, the words `status` prints, from the one place that decides the state."""

    batch, withheld = HeldWork.batch, HeldWork.withheld       # the fixtures, without that class's tests

    def test_a_blocked_job_s_reason_is_in_the_view_in_the_words_status_prints(self):
        repo = self.repo()
        self.withheld(repo)
        rows = self.batch(repo, [{"row": "withheld", "override": {"needs": [{"readiness": KEY}], "environment": {"network": "none"}}}])
        blocked = rows["withheld"]["current"]
        runs = repo.submit2("Runs and is not collected", "build", "--run", "true")
        behind = repo.submit2("Waits for the blocked one", "build", "--needs", blocked, "--run", "true")
        repo.commit("jobs")
        repo.pipeline("run", "--rev", "HEAD")
        view, _ = self.view(repo)
        jobs = {job["id"]: job for job in view["jobs"]}
        said = "readiness 0d0d0d0d0d0d was withheld at the fetch stage (absent): g:parent:1.0-SNAPSHOT: no such file"
        self.assertEqual((jobs[blocked]["state"], jobs[blocked]["reason"]), ("blocked", said))
        self.assertEqual(jobs[behind]["state"], "blocked")
        self.assertIn(said, jobs[behind]["reason"])                       # the first cause, through the job it waits for
        # (A receipt in the checkout that no commit should take is named by `status` with the command that settles it: VF-103.)
        heavy = repo.dir / "verification/readiness/receipts" / f"{'9a' * 32}.json"
        heavy.parent.mkdir(parents=True, exist_ok=True)
        with open(heavy, "wb") as large:
            large.truncate((16 << 20) + 1)
        status = repo.pipeline("status", "--rev", "HEAD").stdout
        self.assertIn("1 readiness receipt(s) here are over 16 MiB, which no commit should take", status)
        self.assertIn("9a9a9a9a9a9a (16,777,217 bytes). `python3 jobs/readiness.py slim` says what it would do", status)
        for job_id in (blocked, behind):
            line = next(row for row in status.splitlines() if job_id in row)
            self.assertTrue(line.endswith("; cannot run here: blocked: " + jobs[job_id]["reason"]), line)
        # Finished here and not collected: `status` lists it under that heading, and the row says so too.
        self.assertEqual(jobs[runs]["state"], "finished")
        self.assertIn("not collected", jobs[runs]["reason"])
        # Every row has the key, and the two names never disagree; only a collected result needs no reason.
        for job in view["jobs"]:
            self.assertEqual(job["reason"], job.get("why"), job["id"])
            self.assertEqual(job["reason"] is None, job["state"] == "collected", job["id"])
        batch = json.loads(repo.pipeline("batch", "replays", "--json").stdout)
        self.assertEqual([row["reason"] for row in batch["rows"]], [said])


class ARunnersCode(View):
    """VF-097 items 17 and 20: the runner at work ran the line before the run's, said nothing of which, and went on
    running it after the run landed."""

    @cost("timing", "live --watch runner with poll_seconds=1 and five 90 s polling loops (~22-52 s); "
          "no longer checks live runner code-format holding and exec handover after landing by default")
    def test_a_runner_records_its_code_holds_a_job_of_a_newer_format_and_hands_over_after_a_landing(self):
        repo = Repo(poll_seconds=1)
        self.addCleanup(repo.close)
        table = repo.dir / "jobs/schema/job-format.json"
        landed = table.read_text()
        # The line before: its job format has no level above the first.
        table.write_text(json.dumps({"schema": "itl-job-format/v1", "level": 1, "introduced": {}}))
        repo.commit("the watcher's line")
        runner = subprocess.Popen([sys.executable, repo.ENTRY, "run", "--rev", "HEAD", "--watch"], cwd=repo.dir, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, env=dict(os.environ, VERIFY_REPO=str(repo.dir)))
        self.addCleanup(lambda: (runner.poll() is None and runner.kill(), runner.wait(), runner.stdout.close()))
        state = repo.dir / "verification/.state"

        def wait_for(what, test, seconds=90):
            deadline = time.monotonic() + seconds
            while not (found := test()):
                self.assertLess(time.monotonic(), deadline, f"waited {seconds} s for {what}")
                self.assertIsNone(runner.poll(), "the runner ended")
                time.sleep(0.1)
            return found

        def record():
            try:
                return json.loads((state / "runner.json").read_text())
            except (OSError, ValueError):
                return None
        first = wait_for("the runner's record of its code", record)
        self.assertEqual((first["pid"], first["code"]["formatLevel"], len(first["code"]["digest"]), first["handover"]), (runner.pid, 1, 64, "landed"))
        # A run's line commits a job that needs the format of its own line.
        job_id = repo.submit2("Uses a word of the run's line", "build", "--run", "true")
        path = repo.job_path(job_id)
        path.write_text(json.dumps({**json.loads(path.read_text()), "format": 3}, indent=2) + "\n")
        repo.commit("a job of the run's line")
        row = wait_for("the job to be held", lambda: next((j for j in self.view(repo)[0]["jobs"] if j["id"] == job_id and j["state"] == "held"), None))
        self.assertIn(f"it needs job format level 3, and the runner at work here (pid {runner.pid}) reads level 1", row["why"])
        self.assertIn("hands over to the landed code once this line has landed there", row["why"])
        view, _ = self.view(repo)
        self.assertEqual((view["runner"]["code"]["formatLevel"], view["runner"]["reads"]["level"], view["runner"]["stale"], view["idle"]), (1, 1, False, True))
        self.assertFalse((state / "runner-handovers.jsonl").exists())
        # The run lands: the checkout's code is the run's line now. The runner, with nothing running, hands over.
        table.write_text(landed)
        repo.commit("the run's line lands")
        result = wait_for("the job to run on the landed code", lambda: (state / "results" / job_id / "result.json").is_file() and
                          json.loads((state / "results" / job_id / "result.json").read_text()))
        self.assertEqual((result["status"], result["runner"]["code"]["formatLevel"]), ("passed", json.loads((HERE / "schema/job-format.json").read_text())["level"]))
        log = lambda: [json.loads(line) for line in (state / "runner-handovers.jsonl").read_text().splitlines()]
        handed = log()
        self.assertEqual([(h["from"]["formatLevel"], h["to"]["formatLevel"], h["from"]["digest"] == first["code"]["digest"]) for h in handed], [(1, json.loads((HERE / "schema/job-format.json").read_text())["level"], True)])
        after = record()
        self.assertEqual((after["pid"], after["code"]["formatLevel"], after["code"]["digest"]), (runner.pid, handed[0]["to"]["formatLevel"], handed[0]["to"]["digest"]))      # the same process, another image
        # An edit under way in the working copy is no landing: the runner is not handed over to code nobody committed.
        broken = repo.dir / "jobs/scheduling.py"
        kept = broken.read_text()
        broken.write_text(kept + "\n# an edit somebody is in the middle of\n")
        refused = wait_for("the first refusal", lambda: [h for h in log() if h.get("refused")])
        self.assertIn("it is not the checkout's last commit", refused[0]["refused"])
        # Nor to code that does not start, committed though it is (a conflict a landing left in a file).
        broken.write_text(kept + "\n<<<<<<< a conflict a landing left\n")
        repo.commit("a landing that left a conflict")
        refused = wait_for("the second refusal", lambda: [h for h in log() if h.get("refused") and "does not start" in h["refused"]])
        self.assertIn("SyntaxError", refused[0]["refused"])
        self.assertEqual((record()["code"]["digest"], runner.poll()), (after["code"]["digest"], None))      # it goes on as it is
        broken.write_text(kept)
        repo.commit("put right")
        self.assertEqual(len([h for h in log() if h.get("to")]), 1)
        runner.terminate()
        out, _ = runner.communicate(timeout=60)
        self.assertIn("code: ", out)
        self.assertIn("job format level 1; it hands over to its checkout's code when that changes and nothing is running", out)
        self.assertIn(f"{job_id}: held: it needs job format level 3 and this runner's code reads level 1", out)
        self.assertIn("handing over to the landed code: ", out)
        self.assertIn("not handing over to the code on disk", out)
        self.assertIn("stopping on SIGTERM", out)

    def test_every_word_of_a_jobs_schema_has_the_level_it_came_with(self):
        """A word added to a job's format without a level would make a job a runner of the line before reads as no job
        at all, and nothing would say why: the list is held to the schemas."""
        import pipeline
        table = json.loads((HERE / "schema/job-format.json").read_text())
        known = {  # level 1: what both formats had when no level was stated
            "v2": ["$schema", "schema", "id", "title", "description", "purpose", "workload", "labels", "links", "expected", "case", "batch", "submitted", "source", "needs",
                   "priority", "requires", "resources", "environment", "steps", "stopOnFailure", "outputs", "supersedes"],
            "v1": ["$schema", "schema", "id", "title", "description", "kind", "capabilities", "links", "expected", "submitted", "revision", "priority", "requires", "resources",
                   "env", "steps", "stopOnFailure", "outputs", "supersedes"],
            "resources": ["cpus", "memory", "duration", "memoryLimit", "timeout", "fetch", "notes"]}
        for name, path in (("v2", HERE / "schema/job.schema.json"), ("v1", HERE.parent / "verification/schema/job.schema.json")):
            schema = json.loads(path.read_text())
            later = sorted(set(schema["properties"]) - set(known[name]))
            self.assertEqual(later, sorted(k for k in table["introduced"] if "." not in k), f"{path.name}: a top-level word with no level in jobs/schema/job-format.json")
            more = sorted(f"resources.{k}" for k in set(schema["properties"]["resources"]["properties"]) - set(known["resources"]))
            self.assertEqual(more, sorted(k for k in table["introduced"] if k.startswith("resources.")), f"{path.name}: a word of resources with no level")
            turn = schema["properties"]["submitted"]["properties"]["turn"]
            self.assertEqual(set(turn["required"]), {"leg", "cycle"})
            self.assertFalse(turn["additionalProperties"])
        self.assertEqual(pipeline.format_needed({"submitted": {"turn": {"leg": 1, "cycle": 2}}}),
                         (10, ["submitted.turn"]))
        plain = {"projectWork": {"inputs": {}}}
        self.assertEqual(pipeline.stamp_format(plain)["format"], 6)
        plain["projectWork"]["reader"] = "schedule-cover/v1"
        self.assertEqual(pipeline.stamp_format(plain)["format"], 11)
        self.assertEqual(table["level"], max([*table["introduced"].values(), *table["operation"].values()]))
        # A job on a readiness is of the level its operation's words need: the runner makes the view and the door its
        # steps run behind (gRPC #13083's and Jackson Dataformats Binary #905's task jobs failed on a runner of the
        # line before, which knew neither a pin nor a tree beside the base).
        plain = {"door": {"tools": ["gradle"], "held": [{"layout": "maven", "path": "m2"}]}}
        self.assertEqual([pipeline.operation_level(o) for o in (plain, {"door": {"tools": [], "pins": [{"path": "g/a/1/a-1.pom", "sha256": "ab" * 32}]}},
                                                              {"door": {"ivy": ["https://dist.example.org/"]}}, {"door": {"ivy": []}}, {},
                                                              {"door": {"held": [{"layout": "maven", "path": "m2"}, {"layout": "maven", "read": "/srv/tree", "owns": True}]}},
                                                              {"door": {"content": [{"repository": "https://r.example.org/", "groups": ["g"]}]}})],
                         [1, 4, 4, 1, 1, 4, 4])
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / pipeline.readiness.FOLDER
            folder.mkdir(parents=True)
            (folder / "aa.json").write_text(json.dumps(plain))
            (folder / "bb.json").write_text(json.dumps({"door": {"pins": [{"path": "g/a/1/a-1.pom", "sha256": "ab" * 32}]}}))
            self.assertEqual([pipeline.readiness_level({"needs": needs}, d) for needs in ([], [{"job": "x"}], [{"readiness": "aa"}], [{"readiness": "aa"}, {"readiness": "bb"}],
                                                                                         [{"readiness": "not-there"}])], [1, 1, 1, 4, 1])
            from unittest import mock
            with mock.patch.object(pipeline, "ROOT", Path(d)):
                self.assertEqual((pipeline.stamp_format({"needs": [{"readiness": "bb"}]}).get("format"), pipeline.stamp_format({"needs": [{"readiness": "aa"}]}).get("format")), (4, None))
        self.assertEqual(sorted(table["levels"], key=int), [str(n) for n in range(1, table["level"] + 1)])
        # A job states a level only when it needs one above the first, so that every runner reads a job of the first.
        self.assertEqual((pipeline.format_needed({"resources": {"cpus": 1}}), pipeline.format_needed({"resources": {"disk": "1G"}}), pipeline.format_needed({"format": 9})),
                         ((1, []), (2, ["resources.disk"]), (9, [])))
        direct = {"run": "python3 lib/tools/tests_leave_nothing.py", "promises": {"tests": {"min": 700}}}
        self.assertEqual(pipeline.format_needed({"steps": [direct]}), (4, ["repository-test-runner"]))
        self.assertEqual(pipeline.stamp_format({"steps": [direct]})["format"], 4)
        self.assertEqual(pipeline.format_needed({"steps": [{**direct, "run": "python3 -m unittest"}]}), (1, []))
        self.assertEqual(pipeline.format_needed({"steps": [{**direct, "promises": {"tests": {"reports": ["target/*.xml"]}}}]}), (1, []))
        self.assertEqual(("format" in pipeline.stamp_format({"resources": {"disk": "1G"}}), "format" in pipeline.stamp_format({"format": 3, "resources": {}}, keep=False)), (False, False))
        # A level a job states beyond its words is its submitter's own word for what it needs of the runner, and stays.
        self.assertEqual((pipeline.stamp_format({"format": 4, "resources": {"disk": "1G"}})["format"], pipeline.stamp_format({"format": 3, "resources": {}})["format"]), (4, 3))
        # A checkout that states no level is read from its schema: the line that knew `resources.disk` reads level 2.
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(pipeline.job_format(d), {"level": 1, "introduced": {}, "stated": False})
            (Path(d) / "jobs/schema").mkdir(parents=True)
            (Path(d) / "jobs/schema/job.schema.json").write_text(json.dumps({"properties": {"resources": {"properties": {"disk": {}}}}}))
            self.assertEqual(pipeline.job_format(d)["level"], 2)

    @cost("tool")
    def test_keeper_inventory_excludes_deletions_unrelated_edits_and_other_attempts(self):
        repo = self.repo()
        (repo.dir / "files").mkdir()
        original = repo.dir / "files/original.txt"
        original.write_text("source")
        first = repo.submit2("Directory output", "build", "--output", "files",
                             "--run", "mv files/original.txt files/moved.txt")
        second = repo.submit2("Unrelated", "build", "--run", "true")
        repo.commit("two pending jobs")
        pinned = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo.dir)
        repo.pipeline("run", "--rev", "HEAD")
        self.assertEqual(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo.dir), pinned)
        args = ("collect", "--json", "--keep-staged", "--keeper")
        self.assertNotEqual(repo.pipeline(*args, check=False).returncode, 0)
        index = repo.dir / "verification/results/index.json"
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text("uncommitted index")
        self.assertNotEqual(repo.pipeline(*args, first, check=False).returncode, 0)
        self.assertEqual(index.read_text(), "uncommitted index")
        index.unlink()
        unrelated = repo.dir / "verification/jobs/unrelated.json"
        unrelated.write_text("{}")
        taken = json.loads(repo.pipeline(*args, first).stdout)
        self.assertEqual(taken["stagedKept"], [first])
        paths = taken["inventory"]
        self.assertIn("files/moved.txt", paths)
        self.assertIn("verification/results/index.json", paths)
        self.assertNotIn("files/original.txt", paths)
        self.assertNotIn("verification/jobs/unrelated.json", paths)
        self.assertEqual(original.read_text(), "source")
        self.assertTrue(all((repo.dir / name).is_file() for name in paths))
        self.assertNotEqual(repo.pipeline(*args, second, check=False).returncode, 0)
        recovered = json.loads(repo.pipeline(*args, first, second).stdout)
        self.assertIn(first, [row["id"] for row in recovered["uncommitted"]])
        self.assertIn(second, [row["id"] for row in recovered["collected"]])

    @cost("tool")
    def test_keeper_inventory_leaves_out_ignored_untracked_outputs(self):
        # A setup's reports under an ignored `out/` are applied for their reader, but no commit can hold
        # them: an inventory naming them never matches the writer's snapshot (Boot U17, 2026-12-21).
        repo = self.repo()
        (repo.dir / ".gitignore").write_text("out/\n")
        job = repo.submit2("Setup report", "build", "--output", "out/report.json", "--output", "kept.txt",
                           "--run", "mkdir -p out && echo 1 > out/report.json && echo 2 > kept.txt")
        repo.commit("a job with an ignored output")
        repo.pipeline("run", "--rev", "HEAD")
        taken = json.loads(repo.pipeline("collect", "--json", "--keep-staged", "--keeper", job).stdout)
        paths = taken["inventory"]
        self.assertIn("kept.txt", paths)
        self.assertNotIn("out/report.json", paths)
        self.assertEqual((repo.dir / "out/report.json").read_text(), "1\n")
        self.assertEqual(subprocess.check_output(["git", "check-ignore", "out/report.json"], cwd=repo.dir, text=True),
                         "out/report.json\n")
        self.assertTrue(all((repo.dir / name).is_file() for name in paths))

    @cost("tool")
    def test_keep_staged_defers_release_until_release_staged_and_batched_sources_match(self):
        import pipeline
        from unittest import mock

        repo = self.repo()
        j1 = repo.submit2("First job", "build", "--output", "one.txt", "--run", "echo 1 > one.txt")
        repo.commit("add job 1")
        j2 = repo.submit2("Second job", "build", "--output", "two.txt", "--run", "echo 2 > two.txt")
        repo.commit("add job 2")

        # Batched source lookup matches individual git log -1 for every job.
        rev = subprocess.check_output(["git", "-C", str(repo.dir), "rev-parse", "HEAD"], text=True).strip()
        with mock.patch.object(pipeline, "ROOT", repo.dir):
            jobs = pipeline.committed_jobs(rev)
            self.assertEqual({j["id"] for j, _, _ in jobs}, {j1, j2})
            for job, path, source in jobs:
                direct = subprocess.check_output(["git", "-C", str(repo.dir), "log", "-1", "--format=%H", rev, "--", path], text=True).strip()
                self.assertEqual(source, direct)

        repo.pipeline("run", "--rev", "HEAD")
        kept = json.loads(repo.pipeline("collect", "--json", "--keep-staged").stdout)
        self.assertEqual(sorted(kept["stagedKept"]), sorted([j1, j2]))
        staged_dir = repo.dir / "verification/.state/results"
        self.assertTrue((staged_dir / j1 / "result.json").is_file())
        self.assertTrue((staged_dir / j2 / "result.json").is_file())

        # A prepared commit or an older receipt under the same name is not admission.
        def refuse(*jobs):
            release = repo.pipeline("collect", "--json", "--release-staged", *jobs, check=False)
            self.assertNotEqual(release.returncode, 0)
            self.assertTrue(all(not row["released"] for row in json.loads(release.stdout)["released"]))
            for job in jobs:
                self.assertTrue((staged_dir / job / "result.json").exists())

        refuse(j1, j2)
        self.assertEqual(sorted(json.loads(repo.pipeline("collect", "--json").stdout)["stagedKept"]), sorted([j1, j2]))
        line = "refs/itl/writer/v1/line"
        repo.git("update-ref", line, rev)
        admitted = repo.commit("admit collected results")
        refuse(j1, j2)
        receipt = pipeline.layout.find_result(repo.dir, j1) / "result.json"
        saved = receipt.read_bytes()
        receipt.write_bytes(saved + b" ")
        wrong = repo.commit("different bytes with the same staged digest")
        receipt.write_bytes(saved)
        repo.git("update-ref", line, wrong)
        refuse(j1)
        self.assertEqual(self.view(repo)[0]["collectedNotCommitted"], [j1])
        repo.git("update-ref", line, admitted)
        after_crash, _ = self.view(repo)
        self.assertEqual(after_crash["collectedNotCommitted"], [])
        self.assertEqual(sorted(after_crash["stagedForRelease"]), sorted([j1, j2]))
        released = json.loads(repo.pipeline("collect", "--json", "--release-staged", j1, j2).stdout)
        self.assertEqual(sorted(r["id"] for r in released["released"] if r["released"]), sorted([j1, j2]))
        self.assertFalse((staged_dir / j1).exists())
        self.assertFalse((staged_dir / j2).exists())

        # recorded_on_heads persists its immutable per-tree cache and reloads cleanly across cleared memory.
        with mock.patch.object(pipeline, "ROOT", repo.dir):
            pipeline._RECORDED.clear()
            pipeline._RESULT_TREE.clear()
            first_heads = pipeline.recorded_on_heads()
            self.assertIn(j1, first_heads)
            cache = pipeline._recorded_cache_path()
            self.assertIsNotNone(cache)
            self.assertTrue(cache.is_file())
            pipeline._RECORDED.clear()
            pipeline._RESULT_TREE.clear()
            second_heads = pipeline.recorded_on_heads()
            self.assertEqual(first_heads, second_heads)
            cache.write_text(json.dumps({pipeline._RESULT_TREE[admitted]: [{}]}))
            pipeline._RECORDED.clear()
            pipeline._RESULT_TREE.clear()
            self.assertIn(j1, pipeline.recorded_on_heads())

        # Directory history without merge diffs reported one of the parents as
        # the job source even when a manual resolution supplied the actual spec.
        path = repo.job_path(j1)
        path.write_bytes(path.read_bytes() + b" ")
        left = repo.commit("left version")
        repo.git("update-ref", "HEAD", wrong)
        path.write_bytes(path.read_bytes() + b" ")
        right = repo.commit("right version")
        path.write_bytes(path.read_bytes() + b" ")
        repo.git("add", "-A")
        merge = repo.git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid",
                         "commit-tree", repo.git("write-tree"), "-p", left, "-p", right, "-m", "resolve job")
        with mock.patch.object(pipeline, "ROOT", repo.dir):
            jobs = pipeline.committed_jobs(merge)
            self.assertEqual({j["id"]: src for j, _, src in jobs}[j1], merge)
            for _, rel, source in jobs:
                self.assertEqual(source, repo.git("log", "-1", "--format=%H", merge, "--", rel))

    @cost("tool")
    def test_view_ignores_a_sibling_jj_workspace_parented_on_the_empty_root_commit(self):
        if not shutil.which("jj"):
            self.skipTest("jj not installed")
        repo = self.repo()
        job = repo.submit2("Survives a workspace on jj root", "build", "--run", "true")
        repo.commit("job")
        subprocess.run(["jj", "git", "init", "--colocate", str(repo.dir)], check=True, capture_output=True)
        side = repo.dir.parent / f"{repo.dir.name}-side-root"
        self.addCleanup(shutil.rmtree, side, True)
        subprocess.run(["jj", "workspace", "add", "--name", "side-root", "-r", "root()", str(side)],
                       cwd=repo.dir, check=True, capture_output=True)
        # Confirm the sibling workspace actually puts jj's empty root commit in parents(working_copies()).
        raw = subprocess.run(["jj", "log", "--no-graph", "--ignore-working-copy", "-r", "parents(working_copies())",
                              "-T", 'commit_id ++ "\\n"'], cwd=repo.dir, check=True, capture_output=True, text=True)
        self.assertIn("0" * 40, raw.stdout.split())
        view = json.loads(repo.pipeline("view").stdout)
        self.assertEqual(view["snapshot"]["views"]["queue"], "available")
        self.assertNotIn("0" * 40, view["snapshot"]["queueHeads"])
        self.assertEqual({row["id"]: row["state"] for row in view["jobs"]}[job], "queued")


class PriorityHoldDecisions(unittest.TestCase):
    # guards: esc-8fc2d2d0e92549399ce53c6307338abf
    def test_priority_hold_lifecycle_and_superseded_resolve_decisions(self):
        from types import SimpleNamespace
        import pipeline as p
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        op = {"title": "Made-up release check"}
        key = p.readiness.key(op)
        op_file = root / p.readiness.FOLDER / f"{key}.json"
        op_file.parent.mkdir(parents=True, exist_ok=True)
        op_file.write_text(json.dumps(op))
        config = {"runner": {"machine_name": "fixture", "state_dir": root / "state", "fetch_allow": []}}
        facts = dict(
            collected_index={}, recorded_on_heads={}, runner_pid=None, workspace_elsewhere=None,
            runner_record={}, format_read={"level": 1, "handsOver": False}, drain_mark=None,
            permits_now=None, originals=None, repo_store=None, validate=[], project_problems=[],
            format_needed=(1, []), disk_view={}, job_format={"level": 1}, code_digest="fixture",
            readiness_answer=lambda k: dict(state="waiting", why="mock"),
            sources_not_allowed=[], load_config=config, submitted_by={"at": "2027-01-01T00:00:00Z"},
            stamp_format=None, proposed_sources=[],
        )
        need_row = lambda i, rev="b" * 40: (dict(id=i, priority=1, needs=[dict(readiness=key)], purpose="maintenance"), f"{i}.json", rev)
        rep_row = lambda target: (dict(id="replacement", supersedes=target, purpose="maintenance"), "replacement.json", "c" * 40)

        def call_resolve(view, *, keys, again=False, source=None, dry_run=True):
            args = SimpleNamespace(keys=keys, again=again, source=source, json=True, dry_run=dry_run)
            buf = io.StringIO()
            with mock.patch.object(p, "view_of", return_value=view), \
                    mock.patch.object(p, "request_operation", return_value=op) as lookup, \
                    contextlib.redirect_stdout(buf):
                p.cmd_resolve(args)
            return json.loads(buf.getvalue()), lookup.call_count

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(p, "ROOT", root))
            for name, value in facts.items():
                stack.enter_context(mock.patch.object(p, name, return_value=value))
            stack.enter_context(mock.patch.object(p, "committed_jobs", return_value=[need_row("frozen"), need_row("free"), need_row("old_need")]))
            stack.enter_context(mock.patch.object(p, "default_rev", return_value="b" * 40))
            stack.enter_context(mock.patch.object(p, "resolve", side_effect=lambda r: r))
            stack.enter_context(mock.patch.object(p, "show", side_effect=lambda r, path: (root / path).read_bytes()))
            # Argument validation and persistence for prioritize --hold.
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                p.cmd_prioritize(SimpleNamespace(ids=["frozen"], hold=True, clear=False, priority=None, reason=None))
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                p.cmd_prioritize(SimpleNamespace(ids=["frozen"], hold=True, clear=True, priority=None, reason="bad"))
            with contextlib.redirect_stdout(io.StringIO()):
                p.cmd_prioritize(SimpleNamespace(ids=["frozen"], hold=True, clear=False, priority=None, reason="fixture hold"))
            listed = io.StringIO()
            with contextlib.redirect_stdout(listed):
                p.cmd_prioritize(SimpleNamespace(ids=[], hold=False, clear=False, priority=None, reason=None))
            self.assertIn("HELD  frozen  fixture hold", listed.getvalue())
            # Sole held job (normal and oversized) suppresses unanswered, sources.asked, and all resolve routes.
            for unsuitable in (False, True):
                plan = dict(cpus=1, memoryEstimate=1, memoryLimit=1, durationEstimate=1, timeout=1,
                            cannotRun=["too small"] if unsuitable else [])
                with mock.patch.object(p, "queued_jobs", return_value=[need_row("frozen")]), \
                        mock.patch.object(p, "plan", return_value=plan), \
                        mock.patch.object(p, "sources_not_allowed", return_value=[{"url": "https://example.invalid", "for": "tool"}]):
                    view = p.lifecycle_view(config, ["b" * 40])
                row = next(j for j in view["jobs"] if j["id"] == "frozen")
                self.assertEqual((row["state"], row.get("priorityHeld")), ("unschedulable" if unsuitable else "held", True))
                self.assertEqual(view["sources"]["asked"], [])
                self.assertIs(view["readiness"][0]["unanswered"], False)
                if not unsuitable:
                    self.assertEqual(row["heldFor"], {"kind": "priority-hold", "reason": "fixture hold"})
                    self.assertIs(view["idle"], True)
                    self.assertIn("[held]  frozen", "\n".join(p.legacy_rows(view)["pending"]))
                    status_out = io.StringIO()
                    with mock.patch.object(p, "view_of", return_value=view), contextlib.redirect_stdout(status_out):
                        p.cmd_status(SimpleNamespace(json=False, all=False, ids=["frozen"]))
                    self.assertIn("frozen  held  held in verification/priorities.json: fixture hold", status_out.getvalue())
                auto_res, auto_calls = call_resolve(view, keys=[], again=False, source=None)
                self.assertEqual((auto_res["written"], auto_res["skipped"], auto_calls), ([], [], 0))
                for source in (None, "c" * 40):
                    res, calls = call_resolve(view, keys=[key[:12]], again=True, source=source)
                    self.assertEqual((res["written"], calls), ([], 0))
                    self.assertIn("held in verification/priorities.json", res["skipped"][0]["why"])
            # Held requester with a queued replacement stays suppressed under --again --source in normal and oversized hosts,
            # while adding an active unheld consumer re-enables unanswered and resolution.
            for shared in (False, True):
                for unsuitable in (False, True):
                    plan = dict(cpus=1, memoryEstimate=1, memoryLimit=1, durationEstimate=1, timeout=1,
                                cannotRun=["too small"] if unsuitable else [])
                    jobs_in = [need_row("frozen"), rep_row("frozen")] + ([need_row("free")] if shared else [])
                    with mock.patch.object(p, "queued_jobs", return_value=jobs_in), mock.patch.object(p, "plan", return_value=plan):
                        view = p.lifecycle_view(config, ["b" * 40])
                    self.assertIs(view["readiness"][0]["unanswered"], shared)
                    res, calls = call_resolve(view, keys=[key[:12]], again=True, source="c" * 40)
                    if shared:
                        self.assertEqual((len(res["written"]), calls), (1, 1))
                    else:
                        self.assertEqual((res["written"], calls), ([], 0))
                        self.assertIn("held in verification/priorities.json", res["skipped"][0]["why"])
            # Superseded-only positive control (unheld old_need) works under --again --source, and holding old_need stops it.
            plan_ok = dict(cpus=1, memoryEstimate=1, memoryLimit=1, durationEstimate=1, timeout=1, cannotRun=[])
            with mock.patch.object(p, "queued_jobs", return_value=[need_row("old_need"), rep_row("old_need")]), \
                    mock.patch.object(p, "plan", return_value=plan_ok):
                view_unheld = p.lifecycle_view(config, ["b" * 40])
            no_src, no_src_calls = call_resolve(view_unheld, keys=[key[:12]], again=True, source=None)
            self.assertEqual((no_src["written"], no_src_calls), ([], 0))
            self.assertIn("no active consumer", no_src["skipped"][0]["why"])
            with_src, with_src_calls = call_resolve(view_unheld, keys=[key[:12]], again=True, source="c" * 40)
            self.assertEqual((len(with_src["written"]), with_src_calls), (1, 1))
            with contextlib.redirect_stdout(io.StringIO()):
                p.cmd_prioritize(SimpleNamespace(ids=["old_need"], hold=True, clear=False, priority=None, reason="hold old"))
            with mock.patch.object(p, "queued_jobs", return_value=[need_row("old_need"), rep_row("old_need")]), \
                    mock.patch.object(p, "plan", return_value=plan_ok):
                view_held = p.lifecycle_view(config, ["b" * 40])
            held_src, held_src_calls = call_resolve(view_held, keys=[key[:12]], again=True, source="c" * 40)
            self.assertEqual((held_src["written"], held_src_calls), ([], 0))
            self.assertIn("held in verification/priorities.json", held_src["skipped"][0]["why"])
            # Clearing releases the hold cleanly.
            with contextlib.redirect_stdout(io.StringIO()):
                p.cmd_prioritize(SimpleNamespace(ids=["frozen"], hold=False, clear=True, priority=None, reason=None))
            self.assertIsNone(p.scheduling.hold_of({"id": "frozen"}, p.load_priorities("b" * 40)))


class PriorityHoldCli(View):
    # guards: esc-a49275bcda38454496df1cf12db598ad
    @cost("tool")
    def test_priority_hold_cli_blocks_run_until_cleared(self):
        repo = self.repo()
        plain = repo.submit2("Plain maintenance job", "maintenance", "--run", "true")
        repo.commit("plain job")
        repo.pipeline("prioritize", plain, "--hold", "--reason", "dropped in cli test")
        repo.commit("hold plain job")
        pinned = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo.dir)
        repo.pipeline("run", "--rev", "HEAD", "--min-priority", "-100")
        named = repo.pipeline("run", "--rev", "HEAD", plain).stdout
        self.assertEqual(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo.dir), pinned)
        self.assertIn(f"{plain}: held: held in verification/priorities.json: dropped in cli test", named)
        self.assertFalse((repo.dir / "verification/.state/results" / plain).exists())
        repo.pipeline("prioritize", plain, "--clear")
        repo.commit("release plain job")
        repo.pipeline("run", "--rev", "HEAD")
        self.assertTrue((repo.dir / "verification/.state/results" / plain / "result.json").is_file())


if __name__ == "__main__":
    unittest.main()
