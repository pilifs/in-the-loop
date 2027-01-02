"""Observer contract on disposable writer refs, queue files, clocks and spools."""
import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
import subprocess
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock
import uuid

from factory.briefs import brief_queue
from factory.briefs import keeper_receipts
from factory.landing.commit_writer import Authority
from factory.briefs import queue_state
from factory.briefs import run_record
from factory.briefs import upcoming_work as work
from factory.landing import writer_ledger
from factory.briefs import writer_upcoming as upcoming
from factory.base.places import scratch

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401


@contextlib.contextmanager
def fixture(njobs, count):
    """A throwaway writer with two waiting briefs, COUNT deliveries and NJOBS jobs."""
    with scratch("upcoming-fixture-") as folder:
        root = Path(folder)
        subprocess.run(["git", "init", "--quiet", str(root)], check=True)
        authority = Authority(root)
        base = authority.descriptor({"kind": "fixture"})
        authority.initialize(base, "upcoming-fixture")
        with queue_state.locked(root, "initialize the fixture") as queue:
            queue["entries"].extend(queue_state.new_entry(n) for n in ("alpha", "beta"))
        with authority.ledger() as ledger:
            authority.reconcile(ledger)
            with ledger.transaction():
                for i in range(count):
                    event = ledger.fact("upcoming-fixture", "ProjectionRequested", "metrics", str(i),
                                        {"revision": base}, ["metrics"])
                    if i % 20:
                        ledger.cover(event["id"], "metrics", {"state": "covered"})
        (authority.directory / "maintenance-health.json").write_text(json.dumps({
            "schema": "maintenance-health/v1", "heartbeat": time.time(), "state": "active",
            "interval": 15, "verification": "watcher", "polling": "watcher-only"}))
        jobs = {"schema": "itl-job-lifecycle/v1", "idle": False, "runner": {"atWork": True},
                "snapshot": {"queueHeads": [base], "revision": base,
                             "views": dict.fromkeys(("queue", "live", "collected", "otherHeads"), "available")},
                "jobs": [{"id": f"20261215-110000-sample-{i}", "state": "collected" if i % 20 else "queued",
                          "result": {"status": "passed"} if i % 20 else None,
                          "submitted": {"session": "private-placeholder"}, "batch": "test-series",
                          "title": "a private job title", "why": "private job note"} for i in range(njobs)]}
        yield authority, jobs


def options(*args):
    parser = argparse.ArgumentParser()
    upcoming.configure(parser.add_subparsers(dest="action"))
    return parser.parse_args(["upcoming", *args])


class Projection(unittest.TestCase):
    def test_each_waiting_brief_names_the_turn_in_its_own_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            entries = [queue_state.new_entry(n) for n in ("one", "two", "three", "four")]
            for e in entries[1::2]:
                e["settings"] = {"workspace": "other"}
            data = {"defaults": {}, "entries": entries}
            rows, summary, _, _ = work.queue_rows(Path(directory), data, None, 0)
            self.assertEqual(summary["current"], "one")
            self.assertEqual([r["brief"] for r in rows if r["eligible"]], ["one", "two"])
            self.assertEqual([r["dependency"] for r in rows if not r["eligible"]], ["one", "two"])

    def test_turns_holds_preparations_capacity_and_briefs_set_aside(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            one, two, three = [queue_state.new_entry(k) for k in ("first", "prepare", "third")]
            two["settings"] = {"earlySetup": "yes", "setup": "claude-opus-5-6"}
            data = {"entries": [one, two, three], "defaults": {},
                    "deadLetter": [{"name": "archive", "deadLetter": {"archive": True}},
                                   {"name": "active", "deadLetter": {"blocker": {"kind": "test"}}}]}
            def observe():
                return {j["brief"]: j for j in work.queue_rows(root, data, None, 0)[0]}
            with mock.patch.object(brief_queue, "cmd_next", side_effect=AssertionError("dispatch")):
                rows = observe()
                self.assertTrue(rows["first"]["eligible"])
                self.assertEqual(rows["prepare"]["reason"], "advance setup")
                self.assertEqual(rows["third"]["dependency"], "first")
                self.assertNotIn("archive", rows)
                self.assertEqual(rows["active"]["group"], "attention")
                data["hold"] = {"reason": "secret text"}
                self.assertFalse(any(r.get("eligible") for r in observe().values()))
                del data["hold"]
                data["earlySetup"] = {"maxEarlySetups": 0}
                self.assertEqual(observe()["prepare"]["setupGate"], "concurrency limit")
                data["entries"] = [three, one, two]
                self.assertTrue(observe()["third"]["eligible"])
                three["intake"] = {"pending": True}
                self.assertEqual(observe()["third"]["reason"], "admission incomplete")

    def test_stale_workspace_is_rechecked_against_current_ancestry_without_clearing_a_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            entry = queue_state.new_entry("case")
            entry["settings"] = {"setup": "none", "workspace": "studio"}
            entry["problem"] = "domain-start: " + brief_queue.landing.unlanded_workspace("studio")
            data = {"entries": [entry], "defaults": {}}
            def observe():
                return work.queue_rows(Path(directory), data, None, 0)[0][0]
            with mock.patch.object(brief_queue.landing, "merged_in", return_value=False) as landed:
                self.assertEqual(observe()["reason"], "land workspace owner first")
                landed.return_value = True
                self.assertEqual(observe()["reason"], "workspace cleared, recheck start")
                data["hold"] = {"why": "do not copy"}
                self.assertEqual(observe()["reason"], "queue hold")
                self.assertIn("problem", entry)

    def test_setup_uses_its_marker_and_current_leg_with_resubmissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = queue_state.new_entry("sample")
            entry.update(state="setup", runs={"setup": "prep"}, done=["setup-start"])
            run = run_record.Run(root, "prep")
            run.update(session="fixed session", setup=True, legs=[{}], loop={"ended": "then"})
            marker = root / "verification/.state/setup-waits/single-prep.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(json.dumps({"leg": 1, "batch": "first", "rows": {"step": "old", "two": "refused"}}))
            view = {"jobs": [{"id": "other", "state": "running"}, {"id": "old", "state": "queued", "supersededBy": ["new"]},
                             {"id": "new", "state": "collected", "result": {"status": "passed"}},
                             {"id": "refused", "state": "collected", "result": {"status": "withheld"}}]}
            def observe():
                return work.queue_rows(root, {"entries": [entry], "defaults": {}}, view, 0)[0][0]
            row = observe()
            self.assertEqual(row["batchCounts"], {"passed": 1, "withheld": 1})
            self.assertEqual(row["group"], "attention")
            self.assertNotIn("fixed session", json.dumps(row))
            entry["preparation"] = {"state": "consumed", "run": "prep", "generation": "boot-generation"}
            _, _, owners, runs = work.queue_rows(root, {"entries": [entry], "defaults": {}}, view, 0)
            receipt = {"id": "resolved", "state": "collected", "result": {"status": "passed"},
                       "batch": {"id": "first", "row": "package"}, "submitted": {"run": "single-prep"},
                       "labels": {"early-setup": ["boot-generation"]}}
            observed = work.job_rows(root, {"jobs": [receipt]}, 0, owners, runs, {})[0][0]
            self.assertEqual((observed["group"], observed["run"], observed["brief"], observed["batch"],
                              observed["batchRow"]), ("settled", "prep", "sample", "first", "package"))
            ready = queue_state.new_entry("prepared")
            ready["preparation"] = {"state": "ready", "run": "prep-ready", "generation": "ready-gen"}
            _, _, ready_owners, ready_runs = work.queue_rows(root, {"entries": [ready], "defaults": {}}, view, 0)
            ready_job = {"id": "ready-job", "state": "collected", "result": {"status": "passed"},
                         "submitted": {"run": "single-prep-ready"}, "labels": {"early-setup": ["ready-gen"]}}
            observed_ready = work.job_rows(root, {"jobs": [ready_job]}, 0, ready_owners, ready_runs, {})[0][0]
            self.assertEqual((observed_ready["group"], observed_ready["brief"], observed_ready["phase"]),
                             ("settled", "prepared", "setup"))
            run.update(legs=[{}, {}])
            self.assertEqual(observe()["state"], "unknown")

    def test_consumed_pin_needs_matching_landed_lock_and_applied_snapshot(self):
        generation, landing, inputs = "a" * 32, "b" * 40, "c" * 64
        entry = queue_state.new_entry("sample")
        entry.update(state="setup", runs={"setup": "prep"}, done=["setup-start", "setup-land", "notes"],
                     preparation=dict(state="consumed", run="prep", generation=generation), landed={"prep": landing})
        folder, base = "verification/results/pin-job", "verification/setups/sample"
        mutable = base + "/pins.json"
        applied = f"{base}/pin-snapshots/{inputs}/pins-pin-job.json"
        labels = {"early-setup": [generation], "proof-producer": ["prep"], "setup": ["sample"]}
        spec = dict(id="pin-job", labels=labels, batch={"id": "sample-pin", "row": "pin"})
        source = "d" * 40
        pin = dict(schema="itl-input-pins/v1", batch="sample", inputs=inputs, job="pin-job", state="pinned",
                   entries=[{"id": "input"}], problems=[])
        saved = json.dumps(pin).encode()
        digest = hashlib.sha256(saved).hexdigest()
        finished = "2026-12-15T07:00:00Z"
        receipt = dict(id="pin-job", sourceCommit=source, status="passed", finishedAt=finished,
                       job={"spec": spec, "sha256": hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()},
                       outputs=[dict(path=p, sha256=digest) for p in (mutable, applied)],
                       collected=dict(conflicts=[mutable], applied=[applied]))
        lock = dict(schema="itl-input-lock/v1", state="pinned", batch="sample", entries=pin["entries"], problems=[],
                    request=dict(inputs=inputs, path=base + "/request.json"))
        lock["from"] = [dict(row="pin", job="pin-job", status="passed", sha256=digest)]
        job = dict(spec, state="collected", result=dict(path=folder, where="collected", sourceCommit=source,
                                                  finishedAt=finished, status="passed"),
                   operationalReasons=[dict(level="action", reason="outputs-unapplied")])
        files = {folder + "/result.json": receipt, base + "/input-lock.json": lock,
                 folder + "/outputs/" + mutable: pin, applied: pin}

        def read(tree, page):
            for source, path in page:
                self.assertEqual(source["after"], landing)
                if path not in files:
                    yield None
                elif isinstance(files[path], bytes):
                    yield files[path]
                else:
                    yield json.dumps(files[path]).encode()

        with tempfile.TemporaryDirectory() as tmp, mock.patch("queue_events._read", side_effect=read) as lookup:
            root = Path(tmp)

            def observe():
                owners = work.queue_rows(root, {"entries": [entry], "defaults": {}}, None, 0)[2]
                return work.job_rows(root, {"jobs": [job]}, 0, owners, {}, {})[0][0]

            for target, change in [(entry, {"done": ["setup-start"]}), (entry, {"landed": {}}),
                                   (entry["preparation"], {"state": "ready"}), (labels, {"early-setup": ["e" * 32]}),
                                   (job["result"], {"status": "failed"}), (job["result"], {"where": "other-head"}),
                                   (spec["batch"], {"row": "other"}),
                                   (job, {"operationalReasons": job["operationalReasons"] +
                                          [dict(level="action", reason="collection-hook")]})]:
                with mock.patch.dict(target, change):
                    self.assertEqual(observe()["group"], "attention")
            lookup.assert_not_called()
            row = observe()
            self.assertEqual(lookup.call_count, 2)
            self.assertEqual((row["group"], row["run"], row["preparationGeneration"]), ("settled", "prep", generation))
            self.assertIn("outputs-unapplied", row["reason"])
            for target, change in [(receipt["collected"], {"conflicts": [mutable, "other"]}),
                                   (receipt["job"], {"sha256": "1" * 64}), (receipt, {"finishedAt": "earlier"}),
                                   (receipt["outputs"][0], {"sha256": "0" * 64}),
                                   (receipt, {"status": "failed"}), (receipt, {"attention": ["unexpected"]}),
                                   (receipt, {"sourceCommit": "f" * 40}), (lock, {"entries": [{"id": "wrong"}]}),
                                   (files, {base + "/input-lock.json": b'{"state":"blocked",' + json.dumps(lock).encode()[1:]}),
                                   (files, {applied: b"broken"}),
                                   (lock["from"][0], {"job": "other"}), (lock["from"][0], {"sha256": "0" * 64}),
                                   (files, {applied: {}}), (files, {folder + "/outputs/" + mutable: {}})]:
                with mock.patch.dict(target, change):
                    self.assertEqual(observe()["group"], "attention")
            with mock.patch.dict(files):
                del files[applied]
                self.assertEqual(observe()["group"], "attention")
            # Even matching pins and lock entries cannot establish a non-finite measurement.
            pin["entries"][0]["size"] = json.loads("1e999")
            changed = hashlib.sha256(json.dumps(pin).encode()).hexdigest()
            lock["from"][0]["sha256"] = changed
            for output in receipt["outputs"]:
                output["sha256"] = changed
            self.assertEqual(observe()["group"], "attention")
            import queue_events
            for args in ((None, "a"), (landing, Path("a"))):
                with self.assertRaises(ValueError):
                    queue_events.landed_documents(root, *args)

    def test_deadlines_remote_and_missing_claims_source_decisions_and_generation(self):
        with tempfile.TemporaryDirectory() as folder:
            here = {"id": "here", "state": "finished",
                    "result": {"status": "passed", "finishedAt": "1970-01-01T00:01:00+00:00"}}
            ready = {"key": "key", "unanswered": True, "wantedBy": ["queued"], "sourcesNotAllowed": ["private-url"]}
            view = {"readiness": [ready], "runner": {"elsewhere": {"pid": 10}},
                    "jobs": [here, {"id": "there", "state": "finished", "result": {"where": "staged-elsewhere"}},
                             {"id": "running", "state": "running"}, {"id": "queued", "state": "waiting"},
                             {"id": "superseded", "state": "queued", "supersededBy": ["here"]},
                             {"id": "moved", "state": "queued",
                              "labels": {"proof-producer": ["prep"], "early-setup": ["stale"]}}]}
            def observe():
                rows, meta = work.job_rows(Path(folder), view, 80, {"prep": {"generation": "new"}}, {}, {})
                self.assertEqual(meta["runner"], "other workspace")
                return {r["id"]: r for r in rows}
            rows = observe()
            self.assertEqual(rows["jobs/collection"]["dueAt"], 1860)
            self.assertEqual(rows["job/there"]["owner"], "other workspace")
            self.assertEqual(rows["job/running"]["reason"], "claim unavailable")
            self.assertEqual(rows["job/moved"]["group"], "attention")
            self.assertEqual(rows["job/superseded"]["group"], "settled")
            self.assertEqual(rows["readiness/key"]["owner"], "person")
            self.assertNotIn("private-url", json.dumps(rows))
            here["purpose"] = "resolve"
            self.assertEqual(observe()["jobs/collection"]["state"], "due")
            service = {"verification": "execute", "actions": ["collect"], "state": "active"}
            def owner():
                return next(row["owner"] for row in work.job_rows(Path(folder), view, 80, {}, {}, service)[0]
                            if row.get("job") == "here")
            self.assertEqual(owner(), "watcher")
            here["submitted"] = {"run": "single-sample"}
            current = run_record.Run(Path(folder), "sample")
            current.update(verification="on")
            self.assertEqual(owner(), "maintenance")
            current.update(stopAsked={"leg": 1})
            self.assertEqual(owner(), "watcher")

    def test_individual_review_outcomes_gap_expiry_and_no_raw_details(self):
        with tempfile.TemporaryDirectory() as folder, writer_ledger.Ledger(Path(folder) / "db") as ledger:
            events = []
            for i in range(4):
                events.append(ledger.fact("sample", "PrepareReview", "review/one", str(i),
                                          {"payload": {"brief": "batch.md", "private": "inbox-note"}}, ["review"]))
            leases = ledger.claim_reviews(10, now=100)
            ledger.settle(leases[1], "done", {"state": "covered"}, now=102)
            ledger.settle(leases[2], "retry", {"reason": "raw-error"}, delay=100, now=102)
            ledger.settle(leases[3], "blocked", {"reason": "raw-error"}, now=102)
            rows, summary = work.writer_rows(ledger, 115, "active")
            self.assertEqual([r["state"] for r in rows], ["expired", "covered", "retry", "blocked"])
            self.assertEqual(summary["consumers"][0]["nextOutstanding"], events[0]["id"])
            self.assertIsNone(summary["consumers"][0]["settledThrough"])
            self.assertEqual(rows[2]["dueAt"], 202)
            self.assertEqual(work.writer_rows(ledger, 105, "active")[0][0]["state"], "leased")
            for secret in ("inbox-note", "raw-error", leases[0]["token"]):
                self.assertNotIn(secret, json.dumps(rows))


class PrivateCache(unittest.TestCase):
    # guards: esc-0133f46988b12371ddbb36d4bed3dc75
    def test_a_change_of_the_pipeline_s_code_is_seen_behind_its_old_name(self):
        with tempfile.TemporaryDirectory() as directory:
            root, seen = Path(directory), []
            for path in ("jobs/pipeline.py", "build/jobs/pipeline.py", "verification/priorities.json"):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                before = upcoming.jobs_signal(root)
                (root / path).write_text("here\n")
                seen.append(upcoming.jobs_signal(root) != before)
                before = upcoming.jobs_signal(root)
                (root / path).write_text("changed here\n")
                seen.append(upcoming.jobs_signal(root) != before)
            self.assertEqual(seen, [True] * 6)

    def test_backlog_preview_is_local_to_one_writer_and_ledger(self):
        with (tempfile.TemporaryDirectory() as directory, mock.patch.object(upcoming, "_preview", None),
              mock.patch("factory.services.writer_backlog.reconcile") as preview):
            boundary = {"base": "shared", "control": "active"}
            preview.side_effect = [{"commit": commit, "base": "shared", "commands": [], "deliveries": [],
                                    "preserved": []} for commit in ("one", "two", "restored")]
            for revision in ("one", "two"):
                root = Path(directory) / revision
                root.mkdir()
                ledger = root / "events.sqlite"
                ledger.touch()
                writer = mock.Mock(directory=root)
                self.assertEqual(upcoming._backlog(writer, 10, boundary)["revision"], revision)
                self.assertEqual(upcoming._backlog(writer, 11, boundary)["revision"], revision)
            replacement = root / "replacement"
            replacement.touch()
            replacement.replace(ledger)
            self.assertEqual(upcoming._backlog(writer, 12, boundary)["revision"], "restored")
            self.assertEqual(preview.call_count, 3)

    @cost("tool")
    def test_cache_reads_are_private_atomic_filtered_and_never_trigger_refresh(self):
        with fixture(20, 40) as (writer, jobs):
            head = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=writer.root, text=True)
            self.assertEqual(head.strip(), jobs["snapshot"]["revision"])
            clock = time.time()
            read = lambda *args: upcoming.read(writer, options(*args), clock=lambda: clock)
            self.assertEqual(read()["state"], "unknown")
            self.assertFalse((writer.directory / upcoming.CACHE).exists())
            supplier = mock.Mock(return_value=jobs)
            self.assertTrue(upcoming._refresh(writer, clock=lambda: clock, read_jobs=supplier))
            path = writer.directory / upcoming.CACHE
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(b"private-placeholder", path.read_bytes())
            with mock.patch.object(upcoming, "_read_jobs", side_effect=AssertionError), mock.patch.object(
                    upcoming, "refresh", side_effect=AssertionError):
                doc = read("--limit", "1")
                self.assertEqual(doc["state"], "observed")
                self.assertEqual(sum(doc["omitted"].values()), 4)
                first = doc["items"][0]
                self.assertEqual(read("--item", first["key"])["items"], [first])
                self.assertEqual(read("--job", jobs["jobs"][1]["id"])["items"][0]["state"], "collected")
                self.assertEqual(read("--brief", "alpha")["items"][0]["order"], 1)
                self.assertTrue(all(r["consumer"] == "metrics" for r in read("--consumer", "metrics")["items"]))
            queue = writer.root / queue_state.QUEUE
            data = json.loads(queue.read_text())
            data["entries"].reverse()
            queue.write_text(json.dumps(data))
            self.assertIn("queue", read()["reasons"])
            self.assertTrue(upcoming._refresh(writer, clock=lambda: clock, read_jobs=supplier))
            self.assertEqual(read("--brief", "alpha")["items"][0]["order"], 2)
            self.assertEqual(supplier.call_count, 1)
            clock -= 1
            self.assertEqual(read()["state"], "unknown")
            clock += 200
            self.assertIn("expired", read()["reasons"])
            queue.unlink()
            self.assertEqual(read()["state"], "unknown")

    @cost("tool")
    def test_idle_refresh_coalesces_until_lease_expiry_and_spool_finish(self):
        with fixture(0, 1) as (writer, jobs):
            head = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=writer.root, text=True)
            self.assertEqual(head.strip(), jobs["snapshot"]["revision"])
            now = time.time()
            with writer.ledger() as ledger:
                ledger.claim("metrics", seconds=5, now=now)
            view = mock.Mock(return_value=jobs)
            def refresh():
                self.assertTrue(upcoming._refresh(writer, read_jobs=view, clock=lambda: now))
            read = lambda: upcoming.read(writer, options("--consumer", "metrics"), clock=lambda: now)
            refresh()
            identity = (writer.directory / upcoming.CACHE).stat().st_ino
            now += 2
            refresh()
            self.assertEqual(identity, (writer.directory / upcoming.CACHE).stat().st_ino)
            self.assertEqual(read()["items"][0]["state"], "leased")
            now += 4
            self.assertIn("deadline", read()["reasons"])
            refresh()
            self.assertEqual(read()["items"][0]["state"], "expired")
            self.assertEqual(view.call_count, 1)
            (writer.root / "verification/.state/results/finish").mkdir(parents=True)
            self.assertEqual((read()["moved"], read()["reasons"]), (["jobs"], []))    # no job is on this list
            refresh()
            self.assertEqual(view.call_count, 2)
            now += 61
            refresh()
            self.assertEqual(view.call_count, 3)

    def test_a_deadline_counts_from_the_moment_of_reading_while_the_list_holds(self):
        def said(age, state="observed", reasons=(), observedAt=100.4, **fields):
            row = {"key": "k", "id": "writer/metrics/k", "owner": "maintenance", "state": "leased", "reason": "lease active", "dueAt": 130.4, **fields}
            doc = {"state": state, "observedAt": observedAt, "ageSeconds": age, "reasons": list(reasons), "sources": {}, "omitted": {}, "items": [row]}
            before = json.dumps(doc)
            text = upcoming.human(doc)
            self.assertEqual(json.dumps(doc), before)
            self.assertEqual(("verify before acting" in text), bool(reasons))
            line, = (line for line in text.splitlines() if line.startswith("k  "))
            self.assertLessEqual(len(line), len("k  ") + 12 + 2 + 10 + 2 + 27 + 2 + 55)
            return line.split("k  ", 1)[1][12 + 2 + 10 + 2 + 27 + 2:]

        self.assertEqual([said(age) for age in (0, 20, 29)], [f"lease active · in {left}s" for left in (30, 10, 1)])
        self.assertEqual(said(20, "partial", ["jobs unavailable"]), "lease active · in 10s")
        for age, why in ((20, "queue"), (30, "deadline"), (31, "deadline"), (130, "expired")):    # a stale list promises nothing
            self.assertEqual(said(age, "stale", [why]), "lease active")
        self.assertEqual(said(20, reason="retry backoff", dueAt=3700.4), "retry backoff · in 3580s")
        self.assertEqual(said(20, reason="a long reason " * 6), ("a long reason " * 6)[:55 - len(" · in 10s")] + " · in 10s")
        self.assertEqual((said(29, dueAt=129.9), said(20, dueAt=131.3)), ("lease active · in 1s", "lease active · in 10s"))
        for part in range(200):    # times as they are today, where adding seconds is not exact
            at = 1766683000 + part * 0.00517
            self.assertEqual(said(20, dueAt=at + 30, observedAt=at), "lease active · in 10s")
        self.assertEqual([said(20, dueAt=due) for due in (None, 0, 90, 120.4)], ["lease active"] * 4)
        for more, shown in (({"nextStep": "domain"}, "domain"), ({"dependency": "alpha", "nextStep": "domain"}, "alpha"),
                            ({"batchCounts": {"passed": 2}, "dependency": "alpha"}, "2 passed")):
            self.assertEqual(said(20, **more), "lease active · " + shown)
        unknown = {"state": "unknown", "reason": "snapshot unavailable", "fallback": ["the writer"]}
        self.assertEqual(upcoming.human(unknown), "Unknown · snapshot unavailable\nCheck the writer")

    @cost("tool")
    def test_reading_a_lease_later_shows_less_time_and_changes_nothing(self):
        with fixture(0, 1) as (writer, jobs):
            now = time.time()
            with writer.ledger() as ledger:
                ledger.claim("metrics", seconds=30, now=now)
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now))
            cache = writer.directory / upcoming.CACHE
            before, rows = (cache.stat().st_ino, cache.read_bytes()), []
            with mock.patch.object(upcoming, "refresh", side_effect=AssertionError), mock.patch.object(upcoming, "_refresh", side_effect=AssertionError):
                for age, left, reasons in ((0, "in 30s", []), (20, "in 10s", []), (30, "", ["deadline"]), (31, "", ["deadline"])):
                    with self.subTest(age=age):
                        doc = upcoming.read(writer, options("--consumer", "metrics"), clock=lambda: now + age)
                        rows.append(doc["items"])
                        out = io.StringIO()
                        with mock.patch.object(upcoming, "read", return_value=doc), contextlib.redirect_stdout(out):
                            code = upcoming.run(writer, options("--consumer", "metrics"))
                        text = out.getvalue()
                        self.assertEqual((code, doc["reasons"]), (int(bool(reasons)), reasons))
                        self.assertEqual((" · in " in text, left in text, "STALE · verify before acting" in text), (bool(left), True, bool(reasons)))
            self.assertEqual(rows, rows[:1] * 4)
            self.assertEqual((cache.stat().st_ino, cache.read_bytes()), before)

    def test_which_rows_a_source_can_change(self):
        rows = {"brief": {"id": "brief/a", "run": "one"}, "batch": {"id": "brief/b", "run": "two", "batch": "x"}, "service": {"id": "service/restart"},
                "queued": {"id": "job/q", "run": "one", "state": "queued"}, "finished": {"id": "job/f", "run": "three", "group": "waiting"},
                "settled": {"id": "job/s", "run": "three", "group": "settled"},
                "collection": {"id": "jobs/collection", "state": "scheduled"}, "build": {"id": "readiness/k"}, "keeper": {"id": "keeper/k"}}
        jobs = {"queued", "finished", "settled", "collection", "build"}
        work = jobs | {"brief", "batch"}
        for source, touched in {"line": work, "queue": work, "kinds": work, "jobs": jobs | {"batch"}, "grant": jobs | {"service"}, "keeper": {"keeper"},
                                "runs": {"brief", "queued", "finished", "collection", "build"}, "a new source": set(rows)}.items():
            boundary = {"runs": {"one": ["a"], "two": ["b"]}, "ledger": [0, 0, None]}
            meta = {"boundary": boundary, "observedAt": 0, "nextDeadline": 9, "expiresAt": 20}
            now = {**boundary, "runs": {"one": ["changed"], "two": ["b"]}}
            found = {name for name, row in rows.items() if upcoming._outdated(None, [row], meta, now, [source], 1)}
            self.assertEqual((source, found), (source, touched))
            self.assertEqual(upcoming._outdated(None, [], meta, now, [source], 1), [source])
        look = lambda at, *some: upcoming._outdated(None, some, meta, boundary, [], at)
        self.assertEqual([look(at, rows["finished"] | {"dueAt": 5}) for at in (4, 5, 20)], [[], ["deadline"], ["expired"]])
        self.assertEqual([look(at) for at in (8, 9)], [[], ["deadline"]])

    @cost("tool")
    def test_a_list_is_stale_only_if_one_of_its_rows_has_changed(self):
        with fixture(1, 21) as (writer, jobs):
            now = time.time()
            with writer.ledger() as ledger, ledger.transaction():
                ledger.db.execute("UPDATE deliveries SET due=? WHERE event=(SELECT id FROM events ORDER BY seq DESC LIMIT 1)", (now + 30,))
            keeper, run = writer.root / keeper_receipts.STATE, run_record.Run(writer.root, "at-work")
            keeper.parent.mkdir(parents=True, exist_ok=True)
            keeper.write_text(json.dumps(keeper_receipts.read(writer.root)))
            run.update(session="session", legs=[{}])
            with queue_state.locked(writer.root, "start a run") as queue:
                queue["entries"][0].update(state="domain", settings={"setup": "none"}, runs={"domain": "at-work"}, done=["domain-start"])
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now))
            def look(*args, after=1):
                doc = upcoming.read(writer, options(*args), clock=lambda: now + after)
                return doc["moved"], doc["reasons"]
            lists = {"all": (), "deliveries": ("--consumer", "metrics"), "jobs": ("--job", jobs["jobs"][0]["id"]), "nothing": ("--job", "none")}
            looks = lambda: {name: look(*args)[1] for name, args in lists.items()}
            calm = dict.fromkeys(lists, [])
            for path in (keeper, run.path):    # the same text again
                path.write_bytes(path.read_bytes())
            self.assertEqual((look(), looks()), (([], []), calm))
            keeper.write_text(json.dumps(keeper_receipts.read(writer.root) | {"at": "later"}))
            self.assertEqual((look()[0], looks()), (["keeper"], {**calm, "nothing": ["keeper"]}))
            # A time that passes changes only the row that waits for it.
            self.assertEqual({name: look(*args, after=31)[1] for name, args in lists.items()},
                             {"all": ["deadline"], "deliveries": ["deadline"], "jobs": [], "nothing": ["keeper", "deadline"]})
            # The other one was due at once, and later it's late. Then it needs a look, and this list isn't empty any more.
            late = "--attention", "--consumer", "metrics"
            self.assertEqual([look(*late, after=at) for at in (1, 70)], [(["keeper"], ["keeper"]), (["keeper"], ["keeper", "deadline"])])
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now + 1))
            now += 1
            with writer.ledger() as ledger:    # one that waits for a person comes and goes
                ledger.fact("upcoming-fixture", "ProjectionRequested", "metrics", "more", {"revision": "x"}, ["metrics"])
            self.assertEqual((look()[0], looks()), (["ledger"], {**calm, "nothing": ["ledger"]}))
            with writer.ledger() as ledger:
                ledger.claim("metrics", now=now)
            self.assertEqual(looks(), {**calm, "all": ["ledger"], "deliveries": ["ledger"], "nothing": ["ledger"]})
            now = time.time()
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now))
            run.update(legs=[{}, {}])
            self.assertEqual((look()[0], looks()), (["runs"], {**calm, "all": ["runs"], "jobs": ["runs"], "nothing": ["runs"]}))

    @cost("tool")
    def test_a_run_without_a_queue_entry_counts_while_its_jobs_are_open(self):
        with fixture(3, 1) as (writer, jobs):
            now, (mine, other, old) = time.time(), jobs["jobs"]
            finished = {"status": "passed", "where": "staged", "finishedAt": datetime.fromtimestamp(now - 5, timezone.utc).isoformat()}
            mine.update(state="finished", result=finished, labels={"proof-producer": ["alone"]})
            other.update(state="finished", result=finished, labels={"proof-producer": ["No run's name"]})
            old.update(state="collected", labels={"proof-producer": ["long-gone"]})
            self.assertEqual([upcoming._owners({**jobs, "collectedNotCommitted": left}) for left in (None, [old["id"]])],
                             [{"alone"}, {"alone", "long-gone"}])
            session = {"id": "x", "state": "queued", "labels": {"proof-producer": [str(uuid.uuid4())]}}
            self.assertEqual(upcoming._owners({"jobs": [session]}), set())
            run = run_record.Run(writer.root, "alone")
            run.update(session="session", legs=[{}])
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now))
            read = lambda *args: upcoming.read(writer, options(*args), clock=lambda: now + 1)
            rows = {row["id"]: row for row in read()["items"]}
            held = [rows["jobs/collection"], rows["job/" + other["id"]]]    # results of others wait for the same moment
            self.assertEqual([read("--item", row["key"])["state"] for row in held], ["observed"] * 2)
            run.update(loop={"ended": "now"})    # it has no work left, so all of them are due at once
            self.assertEqual([read("--item", row["key"])["reasons"] for row in held], [["runs"]] * 2)
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs, clock=lambda: now + 1))
            fresh = {row["id"]: row for row in read()["items"]}
            self.assertEqual([(row["state"], "dueAt" in row and row["dueAt"] is not None) for row in (held[0], fresh["jobs/collection"])],
                             [("scheduled", True), ("due", False)])

    @cost("tool")
    def test_continuous_movement_discards_publication_with_bounded_retry(self):
        with fixture(0, 1) as (writer, jobs):
            head = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=writer.root, text=True)
            self.assertEqual(head.strip(), jobs["snapshot"]["revision"])
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs))
            path = writer.directory / upcoming.CACHE
            before = path.read_bytes()
            spool = writer.root / "verification/.state/results"
            spool.mkdir(parents=True)
            calls = []
            def racing(root):
                calls.append(1)
                (spool / str(len(calls))).mkdir()
                return jobs
            detail = {}
            self.assertFalse(upcoming._refresh(writer, read_jobs=racing, detail=detail))
            self.assertEqual((detail["outcome"], detail["sources"]), ("superseded", ["jobs"]))
            with mock.patch.object(upcoming, "_attempt", (writer.directory, detail)), mock.patch.object(
                    upcoming, "_refresh", side_effect=RuntimeError("private-text")):
                upcoming.refresh(writer, wait=True)
                health = upcoming.health(writer, detail["observedAt"] + 130)
                self.assertEqual(health["outcome"], "failed")
                self.assertNotIn("sources", health)
                self.assertEqual(health["ageSeconds"], 130)
                self.assertTrue(health["expired"])
                self.assertNotIn("private-text", json.dumps(health))
            with mock.patch.object(upcoming, "_attempt", None):
                cold = upcoming.health(writer, detail["observedAt"] + 130)
                self.assertEqual(cold["outcome"], "unknown")
                self.assertEqual(cold["ageSeconds"], 130)
                self.assertTrue(cold["expired"])
            retry_detail = {}
            outcomes = [upcoming._Moved("jobs"), None]
            def moved_then_missing(*_args):
                nxt = outcomes.pop(0)
                if isinstance(nxt, Exception):
                    raise nxt
                return nxt
            with mock.patch.object(upcoming, "_unchanged", return_value=False), mock.patch.object(
                    upcoming, "_materialize", side_effect=moved_then_missing):
                self.assertFalse(upcoming._refresh(writer, detail=retry_detail))
                self.assertEqual(retry_detail, {"outcome": "unavailable"})
            self.assertEqual(len(calls), 2)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(upcoming.read(writer, options())["moved"], ["jobs"])

    @cost("tool")
    def test_a_new_commit_or_an_open_merge_in_a_run_s_workspace_calls_for_no_attention(self):
        # 2026-12-21: each commit of a run at work, and a merge being resolved, showed as "required job head
        # unavailable" until the next refresh, because the view of the jobs was older or knew one parent at most.
        with fixture(0, 1) as (writer, jobs):
            root = writer.root
            base = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=root, text=True).strip()
            self.assertEqual(base, jobs["snapshot"]["revision"])
            (root / ".jj").mkdir()
            with queue_state.locked(root, "start a run") as queue:
                queue["entries"][0].update(state="domain", settings={"setup": "none"}, runs={"domain": "at-work"},
                                           done=["domain-start"])
            run_record.Run(root, "at-work").update(session="session", workspace="studio", legs=[{}])
            stands_on, known, real = [], [base], subprocess.run
            view = mock.Mock(side_effect=lambda _: {**jobs, "snapshot": {**jobs["snapshot"], "queueHeads": known[:]}})

            def run(argv, **kwargs):
                if argv[0] != "jj":
                    return real(argv, **kwargs)
                answer = str(root) if "root" in argv else " ".join(["studio", *stands_on])
                return subprocess.CompletedProcess(argv, 0, stdout=answer + "\n", stderr="")

            def flagged(reads):
                before = view.call_count
                (writer.directory / upcoming.CACHE).unlink(missing_ok=True)
                with mock.patch.object(upcoming.subprocess, "run", side_effect=run):
                    self.assertTrue(upcoming._refresh(writer, read_jobs=view))
                    shown = upcoming.read(writer, options())
                self.assertEqual(view.call_count - before, reads)
                row, = (row for row in shown["items"] if row.get("run") == "at-work")
                return row["reason"] == "required job head unavailable"

            stands_on[:] = [base]
            self.assertFalse(flagged(reads=1))
            stands_on[:] = ["b" * 40]  # it commits, and the kept view is older
            known.append("b" * 40)
            self.assertFalse(flagged(reads=1))
            stands_on[:] = ["b" * 40, base]  # an open merge
            self.assertFalse(flagged(reads=0))
            stands_on[:] = ["c" * 40]  # a commit that no view holds
            self.assertTrue(flagged(reads=1))

    @cost("tool")
    def test_read_refuses_permission_change_mixed_version_and_pause_generation(self):
        with fixture(0, 1) as (writer, jobs):
            head = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=writer.root, text=True)
            self.assertEqual(head.strip(), jobs["snapshot"]["revision"])
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs))
            path = writer.directory / upcoming.CACHE
            path.chmod(0o644)
            self.assertEqual(upcoming.read(writer, options())["state"], "unknown")
            with mock.patch.object(upcoming, "_attempt", None):
                self.assertNotIn("ageSeconds", upcoming.health(writer, time.time()))
                path.chmod(0o600)
                saved = path.with_suffix(".saved")
                path.rename(saved)
                path.symlink_to(saved)
                with mock.patch.object(upcoming.sqlite3, "connect", side_effect=AssertionError):
                    self.assertNotIn("ageSeconds", upcoming.health(writer, time.time()))
                    self.assertFalse(upcoming._unchanged(writer, writer.root, time.time(), {}))
                path.unlink()
                with contextlib.closing(sqlite3.connect(path)) as db:
                    path.chmod(0o600)
                    db.execute("CREATE TABLE header(meta TEXT)")
                    for bad in (json.dumps(dict(schema=upcoming.SCHEMA, observedAt=True)), "["*2000 + "]"*2000):
                        db.execute("DELETE FROM header")
                        db.execute("INSERT INTO header VALUES (?)", (bad,))
                        db.commit()
                        self.assertNotIn("observedAt", upcoming.health(writer, time.time()))
                saved.replace(path)
            with mock.patch.object(upcoming, "IMPLEMENTATION", "another"):
                self.assertEqual(upcoming.read(writer, options())["state"], "unknown")
            writer.set_mode("paused")
            self.assertEqual(upcoming.read(writer, options())["state"], "unknown")

    @cost("tool")
    def test_ledger_without_new_event_restore_and_broken_pipeline(self):
        with fixture(0, 1) as (writer, jobs):
            head = subprocess.check_output(["git", "rev-parse", "refs/itl/writer/v1/line"], cwd=writer.root, text=True)
            self.assertEqual(head.strip(), jobs["snapshot"]["revision"])
            read = lambda: upcoming.read(writer, options())
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: None))
            self.assertEqual((read()["sources"]["jobs"], read()["state"], read()["reasons"]), ("unavailable", "partial", ["jobs unavailable"]))
            self.assertIn("INCOMPLETE · verify before acting · jobs unavailable", upcoming.human(read()))
            self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs))
            path = writer.directory / upcoming.CACHE
            path.unlink()
            with mock.patch.object(writer_ledger.Ledger, "cursor", return_value="0" * 40):    # as after each landing, for a while
                self.assertTrue(upcoming._refresh(writer, read_jobs=lambda _: jobs))
            empty = upcoming.read(writer, options("--job", "none"))
            self.assertEqual((read()["state"], empty["state"], empty["reasons"]), ("observed", "partial", ["writer behind"]))
            self.assertNotIn("source/writer", [row["id"] for row in read()["items"]])
            self.assertIn("The newest landing isn't in the ledger yet", upcoming.human(read()))
            with writer.ledger() as ledger:
                ledger.claim("metrics")
                self.assertIn("ledger", read()["reasons"])
            index = writer.directory / "events.sqlite"
            replacement = index.with_suffix(".new")
            replacement.write_bytes(index.read_bytes())
            replacement.replace(index)
            self.assertEqual(read()["state"], "unknown")
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE header SET meta='{}'")
            self.assertEqual(read()["state"], "unknown")
            path.unlink()
            with writer.ledger() as ledger:
                self.assertEqual(ledger.status()[0]["state"], "leased")


if __name__ == "__main__":
    unittest.main()
