"""Whole-brief registration, handoffs and admission across the ordinary queue command."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import batch_commands
import batch_evidence
import batch_queue
import brief_batch as batch
import brief_queue as queue
import proof_line
import queue_state
from queue_settings import Problem


class Budget:
    def __init__(self):
        self.outstanding = []
        self.returned = []

    def configure(self, policy):
        self.policy = policy

    def reserve(self, run, stage, policy, *, leave_for_domain=False):
        return None

    def release(self, run):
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
        with self.assertRaisesRegex(Problem, "isolated"):
            self.add("paired", {"positions": [{**self.options["positions"][0], "view": "blind"}, self.options["positions"][1]]})
        with self.assertRaisesRegex(Problem, "different domain profile"):
            self.add("conflicting", {"positions": [{**self.options["positions"][0], "profile": {"domain": {"client": "incompatible"}}},
                                                    self.options["positions"][1]]})
        entry = {"name": "independent", "project": str(batch.project_pr.folder({"url": self.urls[0],
                 "before": self.pins["parent"], "after": self.pins["fix"]})), "deadLetter": {"hold": {"policy": "provider-filter-stop"}}}
        self.assertIn("hold", batch_queue.exclusion(self.root, {"deadLetter": [entry]}, self.options["positions"]))
        self.assertIsNone(batch_queue.exclusion(self.root, {"deadLetter": [entry]}, [
            {**self.options["positions"][0], "revisions": {**self.pins, "fix": "3" * 40}}]))
        folder, roster = batch.reopen(self.root, self.entry()["wholeBrief"])
        packet = self.source(self.case(1).replace(b"2" * 40, b"3" * 40), self.case(2))
        self.assertIn("comparison pins", batch.preview(self.root, roster, packet)[0]["errors"][0])
        self.assertIsNone(batch.generation(folder))

    def test_strict_and_shared_setup_barriers(self):
        rows = [{"position": 1, "state": "ready"}, {"position": 2, "state": "withheld"}]
        self.assertEqual(batch_evidence.barrier(rows, "setup")["state"], "complete with withheld cases")
        self.assertEqual(batch_evidence.barrier(rows, "setup", True)["state"], "blocked")
        rows[1]["shared"] = True
        self.assertEqual(batch_evidence.barrier(rows, "setup")["state"], "blocked")
        self.assertEqual(batch_evidence.barrier([*rows, {"position": 3, "state": "waiting"}], "setup")["pending"], [3])


def families_active(root):
    return queue.families.active(queue.read(root))


if __name__ == "__main__":
    unittest.main()
