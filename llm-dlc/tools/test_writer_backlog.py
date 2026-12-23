"""Rehearse an upgrade using a disposable local authority with historical work."""

from collections import Counter
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

from factory.landing.commit_writer import LINE, key
import project_pr
import project_review
from factory.briefs import queue_state
import run_common
import subprocess
from factory.briefs import brief_queue
from factory.older import sync
from test_writer_workflows import Outage
from factory.landing import writer_effects
from factory.landing import writer_workspace
from factory.briefs import single_run
from factory.briefs import writer_polls
from factory.briefs import writer_runs

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Backlog(unittest.TestCase):
    def registration(self):
        pair = {
            "url": "https://github.com/fixture/project/pull/4", "before": "a" * 40, "after": "b" * 40,
            "entry": "early-receipt", "kind": "submitted", "compare": "fixture", "submittedHead": "b" * 40,
            "targetTip": "a" * 40, "submittedAt": "2026-12-07T00:00:00Z",
        }
        case = str(project_pr.folder(pair))
        plan = {
            "schema": "project-review-plan/v1", "url": pair["url"], "summary": "Operator backlog sample",
            "revisions": {"parent": pair["before"], "fix": pair["after"]},
            "claims": [{"id": "Q", "role": "Control", "statement": "Observe the fixture",
                        "basis": "Receipt", "domain": "one sample"}],
        }
        return pair, case, plan

    @cost("tool")
    def test_inline_setup_domain_review_and_landing_close_all_operator_work(self):
        pair, case, plan = self.registration()
        review_template = "llm-dlc/loops/review-agent-template.md"
        host = Outage(self, baseline_files={
            "llm-dlc/tools/feature-loop.sh": "# fixture single-agent)\n",
            review_template: (Path(__file__).resolve().parents[2] / review_template).read_bytes(),
            "brief.md": "# Check the operator workflow\n",
        })
        writer = host.authority
        entry = {"name": "operator", "state": "setup", "runs": {}, "generation": "g1",
                 "done": [], "settings": {"review": "gemini-4-neon"}, "copy": "brief.md"}
        state = {"entries": [entry], "defaults": {}}
        self.enterContext(mock.patch.object(queue_state, "read", return_value=state))
        self.enterContext(mock.patch.object(run_common, "nested_run_refusal", return_value=None))
        self.enterContext(mock.patch.object(run_common, "loops_in", return_value=[]))
        self.enterContext(mock.patch.object(single_run, "start_client", return_value=("claude", {"model": "fixture"})))
        self.enterContext(mock.patch.object(single_run, "has_session", return_value=True))
        spawn = self.enterContext(mock.patch.object(run_common, "detached", side_effect=[111111, 222222, 333333, 444444]))
        self.enterContext(mock.patch.object(single_run.landing, "commit_pending_decisions"))

        def leg(phase, files):
            run = single_run.Run(host.root, "operator-" + phase)
            entry["runs"][phase] = run.name
            entry["state"] = phase
            workspace = "operator-setup" if phase == "setup" else "operator-work"
            review = phase == "review"
            queue = {"entry": entry["name"], "phase": phase}
            args = ["review" if review else "start", run.name, "--workspace", workspace, "--brief", "brief.md",
                    "--queue-record", json.dumps(queue), "--memory", "1G"]
            args.extend(["--domain-run", entry["runs"]["domain"]] if review else ["--prompt", "Do this phase"])
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(single_run.main(args, root=host.root), 0, err.getvalue())
            reply = json.loads(out.getvalue())
            identity = run.read()["launchIntent"]
            with writer.ledger() as ledger:
                command = ledger.command(identity)
            self.assertEqual(writer_runs.drive_inline(sync.services(), writer, command), reply)
            entry["done"].append(phase + "-start")
            for name, data in files.items():
                path = run.folder / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(data)
            if files:
                writer_workspace.jj(run.folder, "commit", "-m", "Exercise " + phase, snapshot=True)
            receipt = writer_runs.ended(writer, run, identity, 0)
            self.assertEqual(writer_runs.ended(writer, run, identity, 0), receipt)
            return run

        setup = leg("setup", {"fixture.txt": "setup"})
        def setup_steps(root, selected, carried, **options):
            self.assertEqual(selected, setup.name)
            self.assertEqual(writer_workspace.land(setup, "operator-setup", None, writer)["landed"], "accepted")
            entry["done"].append("setup-land")
            return {"steps": ["operator: setup-land"]}

        with mock.patch.object(brief_queue, "next_steps", side_effect=setup_steps):
            self.assertEqual(brief_queue.cmd_next(host.root, True)["receipt"]["stage"], "setup")
        self.assertEqual(subprocess.check_output(["git", "rev-parse", LINE], cwd=host.root,
                                                text=True).strip(), writer.ref(LINE))
        domain = leg("domain", {case + "/comparison.json": json.dumps(pair), case + "/plan.json": json.dumps(plan)})
        reviewer = leg("review", {"review.txt": "fix"})
        # Exercise the actual queue-to-writer handover and a controller killed before writing its exit.
        with writer_runs._finish_lock(writer):
            out = brief_queue._start_final_step(host.root, state, entry, True)
        self.assertEqual((out["started"], out["session"]), ("operator-g1-final", domain.read()["session"]))
        final = single_run.Run(host.root, out["started"])
        entry["done"].append("final-start")
        self.assertEqual(spawn.call_count, 4)
        # A failed exit snapshot must leave the leg recoverable even if the process
        # wrote an ordinary successful end event. No completion or wake may escape.
        watch = final.read()
        stamp = single_run.conductor.now()
        final.update(loop={**watch["loop"], "status": 0, "ended": stamp},
                     legs=[{**watch["legs"][-1], "status": 0, "ended": stamp}])
        single_run.conductor.append_event(final.dir, type="ended", status=0)
        with self.assertRaisesRegex(ValueError, "exit snapshot"):
            writer_runs.ended(writer, final, watch["launchIntent"], 0)
        with writer.ledger() as ledger:
            self.assertEqual(ledger.command(watch["launchIntent"])["state"], "started")
        self.assertIn("single_run.py stop " + final.name, single_run.next_thing(final, 0)["next"])
        with mock.patch.object(writer_runs, "_started_leg_alive", return_value=False):
            partial = final.folder / "unfinished.txt"
            partial.write_text("keep this")
            with self.assertRaisesRegex(ValueError, "preserve later work"):
                writer_runs.stop(writer, final)
            self.assertEqual(partial.read_text(), "keep this")
            partial.unlink()
            self.assertEqual(writer_runs.stop(writer, final), "completed")
            self.assertEqual(final.read()["legs"][-1]["status"], 137)
            self.assertTrue(final.read()["legs"][-1].get("ended"))
        self.assertIsNone(brief_queue._finish_final(host.root, entry, final.name))
        self.assertEqual(entry["finalNote"]["status"], "warning")
        self.assertEqual(entry["finalNote"]["head"], run_common.working_parents(final.folder))
        with writer_workspace.queue_landing(host.root, entry):
            result = writer_workspace.land(domain, "operator-work", None, writer)
            self.assertEqual(result["landed"], "accepted")
            self.assertEqual(writer_workspace.land(domain, "operator-work", None, writer)["receipt"], result["receipt"])
        rows = writer_effects.maintenance(sync.services(), writer)
        self.assertTrue(any(r["consumer"] == "review" and r["state"] == "done" for r in rows), rows)
        self.assertTrue(writer.call("cat-file", "blob", f"{writer.ref(LINE)}:{case}/review.json"))
        with writer.ledger() as ledger:
            counted = Counter()
            for row in ledger.status():
                if row["consumer"] in ("launch", "wake-queue", "poll", "review-intake", "review"):
                    self.assertEqual(row["state"], "done", row)
                    self.assertTrue(row["detail"])
                    counted[row["consumer"]] += 1
            self.assertEqual(counted, {"launch": 4, "wake-queue": 4, "poll": 4, "review-intake": 1, "review": 1})
            self.assertEqual(ledger.db.execute("SELECT count(*) FROM commands WHERE state='recorded'").fetchone()[0], 0)

    @cost("tool")
    def test_historical_receipts_do_not_replay_launch_attention_or_review(self):
        pair, case, plan = self.registration()
        host = Outage(self, baseline_files={
            case + "/comparison.json": json.dumps(pair), case + "/plan.json": json.dumps(plan),
        })
        writer = host.authority
        repo = writer.baseline()["repository"]

        def evidence(ledger, cause, **fields):
            return ledger.fact(repo, "ReviewEvidenceAvailable", "review/" + case, cause,
                               {"case": case, "revision": host.base, **fields}, ["review-intake"])

        with writer.ledger() as ledger:
            first = evidence(ledger, "manual")
        project_review.publish(host.root, pair, {"jobs": []})
        entries = []
        with writer.ledger() as ledger:
            self.assertEqual(ledger.status(first["id"])[0]["detail"]["state"], "covered")
            for i in range(24):
                evidence(ledger, str(i))
            for i in range(14):
                name, run = f"member-{i}", f"run-{i}"
                approval = {"generation": "g1", "digest": key(name), "copy": name + ".md"}
                entries.append({"name": name, "state": "done", "done": ["domain-start", "domain-land"],
                                "generation": "g1", "approvedBrief": approval, "runs": {"domain": run}})
                fields = {"run": run, "leg": "1", "memberGeneration": "g1", "phase": "domain", "entry": name}
                ledger.issue(repo, run, "ContinueRun", "run/" + run, fields, ["launch"])
                if i < 11:
                    end = ledger.fact(repo, "AgentLegEnded", "run/" + run, run,
                                      {**fields, "outcome": "clean", "pollGeneration": 0},
                                      ["wake-queue"] if i < 10 else [])
                    ledger.answer(run, "completed", end)
                    if i < 10:
                        writer_polls.trigger(writer, run, "g1", end["id"], outcome="clean")
                if i < 4:
                    ledger.issue(repo, "finish-" + run, "FinishRun", "finish/" + run,
                                 {"run": run, "memberGeneration": "g1", "stage": "domain"}, [], select=False)
                if i < 2:
                    ledger.issue(repo, "approve-" + run, "ApproveBriefGeneration", "brief/" + name, approval, [])
            self.assertEqual(sum(r["state"] == "pending" for r in ledger.status()
                                 if r["consumer"] in ("poll", "wake-queue", "launch", "review-intake")), 58)
            self.assertEqual(ledger.db.execute("SELECT count(*) FROM commands WHERE state='recorded'").fetchone()[0], 19)
            before_gap = ledger.lookup(command="run-13")[0]["id"]
            ledger.issue(repo, "live", "ContinueRun", "run/live", {"run": "live", "memberGeneration": "g2"}, ["launch"])
            gap = ledger.lookup(command="live")[0]["id"]
            lease = ledger.claim("launch", event=gap)
            ledger.issue(repo, "uncertain", "ContinueRun", "run/uncertain", {"run": "uncertain"}, ["launch"])
            ledger.answer("uncertain", "launch_unknown", {"state": "launch_unknown"})
            wrong = evidence(ledger, "wrong", job="wrong", receipt=key("wrong"))
            ledger.issue(repo, "partial", "FinishRun", "finish/run-0",
                         {"run": "run-0", "memberGeneration": "g1", "stage": "domain"}, [], select=False)
            ledger.answer("partial", "recorded", {"progress": ["domain-land"]})
            ledger.issue(repo, "new", "FinishRun", "finish/run-1",
                         {"run": "run-1", "memberGeneration": "g2", "stage": "domain"}, [], select=False)

        path = host.root / queue_state.QUEUE
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps({"version": 1, "entries": entries, "defaults": {}}))

        def cli(*args):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(sync.run("writer", ["reconcile-backlog", *args]), 0, err.getvalue())
            return json.loads(out.getvalue())

        self.assertEqual(subprocess.check_output(["git", "rev-parse", LINE], cwd=host.root,
                                                text=True).strip(), writer.ref(LINE))

        def snapshot():
            with writer.ledger() as ledger:
                return (list(ledger.db.iterdump()), path.read_bytes(), writer.call("for-each-ref"))

        with (mock.patch.object(run_common, "detached", side_effect=self.fail),
              mock.patch.object(writer_runs, "drive", side_effect=self.fail),
              mock.patch.object(writer_polls, "deliver", side_effect=self.fail)):
            original = snapshot()
            plan = cli("--dry-run")
            self.assertEqual(snapshot(), original)
            self.assertEqual(Counter(item["consumer"] for item in plan["deliveries"]),
                             {"review-intake": 24, "launch": 14, "wake-queue": 10, "poll": 10})
            self.assertEqual(len(plan["commands"]), 19)
            self.assertTrue(all(item["successor"] and item["reason"] for item in plan["commands"] + plan["deliveries"]))
            self.assertEqual(len(plan["preserved"]), 6)
            result = cli()
            self.assertEqual(result, {**plan, "dryRun": False})
            changed = snapshot()
            self.assertEqual(cli()["deliveries"], [])
            self.assertEqual(snapshot(), changed)
        with writer.ledger() as ledger:
            progress = ledger.consumer_progress("launch")[0]
            self.assertEqual((progress["settledThrough"], progress["nextOutstanding"]), (before_gap, gap))
            self.assertEqual(ledger.status(wrong["id"])[0]["state"], "pending")
            self.assertTrue(ledger.renew(lease, 120))
            self.assertEqual(ledger.command("uncertain")["state"], "launch_unknown")
            self.assertEqual(ledger.command("partial")["state"], "recorded")
            self.assertEqual(ledger.command("new")["state"], "recorded")
            self.assertEqual(ledger.db.execute(
                "SELECT count(*) FROM events WHERE kind IN ('WatcherAttentionRequested','LaunchAgentLeg')"
            ).fetchone()[0], 0)

    @cost("tool")
    def test_supporting_files_need_separate_exact_approval_and_preserve_real_gaps(self):
        from functools import lru_cache
        from factory.landing.commit_writer import WriterError
        from factory.older.sync_commands.writer import submit
        from factory.services import writer_backlog
        import writer_reviews
        import writer_projections

        pair, case, _ = self.registration()
        pair["schema"] = "project-pr-comparison/v1"
        host = Outage(self)
        writer = host.authority
        caller = {"schema": "public-comparison/v1", "source": pair["url"],
                  "revisions": {"parent": pair["before"], "fix": pair["after"]}}
        files, supporters = {case + "/comparison.json": json.dumps(pair)}, []
        for n in range(61):
            assessment = {**pair, "assessment": "sample-" + str(n)}
            parent = str(project_pr.folder(assessment))
            name = parent + ("/public" if n < 57 else "/first-registration")
            supporters.append(name)
            files[parent + "/comparison.json"] = json.dumps(assessment)
            files[name + "/comparison.json"] = json.dumps(caller)
        revision = host.fixture.commit("Admit registrations and their caller files", files)
        submit(sync.services(), writer, "cases", host.base, revision)
        self.assertEqual(subprocess.check_output(["git", "rev-parse", LINE], cwd=host.root, text=True).strip(),
                         revision)
        # Use immutable object memoization in this large fixture only. Ref and lock reads stay live.
        immutable = lru_cache(None)(writer.call)
        original = writer.call
        self.enterContext(mock.patch.object(writer, "call", side_effect=lambda *args, **kw:
            immutable(*args) if args[0] in ("cat-file", "--literal-pathspecs") and not kw else original(*args, **kw)))
        repo = writer.baseline()["repository"]
        kept, eligible = [], []
        with writer.ledger() as ledger:
            writer.reconcile(ledger)
            source, = [e for e in ledger.lookup(commit=revision) if e["kind"] == "CommitLanded"]

            def evidence(name, **extra):
                data = {"case": name, **extra}
                return ledger.fact(repo, "ReviewEvidenceAvailable", "review/" + name, key([source["id"], data]),
                                   {**data, "revision": revision}, ["review-intake"])

            for n in range(3):
                name = case if not n else case + "/assessments/late-" + str(n)
                event = evidence(name, **({"job": "late-" + str(n), "receipt": key(n)} if n else {}))
                lease = ledger.claim("review-intake", event=event["id"])
                result = writer_reviews.intake(writer, event)
                self.assertEqual(result["member"], "comparison.json" if n else "plan.json")
                self.assertTrue(ledger.settle(lease, "waiting", result))
                kept.append(event["id"])
            for name in supporters:
                event = evidence(name)
                lease = ledger.claim("review-intake", event=event["id"])
                self.assertTrue(ledger.settle(lease, "waiting", {"member": "plan.json"}))
                eligible.append(event["id"])
            for n in range(2):
                event = evidence(case, job="missing-" + str(n), receipt=key(n))
                lease = ledger.claim("review-intake", event=event["id"])
                self.assertTrue(ledger.settle(lease, "blocked", {"reason": "earlier receipt missing"}))
                kept.append(event["id"])
            first = ledger.consumer_progress("review-intake")[0]["nextOutstanding"]
            self.assertEqual(first, kept[0])
        planned = writer_projections.schedule(writer, {**source, "id": "new-projection"})
        self.assertEqual(len(planned["reviews"]), 62)
        self.assertTrue(all(r["case"] not in supporters for r in planned["reviews"]))
        self.assertIn("candidate-page", planned["projections"])
        self.assertEqual(writer_backlog.reconcile(writer, dry_run=True)["deliveries"], [])

        def select(**kw):
            return writer_backlog.reconcile(writer, non_cases=True, **kw)

        plan = select(dry_run=True)
        self.assertEqual([r["event"] for r in plan["deliveries"]], eligible)
        with self.assertRaisesRegex(WriterError, "approve-plan"):
            select(dry_run=False)
        with mock.patch.object(writer, "effect_lock", wraps=writer.effect_lock) as lock:
            @contextlib.contextmanager
            def race():
                with writer.ledger() as ledger:
                    ledger.retry(eligible[0], "review-intake")
                    owned = ledger.claim("review-intake", event=eligible[0])
                yield
                self.fail("concurrent selection went unnoticed")

            lock.side_effect = race
            with self.assertRaisesRegex(WriterError, "changed during inspection"):
                select(dry_run=False, approve_plan=plan["planSha256"])
        with writer.ledger() as ledger:
            self.assertEqual(ledger.status(eligible[0])[0]["state"], "leased")
            self.assertEqual(ledger.status(eligible[-1])[0]["state"], "waiting")
        plan = select(dry_run=True)
        self.assertEqual(len(plan["deliveries"]), 60)
        selected = select(dry_run=False, approve_plan=plan["planSha256"])
        self.assertEqual(selected["commands"], [])
        self.assertEqual(selected["externalActions"], 0)
        self.assertEqual(select(dry_run=False, approve_plan=plan["planSha256"])["deliveries"], [])
        with writer.ledger() as ledger:
            self.assertEqual(ledger.consumer_progress("review-intake")[0]["nextOutstanding"], first)
            self.assertEqual([ledger.status(e)[0]["state"] for e in kept],
                             ["pending", "waiting", "waiting", "blocked", "blocked"])
            for event in eligible[1:]:
                row, = ledger.status(event)
                self.assertEqual(row["detail"]["state"], "inapplicable-trigger")
                self.assertEqual(row["detail"]["planSha256"], plan["planSha256"])
                self.assertEqual(row["detail"]["original"]["schema"], "public-comparison/v1")
            self.assertFalse(ledger.db.execute("SELECT 1 FROM events WHERE kind='ViewPublished'").fetchone())
