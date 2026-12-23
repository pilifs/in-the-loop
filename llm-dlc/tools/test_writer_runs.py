"""Qualify selected parents, controlled launch ambiguity and the authority of an ordinary poll."""

import contextlib
import gzip
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import artifacts
from factory.briefs import brief_queue
from factory.landing.commit_writer import Authority, LINE
from factory.briefs import queue_state
import run_common
from factory.briefs import single_run
from factory.older import sync
from factory.older.sync_commands.writer import submit
from test_promotion_records import paths
from test_writer_workflows import Outage
from factory.landing import writer_effects
from factory.briefs import writer_polls
from factory.briefs import writer_runs
from factory.landing import writer_workspace

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def precursor():
    path = Path(__file__).resolve().parents[2] / "verification/experiments/run-operations-recovery/incidents.py"
    spec = importlib.util.spec_from_file_location("writer_precursor_incidents", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Runs(unittest.TestCase):
    @cost("tool")
    def test_frozen_brief_replacement_and_named_finish_are_generation_bound(self):
        host = Outage(self, baseline_files={"brief.md": "Approved instructions\n"})
        run = single_run.Run(host.root, "member")
        entry = {
            "name": "case",
            "copy": "brief.md",
            "source": "brief.md",
            "generation": "g1",
            "state": "setup",
            "runs": {"setup": "member"},
            "done": [],
        }
        entry["approvedBrief"] = writer_runs.freeze_entry(host.authority, host.root, entry)
        first = entry["approvedBrief"]["digest"]
        (host.root / "brief.md").write_text("Changed instructions after enqueue\n")
        args = SimpleNamespace(
            leg_id="first",
            queue_record=json.dumps({"entry": "case", "phase": "setup"}),
            brief=None,
            start_revision=None,
            prompt="Exercise the retained instructions",
        )
        state = {"entries": [entry]}
        with mock.patch.object(queue_state, "read", return_value=state):
            command = writer_runs.register(host.authority, sync.services(), run, args)
            self.assertEqual(command["payload"]["brief"]["digest"], first)
            pinned = writer_runs.brief_file(host.authority, command["payload"]["brief"])
            self.assertEqual(pinned.read_text(), "Approved instructions\n")
            with (
                mock.patch.dict(state, {"hold": {"reason": "pre-launch hold"}}),
                self.assertRaisesRegex(ValueError, "held"),
            ):
                writer_runs.reserve(host.authority, run, command)
            entry["parked"] = {"at": "now", "by": "watcher"}
            state["entries"].append({"name": "other", "state": "domain", "runs": {"domain": "other"}})
            with self.assertRaisesRegex(ValueError, "waits behind other"):
                writer_runs.reserve(host.authority, run, command)
            state["entries"].pop()
            entry.pop("parked")
            entry["approvedBrief"] = writer_runs.freeze_entry(host.authority, host.root, entry)
            with self.assertRaisesRegex(ValueError, "replaced"):
                writer_runs.reserve(host.authority, run, command)
            args.leg_id = "replacement"
            replacement = writer_runs.register(host.authority, sync.services(), run, args)
            self.assertTrue(writer_runs.reserve(host.authority, run, replacement))
            self.assertFalse(writer_runs.reserve(host.authority, run, replacement))
            calls = []

            def finish(selection):
                calls.append(selection)
                entry["done"].append("setup-land")
                return {"steps": ["setup-land"]}

            one = writer_runs.finish(host.authority, host.root, "member", finish)
            two = writer_runs.finish(host.authority, host.root, "member", self.fail)
            self.assertEqual(one["receipt"], two["receipt"])
            (selection,) = calls
            self.assertEqual(selection["memberGeneration"], "g1")
            with self.assertRaisesRegex(run_common.Problem, "no longer matches"):
                writer_runs.finish(host.authority, host.root, False, self.fail, carry={**selection, "memberGeneration": "old"})
        self.assertEqual(
            subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip(), host.base
        )

    @cost("tool")
    def test_pulsar_parent_is_qualified_on_its_own_line_and_opened_exactly(self):
        env = Outage(self)
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as context:
            root = Path(tmp)
            incident = precursor().pulsar(root)
            repo = root / "history"
            for name, value in paths(repo).items():
                context.enter_context(mock.patch.object(sync, name, value))
            authority = Authority(repo)
            base = authority.call("rev-parse", incident["producer"] + "^").decode().strip()
            authority.initialize(base, "pulsar-fixture", "bindings.json")
            sid = "peer"
            sha = incident["digest"]
            gz = root / (sha + ".gz")
            gz.write_bytes(gzip.compress((repo / "payload").read_bytes()))
            with contextlib.closing(artifacts.Archive()) as archive:
                for session in (sid, "affected"):
                    archive.seal_log(gz, sha, session + "/" + sha, session=session)
            peer = incident["first"]["members"][sid]["member"]
            self.assertEqual(submit(sync.services(), authority, "peer", base, peer)["state"], "accepted")
            with self.assertRaisesRegex(ValueError, "missing binding.*affected"):
                writer_runs.parent_check(authority, sync.services(), incident["first"]["commit"], 1)
            proof = writer_runs.parent_check(authority, sync.services(), peer, 1)
            self.assertEqual(proof["visitedBindings"][0]["sha256"], sha)
            selected = incident["later"]["commit"]
            got = submit(sync.services(), authority, "admit-producer", peer, selected)
            self.assertEqual(got["state"], "accepted", got)
            writer_runs.select_parent(sync.services(), authority, "affected", 2, selected)
            folder, made = single_run.workspace_folder(single_run.Run(repo, "affected"), "eligible-affected", selected)
            self.assertTrue(made)
            opened = subprocess.check_output(
                ["jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "commit_id"],
                cwd=folder,
                text=True,
            )
            self.assertEqual(opened, selected)

    @cost("tool")
    def test_normal_controller_reconciles_lost_spawn_and_preserves_the_original_message(self):
        host = Outage(self, baseline_files={"llm-dlc/tools/feature-loop.sh": "# fixture single-agent)\n"})
        root = host.root
        run = single_run.Run(root, "controlled")
        namespace = [
            "start",
            "controlled",
            "--workspace",
            "controlled-ws",
            "--prompt",
            "First text",
            "--continue",
            "Keep this exact message.",
            "--memory",
            "1G",
            "--leg-id",
            "leg-one",
            "--queue-leg",
        ]
        with (
            mock.patch.object(run_common, "nested_run_refusal", return_value=None),
            mock.patch.object(run_common, "loops_in", return_value=[]),
            mock.patch.object(single_run, "start_client", return_value=("claude", {"model": "fixture"})),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(single_run.main(namespace, root=root), 0)
            ident = json.loads(out.getvalue())["legCommand"]
            with host.authority.ledger() as ledger:
                command = ledger.command(ident)
            launched = []

            def ambiguous(*args):
                launched.append(args[0])
                raise OSError("lost controlled launcher acknowledgement")

            with mock.patch.object(run_common, "detached", side_effect=ambiguous):
                with self.assertRaisesRegex(OSError, "acknowledgement"):
                    writer_runs.drive(sync.services(), host.authority, command)
                self.assertEqual(writer_runs.drive(sync.services(), host.authority, command)["state"], "launch_unknown")
                writer_runs.started(host.authority, run, ident, 12345678)
                self.assertEqual(writer_runs.drive(sync.services(), host.authority, command)["pid"], 12345678)
            self.assertEqual(len(launched), 1)
            self.assertEqual(run.message.read_text().strip(), "Keep this exact message.")
            self.assertEqual(run.read()["startRevision"], host.base)
            ended = writer_runs.ended(host.authority, run, ident, 0)
            self.assertEqual(writer_runs.ended(host.authority, run, ident, 0), ended)
            self.assertEqual(
                subprocess.check_output(["git", "-C", str(root), "rev-parse", LINE], text=True).strip(), host.base
            )

            # A setup can stop with unlanded work, wait through a collector
            # advance, and launch by its ordinary name without a forced parent.
            folder = run.folder
            (folder / "setup-progress.txt").write_text("pinned")
            writer_workspace.jj(folder, "commit", "-m", "Pin private inputs", snapshot=True)
            private = run_common.working_parents(folder)[0]
            collector = root.parent / "collector"
            host.fixture.jj("workspace", "add", "--colocate", "--name", "collector", "-r", host.base, str(collector))
            (collector / "collected.txt").write_text("done")
            writer_workspace.jj(collector, "commit", "-m", "Collect setup jobs", snapshot=True)
            new_line = run_common.working_parents(collector)[0]
            received = submit(sync.services(), host.authority, "jobs", host.base, new_line)
            self.assertEqual(received["state"], "accepted", received)
            run.update(session="setup-session", setup={"record": "setup.md"}, queue={"phase": "setup"})
            self.assertTrue(single_run.unfinished_setup(run))
            advice = single_run.jobs_next(run, None, [{"kind": "results"}], [])
            self.assertIn("single_run.py start controlled", advice)
            self.assertNotIn("single_run.py land", advice)
            with mock.patch.object(run_common, "detached", return_value=12345679) as launch:
                self.assertEqual(single_run.main(["start", run.name], root=root), 0)
                launch.assert_called_once()
            with host.authority.ledger() as ledger:
                active = ledger.command(ledger.selected("run/" + run.name)["command"])
                self.assertEqual((active["state"], active["payload"]["privateHead"]), ("started", private))
            self.assertEqual(run_common.working_parents(folder), [private])
            self.assertEqual(host.authority.ref(LINE), new_line)
            writer_runs.ended(host.authority, run, active["id"], 0)

    @cost("tool")
    def test_final_controller_binds_both_receipts_and_only_its_exact_workspace_head(self):
        script = "llm-dlc/tools/feature-loop.sh"
        template = "llm-dlc/loops/review-agent-template.md"
        host = Outage(self, baseline_files={
            script: '#!/bin/sh\n# single-agent)\ntest "$FEATURE_LOOP_REQUIRE_RESUME" = bound && test "$2" = 1\n',
            template: (Path(__file__).resolve().parents[2] / template).read_bytes(), "brief.md": "Build a tool\n",
        })
        auth, root = host.authority, host.root
        domain, review, final = (single_run.Run(root, "sample" + name) for name in ("", "-review", "-final"))
        entry = {"name": domain.name, "copy": "brief.md", "state": "domain", "runs": {"domain": domain.name},
                 "done": ["domain-start"]}
        self.enterContext(mock.patch.object(queue_state, "read", return_value={"entries": [entry]}))
        self.enterContext(mock.patch.object(run_common, "nested_run_refusal", return_value=None))
        self.enterContext(mock.patch.object(run_common, "loops_in", return_value=[]))
        self.enterContext(mock.patch.object(run_common, "detached", return_value=99999999))
        self.enterContext(mock.patch.object(single_run, "start_client", return_value=("claude", {"model": "fixture"})))
        self.enterContext(mock.patch.object(single_run.signal, "signal"))
        binding = self.enterContext(mock.patch.object(single_run, "has_session", return_value=True))

        def launch(*args, error=None):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(single_run.main(list(args), root=root), int(bool(error)), err.getvalue())
                if error:
                    self.assertIn(error, err.getvalue())

        def queue(phase, **fields):
            return ["--queue-record", json.dumps({"entry": domain.name, "phase": phase, "watcherLanding": True, **fields}),
                    "--memory", "1G", "--workspace", "work"]

        def commit(name):
            (domain.folder / name).write_text(name)
            subprocess.run(["jj", "commit", "-m", name], cwd=domain.folder, check=True, capture_output=True)
            return run_common.working_parents(domain.folder)[0]

        launch("start", domain.name, "--prompt", "Implement", *queue("domain"))
        (domain.folder / script).chmod(0o755)
        base = commit("implementation")
        owner = domain.read()
        writer_runs.ended(auth, domain, owner["launchIntent"], 0)
        launch("review", review.name, "--brief", "brief.md", "--domain-run", domain.name, *queue("review"))
        entry.update(state="review")
        entry["runs"]["review"] = review.name
        entry["done"].append("review-start")
        head = commit("fix")
        with self.assertRaisesRegex(ValueError, "completed reviewer"):
            writer_runs.check_finished_review(auth, root, entry)
        receipt = writer_runs.ended(auth, review, review.read()["launchIntent"], 1)
        self.assertEqual(writer_runs.check_finished_review(auth, root, entry), base)
        handover = dict(domainRun=domain.name, reviewRun=review.name, base=base, head=head)
        args = ["start", final.name, *queue("final", finalReview=handover), "--cycles", "1", "--model", owner["model"],
                "--effort", owner["effort"], "--prompt", "Inspect fixes", "--continue", "Finish the inspection", "--session"]
        launch(*args, review.read()["session"], error="original domain session")
        binding.return_value = False
        launch(*args, owner["session"], error="original stopped domain session")
        self.assertTrue(writer_runs.cancel_pending_final(auth, final, entry))
        binding.return_value = True
        with writer_runs._finish_lock(auth):
            launch("review", review.name, error="handover is in progress")
            launch("start", domain.name, error="handover is in progress")
            launch(*args, owner["session"])
        self.assertFalse(writer_runs.cancel_pending_final(auth, final, entry))
        self.assertEqual(run_common.working_parents(domain.folder), [head])
        self.assertEqual(final.read()["session"], owner["session"])
        with auth.ledger() as ledger:
            payload = ledger.command(final.read()["launchIntent"])["payload"]
        self.assertEqual((payload["parent"], payload["dependency"]), (host.base, receipt["id"]))
        # Even a lost queue save cannot let a late domain restart select another receipt.
        launch("start", domain.name, error="already owns")
        entry.update(state="final")
        entry["runs"]["final"] = final.name
        entry["done"].append("final-start")
        launch("review", review.name, error="already owns")
        seen = writer_runs.finish(auth, root, review.name, self.fail)
        self.assertEqual(seen["receipt"]["stage"], "review")
        accepted = commit("adjustment")
        scratch = final.folder / "unfinished"
        scratch.write_text("partial")
        self.assertEqual(single_run._loop(final), 0)
        first = writer_runs.ended(auth, final, final.read()["launchIntent"], 1)
        self.assertEqual(first["finalDirty"], writer_workspace.jj(final.folder, "log", "-r", "@", "--no-graph", "-T", "commit_id"))
        scratch.unlink()
        with self.assertRaisesRegex(ValueError, "cleanly"):
            writer_runs.final_completion(auth, final, entry)
        self.assertEqual(writer_runs.final_completion(auth, final, entry, allow_failure=True), accepted)
        launch("start", final.name, error="already completed")
        for status in ("ok", "warning", "skipped"):
            with mock.patch.dict(entry, finalNote={"status": status}):
                launch("start", final.name, error="active review")
        commit("unreviewed")
        with self.assertRaisesRegex(ValueError, "workspace changed"):
            writer_runs.final_completion(auth, final, entry, allow_failure=True)

    @cost("tool")
    def test_a_runs_end_wakes_an_armed_queue_once_and_an_unarmed_one_only_asks_for_the_watcher(self):
        host = Outage(self)
        data = {"entries": [{"name": "case", "state": "domain", "runs": {"domain": "case-domain"}}]}
        polls = []

        def poll(root, finished, *, wait):
            polls.append((root, finished, wait))
            return {"steps": ["domain-land"], "started": "next-domain",
                    "others": [{"brief": "beside", "started": "beside-domain"}, {"brief": "case", "underWay": "case-domain"}]}

        self.enterContext(mock.patch.object(brief_queue, "cmd_next", poll))

        def deliver():
            return writer_effects.work(
                host.authority,
                "poll",
                lambda event: writer_polls.deliver(host.authority, event, inspect=lambda: data),
            )

        def due(source, **more):
            writer_polls.trigger(host.authority, "case-domain", 0, source, **more)

        due("ended")
        self.assertEqual(deliver()[0]["result"]["state"], "watcher-attention")
        due("ended")
        self.assertEqual(deliver(), [])
        self.assertEqual(polls, [])
        writer_polls.configure(host.authority, "armed")
        due("ended")
        with mock.patch.object(writer_polls.decided, "save", side_effect=OSError("disk full")), contextlib.redirect_stderr(io.StringIO()):
            answer = deliver()[0]["result"]
        self.assertEqual((answer["state"], answer["landed"], answer["started"]), ("ordinary-poll", ["domain-land"], ["next-domain", "beside-domain"]))
        observed = subprocess.check_output(["git", "-C", str(host.root), "rev-parse", LINE], text=True).strip()
        self.assertEqual(observed, host.base)
        self.assertEqual(deliver(), [])
        for outcome in ("permission-denied", "permission-no-verdict", "sign-in", "launch_unknown", "stopped"):
            due(outcome, outcome=outcome)
            self.assertEqual(deliver()[0]["result"]["state"], outcome)
        due("held")
        with mock.patch.dict(data, {"hold": {"reason": "fixture"}, "entries": [{"runs": ["unused"]}]}):
            self.assertEqual(deliver()[0]["result"]["state"], "queue-held")
        due("queued-before-stop")
        writer_polls.configure(host.authority, "stopped")
        self.assertEqual(deliver()[0]["result"]["state"], "stopped-or-superseded")
        self.assertEqual(polls, [(host.root, False, 0)])


if __name__ == "__main__":
    unittest.main()
