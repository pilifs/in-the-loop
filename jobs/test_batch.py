#!/usr/bin/env python3
"""Tests of jobs/batch.py: a manifest's rows as ordinary jobs, and the map from rows to jobs.

  python3 jobs/test_batch.py

In process, against the pipeline's own functions and a folder of its own for the repository. The fixture is the
49 rows of jobs/fixtures/batch-49.json: one row that needs another, one expected to fail by assertion, and one
that is resubmitted (jobs/test_fanout.py runs them).
"""

import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import batch  # noqa: E402
import pipeline  # noqa: E402

FIXTURE = json.loads((HERE / "fixtures/batch-49.json").read_text())


class Batches(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(pipeline, "ROOT", self.root))
        self.manifest = copy.deepcopy(FIXTURE)
        self.commits = {"0123abcd": "0123abcd" + "0" * 32}      # by a name that Git knows. A full ID is its own name
        self.enterContext(mock.patch.object(pipeline, "resolve", lambda name: self.commits.get(name, name)))

    def files(self):
        """Every file under the repository's folder with the digest of its bytes (but the locks)."""
        return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(self.root.rglob("*")) if p.is_file() and not p.name.endswith(".lock")}

    def job_files(self):
        return [name for name in self.files() if name.startswith("verification/jobs/")]

    def row(self, name):
        return next(r for r in self.manifest["rows"] if r["row"] == name)


class AManifestBecomesOrdinaryJobs(Batches):
    def test_forty_nine_rows_are_forty_nine_valid_jobs_with_ids_the_manifest_alone_decides(self):
        jobs = batch.expand(self.manifest, pipeline)
        self.assertEqual(len({job["id"] for job in jobs}), 49)
        self.assertEqual([job["id"] for job in jobs], [job["id"] for job in batch.expand(copy.deepcopy(FIXTURE), pipeline)])
        by_row = {job["batch"]["row"]: job for job in jobs}
        self.assertTrue(all(pipeline.validate(job, "job.schema.json") == [] for job in jobs))
        self.assertTrue(by_row["R01"]["id"].startswith("20261128-090000-fixture-49-r01-"))
        self.assertEqual(by_row["R01"]["id"].rsplit("-", 1)[1], by_row["R01"]["batch"]["work"][:8])
        self.assertEqual((by_row["R01"]["case"], by_row["R01"]["steps"][0]["run"], by_row["R01"]["outputs"]),
                         ("R01", "python3 tools/case.py R01 plain", ["out/R01.txt"]))
        self.assertEqual(by_row["R14"]["needs"], [{"job": by_row["R13"]["id"]}])       # a row named, a job id written
        self.assertEqual(by_row["R20"]["steps"][0]["promises"]["tests"]["failing"], ["fails_before_the_fix"])
        # Who submits is what the manifest says, and nothing of the process that happens to run it.
        self.assertEqual(by_row["R01"]["submitted"], {"by": "the fan-out tests", "at": "2026-11-28T09:00:00+00:00"})

    # guards: esc-690c8dc551074234a9b20f4f534e24e3
    def test_no_row_is_written_while_another_file_has_the_name_of_its_request(self):
        request = {"describes": {"task": "made up"}}
        key = pipeline.readiness.key(request)
        there = self.root / pipeline.readiness.FOLDER / f"{key}.json"
        there.parent.mkdir(parents=True)
        self.manifest["rows"] = self.manifest["rows"][:2]
        self.row("R02")["override"] = {"needs": [{"readiness": key}], "environment": {"network": "none"}}
        for held in ('{"describes": {"task": "another"}}', "{"):
            there.write_text(held)
            before = self.files()
            for dry_run in (True, False):
                with self.assertRaises(batch.Problem) as refused:
                    batch.submit(self.manifest, pipeline, dry_run=dry_run)
                problem, = refused.exception.problems
                self.assertTrue(problem.startswith(f"row R02: {pipeline.readiness.FOLDER}/{key}.json holds "), problem)
                self.assertEqual(self.files(), before)
        there.write_text(json.dumps(request))
        self.assertEqual(len(batch.submit(self.manifest, pipeline)["jobs"]), 2)

    def test_everything_wrong_with_a_batch_is_said_at_once_and_nothing_is_written(self):
        self.manifest["rows"] += [{"row": "R01"}, {"row": "R50", "override": {"needs": [{"row": "R99"}]}},
                                  {"row": "R51", "override": {"needs": [{"row": "R52"}]}}, {"row": "R52", "override": {"needs": [{"row": "R51"}]}},
                                  {"row": "R53", "override": {"purpose": "celebrate"}}]
        self.manifest["template"]["steps"][0]["run"] += " {flavour}"
        with self.assertRaises(batch.Problem) as raised:
            batch.submit(self.manifest, pipeline)
        said = " | ".join(raised.exception.problems)
        for expected in ("row 'R01' is there 2 times", "row R50: needs row 'R99', which the batch does not have",
                         "its prerequisites come back to itself (R51 -> R52 -> R51)", "row R02: no variable 'flavour'",
                         "row R53: purpose: 'celebrate' is not one of"):
            self.assertIn(expected, said)
        self.assertEqual(self.files(), {})
        del self.manifest["created"]
        with self.assertRaises(batch.Problem) as raised:
            batch.submit(self.manifest, pipeline)
        self.assertIn("no `created` time", str(raised.exception))


class SubmittingItAgain(Batches):
    def test_a_submission_killed_half_way_and_then_run_twice_more_gives_exactly_49_jobs(self):
        written, real = [], pipeline.write_json

        def killed_after_twenty(path, document):
            if len(written) == 20:
                raise KeyboardInterrupt("the submission is killed here")
            written.append(path)
            real(path, document)

        with mock.patch.object(pipeline, "write_json", killed_after_twenty), self.assertRaises(KeyboardInterrupt):
            batch.submit(self.manifest, pipeline)
        self.assertEqual(len(self.job_files()), 20)
        self.assertIsNone(batch.read_map(self.root, "fixture-49"))            # the map is written last
        said = batch.submit(self.manifest, pipeline)
        self.assertEqual(([r["did"] for r in said["rows"]].count("there"), [r["did"] for r in said["rows"]].count("written")), (20, 29))
        after = self.files()
        self.assertEqual((len(self.job_files()), len(set(said["jobs"]))), (49, 49))
        again = batch.submit(self.manifest, pipeline)
        self.assertEqual({r["did"] for r in again["rows"]}, {"there"})
        self.assertEqual(self.files(), after)                                 # to the byte
        document = batch.read_map(self.root, "fixture-49")
        self.assertEqual((len(document["rows"]), document["rows"]["R07"]["history"]),
                         (49, [{"job": document["rows"]["R07"]["current"], "work": document["rows"]["R07"]["work"], "why": "submitted"}]))

    def test_late_delivery_and_a_lost_map_recover_the_repaired_head(self):
        older = copy.deepcopy(self.manifest)
        original = batch.submit(older, pipeline)["jobs"][0]
        self.row("R01").setdefault("override", {})["steps"] = [{"name":"repair","run":"echo repaired"}]
        repaired = batch.submit(self.manifest, pipeline)["jobs"][0]
        self.assertNotEqual(original, repaired)
        batch.map_path(self.root, self.manifest["batch"]).unlink()
        self.assertEqual(batch.submit(older,pipeline)["jobs"][0],repaired)
        self.assertEqual(batch.rebuild_views(self.root,pipeline),[self.manifest["batch"]])
        self.assertEqual(batch.read_map(self.root,self.manifest["batch"])["rows"]["R01"]["current"],repaired)

    def test_two_submissions_at_once_end_with_the_same_files_as_one(self):
        alone = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with mock.patch.object(pipeline, "ROOT", alone):
            batch.submit(copy.deepcopy(FIXTURE), pipeline)
        expected = {p.relative_to(alone).as_posix(): p.read_bytes() for p in alone.rglob("*.json")}
        errors = []

        def one():
            try:
                batch.submit(copy.deepcopy(FIXTURE), pipeline)
            except Exception as e:  # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=one) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual({p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*.json")}, expected)

    def test_a_manifest_with_the_batchs_name_and_another_time_is_another_batch_and_is_refused(self):
        batch.submit(self.manifest, pipeline)
        self.manifest["created"] = "2026-11-29T09:00:00+00:00"
        with self.assertRaises(batch.Problem) as raised:
            batch.submit(self.manifest, pipeline)
        self.assertIn("batch fixture-49 was created 2026-11-28T09:00:00+00:00", str(raised.exception))
        self.assertEqual(len(self.job_files()), 49)


class WorkThatChangedAndWorkThatWasTriedAgain(Batches):
    def named(self, step="true", **names):
        """Submits a manifest with a row for each NAME of a commit. What was done with each row, and how its job names the commit."""
        template = {**self.manifest["template"], "steps": [{"name": "one", "run": step}]}
        rows = [{**self.row("R01"), "row": row, "override": {"source": {"revision": name}}} for row, name in names.items()]
        with mock.patch.object(os, "fsync"):      # nothing here is about a power cut
            said = batch.submit({**self.manifest, "template": template, "rows": rows}, pipeline)
        self.answered = {row["row"]: row.get("source") for row in said["rows"]}
        files = {row["row"]: pipeline.layout.find_job(self.root, row["job"]).read_text() for row in said["rows"]}
        return {row["row"]: (row["did"], (text := files[row["row"]]) and json.loads(text)["source"]["revision"]) for row in said["rows"]}

    def test_reusing_a_row_cannot_remove_its_wait_for_a_landing(self):
        self.manifest["rows"] = self.manifest["rows"][:1]
        self.manifest["template"]["links"] = {"afterBriefs": ["first", "second"]}
        job_id, = batch.submit(self.manifest, pipeline)["jobs"]
        old = json.loads(pipeline.layout.find_job(self.root, job_id).read_bytes())
        self.assertEqual(old["format"], 13)
        new = dict(old, supersedes=job_id, id="replacement")
        batch.check_retry(self.root, old, new)
        new.pop("links")
        with self.assertRaises(batch.Problem):
            batch.check_retry(self.root, old, new)
        self.manifest["template"].pop("links")
        with self.assertRaisesRegex(batch.Problem, "afterBriefs"):
            batch.submit(self.manifest, pipeline)

    def test_other_inputs_or_another_revision_are_other_work_and_an_estimate_is_not(self):
        first = batch.submit(self.manifest, pipeline)
        old = dict(zip([r["row"] for r in first["rows"]], first["jobs"]))
        self.manifest["template"]["resources"]["memory"] = "512M"             # an estimate: the same work
        self.manifest["template"]["title"] = "Case {row}, retitled"
        self.assertEqual({r["did"] for r in batch.submit(self.manifest, pipeline)["rows"]}, {"there"})
        self.row("R40")["vars"]["kind"] = "other-input"                       # another input
        self.row("R41")["override"] = {"source": {"revision": "0123abcd"}}    # another revision
        said = {r["row"]: r for r in batch.submit(self.manifest, pipeline)["rows"]}
        self.assertEqual(sorted(r for r, did in said.items() if did["did"] != "there"), ["R40", "R41"])
        self.assertEqual((said["R40"]["did"], said["R40"]["supersedes"]), ("superseded", old["R40"]))
        self.assertNotEqual(said["R40"]["job"], old["R40"])
        self.assertEqual(len(self.job_files()), 51)                           # the two old jobs stay, as they were committed
        new = json.loads((pipeline.layout.find_job(self.root, said["R40"]["job"])).read_text())
        self.assertEqual((new["supersedes"], new["steps"][0]["run"]), (old["R40"], "python3 tools/case.py R40 other-input"))
        history = batch.read_map(self.root, "fixture-49")["rows"]["R40"]["history"]
        self.assertEqual([(h["job"], h["why"]) for h in history], [(old["R40"], "submitted"), (said["R40"]["job"], "the row's work changed")])
        self.assertNotEqual(history[0]["work"], history[1]["work"])

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5
    def test_a_row_keeps_its_commit_while_the_manifest_is_the_same(self):
        """Its jobs named the branch, and ran wherever that was by then. The same manifest still has to give the same jobs."""
        first, moved = "a" * 40, "b" * 40
        self.commits |= {"main": first, "aaaaaaaa": first}

        def resolve(name):      # main moves on after the first look at it, so also between two rows
            found = self.commits.get(name, name)
            self.commits["main"] = moved if name == "main" else self.commits["main"]
            return found
        self.enterContext(mock.patch.object(pipeline, "resolve", resolve))
        rows = {"branch": "main", "twin": "main", "short": "aaaaaaaa"}
        self.assertEqual(self.named(**rows), dict.fromkeys(rows, ("written", first)))
        before = self.files()
        self.assertEqual(self.named(**rows), dict.fromkeys(rows, ("there", first)))
        self.assertEqual(self.files(), before)
        # That holds for one that wrote no job too, because only an estimate is new.
        self.commits["main"] = first
        self.manifest["template"]["resources"]["memory"] = "512M"
        for _ in range(2):
            self.assertEqual(self.named(**rows), dict.fromkeys(rows, ("there", first)))
        # A changed manifest is looked up again. Another name of the same commit is no other work.
        self.assertEqual(self.named(branch="main", short=first, new="main"), {"branch": ("superseded", moved), "short": ("there", first), "new": ("written", moved)})
        # A late copy of an earlier manifest changes nothing. Its answer has the commit of the job that each row has now, if that can be read.
        self.assertEqual(self.named(**rows), {"branch": ("there", moved), "twin": ("there", first), "short": ("there", first)})
        self.assertEqual(self.answered, {"branch": moved, "twin": first, "short": first})
        pipeline.layout.find_job(self.root, batch.read_map(self.root, "fixture-49")["rows"]["branch"]["current"]).write_text("")
        self.named(**rows)
        self.assertEqual(self.answered, {"branch": None, "twin": first, "short": first})

    # guards: esc-f7e765c55f094bc5a84078c2b8f9d4e5
    def test_a_submission_that_was_cut_off_goes_on_with_the_commits_that_it_began_with(self):
        """The branch moves on before the next try. Looked up again, it would leave the jobs that are already written without a row."""
        first, moved, rows = "a" * 40, "b" * 40, {"one": "main", "two": "main"}
        self.commits["main"] = first
        write = pipeline.write_json

        def cut_off(path, document):      # right after the first job
            write(path, document)
            raise KeyboardInterrupt
        with mock.patch.object(pipeline, "write_json", cut_off), self.assertRaises(KeyboardInterrupt):
            self.named(**rows)
        self.commits["main"] = moved
        self.assertEqual(self.named(**rows), {"one": ("there", first), "two": ("written", first)})
        self.assertEqual(len(self.job_files()), 2)

    def test_the_commits_of_a_manifest_are_kept_only_with_its_jobs(self):
        """What a name meant in a preview or a refused submission is no choice. If two submissions run at once, the first one's commits count."""
        first, moved, rows = "a" * 40, "b" * 40, {"one": "main"}
        self.commits["main"] = first
        self.named(id=first, short="0123abcd")      # an ID can't move
        self.assertEqual([name for name in self.files() if "/commits/" in name], [])
        before = self.files()
        manifest = {**self.manifest, "template": {**self.manifest["template"], "source": {"revision": "main"}}, "rows": self.manifest["rows"][:1]}
        batch.submit(manifest, pipeline, dry_run=True)
        with self.assertRaisesRegex(batch.Problem, "was created"):
            batch.submit({**manifest, "created": "2026-12-27T00:00:00+00:00"}, pipeline)
        self.assertEqual(self.files(), before)

        def slow(name):      # another session is through with the same manifest before this one has its answer from Git
            self.commits["main"] = moved
            with mock.patch.object(pipeline, "resolve", self.commits.get):
                self.named(**rows)
            return first
        with mock.patch.object(pipeline, "resolve", slow), self.assertRaisesRegex(batch.Problem, "another submission of this manifest was first"):
            self.named(**rows)
        self.assertEqual(self.named(**rows), {"one": ("there", moved)})

    def test_an_older_row_stays_as_it_named_its_commit_and_a_new_job_gets_the_id(self):
        """Until December 2026 a job had the name that the manifest gave. The text is part of the row's work."""
        self.commits |= {"main": "a" * 40, "aaaaaaaa": "a" * 40}
        with mock.patch.object(pipeline, "fix_commit", return_value=None):      # as it was
            self.named(branch="main", short="aaaaaaaa")
        self.commits["main"] = "b" * 40
        stays = {"branch": ("there", "main"), "short": ("there", "aaaaaaaa")}
        self.assertEqual(self.named(branch="main", short="aaaaaaaa"), stays)
        self.assertEqual(self.named(branch="main", short="a" * 40, new="main"), {**stays, "new": ("written", "b" * 40)})
        self.assertEqual(self.named("true again", branch="main", short="aaaaaaaa"), {"branch": ("superseded", "b" * 40), "short": ("superseded", "a" * 40)})

    def test_a_resubmission_with_other_resources_is_the_same_work_and_the_map_follows_it(self):
        self.manifest["rows"] = [self.row("R12"), self.row("R13")]
        self.row("R13")["override"] = {"source": {"revision": "0123abcd"}}
        self.commits["different"] = "d" * 40
        self.enterContext(mock.patch.object(os, "fsync"))      # nothing here is about a power cut
        plain, old_id = batch.submit(self.manifest, pipeline)["jobs"]
        old = json.loads(pipeline.layout.find_job(self.root, old_id).read_text())
        self.assertEqual(old["batch"]["row"], "R13")
        new_id = "20261128-100000-case-r13-of-the-fixture"
        args = argparse.Namespace(id=old_id, revision=None, drop=[], cpus=None, memory="512M", duration=None,
                                  memory_limit=None, timeout=None, disk=None, estimate_notes=None)
        self.enterContext(mock.patch.object(pipeline, "load_config", return_value={"runner": {"state_dir": self.root}}))
        timing = self.enterContext(mock.patch.object(pipeline, "job_moment"))
        names = self.enterContext(mock.patch.object(pipeline, "new_id", return_value=new_id))
        self.enterContext(mock.patch.object(pipeline, "print", create=True))
        before = self.files()
        for changes in ({"revision": "different"}, {"refresh_source": True}, {"id": plain, "revision": "0123abcd"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(SystemExit, "submit --manifest"):
                pipeline.cmd_resubmit(argparse.Namespace(**(vars(args) | changes)))
        permit = {"family": "later", "run": "setup", "generation": "a" * 32}
        with mock.patch.dict(os.environ, ITL_EARLY_SETUP=json.dumps(permit)), self.assertRaisesRegex(SystemExit, "submit --manifest"):
            pipeline.cmd_resubmit(args)
        wrong = batch.read_map(self.root, "fixture-49")
        wrong["rows"]["R13"]["work"] = "different"
        with mock.patch.object(pipeline.batch, "read_map", return_value=wrong), self.assertRaisesRegex(SystemExit, "current job"):
            pipeline.cmd_resubmit(args)
        wrong["rows"]["R13"]["work"] = old["batch"]["work"]
        wrong["rows"]["R13"]["history"][0]["work"] = "different"
        with mock.patch.object(pipeline.batch, "read_map", return_value=wrong), self.assertRaisesRegex(SystemExit, "conflicts"):
            pipeline.cmd_resubmit(args)
        self.assertEqual(self.files(), before)
        timing.assert_not_called()
        pipeline.cmd_resubmit(args)
        retry = json.loads(pipeline.layout.find_job(self.root, new_id).read_bytes())
        self.assertEqual((retry["source"], retry["resources"]["memory"]), (old["source"], "512M"))
        self.assertEqual(batch.work_identity(retry), old["batch"]["work"])
        entry = batch.read_map(self.root, "fixture-49")["rows"]["R13"]
        self.assertEqual((entry["current"], [h["why"] for h in entry["history"]], len({h["work"] for h in entry["history"]})),
                         (new_id, ["submitted", "resubmitted: the same work, with other resources or at another time"], 1))
        # Submitting the manifest again leaves the row with the job it was resubmitted as.
        said = {r["row"]: r for r in batch.submit(self.manifest, pipeline)["rows"]}
        self.assertEqual((said["R13"]["did"], said["R13"]["job"]), ("there", new_id))
        self.assertFalse(batch.follow(self.root, pipeline, old, "20261128-110000-again", "a second time, from the old job"))   # it is not the row's current job any more
        self.assertFalse(batch.follow(self.root, pipeline, {"id": "20261128-120000-not-a-batchs"}, "x", "y"))
        args.id, args.revision = new_id, "0123abcd"      # another name of the same commit
        with self.assertRaisesRegex(SystemExit, "already exists"):
            pipeline.cmd_resubmit(args)  # the same timestamp would overwrite the job being superseded
        names.return_value = "20261128-110000-again"
        pipeline.cmd_resubmit(args)
        self.assertEqual(batch.submit(self.manifest, pipeline)["jobs"], [plain, names.return_value])
        # A historical retry carried another source under the old work digest. Even restoring
        # the original pin would be a change from that definition.
        prior = pipeline.layout.find_job(self.root, new_id)
        prior.write_text(json.dumps(dict(retry, source={"revision": "other"})))
        before = self.files()
        with self.assertRaisesRegex(SystemExit, "already differs"):
            pipeline.cmd_resubmit(args)
        self.assertEqual(self.files(), before)

    def test_a_row_the_manifest_no_longer_has_keeps_its_job_and_is_named(self):
        batch.submit(self.manifest, pipeline)
        self.manifest["rows"] = [r for r in self.manifest["rows"] if r["row"] != "R49"]
        said = batch.submit(self.manifest, pipeline)
        document = batch.read_map(self.root, "fixture-49")
        self.assertEqual((said["withdrawn"], document["withdrawn"], len(document["rows"]), len(said["jobs"]), len(self.job_files())),
                         (["R49"], ["R49"], 49, 48, 49))


class WhatBecameOfEveryRow(Batches):
    def test_a_row_is_its_current_job_with_the_jobs_it_had_and_one_nobody_can_find_is_missing(self):
        first = batch.submit(self.manifest, pipeline)
        document = batch.read_map(self.root, "fixture-49")
        jobs = {job_id: {"id": job_id, "state": "collected", "why": None, "attempts": [{}], "result": {"status": "passed", "fulfillment": None}}
                for job_id in first["jobs"]}
        jobs[first["jobs"][12]].update(state="finished", result={"status": "failed", "fulfillment": {"state": "unfulfilled"}})
        jobs[first["jobs"][13]].update(state="blocked", why="its prerequisite failed", result=None, attempts=[])
        jobs[first["jobs"][14]].update(state="running", result=None)
        del jobs[first["jobs"][48]]
        seen = batch.view(document, jobs)
        by_row = {row["row"]: row for row in seen["rows"]}
        self.assertEqual((seen["schema"], seen["totals"]["unit"], seen["totals"]["of"]), ("itl-job-batch-view/v1", "rows", 49))
        self.assertEqual(seen["totals"]["byState"], {"collected": 45, "finished": 1, "blocked": 1, "running": 1, "missing": 1})
        self.assertEqual((seen["totals"]["byStatus"], seen["totals"]["withResult"]), ({"passed": 45, "failed": 1}, 46))
        self.assertEqual((seen["settled"], seen["unsettled"]), (False, ["R15", "R49"]))
        self.assertEqual((by_row["R13"]["status"], by_row["R13"]["fulfillment"], by_row["R14"]["why"], by_row["R14"]["attempts"]),
                         ("failed", "unfulfilled", "its prerequisite failed", 0))
        self.assertEqual(by_row["R49"]["state"], "missing")
        jobs[first["jobs"][14]].update(state="finished", result={"status": "passed"})
        jobs[first["jobs"][48]] = {"id": first["jobs"][48], "state": "unschedulable", "why": "needs 64 GiB", "result": None}
        self.assertTrue(batch.view(document, jobs)["settled"])               # nothing is left that waiting would change


class AJobOfTheRetiredAssemblyLine(unittest.TestCase):
    def test_a_committed_one_keeps_its_registered_identity_and_is_not_started_again(self):
        name = "20261203-223850-pr-jackson-core-1698-pr-1698-caller-runti-b68d2926"
        job = json.loads((HERE.parent / f"verification/jobs/2026/12/03/{name}.json").read_bytes())
        self.assertEqual(batch.work_identity(job), job["batch"]["work"])
        self.assertEqual(pipeline.validate(job, "job.schema.json"), [])
        self.assertEqual(pipeline.project_problems(job, "HEAD"), [pipeline.RETIRED_LINE])
        with self.assertRaisesRegex(SystemExit, "removed in December 2026"):
            pipeline.cmd_resubmit(argparse.Namespace(id=name))


if __name__ == "__main__":
    unittest.main()
