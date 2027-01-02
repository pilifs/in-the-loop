"""End-to-end preview and comparison. Only isolated queues, jobs, runs and ledger rows."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import ROOT, commands, run
from factory.base.refs import key
from factory.briefs import queue_state
from factory.commands import now
from factory.operational import activity_events, briefing, database, disclosure, job_order, observe
from build.observability.test_activity import queue, write
from build.observability.test_admissions import AdmissionFixture
from build.observability.test_observe import ONE, TWO, THEN, spec
from build.observability.test_source import fixture
from records import layout
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


def checks(at, *, root=None):
    return dict(at=at, landed={"last": None, "maintenance": {"state": None}}, held=[], gaps=None, told=[],
                unsaved=[], beside=None, beside_jobs=None, dark_lines=["checked live"])


class Briefing(AdmissionFixture, unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = base / "repo"
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=str(base / "state"), VERIFY_CONFIG="",
                                     VERIFY_MACHINE_CONFIG="", VERIFY_REPO_STORE=str(base / "absent"),
                                     VERIFY_READINESS_DIR=str(base / "readiness")))
        self.authority = fixture(self.root)
        self.enterContext(patch.object(commands.store, "ROOT", self.root))
        self.enterContext(patch.object(queue_state, "watcher_root", return_value=self.root))
        self.enterContext(patch.object(observe, "pipeline", return_value=observe.pipeline(self.root)))
        self.live = self.enterContext(patch.object(now, "live", side_effect=checks))
        (self.root / ".itl").mkdir()
        shutil.copy(ROOT / ".itl/operational-store.toml", self.root / ".itl")
        self.cfg = database.config(self.root)
        head = self.land({layout.job_rel(ONE): json.dumps(spec(ONE)).encode()})
        subprocess.run(["git", "update-ref", "HEAD", head], cwd=self.root, check=True)
        self.queue = queue(self.root)
        write(self.queue.parent / "single-private-run/watch.json",
              dict(session="private-session", workspace="private-alias", loop=dict(ended="2026-01-01T00:00:00Z")))
        with self.authority.ledger() as ledger:
            doc = dict(generation="older-generation", digest=key("private-ticket"))
            aggregate = "brief/private-ticket"
            command = key([activity_events.BRIEF, aggregate, doc])
            ledger.issue("fixture", command, activity_events.BRIEF, aggregate, doc, [])
        self.ask("init")

    def ask(self, *words, code=0):
        out = []
        actual = run.run(["store", *words, "--json"], out=out.append)
        self.assertEqual(actual, code, out)
        return json.loads(out[0])

    @cost("tool")
    def test_shared_live_checks_typed_rows_and_full_comparison(self):
        self.assertEqual(self.ask("now", code=3)["state"], "briefing-unread")
        data = self.ask("ingest", "--briefing")["briefing"]
        self.assertEqual([data[k] for k in ("state", "briefs", "runs", "job_origins", "brief_events")],
                         ["observed", 2, 1, 1, 1])
        with database.reader(self.cfg) as db:
            saved = " ".join(db.iterdump())
            for text in ("private-session", "private-alias", "private-ticket", "private-run", "private-source"):
                self.assertNotIn(text, saved)
        self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
        self.live.assert_called_once()
        answer = self.ask("now")
        self.assertEqual(answer["runs"][0]["session"], "private-session")
        self.assertEqual(answer["jobs"][0]["id"], ONE)
        self.assertNotIn("reason_code", answer["jobs"][0])
        self.assertIn("darkRun", answer)
        self.assertEqual(self.live.call_count, 2)

    @cost("tool")
    def test_new_workspace_heads_are_evaluated_and_pinned_for_the_entire_read(self):
        pipe = observe.pipeline(self.root)
        first = self.authority.call("rev-parse", "HEAD").decode().strip()
        side = self.line({"unrelated": b"changed"}, [first])
        job = layout.job_rel(TWO)
        more = self.line({job: json.dumps(spec(TWO)).encode()}, [side])
        (self.root / job).unlink()
        with patch.object(pipe, "queue_revs", return_value=[first, side]) as heads:
            self.ask("ingest", "--briefing")
            heads.return_value = [first]
            self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
            heads.return_value = [first, more]
            self.assertEqual(self.ask("now", code=3)["state"], "jobs-changed")
            heads.return_value = [side, first]
            self.assertEqual(self.ask("now", code=3)["state"], "inputs-changed")
            heads.side_effect = [[first], [first, side]]
            self.assertEqual(self.ask("now", code=3)["state"], "inputs-changed")

    @cost("tool")
    def test_a_rewritten_runner_notice_is_read_live_and_must_still_explain_every_job(self):
        pipe = observe.pipeline(self.root)
        # The tracker stamps the runner's code separately from the data checkout.
        # Give it stable inputs while the scheduling notice changes.
        code = self.root.parent / "runner-code"
        for name in (pipe.JOB_FORMAT, "jobs/schema/job.schema.json", f"{pipe.HERE}/schema/job.schema.json"):
            (code / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pipe.CODE / name, code / name)
        state = self.root / "verification/.state"
        notice = state / "scheduling.json"
        pid = os.getpid()
        write(state / "runner.json", dict(pid=pid, code=dict(digest="previous", formatLevel=99)))
        data = dict(pid=pid, jobs={ONE: dict(state="deferred", why="first")})
        write(notice, data)
        with patch.object(pipe, "CODE", code), patch.object(pipe, "runner_pid", return_value=pid):
            self.ask("ingest", "--briefing")
            write(notice, dict(data, disk={"mode": "other"}))
            self.assertEqual(self.ask("now")["jobs"][0]["why"], "first")
            self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
            # Even an equivalent rewrite during the read must fail the closing check.
            def rewrite(at, **kw):
                write(notice, data)
                return checks(at)
            self.live.side_effect = rewrite
            self.assertEqual(self.ask("now", code=3)["state"], "inputs-changed")
            self.live.side_effect = checks
            data["jobs"][ONE]["why"] = "different"
            write(notice, data)
            self.assertEqual(self.ask("now", code=3)["state"], "jobs-changed")

    @cost("tool")
    def test_watcher_rewrite_preserves_the_projection_and_uses_live_text(self):
        self.ask("ingest", "--briefing")
        path = self.queue.parent / "single-private-run/watch.json"
        data = json.loads(path.read_text())
        write(path, dict(data, session="changed"))
        self.assertEqual(self.ask("now")["runs"][0]["session"], "changed")
        write(path, dict(data, loop=dict(ended="2026-01-02T00:00:00Z")))
        self.assertEqual(self.ask("now", code=3)["state"], "inputs-changed")

    @cost("tool")
    def test_collected_order_is_bound_to_the_exact_blob_and_live_index(self):
        pipe = observe.pipeline(self.root)
        path = layout.job_rel(TWO)
        job = dict(spec(TWO, submitted=dict(at=THEN), priority=7, supersedes=ONE), title="private-title")
        head = self.land({path: json.dumps(job).encode()})
        self.authority.call("update-ref", "HEAD", head)
        with (patch.object(pipe, "collected_index", return_value={TWO: dict(status="passed")}),
              patch.object(pipe.layout, "results", return_value={TWO: "receipt"}) as collected):
            status = self.ask("ingest", "--briefing")
            self.assertEqual(status["briefing"]["job_order"], 1)
            with database.reader(self.cfg) as db:
                raw, = db.execute("SELECT doc FROM job_order").fetchone()
                self.assertNotIn("private-title", raw)
                doc = json.loads(db.execute("SELECT doc FROM briefing_cuts").fetchone()[0])
                legacy = briefing._rows(db, doc["scope"])
                legacy.pop("job_order")
                legacy.pop("briefing_cuts")
                self.assertEqual(key(legacy), doc["digest"])
            reads = []
            original = pipe.show_many

            def read(rev, paths, listing):
                reads.extend(paths)
                return original(rev, paths, listing)

            with patch.object(pipe, "show_many", side_effect=read):
                self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
                self.assertEqual(reads.count(path), 1)  # Fresh comparison only.
                self.assertEqual(reads.count(layout.job_rel(ONE)), 2)
                collected.return_value = {}
                self.assertEqual(self.ask("now", code=3)["state"], "jobs-changed")
                self.assertEqual(reads.count(path), 2)
            with database.writer(self.cfg, "local", False) as db:
                db.execute("DELETE FROM job_order")
            self.assertEqual(self.ask("now", code=3)["state"], "bad-briefing")

    @cost("tool")
    def test_replay_covers_history_and_rebuild_forgets_observations(self):
        self.ask("ingest", "--briefing")
        self.assertEqual(self.ask("compare")["state"], "agrees")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM brief_events")
        self.assertEqual(self.ask("compare", code=1)["differences"], ["brief_events"])
        self.ask("rebuild")
        status = self.ask("status")["briefing"]
        self.assertEqual((status["brief_events"], status["briefs"], status["state"]), (1, 0, "briefing-unread"))
        self.assertEqual(self.ask("now", code=3)["state"], "briefing-unread")
        self.assertEqual(self.ask("compare")["state"], "agrees")

    @cost("tool")
    def test_unrelated_tail_is_checked_and_never_advanced_by_a_read(self):
        position = self.ask("ingest", "--briefing")["position"]
        with self.authority.ledger() as ledger:
            ledger.fact("fixture", "Unrelated", "misc/test", "first", {})
        self.land()  # SubmissionSatisfied names the same line and cannot change job ownership.
        self.assertIn("jobs", self.ask("now"))
        self.assertEqual(self.ask("status")["briefing"]["through"], position["seq"])
        with self.authority.ledger() as ledger:
            ledger.fact("fixture", "JobActionObserved", "job/a", "second", {})
        self.assertEqual(self.ask("now", code=3)["state"], "writer-behind")

    @cost("tool")
    def test_hold_or_changed_inputs_never_release_the_saved_answer(self):
        self.ask("ingest", "--briefing")
        before = disclosure.read(self.root)
        after = disclosure.read(self.root)
        after.stamp = ("changed", None)
        with patch.object(disclosure, "read", side_effect=[before, after]):
            self.assertEqual(self.ask("now", code=3), {"state": "policy-changed"})
        after.restricted = True
        with patch.object(disclosure, "read", return_value=after):
            self.assertEqual(self.ask("now", code=3), {"state": "withheld"})
        with patch.object(briefing.time, "time", return_value=3000000000):
            self.assertEqual(self.ask("now", code=3), {"state": "stale"})
        queue(self.root, "moved")
        self.assertEqual(self.ask("now", code=3), {"state": "inputs-changed"})
        self.queue.unlink()
        self.assertEqual(self.ask("ingest", "--briefing", code=3), {"state": "activity-unavailable"})
        self.assertEqual(self.ask("status")["briefing"]["briefs"], 2)

    @cost("tool")
    def test_tampering_or_interrupted_publication_keeps_the_old_cut(self):
        self.ask("ingest", "--briefing")
        with patch.object(briefing, "publish", side_effect=database.Error("stopped")):
            self.assertEqual(self.ask("ingest", "--briefing", code=3)["state"], "stopped")
        self.assertEqual(self.ask("compare", "--briefing")["state"], "agrees")
        with database.writer(self.cfg, "local", False) as db:
            db.execute("DELETE FROM job_origins")
        self.assertEqual(self.ask("now", code=3)["state"], "bad-briefing")


class JobReads(unittest.TestCase):
    def setUp(self):
        import pipeline
        from factory.services import dark_queue

        self.pipe = pipeline
        self.specs = dark_queue._JobSpecs()
        self.facts = job_order.Order("fixture")
        self.indexed = {ONE}
        self.first, self.second = "a" * 40, "b" * 40
        self.one, self.two = layout.job_rel(ONE), layout.job_rel(TWO)
        self.jobs = {layout.job_rel(name): spec(name, submitted={"at": THEN}) for name in (ONE, TWO)}
        self.raw = {path: json.dumps(job).encode() for path, job in self.jobs.items()}
        self.listing = {path: job_order.git_blob_id(raw, 40) for path, raw in self.raw.items()}
        self.files = []

        def read(rev, paths, listing):
            self.files.extend(paths)
            return {path: self.raw[path] for path in paths}

        # Two commits have the same tree but different last commits for the open job.
        self.enterContext(patch.object(dark_queue, "_tree_oids", return_value=dict.fromkeys([self.first, self.second], "f" * 40)))
        self.lists = self.enterContext(patch.object(pipeline, "_job_listing", return_value=self.listing))
        self.enterContext(patch.object(pipeline, "show_many", side_effect=read))
        self.enterContext(patch.object(pipeline, "resolve", side_effect=lambda rev: rev))
        self.log = self.enterContext(patch.object(pipeline, "git"))

    def scan(self, rev, *, batch=True, order=True, for_now=True):
        self.files.clear()
        self.log.return_value.stdout = rev + "\nsubject\n"
        self.facts.begin()
        jobs = self.pipe.queued_jobs(iter([rev]), lambda name: name not in self.indexed, for_now=for_now,
                                     specs=self.specs if batch else None,
                                     order=(self.facts, self.indexed.__contains__) if order else None)
        if order and for_now:
            self.facts.finish()
        return jobs

    def test_order_and_full_specs_skip_distinct_reads_without_sharing_partial_jobs(self):
        full = self.scan(self.first, batch=False, order=False)
        self.assertEqual(self.scan(self.first, batch=False), full)
        self.assertEqual(self.files, [self.one, self.two])
        projected = self.scan(self.first, batch=False)
        self.assertNotIn("title", projected[0][0])
        self.assertEqual(self.files, [self.two])

        self.lists.reset_mock()
        self.assertEqual(self.scan(self.first), projected)
        self.assertEqual(self.files, [self.two])
        self.assertEqual(self.scan(self.second), [projected[0], (self.jobs[self.two], self.two, self.second)])
        self.assertEqual(self.files, [])
        self.lists.assert_called_once_with(self.first)
        # A batch outside the briefing must get the complete job, even if given an order lookup.
        self.assertEqual(self.scan(self.first, for_now=False), full)
        self.assertEqual(self.files, [self.one])
        self.assertEqual(self.scan(self.first, order=False), full)
        self.assertEqual(self.files, [])
        self.indexed.clear()
        self.assertEqual(self.scan(self.first), [(self.jobs[path], path, self.first) for path in (self.one, self.two)])
        self.assertEqual(self.files, [])

    def test_mixed_hits_never_hide_a_bad_git_reply_or_publish_unverified_facts(self):
        from factory.base.problem import Problem
        self.scan(self.first, order=False)
        self.scan(self.first)  # Full spec hits have no original bytes to verify for persistence.
        self.assertFalse(self.facts.rows)
        self.specs.clear()
        self.scan(self.first)
        self.assertEqual(len(self.facts.rows), 1)
        self.specs.clear()
        self.raw[self.two] = self.raw[self.one]
        with self.assertRaisesRegex(Problem, "cannot read job blob"):
            self.scan(self.first)
        self.assertEqual(self.files, [self.two])
        self.assertFalse(self.specs.get(self.listing[self.two]))


class Formatter(unittest.TestCase):
    def test_replacement_or_an_unavailable_ref_listing_disables_reuse(self):
        from types import SimpleNamespace
        result = SimpleNamespace(returncode=0, stdout="refs/replace/object")
        pipe = SimpleNamespace(git=lambda *a, **kw: result)
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(job_order.available(pipe))
            result.returncode, result.stdout = 1, ""
            self.assertFalse(job_order.available(pipe))
            result.returncode = 0
            self.assertTrue(job_order.available(pipe))
            os.environ["GIT_REPLACE_REF_BASE"] = "refs/other/"
            self.assertFalse(job_order.available(pipe))

    def test_order_facts_keep_only_valid_edges_and_resolver_keys_at_the_same_blob(self):
        order = job_order.Order("fixture")
        good = spec(ONE, submitted={"at": THEN})

        def remember(job):
            raw = json.dumps(job).encode()
            blob = job_order.git_blob_id(raw, 40)
            order.remember(ONE, blob, job, raw)
            return blob

        for more in (dict(labels={"readiness": ["key"]}), dict(needs=[{"job": TWO, "text": "omit"}]),
                     dict(labels={"proof-line": ["old"]}), dict(needs=[{"job": TWO}] * 33),
                     dict(priority="private"), dict(supersedes="invalid id"), dict(submitted={"at": "invalid"})):
            remember(dict(good, **more))
            self.assertFalse(order.rows)
        order.remember(ONE, "a"*40, good, json.dumps(good).encode())
        self.assertFalse(order.rows)
        edges = [{"job": TWO}, {"readiness": "d"*64}]
        blob = remember(dict(good, needs=edges, labels={"readiness": ["c"*64], "note": "omit"}))
        self.assertIsNone(order.lookup(TWO, blob))
        self.assertIsNone(order.lookup(ONE, "c"*40))
        result = order.lookup(ONE, blob)
        self.assertNotIn("supersedes", result)
        self.assertEqual((result["id"], result["needs"], result["labels"]), (ONE, edges, {"readiness": ["c"*64]}))
        self.assertNotIn("omit", str(order.rows))
        order.begin()
        order.finish()
        self.assertFalse(order.rows)

    def test_order_table_is_added_by_ingestion_and_old_cuts_still_verify(self):
        with database.scratch() as db:
            database.enable_briefing(db)
            db.execute("DROP TABLE job_order")
            before = briefing._rows(db, "fixture")
            self.assertNotIn("job_order", before)
            database.enable_briefing(db)
            after = briefing._rows(db, "fixture")
            self.assertEqual(dict(before, job_order={}), after)
            self.assertEqual(briefing._digest(before), briefing._digest(after))

    def test_quiet_follower_renews_only_the_verification_time(self):
        scope = "fixture:" + "a"*64
        with database.scratch() as db:
            database.enable_briefing(db)
            previous = dict(observed=100, instance=database.instance(db))
            docs = {table: {} for table in database.BRIEFING_TABLES if table != "briefing_cuts"}
            briefing.publish(db, scope, docs, json.dumps(previous), "a"*64)
            writes = db.total_changes
            briefing.rechecked(db, scope, previous, "a"*64, 129, 60)
            self.assertEqual(db.total_changes, writes)
            briefing.rechecked(db, scope, previous, "a"*64, 130, 60)
            row = briefing._cut(db, scope)
            self.assertEqual((row["observed"], row["verified"]), (100, 130))
            with self.assertRaisesRegex(database.Error, "inputs-changed"):
                briefing.rechecked(db, scope, previous, "b"*64, 160, 60)

    def test_a_foreign_checkout_cannot_borrow_the_callers_live_checks(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "scope"):
            now.live(datetime.now(timezone.utc), root=Path(d))

    def test_a_malformed_job_has_the_same_alias_in_both_readings(self):
        from factory.operational import local_views
        from types import SimpleNamespace
        scope = "fixture:" + "a"*64
        work = dict(snapshot={"views": {"queue": "available"}}, runner={"atWork": False},
                    jobs=[dict(id="my draft", state="invalid", reason_code="invalid", why="not JSON")])
        docs, _, _ = local_views.project_view(scope, SimpleNamespace(heads=()), work)
        briefing._check_jobs(scope, docs["jobs_by_state"], work)
        self.assertNotIn("my draft", json.dumps(docs))
        work["jobs"][0]["why"] = "changed"
        with self.assertRaisesRegex(database.Error, "jobs-changed"):
            briefing._check_jobs(scope, docs["jobs_by_state"], work)

    def test_warning_priority_truncation_and_json_are_separate_comparisons(self):
        at = datetime(2026, 12, 25, tzinfo=timezone.utc)
        live = dict(checks(at), unsaved=["late", "offsite"], dark_lines=["needs a person: look", "coverage"])
        queue_data = dict(queue=[], deadLetter=[], needsAPerson=[dict(run="one", reason="duplicate")])
        runs = [dict(name="one", needs="own reason", running=False)]
        jobs = dict(jobs=[], runner=dict(atWork=False))
        for n in range(20):
            runs.append(dict(name=f"run{n}", running=True, workspace="here", started="2026-12-24T23:59:00Z"))
        result = now.assemble(queue_data, jobs, runs, live)
        self.assertEqual(result.lines[:4], ["needs a person: one: own reason", "needs a person: late",
                                            "needs a person: offsite", "needs a person: look"])
        self.assertEqual(result.data["backup"], "late\noffsite")
        self.assertIn("duplicate", run.render(result, as_json=True))
        self.assertIn("24 Dec 23:59Z", run.render(result))
        self.assertIn("more lines with --full", run.render(result))
        self.assertNotIn("more lines with --full", run.render(result, full=True))
        other = run.Answer([*result.lines[:-1], "changed"], result.data)
        self.assertEqual(briefing._differences(other, result), ["full"])
        self.assertEqual(briefing._differences(run.Answer(result.lines, {}), result), ["json"])
        other.lines[:2] = reversed(other.lines[:2])
        self.assertIn("warnings", briefing._differences(other, result))


if __name__ == "__main__":
    unittest.main()
