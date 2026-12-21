"""Whole-brief registration, handoffs and admission across the ordinary queue command."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import batch_commands
import batch_evidence
import batch_queue
import batch_rollout
import brief_batch as batch
import brief_queue as queue
import proof_line
import project_submission
import queue_state
from queue_settings import Problem


class Budget:
    def __init__(self):
        self.outstanding = []
        self.returned = []
        self.released = []

    def configure(self, policy):
        self.policy = policy

    def reserve(self, run, stage, policy, *, leave_for_domain=False):
        return None

    def release(self, run):
        self.released.append(run)
        return None

    def jobs(self, run, ended=None):
        return {"outstanding": self.outstanding, "returnedSince": self.returned}


class WholeBrief(unittest.TestCase):
    def setUp(self):
        self.open_queue()

    def open_queue(self, positions=None, initial="sample"):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.root / "inbox")}))
        self.path = self.root / "commission.md"
        self.urls = [r["url"] for r in positions] if positions else [f"https://github.com/example/library/pull/{n}" for n in (2, 7)]
        self.path.write_text("# Reviewed work\n\n" + "\n".join(self.urls))
        self.pins = {"parent": "1" * 40, "fix": "2" * 40}
        self.options = {"positions": positions or [dict(url=u, revisions=self.pins) for u in self.urls]}
        self.starts, self.live, self.durable = [], set(), {}
        self.budget = Budget()
        for obj, attr, replacement in (
                (queue, "commit", self.commit), (queue, "line", lambda root: "a" * 40),
                (queue, "landed_bytes", lambda root, path, rev=None: self.durable.get(path)),
                (queue, "onto_line", lambda root, name: name), (queue, "run_tool", self.controller),
                (queue, "run_state", lambda root, name: "running" if name in self.live else "stopped"),
                (queue, "take_inbox", lambda root: []), (queue, "write_gate", lambda root, data: None),
                (queue.run_common, "enclosing_loop", lambda *args: None),
                (queue, "commit_log", lambda *args: None), (proof_line, "HostBudget", lambda root: self.budget)):
            self.enterContext(mock.patch.object(obj, attr, replacement))
        if initial:
            self.add(initial)

    def add(self, name, options=None):
        path = self.path.with_name(name + ".md")
        path.write_bytes(self.path.read_bytes())
        return queue.add(self.root, path, name, over={"proofMode": batch.MODE}, roster=options or self.options)

    def commit(self, root, paths, title, body):
        for name in paths:
            path = root / name
            for file in path.rglob("*") if path.is_dir() else [path]:
                if file.is_file():
                    self.durable[str(file.relative_to(root))] = file.read_bytes()

    def controller(self, root, action, run, *args):
        owner = queue.single_run.Run(root, run)
        if action == "land":
            owner.update(landed="a" * 40)
            return {"commit": "a" * 40}
        self.assertEqual(action, "start")
        self.live.add(run)
        if "--queue-record" in args:
            record = json.loads(args[args.index("--queue-record") + 1])
            self.starts.append((record["phase"], run))
            owner.update(session=f"session-{run}", queue=record, legs=[{}], folder=str(root),
                         workspace=args[args.index("--workspace") + 1])
        else:
            owner.update(legs=owner.read()["legs"] + [{}])
        return {"session": owner.read()["session"]}

    def stops(self, run):
        self.live.discard(run)
        queue.single_run.Run(self.root, run).update(loop={"status": 0, "ended": queue.now()})

    def next(self):
        return queue.cmd_next(self.root, False)

    def case(self, pos, kind="work", control="Repeat the original control."):
        url = self.urls[pos - 1]
        meta = {"url": url, "revisions": self.pins, "assessment": "original", "kind": kind,
                "routing": {"schema": "project-routing/v1", "url": url, "revisions": self.pins,
                            "decision": "build-proof"}, "prerequisites": ["original JAR"],
                "limits": {"seconds": 180, "attempts": 2, "cents": 50, "sources": []},
                "owner": "packaging", "reason": "module absent", "retryWhen": "module restored"}
        return (f"## Case {pos}\n\n```json\n{json.dumps(meta)}\n```\n\n### Observation\nRead the value twice.\n"
                f"\n### Control\n{control}\n").encode()

    def cli(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(queue.main(["batch", *map(str, args)], self.root), 0)
        return json.loads(stream.getvalue())

    def source(self, *parts):
        path = self.root / "external.md"
        path.write_bytes(b"# Reviewed packet\r\n" + b"".join(parts))
        return path

    def entry(self, name="sample"):
        return batch_queue.named(queue.read(self.root), name)

    def test_external_draft_identity_amendment_and_restored_bytes(self):
        ref = self.entry()["wholeBrief"]
        cmd = ("import", "sample", self.root / "external.md", "--author", "example reviewer", "--revision", ref["revision"])
        self.source(self.case(2))
        self.assertEqual(self.cli(*cmd, "--preview")["missing"], [1])
        self.assertEqual(self.cli(*cmd)["state"], "draft")
        self.source(self.case(2), self.case(2))
        self.assertIn("duplicate position 2", self.cli(*cmd, "--preview")["errors"])
        self.source(self.case(2), self.case(1))
        accepted = self.cli(*cmd)
        seal = accepted["receipt"]["seal"]
        self.assertEqual(self.cli(*cmd)["receipt"]["seal"], seal)
        self.assertEqual(self.cli("status", "sample")[0]["phases"]["generate"]["starts"], 0)
        inspected = self.cli("inspect", self.root / ref["path"], "--position", 1)
        self.assertEqual(inspected["instructions"].encode(), self.case(1))
        self.source(self.case(2), self.case(1, control="Read the second field."))
        updated = self.cli(*cmd, "--amend", seal)["receipt"]
        self.assertEqual(updated["previous"], seal)
        self.assertEqual(updated["positions"][1], accepted["receipt"]["positions"][1])
        self.assertNotEqual(updated["positions"][0]["inputKey"], accepted["receipt"]["positions"][0]["inputKey"])
        self.source(self.case(2), self.case(1))
        self.assertEqual(self.cli(*cmd)["receipt"]["seal"], seal)
        self.assertEqual(batch.generation(self.root / ref["path"])["seal"], updated["seal"])
        with self.assertRaisesRegex(Problem, "live gate"):
            batch_rollout.qualify(queue, self.root, self.entry())
        first = batch.history(self.root / ref["path"], "generate")[0]
        counterfeit = batch.document(first)
        counterfeit["author"] = "changed after acceptance"
        first.write_bytes(batch.encoded(counterfeit))
        with self.assertRaisesRegex(Problem, "predecessor check"):
            batch.previous_delivery(self.root / ref["path"], accepted["receipt"]["submissionSha256"])

    def test_watcher_barriers_session_recovery_and_withheld_closure(self):
        self.next()
        stage, run = self.starts[0]
        self.assertEqual(stage, "generate")
        entry = self.entry()
        folder = self.root / entry["wholeBrief"]["path"]
        packet = self.root / entry["brief"]
        packet.write_bytes(b"# Plan\n" + self.case(2))
        self.next()
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(self.cli("status", "sample")[0]["phases"]["generate"]["missing"], [1])
        packet.write_bytes(packet.read_bytes() + self.case(1))
        self.stops(run)
        self.next()
        self.next()
        self.assertEqual([s for s, _ in self.starts], ["generate", "setup"])
        generation = batch.generation(folder)
        owner = self.starts[-1][1]
        for plan in reversed(generation["positions"]):
            event = {"state": "withheld", "route": "offline build", "firstBlocker": "component missing",
                     "owner": "dependency owner", "retryWhen": "supply the pinned component"}
            batch_evidence.record(self.root, folder, plan, "setup", event, by=owner, now=queue.now(), view=None)
        self.budget.outstanding = ["job-one"]
        self.stops(owner)
        self.next()
        self.assertIsNone(batch.receipt(folder, "setup"))
        self.budget.outstanding = []
        self.next()
        self.next()
        self.next()
        self.assertEqual(self.entry()["state"], "done")
        self.assertEqual(len(self.starts), 2)
        self.assertEqual(batch.receipt(folder, "domain")["withheld"], [1, 2])

    def test_preparation_cannot_advance_domain_pass_a_hold_or_use_the_last_slot(self):
        self.add("later")
        self.cli("prepare", "later", "--phase", "both")
        with queue.locked(self.root) as data:
            queue_state.set_queue_fields(data, assembly=proof_line.configured({"sessions": 1}))
        self.next()
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(self.entry("later")["runs"], {})
        with queue.locked(self.root) as data:
            queue_state.set_queue_fields(data, assembly=proof_line.configured({"sessions": 4, "generate": 2}))
            queue_state.transition(data, "hold", "person", "test", record={"by": "operator", "since": queue.now(), "reason": "log fixes"})
        self.next()
        self.assertEqual(self.entry("later")["runs"], {})
        with queue.locked(self.root) as data:
            queue_state.transition(data, "resume", "person", "test")
        self.next()
        self.assertIn("generate", self.entry("later")["runs"])
        self.assertNotIn("domain", self.entry("later")["runs"])
        self.assertEqual(families_active(self.root), "sample")

    def test_limits_first_outcome_and_outstanding_job_are_fenced(self):
        folder, roster = batch.reopen(self.root, self.entry()["wholeBrief"])
        plan = batch.preview(self.root, roster, self.source(self.case(1), self.case(2)))[0]["positions"][0]
        now = "2026-12-12T02:00:00+00:00"
        request = {"state": "attempt", "requestSha256": "a" * 64, "route": "build", "sources": [], "reservedCents": 25}
        first = batch_evidence.record(self.root, folder, plan, "setup", request, by="setup", now=now, view=None)
        self.assertEqual(batch_evidence.record(self.root, folder, plan, "setup", request, by="setup", now=now, view=None), first)
        waiting = batch_evidence.record(self.root, folder, plan, "setup", {"state": "waiting", "jobs": ["one"]},
                                        by="setup", now=now, view=None, after=first["seal"])
        for changed in (request, {**request, "requestSha256": "b" * 64, "reservedCents": 26},
                        {**request, "sources": ["unlisted"]}):
            with self.assertRaises(Problem):
                batch_evidence.record(self.root, folder, plan, "setup", changed, by="setup", now=now, view=None, after=waiting["seal"])
        withheld = {"state": "withheld", "route": "build", "owner": "owner", "firstBlocker": "absent", "retryWhen": "new pin"}
        with self.assertRaisesRegex(Problem, "still awaits"):
            batch_evidence.record(self.root, folder, plan, "setup", withheld, by="setup", now=now,
                                  view=lambda: {"jobs": [{"id": "one", "state": "running"}]}, after=waiting["seal"])
        last = batch_evidence.record(self.root, folder, plan, "setup", withheld, by="setup", now=now,
                                     view=lambda: {"jobs": [{"id": "one", "state": "blocked"}]}, after=waiting["seal"])
        with self.assertRaisesRegex(Problem, "first disposition"):
            batch_evidence.record(self.root, folder, plan, "setup", request, by="setup", now=now, view=None, after=last["seal"])

    def test_competing_watchers_and_external_import_get_one_owner(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda _: self.next(), range(2)))
        self.assertEqual(len(self.starts), 1)
        ref = self.entry()["wholeBrief"]
        packet = self.source(self.case(1), self.case(2))
        args = queue.queue_parser().parse_args(["batch", "import", "sample", str(packet), "--author", "reviewer",
                                                "--revision", ref["revision"]])
        with self.assertRaisesRegex(Problem, "phase owns"):
            batch_commands.execute(queue, self.root, args)
        self.assertIsNone(batch.generation(self.root / ref["path"]))
        run = self.starts[0][1]
        (self.root / self.entry()["brief"]).write_bytes(packet.read_bytes())
        self.stops(run)
        with mock.patch.object(batch_queue, "commit_handoff", side_effect=OSError("lost acknowledgement")):
            self.assertIn("lost acknowledgement", self.next()["briefPhases"]["sample"]["blocked"])
        self.next()
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(len(batch.history(self.root / ref["path"], "generate")), 1)
        self.assertEqual(self.entry()["done"], ["generate-start", "generate-land"])

    def test_isolation_known_pins_and_scope_precede_paid_admission(self):
        self.assertEqual(batch.urls("First example/library#2, then " + self.urls[1] + " and example/library#7."), self.urls)
        with self.assertRaisesRegex(Problem, "isolated"):
            self.add("paired-batch", {**self.options, "paired": True})
        with self.assertRaisesRegex(Problem, "isolated"):
            self.add("paired", {"positions": [{**self.options["positions"][0], "view": "blind"}, self.options["positions"][1]]})
        with self.assertRaisesRegex(Problem, "different domain profile"):
            self.add("conflicting", {"positions": [{**self.options["positions"][0], "profile": {"domain": {"client": "incompatible"}}},
                                                    self.options["positions"][1]]})
        entry = {"name": "independent", "project": str(batch.project_pr.folder({"url": self.urls[0],
                 "before": self.pins["parent"], "after": self.pins["fix"]})), "deadLetter": {"hold": {"policy": "provider-filter-stop"}}}
        self.assertIn("hold", batch_queue.exclusion(self.root, {"deadLetter": [entry]}, self.options["positions"]))
        entry["deadLetter"]["blocker"] = {"policy": "provider-filter-stop", "given": [{"sha256": "a" * 64}]}
        self.assertIn("policy hold", batch_queue.protected_material({"deadLetter": [entry]}, {"a" * 64}))
        self.assertIsNone(batch_queue.exclusion(self.root, {"deadLetter": [entry]}, [
            {**self.options["positions"][0], "revisions": {**self.pins, "fix": "3" * 40}}]))
        folder, roster = batch.reopen(self.root, self.entry()["wholeBrief"])
        packet = self.source(self.case(1).replace(b"2" * 40, b"3" * 40), self.case(2))
        self.assertIn("comparison pins", batch.preview(self.root, roster, packet)[0]["errors"][0])
        self.assertIsNone(batch.generation(folder))
        entry = self.entry()
        ref = entry["wholeBrief"]
        run = {"name": "owner", "queue": {"entry": entry["name"], "phase": "generate",
               "wholeBrief": {"revision": ref["revision"]}, "input": ref["revision"]}}
        ref["claims"] = {"generate": {"run": "owner", "input": ref["revision"]}}
        self.assertTrue(project_submission.owns_phase(entry, run), "the durable claim permits work before the start acknowledgement")
        ref["claims"]["generate"]["input"] = "superseded"
        self.assertFalse(project_submission.owns_phase(entry, run))

    def test_setup_uses_one_bounded_manifest_for_both_positions(self):
        import pipeline
        import shlex
        from project_evidence import job_setup
        config = queue.effective(queue.read(self.root),self.entry())
        self.assertEqual(batch_queue.profiles({**config,"setupClient":"codex","setup":"gpt-6.3-astra"})["setup"]["client"],"codex")
        ref = self.entry()["wholeBrief"]
        folder, _ = batch.reopen(self.root, ref)
        profile = self.root / "jobs/profiles/example/library.json"
        batch.put(profile, batch.encoded({"schema":"itl-build-profile/v1","repository":"example/library",
            "repositories":["https://repo.example.org/"],"inputRepositories":[{"repository":"github.com/example/bom",
            "provides":["g:bom"],"evidence":"unit fixture"}]}))
        generated = batch.land_generation(self.root, ref, self.source(self.case(1), self.case(2)), origin="internal",
                                          author="fixture", importer="fixture", now=queue.now(), parent="fixture")
        owner = {"run":"test-setup", "phase":"setup","entry":"sample","input":generated["seal"],"commission":ref}
        setup = self.root / "verification/setups/together"
        cases = []
        sample = batch.document(Path(__file__).resolve().parents[2] / "jobs/fixtures/batch-49.json")
        sample.update(batch="together",rows=sample["rows"][:2])
        for plan,row in zip(generated["positions"],sample["rows"],strict=True):
            self.assertEqual(plan["limits"]["sources"],["https://repo.example.org/","https://github.com/example/bom.git"])
            case = "pr-"+str(plan["position"])
            pair = batch.pair_for(plan)
            pair["setup"] = {"request":"verification/setups/together/request.json","case":case}
            batch.put(self.root/batch.project_pr.folder(pair)/"comparison.json",batch.encoded(pair))
            cases.append({"case":case,"revisions":plan["revisions"],"pullRequest":plan["url"]})
            row["override"] = {"case":case,"outputs":[f"verification/setups/together/out/{case}/observation.json"]}
        batch.put(setup/"request.json",batch.encoded({"batch":"together","cases":cases,"resolveFrom":["https://repo.example.org/"]}))
        manifest = setup / "tasks.manifest.json"
        batch.put(manifest,batch.encoded(sample))
        with self.assertRaisesRegex(Problem, r"\ball\b"):
            batch_evidence.submission_guard(self.root, owner, manifest, manifest.read_bytes(), sample)
        with mock.patch.dict(os.environ, ITL_BRIEF_PHASE=json.dumps(owner)):
            words = shlex.split(job_setup.submission_hint(manifest))
        self.assertEqual(words[:2], ["python3", "llm-dlc/tools/brief_queue.py"])
        args = queue.queue_parser().parse_args(words[2:])
        self.assertEqual((args.operation, args.name, args.phase, args.position, args.file),
                         ("submit", "sample", "setup", "all", manifest))

        def submit(argv, **kwargs):
            path = Path(argv[argv.index("--manifest")+1])
            scoped = batch.document(path)
            batch_evidence.submission_guard(self.root,owner,path,path.read_bytes(),scoped)
            jobs = pipeline.batch.submit(scoped,pipeline)
            return subprocess.CompletedProcess(argv,0,json.dumps(jobs),"")
        original = subprocess.run
        def standin(argv,**kwargs):
            if "--manifest" in argv:
                return submit(argv,**kwargs)
            return original(argv,**kwargs)
        with (mock.patch.object(subprocess,"run",standin),mock.patch.object(pipeline,"ROOT",self.root),
              mock.patch.dict(os.environ,{"ITL_ORIGINALS_OFF":"1"})):
            rows = batch_commands.submit_setup(queue,self.root,folder,generated,manifest,owner,"fixture",0)
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[1]["event"]["jobs"],rows[2]["event"]["jobs"])
        self.assertEqual(rows[1]["event"]["manifest"],rows[2]["event"]["manifest"])

    def test_strict_and_shared_setup_barriers(self):
        rows = [{"position": 1, "state": "ready"}, {"position": 2, "state": "withheld"}]
        self.assertEqual(batch_evidence.barrier(rows, "setup")["state"], "complete with withheld cases")
        self.assertEqual(batch_evidence.barrier(rows, "setup", True)["state"], "blocked")
        rows[1]["shared"] = True
        self.assertEqual(batch_evidence.barrier(rows, "setup")["state"], "blocked")
        self.assertEqual(batch_evidence.barrier([*rows, {"position": 3, "state": "waiting"}], "setup")["pending"], [3])

    def test_runner_accepts_the_registered_manifest_once_and_expires_its_wait(self):
        import pipeline
        with mock.patch.object(pipeline, "ROOT", self.root), mock.patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "1"}):
            ref = self.entry()["wholeBrief"]
            folder, roster = batch.reopen(self.root, ref)
            generated = batch.land_generation(self.root, ref, self.source(self.case(1), self.case(2)), origin="internal",
                                              author="fixture", importer="fixture", now=queue.now(), parent="fixture")
            plan = generated["positions"][0]
            case = batch.project_pr.folder(batch.pair_for(plan))
            batch.put(self.root / case / "comparison.json", batch.encoded(batch.pair_for(plan)))
            owner = {"run": "test-setup", "phase": "setup", "entry": "sample", "input": generated["seal"], "commission": ref}
            sample = batch.document(Path(__file__).resolve().parents[2] / "jobs/fixtures/batch-49.json")
            sample["rows"] = sample["rows"][:1]
            sample["template"]["outputs"] = [str(case / "runs/{row}/observation.json")]
            manifest = self.root / "test-manifest.json"
            manifest.write_bytes(batch.encoded(sample))
            with self.assertRaisesRegex(Problem, "batch submit"):
                batch_evidence.submission_guard(self.root, owner, manifest, manifest.read_bytes(), sample)
            original = subprocess.run
            calls = []
            def submit(argv, **kwargs):
                if "--manifest" not in argv:
                    return original(argv, **kwargs)
                path = Path(argv[argv.index("--manifest") + 1])
                scoped = batch.document(path)
                batch_evidence.submission_guard(self.root, owner, path, path.read_bytes(), scoped)
                result = pipeline.batch.submit(scoped, pipeline)
                calls.append(result)
                return subprocess.CompletedProcess(argv, 0, json.dumps(result), "")
            with mock.patch.object(subprocess, "run", submit), mock.patch.object(queue, "now", lambda: "2026-12-12T00:00:00Z"):
                waiting = batch_commands.submit_jobs(queue, self.root, folder, plan, "setup", manifest, owner, "fixture", 0)
                replayed = batch_commands.submit_jobs(queue, self.root, folder, plan, "setup", manifest, owner, "fixture", 0)
            self.assertEqual(waiting["seal"], replayed["seal"])
            self.assertEqual(len(calls), 1)
            job, = calls[0]["jobs"]
            queued = {"outstanding":[job]}
            self.assertEqual(batch_evidence.expired_jobs(self.root, folder, generated, "2026-12-12T00:03:01Z", "test-setup",
                                                         queued), (queued, []))
            active = {**queued,"attempts":{job:[{"startedAt":"2026-12-12T00:03:01Z"}]}}
            self.assertEqual(batch_evidence.expired_jobs(self.root, folder, generated, "2026-12-12T00:03:02Z", "test-setup",
                                                         active), (active, []))
            current, paths = batch_evidence.expired_jobs(self.root, folder, generated, "2026-12-12T00:06:02Z", "test-setup",
                                                         active)
            self.assertFalse(current["outstanding"])
            self.assertEqual(len(paths), 1)
            withheld = batch_evidence.current(folder, "setup", plan)["event"]
            self.assertEqual((withheld["state"], withheld["retiredJobs"]), ("withheld", [job]))
            self.assertEqual(batch_evidence.expired_jobs(self.root, folder, generated, "2026-12-12T00:04:00Z", "test-setup",
                                                        {"outstanding": [job]})[1], [])

    def test_queue_history_replays_whole_brief_actions_revisions_and_setup_amendments(self):
        import queue_history
        self.add("later")
        self.cli("prepare", "later", "--phase", "both")
        self.next()
        gen_run = self.starts[0][1]
        entry = self.entry()
        folder = self.root / entry["wholeBrief"]["path"]
        (self.root / entry["brief"]).write_bytes(b"# Plan\n" + self.case(1) + self.case(2))
        self.stops(gen_run)
        self.next()
        self.next()
        setup_run = self.entry()["runs"]["setup"]
        generation = batch.generation(folder)
        for plan in generation["positions"]:
            event = {"state": "withheld", "route": "offline build", "firstBlocker": "missing",
                     "owner": "owner", "retryWhen": "supply input"}
            batch_evidence.record(self.root, folder, plan, "setup", event, by=setup_run, now=queue.now(), view=None)
        self.stops(setup_run)
        self.next()
        self.assertIn("setup", self.entry()["runs"])
        amended = self.source(self.case(1, control="Check the updated control."), self.case(2))
        self.cli("import", "sample", amended, "--author", "reviewer", "--revision", entry["wholeBrief"]["revision"],
                 "--amend", generation["seal"])
        # Requalifying setup after generation amendment triggers amend-batch-setup (removes setup from runs).
        self.next()
        setup_run2 = self.entry()["runs"]["setup"]
        self.assertNotEqual(setup_run2, setup_run)
        generation2 = batch.generation(folder)
        for plan in generation2["positions"]:
            event = {"state": "withheld", "route": "offline build", "firstBlocker": "missing",
                     "owner": "owner", "retryWhen": "supply input"}
            batch_evidence.record(self.root, folder, plan, "setup", event, by=setup_run2, now=queue.now(), view=None)
        self.stops(setup_run2)
        self.next()
        # Revising the roster triggers revise-batch (clears runs and done).
        revised_pins = {**self.pins, "fix": "3" * 40}
        roster_file = self.root / "revised-roster.json"
        roster_file.write_bytes(batch.encoded({"positions": [
            {"url": self.urls[0], "revisions": self.pins}, {"url": self.urls[1], "revisions": revised_pins}]}))
        self.cli("revise", "sample", "--roster", roster_file, "--revision", self.entry()["wholeBrief"]["revision"],
                 "--reason", "repin position two")
        rows = queue_state.journal_rows(self.root)
        replay = queue_history.replay(rows, queue.read(self.root))
        self.assertEqual(replay["differences"], [])

    def test_malformed_draft_does_not_crash_status_and_resume_continues_cleanly(self):
        self.next()
        run = self.starts[0][1]
        entry = self.entry()
        draft = self.root / entry["brief"]
        for broken in (b"untitled draft without heading\n", b"# Plan\n```json\n{\"unclosed\": true\n"):
            draft.write_bytes(broken)
            shown = self.cli("status", "sample")[0]["phases"]["generate"]
            self.assertTrue(shown["diagnostics"])
            self.assertEqual(shown["missing"], [1, 2])
            self.assertEqual(queue.describe(self.root)["queue"][0]["briefPhases"]["phases"]["generate"]["missing"], [1, 2])
        self.stops(run)
        self.budget.released.clear()
        self.next()
        self.assertIn(run, self.budget.released)
        claim = self.entry()["wholeBrief"]["claims"]["generate"]
        self.assertEqual(claim["state"], "waiting on a decision")
        self.assertTrue(claim["blocker"])
        # Even if lastContinuation already matches jobs-1, an explicit batch resume uses a distinct continuation token.
        with queue.locked(self.root) as data:
            batch_queue.named(data, "sample")["wholeBrief"]["claims"]["generate"]["lastContinuation"] = "jobs-1"
        auth = self.root / "fix-draft.json"
        auth.write_bytes(b'{"note": "add heading and close fence"}\n')
        resumed = self.cli("resume", "sample", "generate", "--input", auth, "--reason", "supply corrected instructions")
        self.next()
        self.assertEqual(len(queue.single_run.Run(self.root, run).read()["legs"]), 2)
        claim = self.entry()["wholeBrief"]["claims"]["generate"]
        self.assertEqual(claim["state"], "running")
        self.assertIsNone(claim["blocker"])
        auth_rel = str(Path(entry["wholeBrief"]["path"]) / "authorizations" / resumed["input"])
        self.assertIn(auth_rel, self.durable)

    def hold_during_reservation(self, *args, **kwargs):
        # A second writer wins the queue lock after selection but before the admission is saved.
        with queue.locked(self.root) as other:
            queue_state.transition(other, "hold", "person", "test",
                                   record={"by": "operator", "since": queue.now(), "reason": "late hold"})

    def release_hold(self):
        with queue.locked(self.root) as data:
            queue_state.transition(data, "resume", "person", "test")

    def test_late_hold_spends_no_start_and_retry_owns_one_claim(self):
        with mock.patch.object(self.budget, "reserve", self.hold_during_reservation):
            report = self.next()
        self.assertIn("late hold", report["briefPhases"]["sample"]["blocked"])
        self.assertFalse(self.starts)
        self.assertFalse(self.entry()["wholeBrief"].get("claims"))
        self.assertEqual(queue.read(self.root).get("assemblyLedger", {}), {})
        self.assertEqual(len(self.budget.released), 1)
        self.release_hold()
        self.next()
        self.next()
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(queue.read(self.root)["assemblyLedger"]["starts"], 1)

    def test_late_hold_keeps_the_authorized_continuation_available_exactly_once(self):
        self.next()
        run = self.starts[0][1]
        self.stops(run)
        self.next()
        auth = self.root / "input.json"
        auth.write_text('{"note":"supply the missing instructions"}')
        changed = self.cli("resume", "sample", "generate", "--input", auth, "--reason", "new input")
        previous = queue.read(self.root)["assemblyLedger"]
        with mock.patch.object(self.budget, "reserve", self.hold_during_reservation):
            report = self.next()
        self.assertNotIn(run, self.live)
        self.assertIn("late hold", report["briefPhases"]["sample"]["blocked"])
        claim = self.entry()["wholeBrief"]["claims"]["generate"]
        self.assertEqual(claim["resumeInput"], changed["input"])
        self.assertNotIn("lastContinuation", claim)
        self.assertTrue(claim["blocker"])
        self.assertEqual(queue.read(self.root)["assemblyLedger"], previous)
        self.release_hold()
        self.next()
        self.next()
        self.assertEqual(len(queue.single_run.Run(self.root, run).read()["legs"]), 2)
        self.assertEqual(queue.read(self.root)["assemblyLedger"]["continuations"], 1)
        self.assertNotIn("resumeInput", self.entry()["wholeBrief"]["claims"]["generate"])

    def test_late_hold_defers_a_job_return_without_spending_the_continuation(self):
        self.next()
        run = self.starts[0][1]
        self.stops(run)
        self.budget.outstanding = ["job-one"]
        self.next()
        self.budget.outstanding = []
        self.budget.returned = ["job-one"]
        with mock.patch.object(self.budget, "reserve", self.hold_during_reservation):
            self.next()
        self.assertNotIn(run, self.live)
        self.assertFalse(queue.read(self.root)["assemblyLedger"].get("continuations"))
        self.assertNotIn("lastContinuation", self.entry()["wholeBrief"]["claims"]["generate"])
        self.budget.returned = []
        self.release_hold()
        self.next()
        self.assertIn(run, self.live)
        self.assertEqual(queue.read(self.root)["assemblyLedger"]["continuations"], 1)

    def test_lane_isolation_cli_guardrails_and_timeout_format(self):
        import pipeline
        # A whole-brief entry must not join a legacy multi-agent lane or lose its frozen family.
        data = {"defaults": {}, "entries": [
            {"name": "head", "state": "domain", "done": ["domain-start"], "runs": {"domain": "head"},
             "kind": "pull-requests", "settings": {"client": "claude", "generate": "none"}, queue.SETTINGS_BY: "kind"},
            {"name": "batch-behind", "state": "queued", "done": [], "runs": {}, "wholeBrief": {"path": "x", "revision": "a" * 64},
             "kind": "pull-requests", "settings": {"client": "claude", "generate": "none", "proofMode": batch.MODE},
             queue.SETTINGS_BY: "kind"},
        ], "kinds": {"pull-requests": {"settings": {"client": "claude"}, queue.AGENTS: 2}}}
        self.assertEqual([e["name"] for e in queue.lane(data)], ["head"])
        # Per-PR prove must not silently ignore --name or --roster.
        for argv in (["prove", self.urls[0], "--name", "ignored"], ["prove", self.urls[0], "--roster", str(self.path)]):
            args = queue.queue_parser().parse_args(argv)
            with self.assertRaisesRegex(Problem, "--whole-brief"):
                queue.cli_prove(self.root, args)
        # inspect accepts an unresolved relative root.
        ref = self.entry()["wholeBrief"]
        inspect_args = queue.queue_parser().parse_args(["batch", "inspect", str(self.root / ref["path"])])
        rel_root = Path(os.path.relpath(self.root, Path.cwd()))
        self.assertEqual(batch_commands.execute(queue, rel_root, inspect_args)["roster"]["name"], "sample")
        # Large setup timeouts avoid scientific notation so pipeline.parse_seconds accepts them.
        with mock.patch.object(pipeline, "ROOT", self.root), mock.patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "1"}):
            folder, _ = batch.reopen(self.root, ref)
            large_case = self.case(1).replace(b'"seconds": 180', b'"seconds": 1000000')
            generated = batch.land_generation(self.root, ref, self.source(large_case, self.case(2)), origin="internal",
                                              author="fixture", importer="fixture", now=queue.now(), parent="fixture")
            plan = generated["positions"][0]
            case = batch.project_pr.folder(batch.pair_for(plan))
            batch.put(self.root / case / "comparison.json", batch.encoded(batch.pair_for(plan)))
            sample = batch.document(Path(__file__).resolve().parents[2] / "jobs/fixtures/batch-49.json")
            sample["rows"] = sample["rows"][:1]
            sample["template"]["outputs"] = [str(case / "runs/{row}/observation.json")]
            manifest = self.root / "large-timeout.json"
            manifest.write_bytes(batch.encoded(sample))
            owner = {"run": "test-setup", "phase": "setup", "entry": "sample", "input": generated["seal"], "commission": ref}
            captured = []
            def fake_submit(argv, **kwargs):
                scoped = batch.document(Path(argv[argv.index("--manifest") + 1]))
                timeout = scoped["rows"][0]["override"]["resources"]["timeout"]
                captured.append(timeout)
                self.assertEqual(pipeline.parse_seconds(timeout), 1000000.0)
                return subprocess.CompletedProcess(argv, 0, json.dumps({"jobs": ["job-1"]}), "")
            with mock.patch.object(subprocess, "run", fake_submit):
                batch_commands.submit_jobs(queue, self.root, folder, plan, "setup", manifest, owner, "fixture", 0)
            self.assertEqual(captured, ["1000000s"])
        # A concurrent hold arriving during sync before launch leaves no dangling unstarted claim.
        self.open_queue()
        def hold_on_sync(current):
            queue_state.transition(current, "hold", "person", "concurrent hold",
                                   record={"by": "operator", "since": queue.now(), "reason": "concurrent hold"})
        with mock.patch.object(queue, "sync", hold_on_sync):
            report = self.next()
        self.assertIn("concurrent hold", report["briefPhases"]["sample"]["blocked"])
        self.assertFalse(self.entry()["wholeBrief"].get("claims"))
        self.assertFalse(queue.read(self.root).get("assemblyLedger", {}).get("starts"))


def families_active(root):
    return queue.families.active(queue.read(root))


if __name__ == "__main__":
    unittest.main()
