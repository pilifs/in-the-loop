#!/usr/bin/env python3
"""A product brief that delegates rounds of proofs to the line and evaluates what comes back
(in-the-loop-parent-child-assembly-operations, increments 1 to 3): the queue's handover from a brief to its round
and back (round_handoff.py), the one-family policy (families.py), declared write scopes, and the accounting.
Run: python3 llm-dlc/tools/test_round_handoff.py
Through the queue's own `next`, on test_queue_agents.py's made-up checkout. Stand-ins throughout: a run is a record
that the test ends, a case's phases are steps that write what the real ones leave (a frozen brief, a setup handoff, a
published review), the landed line is a snapshot of the files each landing and each commit put on it, and the
runner has no job. No model is called, no job is submitted, and nothing touches this repository or the real queue."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import hashlib

import brief_queue
import families
import proof_line
import round_handoff
import rounds
import single_run
import worker_view
from test_queue_agents import TWO, Agents
from test_queue_kinds import KINDS

sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import family_gate  # noqa: E402
import immutable  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402,F401

PARENT_PIN, FIX_PIN = "a" * 40, "b" * 40
BRIEF_ROWS = "| A.1 Intent | input | changed | caller |\n| A.2 Control | other | unchanged | arithmetic |\n"


def url(number: int) -> str:
    return f"https://github.com/made/up/pull/{number}"


class Campaign(Agents):
    """A queue with a product brief that delegates, and a line whose cases are worked by stand-ins."""
    kinds = KINDS    # one product agent at a time, as the repository's own kinds have it

    def setUp(self):
        super().setUp()
        self.line_files, self.line_n = {}, 0      # the landed line: what each landing and each commit put on it
        self.prompts, self.case_steps, self.peak = {}, [], {"running": 0, "parents": 0}
        self.reported_already, self.refuse_step, self.job_out, self.job_back = {}, {}, {}, {}
        self.spend = {}                           # run -> cents its turns reported
        # Views (worker_view.py): what each case run was given to hide, the made-up log of its session, and the line as
        # it stood at a commit a view names as its snapshot.
        self.views_given, self.case_logs, self.lost_logs, self.not_narrowed, self.submitted_inputs, self.snapshots = {}, {}, set(), {}, {}, {}
        self.leg_lines = {}   # what the line held when each leg under a view began
        held = lambda commit, path: [f for f in self.leg_lines.get(commit, ()) if f == path or f.startswith(path + "/")]
        for p in (mock.patch.object(worker_view, "missing_at", lambda root, commit, paths: {x for x in paths if commit in self.leg_lines and not held(commit, x)}),
                  mock.patch.object(worker_view, "files_at", lambda root, commit, path: held(commit, path) if commit in self.leg_lines else [path + "/?"]),
                  mock.patch.object(worker_view, "added_since", lambda root, commit: sorted(set(self.line_files) - self.leg_lines[commit])
                                    if commit in self.leg_lines else [])):
            self.enterContext(p)
        listing = lambda files, prefix: {p: hashlib.sha256(raw).hexdigest()[:40] for p, raw in files.items() if p == prefix or p.startswith(prefix + "/")}
        world = self
        agents_tool = brief_queue.run_tool         # the agents' stand-in: a new run's record, and a landing

        def run_tool(root, command, run, *args):
            args = [str(a) for a in args]
            record = single_run.Run(root, run)
            before = record.read()
            if command == "start" and "--prompt-file" in args:
                world.prompts.setdefault(run, []).append(Path(args[args.index("--prompt-file") + 1]).read_text())
            if command == "start" and before.get("session"):
                # A run that has stopped is continued in its own session: a further leg of the same run.
                world.started.append((command, run, args))
                began = world.tick()
                record.update(legs=[*before["legs"], {"started": began, "first": "the prompt" if "--prompt-file" in args else "the continue message",
                                                      **({"compactFirst": True} if "--compact-first" in args else {})}],
                              loop={"pid": os.getpid(), "started": began}, landed=None)
                world.note_running()
                return {"session": before["session"]}
            out = agents_tool(root, command, run, *args)
            if command == "land":
                world.land(f"the landing of {run}")
            else:
                world.transcript(out["session"]).parent.mkdir(parents=True, exist_ok=True)
                world.transcript(out["session"]).write_text("{}\n")
                world.note_running()
            return out

        class Landed:
            """The landed line as the stand-ins left it."""
            def __init__(self, root):
                self.root, self.commit, self.why = root, f"line-{world.line_n}", None

            @staticmethod
            def named(path):
                return path

            def files(self, paths):
                return {p for p in paths if p in world.line_files}

            def json(self, path):
                try:
                    value = json.loads(world.line_files[path])
                except (KeyError, ValueError):
                    return None
                return value if isinstance(value, dict) else None

        self.budget = SimpleNamespace(reserve=lambda run, stage, policy: None, release=lambda run: None, worker=proof_line.HostBudget.worker,
                                      spent=self.spent, jobs=self.jobs, legs=lambda run: len(single_run.Run(self.root, run).read().get("legs") or []))
        real_step = brief_queue.step
        for p in (mock.patch.object(brief_queue, "run_tool", run_tool),
                  mock.patch.object(brief_queue, "Landed", Landed),
                  mock.patch.object(brief_queue, "landed_bytes", lambda root, path, commit=None: self.line_files.get(path)),
                  mock.patch.object(brief_queue, "landed_holds", lambda root, commit: commit.startswith("line-") or commit == "c" * 40),
                  mock.patch.object(brief_queue, "line", lambda root: f"line-{self.line_n}"),
                  mock.patch.object(brief_queue.landing, "commit_id", lambda root, rev: f"tools-{self.line_n}"),
                  mock.patch.object(brief_queue, "commit", self.commit),
                  mock.patch.object(brief_queue, "submit_member", self.submit_member),
                  mock.patch.object(brief_queue, "step", lambda root, data, e, s, name, finished:
                                    self.case_step(root, data, e, s, name, finished) if e.get("project") else real_step(root, data, e, s, name, finished)),
                  mock.patch.object(worker_view, "blobs", lambda root, commit, prefix: listing(
                      self.line_files if commit == "HEAD" else self.snapshots.get(commit, {}), prefix)),
                  mock.patch.object(brief_queue, "landed_is_file", lambda root, path: path in self.line_files),
                  mock.patch.object(proof_line, "HostBudget", lambda root: self.budget),
                  mock.patch.object(proof_line, "run_spent", lambda root, run: self.spent(run)),
                  mock.patch.dict(os.environ, {"VERIFY_REPO_STORE": ""})):
            p.start()
            self.addCleanup(p.stop)
        self.policy(generate=2, setup=2, domain=2, sessions=6, maxSpendCents="unlimited", maxStarts="unlimited")

    # -- the line
    def transcript(self, session: str) -> Path:
        return brief_queue.run_common.transcript(self.root, session)

    def land(self, why: str, paths=None) -> None:
        """A landing, or a commit of named files: the line holds them from here on."""
        self.line_n += 1
        tops = [self.root / p for p in paths] if paths is not None else [self.root / "llm-dlc/loops", self.root / "verification"]
        for top in tops:
            for path in ([top] if top.is_file() else top.rglob("*") if top.is_dir() else []):
                rel = str(path.relative_to(self.root))
                if path.is_file() and "/.state/" not in rel and rel.startswith(("llm-dlc/loops/", "llm-dlc/traces/", "verification/")):
                    self.line_files[rel] = path.read_bytes()

    def commit(self, root, paths, title, body):
        self.commits.append((list(paths), title))
        self.land(title, [str(p) for p in paths])

    def policy(self, **controls) -> None:
        with brief_queue.locked(self.root) as data:
            data["assembly"] = proof_line.configured({**data.get("assembly", {}), **controls})

    # -- the runner and the cost of a run, as the stand-ins have them
    def jobs(self, run, ended=None):
        return {"outstanding": list(self.job_out.get(run, [])), "returnedSince": list(self.job_back.get(run, [])), "stuck": []}

    def spent(self, run):
        if run not in self.spend:
            return None
        return {"cents": self.spend[run], "turns": 1, "unknownTurns": 0, "basis": "the run's turns"}

    def charge(self, run: str, usd: float) -> None:
        """A turn of RUN reported this cost: in the run's own record of turns, as the loop's display writes it."""
        costs = single_run.session_costs
        n = len(costs.rows_of(costs.journal_path(single_run.Run(self.root, run).dir)))
        costs.append(costs.journal_path(single_run.Run(self.root, run).dir), {"schema": costs.SCHEMA, "key": f"{run}-{n}", "turnUsd": usd, "run": run})
        self.spend[run] = self.spend.get(run, 0) + round(usd * 100)

    def note_running(self) -> None:
        data = brief_queue.read(self.root)
        running = [(e, run) for e in brief_queue.dead_letter.everywhere(data) for run in (e.get("runs") or {}).values()
                   if single_run.Run(self.root, run).running()]
        briefs = {e["name"] for e, _ in running if not e.get("project")}
        self.peak["running"] = max(self.peak["running"], len(running))
        self.peak["parents"] = max(self.peak["parents"], len(briefs))
        if briefs:
            self.peak.setdefault("besideAParent", []).extend(run for e, run in running if e.get("project"))
        self.peak.setdefault("families", []).append(sorted({families.key_of(e) for e, _ in running}))

    # -- a case of the line
    def case_folder(self, number: int, assessment: str | None) -> str:
        return f"verification/projects/made/up/{number}/{PARENT_PIN}-{FIX_PIN}" + (f"/assessments/{assessment}" if assessment else "")

    def case_entry(self, case: str, name: str, generation: bool, pull: str, assessment: str | None, view: dict | None = None) -> dict:
        path = self.root / case
        path.mkdir(parents=True, exist_ok=True)
        if not (path / "comparison.json").exists():
            (path / "comparison.json").write_text(json.dumps({
                "url": pull, "before": PARENT_PIN, "after": FIX_PIN, "entry": name, **({"assessment": assessment} if assessment else {}),
                **({"view": {k: view[k] for k in ("name", "mode", "sha256")}} if view and view["mode"] != "ordinary" else {})}))
        (path / "brief.md").write_text(BRIEF_ROWS)
        copy = case + "/brief.md"
        return dict(name=name, project=case, copy=copy, brief=copy if generation else None, source=copy, state="queued", done=[], runs={},
                    added=brief_queue.now(), settings={"generate": "model" if generation else "none"})

    def submit_member(self, root, declaration, member, get=None):
        number = int(member["url"].rsplit("/", 1)[1])
        key = member["assessment"]
        if (member["url"], key) in self.reported_already:
            return {"refused": {"why": f"its question is reported already ({self.reported_already[member['url'], key]}): a fresh attempt "
                                       f"is never settled from an earlier report", "report": self.reported_already[member["url"], key]}}
        pins = member.get("revisions")
        if pins and (pins["parent"], pins["fix"]) != (PARENT_PIN, FIX_PIN):
            return {"refused": {"why": f"the declaration pins {pins['parent'][:12]}..{pins['fix'][:12]}, and the pull request resolves to "
                                       f"{PARENT_PIN[:12]}..{FIX_PIN[:12]}"}}
        case, name = self.case_folder(number, key), f"pr-up-{number}" + (f"-{key}" if key else "")
        self.submitted_inputs[member["slot"]] = worker_view.inputs(declaration["views"][member["view"]])   # as the real submission is given
        with brief_queue.locked(root) as data:
            if not any(e["name"] == name for e in brief_queue.dead_letter.everywhere(data)):
                data["entries"].append(self.case_entry(case, name, True, member["url"], key, declaration["views"][member["view"]]))
        self.land(f"the submission of {name}", [case])
        return {"entry": name, "project": case, "revisions": {"parent": PARENT_PIN, "fix": FIX_PIN}, "new": True}

    def freeze_leg(self) -> str:
        """The line as a leg's checkout began on it, under a name that worker_view's two questions of a commit answer for."""
        commit = f"leg-{len(self.leg_lines) + 1:037x}"
        self.leg_lines[commit] = set(self.line_files)
        return commit

    def standalone(self, number: int) -> str:
        """A pull request submitted by itself: business as usual."""
        name = f"pr-up-{number}"
        with brief_queue.locked(self.root) as data:
            data["entries"].append(self.case_entry(self.case_folder(number, None), name, True, url(number), None))
        self.land(f"the submission of {name}", [self.case_folder(number, None)])
        return name

    def case_step(self, root, data, e, s, due, finished):
        self.case_steps.append((e["name"], due))
        if (e["name"], due) in self.refuse_step:
            raise brief_queue.Problem(self.refuse_step[e["name"], due])
        folder = self.root / e["project"]
        if due.endswith("-start"):
            stage = due.split("-")[0]
            run = e["name"] if stage == "domain" else f"{e['name']}-{stage}"
            began, session = self.tick(), f"{len(self.case_steps):08x}-0000-4000-8000-00000000cafe"
            narrowed = {}
            if given := os.environ.get("ITL_PROOF_VIEW"):   # single_run.py makes the checkout hold only the view here
                self.views_given[run] = given
                tree = json.loads(given)
                why = self.not_narrowed.get(run) or tree.get("unresolved")
                leg = ({"enforced": False, "why": why} if why else
                       {"enforced": True, "hidden": len(tree["hide"]), "hide": tree["hide"], "watch": tree.get("watch") or [],
                        "line": self.freeze_leg(), **({"declared": tree["declared"]} if tree.get("declared") else {})})
                narrowed = {"view": {k: v for k, v in leg.items() if k != "hide"}, "views": [{**leg, "leg": 1}]}
            single_run.Run(root, run).update(name=run, session=session, client="claude", model="made-up-case-model",
                                             legs=[{"started": began, "first": "the prompt"}], loop={"pid": os.getpid(), "started": began},
                                             scope=os.environ.get("ITL_PROOF_SCOPE"), **narrowed)
            if run not in self.lost_logs:
                self.transcript(session).parent.mkdir(parents=True, exist_ok=True)
                self.transcript(session).write_text("".join(json.dumps(row) + "\n" for row in self.case_logs.get(run, [{"type": "user"}])))
            e["runs"][stage], e["state"] = run, stage
            self.note_running()
            return {"started": run}
        if due.endswith("-land"):
            data["landings"] = {"n": brief_queue.dead_letter.landings(data) + 1, "commit": f"line-{self.line_n + 1}", "at": brief_queue.now()}
            self.land(f"{e['name']} {due}", [e["project"]])
        if due == "brief":
            child = self.case_entry(e["project"], e["name"] + "-brief", False, "", None)
            child["generatedBy"] = e["name"]
            brief_queue.placed(data["entries"], child, "after", e["name"])
            e["queued"] = child["name"]
        if due == "notes":
            (folder / "lock").write_bytes(b"pins")
            pair = json.loads((folder / "comparison.json").read_bytes())
            (folder / "handoff.json").write_text(json.dumps({
                "url": pair["url"], "revisions": {"parent": PARENT_PIN, "fix": FIX_PIN}, "lock": str((folder / "lock").relative_to(self.root)),
                "lockSha256": immutable.digest(b"pins"), "tasks": [{"jobStatus": "passed", "receiptKey": "key", "jobReceiptSha256": "receipt"}]}))
        if due == "checkpoint" and e.get("generatedBy"):
            pair = json.loads((folder / "comparison.json").read_bytes())
            (folder / "review.json").write_text(json.dumps({
                "state": "reported", "url": pair["url"], "revisions": {"parent": PARENT_PIN, "fix": FIX_PIN},
                **({"assessment": pair["assessment"]} if pair.get("assessment") else {}), "by": e["name"]}))
            (folder / "review.md").write_text(f"# Review of {pair['url']} by {e['name']}\n")
            self.land(f"the review of {e['name']}", [e["project"]])
        return None

    # -- driving it
    def data(self) -> dict:
        return brief_queue.read(self.root)

    def named(self, name: str) -> dict:
        return next(e for e in brief_queue.dead_letter.everywhere(self.data()) if e["name"] == name)

    def running(self, cases_only: bool = True) -> list[str]:
        return [run for e in brief_queue.dead_letter.everywhere(self.data()) if e.get("project") or not cases_only
                for run in (e.get("runs") or {}).values() if single_run.Run(self.root, run).running()]

    def poll(self, finished=False) -> dict:
        report = brief_queue.cmd_next(self.root, finished)
        self.note_running()
        return report

    def drain(self, limit: int = 80) -> list[dict]:
        """Poll, as the watcher's wait does, ending each case's run that is under way, until a poll changes nothing."""
        reports = []
        for _ in range(limit):
            reports.append(self.poll())
            under_way = self.running()
            for run in under_way:
                self.end(run)
            took = reports[-1]
            if not under_way and not took.get("startedRuns") and not took.get("steps") and not took.get("released") \
                    and not took.get("settledRounds") and not took.get("families") and not took.get("budgetStopped") and not took.get("deadLettered") and "started" not in took:
                return reports
        self.fail("the queue did not come to rest: " + json.dumps(reports[-1])[:600])

    def declaration(self, parent: str, round_: str, positions: list[dict], **more) -> Path:
        path = self.root / "analysis" / f"{parent}-round-{round_}.json"
        path.write_text(json.dumps({"parent": parent, "round": round_, "decision": more.pop("decision", f"what round {round_} shows"),
                                    "positions": positions, **more}))
        return path

    def delegate(self, parent: str, round_: str, positions: list[dict], **more) -> dict:
        code, out, err = self.queue("delegate", self.declaration(parent, round_, positions, **more))
        self.assertEqual(code, 0, err)
        return out

    def hand_off(self, run: str, verdict: str = "await-round") -> dict:
        """The parent's run ends its turn, the watcher gives its word, and `next --finished` lands the run."""
        self.end(run)
        single_run.record_handoff(single_run.Run(self.root, run), verdict, f"the run said so ({verdict})")
        return self.poll(finished=True)

    def logged(self, *actions: str) -> list[dict]:
        rows = [json.loads(line) for line in (self.root / brief_queue.LOG).read_text().splitlines()]
        return [r for r in rows if not actions or r["action"] in actions]

    def gate(self) -> dict | None:
        return family_gate.read(brief_queue.gate_file(self.root))


def position(name: str, number: int, **more) -> dict:
    return {"position": name, "url": url(number), **more}


class ABriefDelegatesTwoRoundsAndConcludes(Campaign):
    def test_two_rounds_go_out_and_come_back_once_each_and_the_brief_stops_at_the_end(self):
        """Increment 2's acceptance: generate, setup, domain and landing for each case of two rounds, the brief
        returned to automatically after each, and a final stop; no case runs while the brief does, and the brief
        holds no run while its round is out."""
        parent = self.product("campaign-brief.md")
        first = self.poll()
        self.assertEqual(first["started"], parent)
        session = single_run.Run(self.root, parent).read()["session"]
        staged = self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.assertEqual((staged["staged"], staged["members"], staged["family"]), (True, 2, parent))
        self.assertEqual([e["name"] for e in self.data()["entries"]], [parent], "a staged round releases nothing")
        self.charge(parent, 3.5)
        out = self.hand_off(parent)
        waits = out["awaitingRounds"][0]
        self.assertEqual((waits["brief"], waits["awaiting"], waits["phase"], waits["members"]), (parent, "1", 0, 2))
        self.assertEqual([r["slot"] for r in out["released"]], ["alpha--original", "beta--original"])
        self.assertEqual({r["run"] for r in out["startedRuns"]}, {"pr-up-11-generate", "pr-up-12-generate"},
                         "the round's cases start in the same call that landed the brief")
        entry = self.named(parent)
        self.assertEqual((entry["state"], entry["phases"][0]["usd"], single_run.Run(self.root, parent).running()), ("awaiting", 3.5, False))
        self.drain()
        entry = self.named(parent)
        self.assertEqual(single_run.Run(self.root, parent).running(), True, "its round is back, and the brief is at work again")
        state = entry["rounds"]["1"]
        self.assertEqual((state["state"], state["resumed"]["run"], state["resumed"]["session"]), ("sealed", parent, single_run.Run(self.root, parent).read()["session"]))
        self.assertEqual(len(single_run.Run(self.root, parent).read()["legs"]), 2, "the same run, in its own session: a second leg")
        text = self.prompts[parent][-1]
        self.assertIn("Round 1 of this brief is back", text)
        self.assertIn(state["summary"], text)
        self.assertIn("Go on, aspirational-product", text, "then the brief's own continue message")
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual((receipt["denominator"], [m["outcome"]["state"] for m in receipt["members"]], receipt["sealSha256"]),
                         ({"positions": 2, "members": 2, "byOutcome": {"reported": 2}}, ["reported", "reported"], state["sealSha256"]))
        self.assertEqual(receipt["members"][0]["outcome"]["evidence"]["review"], self.case_folder(11, None) + "/review.json")
        self.assertEqual(receipt["costs"]["totals"]["executions"], 6, "three phases a case")
        # The second round, declared in the brief's second phase: the same handoff, and then the brief concludes.
        self.delegate(parent, "2", [position("gamma", 13)], requires=["1"])
        self.hand_off(parent)
        self.drain()
        entry = self.named(parent)
        self.assertEqual((entry["rounds"]["2"]["state"], [p["declared"] for p in entry["phases"]], len(single_run.Run(self.root, parent).read()["legs"])),
                         ("sealed", ["1", "2"], 3))
        done = self.hand_off(parent, "stop")
        self.assertEqual((done["done"], self.named(parent)["state"]), ([parent], "done"))
        starts = [(row["name"], (row.get("round") or {}).get("returns")) for row in self.logged("start") if row["name"] == parent]
        self.assertEqual(starts, [(parent, None), (parent, "1"), (parent, "2")], "one return for each round's seal, and no other start")
        self.assertEqual([row["round"] for row in self.logged("await-round")], ["1", "2"])
        self.assertEqual(sorted(e["name"] for e in self.data()["entries"] if e["state"] != "done"), [])
        self.assertEqual((self.peak["parents"], self.peak.get("besideAParent", [])), (1, []), "no case ran while the brief did")
        self.assertTrue(all(len(names) <= 1 for names in self.peak["families"]), "never two families at work at once")
        self.assertEqual(session, single_run.Run(self.root, parent).read()["session"])

    def test_a_staged_round_is_released_only_by_the_landed_declaration_and_the_watchers_word(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        # The run ends and is landed with no word on the round: the brief neither closes nor waits.
        self.end(parent)
        out = self.poll(finished=True)
        self.assertEqual((out["needsHandoff"], out["staged"]["round"], self.named(parent)["state"]), (parent, "1", "domain"))
        self.assertIn("single_run.py handoff", out["next"])
        self.assertEqual([e["name"] for e in self.data()["entries"]], [parent])
        # The watcher's word, and a line that does not hold the declaration (the run did not commit it): nothing is released.
        single_run.record_handoff(single_run.Run(self.root, parent), "await-round", "the round waits")
        path = str(rounds.folder(parent, "1") / "declaration.json")
        held = self.line_files.pop(path)
        out = self.poll(finished=True)
        self.assertIn("has no declaration", out["problem"])
        self.assertEqual(([e["name"] for e in self.data()["entries"]], self.named(parent).get("awaiting")), ([parent], None))
        # Another plan on the line than the one that was staged: refused as well, with both named.
        other = rounds.normalized({"parent": parent, "round": "1", "decision": "another", "positions": [position("alpha", 19)]})
        self.line_files[path] = json.dumps(other).encode()
        out = self.poll(finished=True)
        self.assertIn(other["planSha256"][:12], out["problem"])
        self.assertEqual([e["name"] for e in self.data()["entries"]], [parent])
        self.line_files[path] = held
        out = self.poll(finished=True)
        self.assertEqual((out["awaitingRounds"][0]["awaiting"], [r["entry"] for r in out["released"]]), ("1", ["pr-up-11"]))

    def test_the_watchers_word_is_for_the_leg_it_was_given_for_and_a_round_requires_only_sealed_rounds(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11)], requires=["0"]))
        self.assertEqual(code, 1)
        self.assertIn("requires round 0", err)
        self.assertIn("not sealed (none is)", err)
        self.assertIsNone(self.named(parent).get("staged"), "a round that would wait for ever is not staged")
        self.delegate(parent, "1", [position("alpha", 11)])
        self.end(parent)
        single_run.record_handoff(single_run.Run(self.root, parent), "await-round", "the round waits")
        # The run is continued instead of handed over, and ends again with no word: the earlier word was for the leg before.
        brief_queue.run_tool(self.root, "start", parent)
        self.end(parent)
        out = self.poll(finished=True)
        self.assertEqual((out["needsHandoff"], self.named(parent).get("awaiting"), [e["name"] for e in self.data()["entries"]]), (parent, None, [parent]))

    def test_a_stop_with_a_round_staged_needs_the_round_withdrawn_and_await_round_needs_one_staged(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.end(parent)
        single_run.record_handoff(single_run.Run(self.root, parent), "await-round", "a mistake")
        out = self.poll(finished=True)
        self.assertIn("has staged no round", out["problem"])
        self.delegate(parent, "1", [position("alpha", 11)])
        single_run.record_handoff(single_run.Run(self.root, parent), "stop", "the brief is done")
        self.assertEqual(self.poll(finished=True)["needsHandoff"], parent)
        code, out, err = self.queue("delegate", "--withdraw", parent, "1", "--reason", "the brief concluded without it")
        self.assertEqual((code, out["withdrawn"]), (0, "1"), err)
        self.assertEqual((self.poll(finished=True)["done"], self.named(parent)["state"]), ([parent], "done"))


    def test_each_start_of_the_evaluator_is_counted_with_its_cost(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.charge(parent, 1.0)
        for round_, number in (("1", 11), ("2", 12)):
            self.delegate(parent, round_, [position(f"p{number}", number)])
            self.hand_off(parent)
            self.drain()
            self.charge(parent, 2.0)
        mine = round_handoff.family_costs(brief_queue, self.root, self.data(), parent)
        self.assertEqual((len(single_run.Run(self.root, parent).read()["legs"]), mine["evaluator"]["starts"], mine["evaluator"]["actualUsd"]), (3, 3, 5.0),
                         "a brief's run has no row in the dispatcher's ledger: each of its legs was a start")


class RestartsAndRecovery(Campaign):
    def start(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        return parent

    def counts(self, parent):
        return {"parentStarts": sum(1 for c, run, _ in self.started if c == "start" and run.startswith(parent)),
                "caseStarts": sorted(name for name, due in self.case_steps if due.endswith("-start")),
                "receipts": sorted(p.name for p in (self.root / rounds.folder(parent, "1") / "results").glob("*.json")),
                "members": sorted(p.name for p in (self.root / rounds.folder(parent, "1") / "members").glob("*.json"))}

    def test_a_next_cut_off_after_the_parent_landed_releases_the_round_once(self):
        parent = self.start()
        self.end(parent)
        single_run.record_handoff(single_run.Run(self.root, parent), "await-round", "the round waits")
        # Cut off inside the release, after the first membership: the queue has one entry and one record.
        real, calls = brief_queue.submit_member, []

        def once(root, declaration, member, get=None):
            calls.append(member["slot"])
            if len(calls) == 2:
                raise KeyboardInterrupt
            return real(root, declaration, member, get)
        with mock.patch.object(brief_queue, "submit_member", once), self.assertRaises(KeyboardInterrupt):
            self.poll(finished=True)
        self.assertEqual((self.named(parent)["state"], self.counts(parent)["members"]), ("awaiting", ["alpha--original.json"]))
        self.assertEqual(self.running(cases_only=False), [], "the waiting brief holds no run, and nothing of the round has started")
        out = self.poll()
        self.assertEqual([r["slot"] for r in out["released"]], ["beta--original"], "the release is finished, not repeated")
        self.drain()
        self.assertEqual(self.counts(parent)["caseStarts"], sorted(f"pr-up-{n}{suffix}" for n in (11, 12) for suffix in ("", "-brief", "-brief")))
        self.assertEqual((self.counts(parent)["parentStarts"], len(self.counts(parent)["receipts"])), (2, 1))

    def test_a_next_cut_off_after_the_last_case_reported_or_after_the_summary_was_written_returns_once(self):
        parent = self.start()
        self.hand_off(parent)
        # Everything of the round lands; the call that would settle it is cut off before it settles ...
        with mock.patch.object(round_handoff, "settle", mock.Mock(side_effect=lambda *a, **k: [])):
            self.drain()
        self.assertEqual((self.counts(parent)["receipts"], self.named(parent)["awaiting"].get("settled")), ([], None))
        # ... and the next one is cut off after the receipt and its summary are on disk, before the queue knows.
        with mock.patch.object(rounds, "summary_text", mock.Mock(side_effect=KeyboardInterrupt)), self.assertRaises(KeyboardInterrupt):
            self.poll()
        before = self.counts(parent)
        self.assertEqual((len(before["receipts"]), self.named(parent)["awaiting"].get("settled"), before["parentStarts"]), (1, None, 1))
        receipt = (self.root / rounds.folder(parent, "1") / "results" / before["receipts"][0]).read_bytes()
        self.tick()
        self.drain()
        after = self.counts(parent)
        self.assertEqual((after["receipts"], after["parentStarts"], after["caseStarts"]), (before["receipts"], 2, before["caseStarts"]),
                         "one receipt, one return, no case worked twice")
        self.assertEqual((self.root / rounds.folder(parent, "1") / "results" / before["receipts"][0]).read_bytes(), receipt)
        # A further poll, with the brief at work again, starts nothing more.
        self.poll()
        self.assertEqual(self.counts(parent)["parentStarts"], 2)

    def test_a_next_cut_off_between_the_return_and_its_record_does_not_return_twice(self):
        parent = self.start()
        self.hand_off(parent)
        real = brief_queue.run_tool

        def cut(root, command, run, *args):
            out = real(root, command, run, *args)
            if command == "start" and run == parent:
                raise KeyboardInterrupt   # the leg has begun, and the queue never heard of it
            return out
        with mock.patch.object(brief_queue, "run_tool", cut), self.assertRaises(KeyboardInterrupt):
            self.drain()
        self.assertEqual((len(single_run.Run(self.root, parent).read()["legs"]), bool(self.named(parent).get("awaiting"))), (2, True))
        self.end(parent)   # that leg's turn ends; the queue then finds the leg, and starts no other
        out = self.poll()
        self.assertEqual((len(single_run.Run(self.root, parent).read()["legs"]), self.named(parent)["rounds"]["1"]["resumed"].get("recovered"),
                          self.named(parent).get("awaiting")), (2, True, None))
        self.assertEqual(out.get("started"), parent)

    def test_a_saved_session_that_is_gone_is_replaced_by_a_fresh_one_told_what_the_line_holds(self):
        parent = self.start()
        self.hand_off(parent)
        old = single_run.Run(self.root, parent).read()["session"]
        self.transcript(old).unlink()   # the saved session is killed
        self.drain()
        entry = self.named(parent)
        fresh = entry["runs"]["domain"]
        change = entry["rounds"]["1"]["resumed"]["sessionChange"]
        self.assertEqual((fresh, change["from"]), (f"{parent}-p1", old))
        self.assertIn("is gone", change["why"])
        record = single_run.Run(self.root, fresh).read()
        self.assertNotEqual(record["session"], old)
        self.assertEqual(record["queue"]["round"]["sessionChange"]["from"], old, "the run's own record says what it replaced")
        args = next(a for c, run, a in self.started if c == "start" and run == fresh)
        self.assertNotIn("--session", args, "a fresh session: never the client's `previous` one")
        self.assertIn("You are in a new session", self.prompts[fresh][0])
        self.assertIn("Round 1 of this brief is back", self.prompts[fresh][0])
        self.assertEqual(len(single_run.Run(self.root, parent).read()["legs"]), 1, "the old run gets no further leg")
        # The brief goes on in the fresh run: its next round is declared and handed off from there.
        self.delegate(parent, "2", [position("gamma", 13)])
        out = self.hand_off(fresh)
        self.assertEqual((out["awaitingRounds"][0]["awaiting"], self.named(parent)["phases"][1]["run"]), ("2", fresh))


    def test_a_seal_cut_off_at_its_commit_is_committed_by_the_next_call_before_the_brief_is_returned_to(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        real = brief_queue.commit

        def cut(root, paths, title, body):
            if title.startswith("Seal round"):
                raise KeyboardInterrupt
            return real(root, paths, title, body)
        with mock.patch.object(brief_queue, "commit", cut), self.assertRaises(KeyboardInterrupt):
            self.drain()
        waits = self.named(parent)["awaiting"]
        self.assertEqual((bool(waits.get("settled")), len(self.logged("settled"))), (False, 1), "nothing says the round is settled before its receipt is on the line")
        self.drain()
        state = self.named(parent)["rounds"]["1"]
        self.assertEqual((state["state"], bool(state.get("resumed")), state["results"] in self.line_files, state["summary"] in self.line_files,
                          [title for _, title in self.commits if title.startswith("Seal round")], len(self.logged("settled"))),
                         ("sealed", True, True, True, ["Seal round 1 of campaign"], 1))
        self.assertIn(state["summary"], self.prompts[parent][-1])
        # One return a seal: asked to return again for the round it was given already, the queue refuses.
        with brief_queue.locked(self.root) as data:
            entry = next(e for e in data["entries"] if e["name"] == parent)
            entry["awaiting"] = {"round": "1", "settled": {"sealSha256": state["sealSha256"], "results": state["results"], "summary": state["summary"],
                                                           "byOutcome": {"reported": 1}}}
            with self.assertRaisesRegex(brief_queue.Problem, "has been given to its brief already .*: one return a seal"):
                round_handoff.resume(brief_queue, self.root, data, entry, brief_queue.effective(data, entry))
            entry.pop("awaiting")

    def test_a_release_cut_off_between_two_members_commits_every_record_of_the_round(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.end(parent)
        single_run.record_handoff(single_run.Run(self.root, parent), "await-round", "the round waits")
        real, calls = brief_queue.submit_member, []

        def once(root, declaration, member, get=None):
            calls.append(member["slot"])
            if len(calls) == 2:
                raise KeyboardInterrupt
            return real(root, declaration, member, get)
        with mock.patch.object(brief_queue, "submit_member", once), self.assertRaises(KeyboardInterrupt):
            self.poll(finished=True)
        records = [str(round_handoff.member_path(parent, "1", slot)) for slot in ("alpha--original", "beta--original")]
        self.assertEqual([(self.root / r).is_file() for r in records], [True, False])
        self.drain()
        self.assertEqual(([r in self.line_files for r in records], self.named(parent)["rounds"]["1"]["state"]), ([True, True], "sealed"))
        self.assertEqual(sorted(e["name"] for e in brief_queue.dead_letter.everywhere(self.data()) if e.get("member")),
                         ["pr-up-11", "pr-up-11-brief", "pr-up-12", "pr-up-12-brief"], "and no entry was made twice")


class WhoAPieceOfWorkIsFor(Campaign):
    """Increment 1: identity and status."""

    def test_a_brief_is_its_own_family_a_standalone_pull_request_is_business_as_usual_and_a_delegated_case_inherits(self):
        parent = self.product("campaign-brief.md")
        alone = self.standalone(31)
        named = self.add("other-brief.md", "kind=product", "family=tooling")["name"]
        rows = {e["name"]: families.assignment(e) for e in self.data()["entries"]}
        self.assertEqual((rows[parent]["key"], rows[alone]["key"], rows[named]["key"]), (parent, families.BAU, "tooling"))
        self.assertIn("default", rows[parent]["method"])
        self.assertEqual((rows[named]["method"], bool(rows[named]["by"])), ("named when it was queued", True), "who assigned it, and how")
        self.assertNotIn("family", self.named(parent), "a default is read, not written: nothing of an earlier entry is rewritten")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        child = self.named("pr-up-11")
        self.assertEqual((child["family"]["key"], child["family"]["method"], child["family"]["parent"], child["member"]["slot"]),
                         (parent, "inherited", parent, "alpha--original"))
        # A conflicting explicit assignment is refused, for the delegated case and for an entry that has begun.
        code, _, err = self.queue("set", "pr-up-11", "family=tooling")
        self.assertEqual(code, 1)
        self.assertIn(f"belongs to its family {parent}", err)
        code, _, err = self.queue("set", parent, "family=tooling")
        self.assertEqual(code, 1)
        self.assertIn("has begun", err)
        code, _, err = self.queue("set", alone, "family=tooling")
        self.assertEqual((code, self.named(alone)["family"]["key"]), (0, "tooling"), err)
        # A declaration that names another family than its parent's is refused before anything is staged.
        self.drain()
        code, _, err = self.queue("delegate", self.declaration(parent, "2", [position("beta", 12)], family="tooling"))
        self.assertEqual(code, 1)
        self.assertIn(f"its parent {parent} belongs to {parent}", err)
        self.assertIsNone(self.named(parent).get("staged"))

    def test_a_declaration_repeated_is_the_same_staging_and_a_sealed_plan_that_changed_is_refused_with_what_differs(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        first = self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        again = self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.assertEqual((first["staged"], again["staged"], again["planSha256"]), (True, True, first["planSha256"]))
        self.assertEqual(len(self.logged("delegate")), 2)
        # Before anything is released the run may still correct its draft: the later one stands, and says what it replaces.
        better = self.delegate(parent, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)])
        self.assertEqual((better["replaces"], self.named(parent)["staged"]["members"]), (first["planSha256"], 3))
        self.hand_off(parent)
        entries = [e["name"] for e in self.data()["entries"]]
        # Released: the same declaration again changes nothing, and makes no second entry for any membership.
        code, out, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)]))
        self.assertEqual((code, out["staged"], out["state"]), (0, False, "released"), err)
        self.poll()
        self.assertEqual(sorted(e["name"] for e in self.data()["entries"] if not e.get("generatedBy")), sorted(entries))
        # A changed plan for the released round is refused, and the refusal says exactly what differs.
        code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11), position("beta", 99)]))
        self.assertEqual(code, 1)
        for said in ("a sealed plan is not changed", "the slot gamma--original is gone", "the slot beta--original changed its url", "amends: 1"):
            self.assertIn(said, err)
        self.assertEqual(self.named(parent)["rounds"]["1"]["planSha256"], better["planSha256"])

    def test_two_arms_of_one_pull_request_are_two_assessments_with_their_own_entries_folders_and_workspaces(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        hint = "verification/projects/made/up/hints.md"   # an asset is a file of the landed line, named with its digest
        (self.root / hint).parent.mkdir(parents=True, exist_ok=True)
        (self.root / hint).write_text("try the epoch observer first\n")
        self.land("the project's hint", [hint])
        views = {"before": {"mode": "blind", "snapshot": "c" * 40, "assets": []},
                 "assisted": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": [
                     {"path": hint, "sha256": hashlib.sha256(b"try the epoch observer first\n").hexdigest(), "role": "hint"}]}}
        arms = [{"assessment": "r4-baseline", "arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted", "view": "assisted"}]
        self.delegate(parent, "4", [position("groups", 41, members=arms, revisions={"parent": PARENT_PIN, "fix": FIX_PIN})], views=views)
        out = self.hand_off(parent)
        self.assertEqual([r["slot"] for r in out["released"]], ["groups--r4-baseline", "groups--r4-assisted"])
        a, b = self.named("pr-up-41-r4-baseline"), self.named("pr-up-41-r4-assisted")
        self.assertNotEqual(a["project"], b["project"])
        workspace = lambda e: "proof-line-" + proof_line.digest(e["project"])[:18]
        self.assertNotEqual(workspace(a), workspace(b), "each arm writes in a workspace of its own")
        self.assertEqual((a["view"]["mode"], b["view"]["mode"], a["view"]["session"], b["view"]["name"]), ("blind", "assisted-assets", "fresh", "assisted"))
        record = json.loads((self.root / a["member"]["record"]).read_text())
        self.assertEqual((record["schema"], record["assessment"], record["arm"], record["requested"]["mode"], record["pinned"]["fix"], record["entry"]),
                         (rounds.MEMBERSHIP, "r4-baseline", "baseline", "blind", FIX_PIN, a["name"]))
        self.assertEqual(record["view"]["sha256"], a["view"]["sha256"], "the view it was declared with, by digest")
        self.assertEqual((record["admitted"]["settings"]["domain"]["session"], record["admitted"]["settings"]["generate"]["generateSession"]),
                         ("new", "new"), "what is in force at admission: every phase of a case starts a session of its own")
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["4"]["results"]).read_text())
        self.assertEqual(receipt["pairs"], [{"position": "groups", "url": url(41), "arms": ["baseline", "assisted"], "paired": True}])
        reviews = [m["outcome"]["evidence"]["review"] for m in receipt["members"]]
        self.assertEqual(reviews, [a["project"] + "/review.json", b["project"] + "/review.json"])
        self.assertEqual([m["outcome"]["effective"]["requestedMode"] for m in receipt["members"]], ["blind", "assisted-assets"])

    def test_pins_that_differ_and_a_question_that_is_reported_already_are_refused_and_stay_in_the_denominator(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.reported_already[url(52), None] = "verification/projects/made/up/52/x/review.md"
        self.delegate(parent, "1", [position("alpha", 51, revisions={"parent": "1" * 40, "fix": "2" * 40}), position("beta", 52), position("gamma", 53)])
        out = self.hand_off(parent)
        refused = {r["slot"]: r.get("refused") for r in out["released"]}
        self.assertIn("pins 111111111111..222222222222, and the pull request resolves to aaaaaaaaaaaa..bbbbbbbbbbbb", refused["alpha--original"])
        self.assertIn("a fresh attempt is never settled from an earlier report", refused["beta--original"])
        self.assertIsNone(refused["gamma--original"])
        self.assertEqual(sorted(e["name"] for e in self.data()["entries"] if e.get("project")), ["pr-up-53"], "nothing is queued for a refused member")
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"], {"positions": 3, "members": 3, "byOutcome": {"refused": 2, "reported": 1}})
        self.assertEqual([b["slot"] for b in receipt["blockers"]], ["alpha--original", "beta--original"])
        text = (self.root / self.named(parent)["rounds"]["1"]["summary"]).read_text()
        self.assertIn("Blockers returned to you", text)
        self.assertIn("alpha--original", text)

    def test_a_landed_review_is_observed_without_a_run_and_its_execution_is_counted_once_by_two_families(self):
        maker = self.standalone(61)
        self.drain()
        review = self.case_folder(61, None) + "/review.json"
        self.assertEqual(self.named(maker + "-brief")["state"], "done")
        self.charge(maker + "-brief", 4.0)
        results = []
        for brief in ("campaign-brief.md", "other-brief.md"):   # one after the other: two families, each with its own edge
            parent = self.product(brief)
            self.poll()
            self.delegate(parent, "1", [position("seen", 61, members=[{"operation": "observe", "review": review, "commit": "c" * 40,
                                                                        "origin": "business as usual"}])])
            before = len(self.case_steps)
            self.hand_off(parent)
            self.drain()
            self.assertEqual(len(self.case_steps), before, "an observed member authorizes no run")
            state = self.named(parent)["rounds"]["1"]
            receipt = json.loads((self.root / state["results"]).read_text())
            self.assertEqual((receipt["denominator"]["byOutcome"], receipt["members"][0]["outcome"]["evidence"]["review"],
                              receipt["costs"]["totals"]["referenced"], receipt["costs"]["totals"]["executions"], receipt["costs"]["totals"]["actualUsd"]),
                             ({"observed": 1}, review, 1, 0, 0.0))
            results.append(json.loads((self.root / round_handoff.member_path(parent, "1", "seen--original")).read_text())["origin"])
            self.hand_off(parent, "stop")
        self.assertEqual(results[0], results[1], "each family has its own membership edge to the one review")
        mine = round_handoff.family_costs(brief_queue, self.root, self.data(), families.BAU)
        self.assertEqual((mine["cases"]["actualUsd"], mine["cases"]["executions"]), (4.0, 3), "the execution is business as usual's, and counted there once")
        # An observed review that is not on the line as named settles as refused: it is never taken on trust.
        third = self.add("more-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(third, "1", [position("seen", 62, members=[{"operation": "observe", "review": self.case_folder(62, None) + "/review.json", "commit": "c" * 40}])])
        self.hand_off(third)
        self.drain()
        receipt = json.loads((self.root / self.named(third)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 1})

    def test_a_repeat_of_a_sealed_attempt_is_a_reassessment_that_names_it_and_never_a_first_attempt_under_a_new_key(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        self.drain()
        refused = lambda members, **more: self.queue("delegate", self.declaration(parent, "2", [position("alpha", 11, members=members)], **more))
        code, _, err = refused([{"assessment": "again"}])
        self.assertEqual(code, 1)
        self.assertIn("is declared as a first attempt of https://github.com/made/up/pull/11, which round 1 of campaign attempted already (alpha--original)", err)
        self.assertIn('The member says `"attempt": "reassessment", "of": {"round": "1", "slot": "alpha--original"}, "reason": TEXT`', err)
        again = {"assessment": "again", "attempt": "reassessment", "reason": "the adapter was repaired", "changedInputs": ["lib/python/kafka_adapter.py"]}
        for of, said in (({"round": "1", "slot": "beta--original"}, "which is not a sealed slot"), ({"round": "7", "slot": "alpha--original"}, "which is not a sealed slot")):
            code, _, err = refused([{**again, "of": of}])
            self.assertEqual((code, said in err), (1, True), err)
        # What the refusal says to write is accepted as it stands; a repeat is of its own pull request, under a key of
        # its own, and says what changed as a list.
        first = {"round": "1", "slot": "alpha--original"}
        self.assertEqual(rounds.normalized({"parent": parent, "round": "2", "decision": "d", "positions": [position("alpha", 11, members=[
            {"assessment": "again", "attempt": "reassessment", "of": first, "reason": "TEXT"}])]})["positions"][0]["members"][0]["of"], first)
        code, _, err = self.queue("delegate", self.declaration(parent, "2", [position("gamma", 13, members=[{**again, "of": first}])]))
        self.assertEqual((code, "which was of https://github.com/made/up/pull/11: a repeat names an attempt of its own pull request" in err), (1, True), err)
        with brief_queue.locked(self.root) as data:   # a round whose first attempt had a key of its own
            next(e for e in data["entries"] if e["name"] == parent)["rounds"]["1"]["assessments"] = {"alpha--original": "again"}
        code, _, err = refused([{**again, "of": first}])
        self.assertEqual((code, "under the same assessment key" in err), (1, True), err)
        with brief_queue.locked(self.root) as data:
            next(e for e in data["entries"] if e["name"] == parent)["rounds"]["1"]["assessments"] = {}
        for wrong, said in (({"changedInputs": "abc"}, "`changedInputs` is a list"), ({"repairInformed": "no"}, "`repairInformed` is true or false")):
            code, _, err = refused([{**again, "of": first, **wrong}])
            self.assertEqual((code, said in err), (1, True), err)
        zero = rounds.normalized({"parent": parent, "round": "3", "decision": "d", "positions": [position("alpha", 11, members=[{**again, "of": {"round": 0, "slot": "alpha--original"}}])]})
        self.assertEqual(zero["positions"][0]["members"][0]["of"]["round"], "0", "round 0 is a round")
        code, out, err = refused([{**again, "of": {"round": "1", "slot": "alpha--original"}, "repairInformed": True}], requires=["1"])
        self.assertEqual((code, out["staged"]), (0, True), err)
        self.hand_off(parent)
        record = json.loads((self.root / round_handoff.member_path(parent, "2", "alpha--again")).read_text())
        self.assertEqual((record["attempt"], record["of"], record["reason"], record["repairInformed"], record["label"], record["entry"]),
                         ("reassessment", {"round": "1", "slot": "alpha--original"}, "the adapter was repaired", True, "assisted", "pr-up-11-again"))

    def test_a_member_that_was_refused_when_its_round_was_released_attempted_nothing(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.reported_already[url(11), None] = "verification/projects/made/up/11/review.md"
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        self.drain()
        self.assertEqual(json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())["denominator"]["byOutcome"],
                         {"refused": 1, "reported": 1})
        # The refusal's own advice, a key of its own, is a first attempt still: nothing of the first one ever ran.
        code, out, err = self.queue("delegate", self.declaration(parent, "2", [position("alpha", 11, members=[{"assessment": "fresh"}])]))
        self.assertEqual((code, out.get("staged")), (0, True), err)
        code, _, err = self.queue("delegate", self.declaration(parent, "2", [position("beta", 12, members=[{"assessment": "fresh"}])]))
        self.assertEqual((code, "attempted already (beta--original)" in err), (1, True), err)

    def test_a_round_is_declared_by_its_own_briefs_run_in_its_phase_one_at_a_time(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        with mock.patch.object(brief_queue, "enclosing_run", lambda root, home: {"run": "pr-up-99", "workspace": "x"}):
            code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11)]))
        self.assertEqual((code, "is not a run of campaign: a round is declared by its parent's own run" in err), (1, True), err)
        for more, said in (({"phase": 3}, "the queue has it in phase 0"), ({"amends": "9"}, "amends round 9 of campaign, which is not on record"),
                           ({"requires": ["9"]}, "requires round 9 of campaign, which is not sealed")):
            code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11)], **more))
            self.assertEqual((code, said in err), (1, True), err)
        self.delegate(parent, "1", [position("alpha", 11)], phase=0)
        self.hand_off(parent)
        code, _, err = self.queue("delegate", self.declaration(parent, "2", [position("beta", 12)]))
        self.assertEqual((code, "waits for its round 1: the next round is declared when that one is back" in err), (1, True), err)

    def test_an_entry_works_one_membership_and_one_that_began_outside_the_round_is_not_taken_into_it(self):
        parent = self.product("campaign-brief.md")
        begun = self.standalone(11)
        declaration = rounds.normalized({"parent": parent, "round": "1", "decision": "d", "positions": [position("alpha", 11), position("beta", 12)]})
        alpha, beta = rounds.memberships(declaration)
        with brief_queue.locked(self.root) as data:
            entry = next(e for e in data["entries"] if e["name"] == begun)
            entry["done"] = ["generate-start"]
            with self.assertRaisesRegex(families.Problem, "is being worked already, by pr-up-11 .*, outside this round"):
                round_handoff.bind(brief_queue, data, entry, declaration, alpha, parent)
            entry["done"] = []
            round_handoff.bind(brief_queue, data, entry, declaration, alpha, parent)
            self.assertEqual((entry["member"]["slot"], entry["family"]["key"], entry["family"]["method"]), ("alpha--original", parent, "inherited"))
            with self.assertRaisesRegex(families.Problem, "is the member alpha--original of round 1 of campaign already: one entry works one membership"):
                round_handoff.bind(brief_queue, data, entry, declaration, beta, parent)

    def test_an_observed_review_counts_only_for_the_very_question_at_the_very_revisions(self):
        maker = self.standalone(61)
        self.drain()
        review = self.case_folder(61, None) + "/review.json"
        self.assertEqual(self.named(maker + "-brief")["state"], "done")
        facts = round_handoff.Facts(brief_queue, self.root)
        record = lambda **more: {"url": url(61), "assessment": None, "origin": {"review": review, "commit": "c" * 40}, **more}
        self.assertEqual(facts.observed(record())["review"], review)
        self.assertEqual(facts.observed(record(pinned={"parent": PARENT_PIN, "fix": FIX_PIN}))["revisions"], {"parent": PARENT_PIN, "fix": FIX_PIN})
        for other in (record(url=url(62)), record(assessment="second"), record(pinned={"parent": PARENT_PIN, "fix": "d" * 40}),
                      record(origin={"review": review, "commit": "e" * 40})):
            self.assertIsNone(facts.observed(other), other)

    def test_a_declaration_says_exactly_what_is_wrong_with_it(self):
        base = lambda **more: {"parent": "p", "round": "1", "decision": "d", "positions": [{"position": "a", "url": "made/up#1"}], **more}
        row = lambda **more: base(positions=[{"position": "a", "url": "made/up#1", **more}])
        for said, document in (
                ("`phase` is the number", base(phase="abc")), ("`phase` is the number", base(phase=1.9)), ("`phase` is the number", base(phase=True)),
                ("`writes` is a list", row(writes="lib")), ("`requires` is a list", base(requires="12")),
                ("`amends` names the round", base(amends={"x": 1})), ("`accepts` says who", base(accepts=["anyone"])),
                ("a member's slot is derived", row(members=[{"slot": "zzz--other"}])),
                ("two members are the arm same", row(members=[{"assessment": "x", "arm": "same"}, {"assessment": "y", "arm": "same"}])),
                ("belong to a `fork` view", {**row(members=[{"view": "v", "assessment": "k"}]), "views": {"v": {"mode": "blind", "forkOf": "a-session"}}}),
                ("names two pull requests", row(case="made/up#2")), ("`after` lists the positions", row(after="a")),
                ("`exclusive` names the later round", base(exclusive={"through": "2", "more": 1}))):
            with self.assertRaisesRegex(rounds.Problem, said, msg=document):
                rounds.normalized(document)
        zero = rounds.normalized({**base(requires=[0], exclusive={"through": 0}, amends=0), "round": 2})
        self.assertEqual((zero["round"], zero["requires"], zero["exclusive"], zero["amends"]), ("2", [{"round": "0", "state": "sealed"}], {"through": "0"}, "0"),
                         "round 0 is a round wherever a round is named")
        self.assertEqual(rounds.normalized(json.loads(json.dumps(zero))), zero)

    def test_status_names_the_family_the_round_its_positions_and_what_may_be_done_next(self):
        parent = self.product("campaign-brief.md")
        self.standalone(71)
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        code, seen, err = self.queue("status", "--json")
        self.assertEqual(code, 0, err)
        fams = {row["family"]: row for row in seen["families"]["families"]}
        self.assertEqual((seen["families"]["active"], fams[parent]["active"], fams[families.BAU]["active"]), (parent, True, False))
        self.assertIn("it waits for a turn", fams[families.BAU]["parked"])
        row = seen["rounds"][0]
        self.assertEqual((row["parent"], row["phase"], row["awaiting"]["round"], row["awaiting"]["denominator"]["members"]), (parent, 1, "1", 2))
        self.assertEqual([(p["slot"], p["entry"], p["view"], p["workType"]) for p in row["awaiting"]["positions"]],
                         [("alpha--original", "pr-up-11", "line", "proof-case"), ("beta--original", "pr-up-12", "line", "proof-case")])
        self.assertIn("the brief returns when every member has a landed report or a recorded disposition", row["next"])
        child = next(r for r in seen["queue"] if r["name"] == "pr-up-11")
        self.assertEqual((child["family"], child["member"]["parent"], child["member"]["round"]), (parent, parent, "1"))
        code, text, _ = self.queue("status")
        for said in (f"active family: {parent}", f"family {parent}, alpha--original of round 1 of {parent}", "waits for its round 1", "alpha--original [single, ordinary under line] pr-up-11"):
            self.assertIn(said, text)
        code, text, _ = self.queue("rounds")
        self.assertIn(f"{parent} [family {parent}, awaiting, phase 1]", text)


class OneFamilyAtATime(Campaign):
    """Increment 3: the family gate, in the queue and in the runner's gate file."""

    def turns(self) -> list[str]:
        return [row["family"] for row in self.data()["families"]["history"]]

    def test_business_as_usual_and_a_second_brief_wait_and_the_next_turn_goes_by_the_queues_order(self):
        one = self.product("campaign-brief.md")
        first, second = self.standalone(21), self.standalone(22)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.assertEqual((families.active(self.data()), self.running(cases_only=False)), (one, [one]), "a standalone case waits while a brief is at work")
        self.assertEqual(self.gate()["parked"], sorted([families.BAU, two]))
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.assertEqual(self.running(), ["pr-up-11-generate"], "the round's case runs; business as usual stays parked")
        self.drain()
        # The round drained: the next turn went to the family that stands first in the queue's order and is ready,
        # business as usual, for the entries it had then; after it the brief returned, before the second brief.
        self.assertEqual(self.turns()[:3], [one, families.BAU, one])
        self.assertEqual((self.named(first + "-brief")["state"], self.named(second + "-brief")["state"]), ("done", "done"))
        self.assertTrue(single_run.Run(self.root, one).running())
        self.assertEqual(self.named(two)["runs"], {}, "at most one product brief at work")
        self.assertEqual(self.gate()["active"], one)
        self.hand_off(one, "stop")
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running()), ([one, families.BAU, one, two], True))
        self.assertEqual(self.peak["parents"], 1)
        self.assertTrue(all(len(names) <= 1 for names in self.peak["families"]), self.peak["families"])
        logged = [(row["from"], row["to"]) for row in self.logged("family")]
        self.assertEqual(logged, [(one, families.BAU)], "a turn that was a choice between ready families is in the log, with why; "
                         "one that only follows the queue's order is on its entries' start lines")
        self.assertIn("stands first in the queue's order", self.logged("family")[0]["why"])
        starts = [(row["name"], row["family"], row["turn"]) for row in self.logged("start")]
        self.assertEqual([s[:2] for s in starts], [(one, one), (one, one), (two, two)], "each start names the family and the turn it was admitted in")

    def test_an_exclusive_span_keeps_other_briefs_out_between_two_rounds_and_business_as_usual_goes_on(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        alone = self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)], exclusive={"through": "2"})
        self.hand_off(one)
        self.drain()
        # Round 1 has drained. The brief that stands next in the queue's order is kept out; business as usual is not.
        self.assertEqual((self.turns(), self.named(two)["runs"], self.named(alone + "-brief")["state"]), ([one, families.BAU, one], {}, "done"))
        self.assertIn(f"kept out by {two}: the exclusive span of {one}", self.logged("family")[0]["why"])
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual([(sp["parent"], sp["from"], sp["through"]) for sp in seen["spans"]], [(one, "1", "2")])
        self.assertIn(f"no other family with a brief of its own is given a turn between its rounds 1 and 2",
                      next(row for row in seen["families"] if row["family"] == two)["parked"])
        code, text, _ = self.queue("families")
        self.assertIn(f"exclusive span: the exclusive span of {one}", text)
        code, _, err = self.queue("families", "next", two)
        self.assertEqual(code, 1)
        self.assertIn("is kept from a turn by the exclusive span", err)
        # Round 2 is sealed: the span is over, and the next turn goes by the queue's order again.
        self.delegate(one, "2", [position("beta", 12)])
        self.hand_off(one)
        self.drain()
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running(), self.queue("families", "--json")[1]["spans"]),
                         ([one, families.BAU, one, two], True, []))

    def test_moving_a_brief_before_business_as_usual_gives_it_the_turn_first(self):
        one = self.product("campaign-brief.md")
        first = self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        code, _, err = self.queue("move", two, "--before", first)
        self.assertEqual(code, 0, err)
        self.hand_off(one, "stop")
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running(), self.named(first)["runs"]), ([one, two], True, {}))

    def test_a_turn_of_business_as_usual_is_bounded_by_what_was_queued_when_it_began_or_by_its_quantum(self):
        one = self.product("campaign-brief.md")
        self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        late = None

        def later(*_):
            nonlocal late
            if late is None and families.active(self.data()) == families.BAU:
                late = self.standalone(23)   # queued in the middle of the turn: not of its cohort
        with mock.patch.object(self, "note_running", side_effect=later):
            self.drain()
        self.assertEqual((self.turns()[:3], self.named(late)["runs"]), ([one, families.BAU, one], {}), "the brief returned before the late entry began")
        # With a quantum of one, a turn takes one entry that has not begun, however many are queued.
        self.policy(bauQuantum=1)
        self.standalone(24)
        self.hand_off(one, "stop")
        self.assertEqual(self.data()["families"]["turn"]["cohort"], [late])

    def test_a_family_that_waits_for_a_person_gives_its_turn_up_and_is_asked_again_when_something_of_it_changed(self):
        one = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        # The round's one case stops in a way that takes a person: the family cannot go on, and business as usual goes.
        run = "pr-up-11-generate"
        self.end(run, status=1)
        out = self.poll()
        self.assertIn(run, json.dumps(out["attention"]))
        self.assertEqual(families.active(self.data()), families.BAU)
        gave_up = self.logged("family")[-1]
        self.assertIn(f"{one} cannot go on (person: pr-up-11)", gave_up["why"])
        self.assertEqual(self.gate()["parked"], [one])
        epoch = self.data()["families"]["epoch"]
        self.poll()
        self.assertEqual(self.data()["families"]["epoch"], epoch, "a poll that changes nothing begins no turn")
        # A word for the parked family's run is stale: refused, with what brings the family back.
        generation = self.named("pr-up-11")["generation"]
        code, _, err = self.queue("next", "--finish", run, generation)
        self.assertEqual(code, 1)
        self.assertIn(f"belongs to the family {one}, which is parked", err)
        # The person continues the run. Business as usual finishes the turn it was given; the family that gave its
        # turn up is then asked again, its case goes on, its round comes back, and so does the brief.
        single_run.Run(self.root, run).update(loop={"pid": os.getpid(), "started": self.tick()})
        self.drain()
        self.assertEqual((self.turns(), self.named(alone + "-brief")["state"]), ([one, families.BAU, one, one], "done"),
                         "the turn it gave up, business as usual's, the rest of its round, and its next evaluation")
        self.assertTrue(single_run.Run(self.root, one).running())
        self.assertEqual(self.named(one)["rounds"]["1"]["state"], "sealed")

    def test_a_family_that_cannot_go_on_keeps_the_selection_when_no_other_family_is_ready(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.end("pr-up-11-generate", status=1)
        self.poll()
        before = self.data()["families"]
        self.poll()
        after = self.data()["families"]
        self.assertEqual((after["active"], after["epoch"], after["blocked"][one]["why"]), (one, before["epoch"], "person: pr-up-11"))
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual(seen["families"][0]["waitsFor"], {"person": ["pr-up-11"]})

    def test_a_parked_familys_jobs_wait_at_the_runner_and_a_job_of_no_family_never_does(self):
        one = self.product("campaign-brief.md")
        self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        scope = json.loads(single_run.Run(self.root, "pr-up-11-generate").read()["scope"])
        self.assertEqual(scope["family"], one, "the worker's scope names its family: its jobs carry the label")
        gate = self.gate()
        job = lambda family=None: {"id": "j", "labels": {family_gate.LABEL: [family]} if family else {}}
        self.assertIsNone(family_gate.held(gate, job(one)))
        self.assertIn("its family bau is parked", family_gate.held(gate, job(families.BAU)))
        self.assertIsNone(family_gate.held(gate, job()), "a job a person, the advisor or the watcher submits is never held")
        row = self.data()["assemblyLedger"]["admissionLog"][-1]
        self.assertEqual((row["family"], row["turn"]), (one, self.data()["families"]["epoch"]), "the family and its turn, in the admission's own record")


    def test_the_operators_word_brings_back_a_family_that_gave_its_turn_up_and_it_keeps_the_turn_for_that_word(self):
        one = self.product("campaign-brief.md")
        self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        run = "pr-up-11-generate"
        self.end(run, status=1)
        self.poll()
        self.assertEqual(families.active(self.data()), families.BAU)
        generation = self.named("pr-up-11")["generation"]
        code, _, err = self.queue("next", "--finish", run, generation)
        self.assertEqual(code, 1)
        self.assertIn(f"`brief_queue.py families next {one}` asks for the next turn", err)
        code, _, err = self.queue("families", "next", one)
        self.assertEqual(code, 0, err)
        # Business as usual finishes its turn. The family that was asked for is next, though nothing of it can go on by
        # itself and another brief is ready; and it keeps the turn, for the word that was refused while it was parked.
        self.drain()
        rec = self.data()["families"]
        self.assertEqual((self.turns(), rec["active"], rec.get("requested"), self.named(two)["runs"]), ([one, families.BAU, one], one, None, {}))
        self.assertIn("it was asked for", rec["turn"]["why"])
        self.policy(maxStarts=500)   # a limit that is changed is not the word the turn is kept for
        for _ in range(3):
            self.poll()
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual((self.data()["families"]["epoch"], seen["families"][0]["family"]), (rec["epoch"], one))
        self.assertIn("its turn was asked for", seen["families"][0]["holds"])
        code, _, err = self.queue("next", "--finish", run, generation)
        self.assertEqual(code, 0, err)
        self.drain()
        # From there its turn was an ordinary one: its round drained, and the brief that waited got the next turn first.
        self.assertEqual((self.named(one)["rounds"]["1"]["state"], self.turns()[3:], single_run.Run(self.root, two).running()), ("sealed", [two], True))
        self.assertFalse(any("holds" in row for row in self.queue("families", "--json")[1]["families"]))
        self.hand_off(two, "stop")
        self.drain()
        self.assertTrue(single_run.Run(self.root, one).running())

    def test_the_word_an_active_family_waits_for_is_taken_in_the_call_that_would_have_parked_it(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        run = "pr-up-11-generate"
        self.end(run, status=1)
        for _ in range(2):
            self.poll()
        self.assertEqual(families.active(self.data()), one, "nobody else is ready: it keeps the selection")
        late = self.standalone(21)   # now somebody is, and the person's word comes before the next poll
        code, _, err = self.queue("next", "--finish", run, self.named("pr-up-11")["generation"])
        self.assertEqual((code, families.active(self.data()), self.turns(), self.named(late)["runs"]), (0, one, [one], {}), err)

    def test_a_stale_word_in_a_call_that_changed_the_family_leaves_the_change_on_record_once(self):
        one = self.product("campaign-brief.md")
        alone = self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.end("pr-up-11-generate", status=1)
        self.poll()
        self.assertEqual(families.active(self.data()), families.BAU)
        self.end(f"{alone}-generate")
        # Business as usual has nothing left: the next look gives the turn to the second brief.
        code, _, err = self.queue("remove", alone, "--generation", self.named(alone)["generation"], "--run", f"{alone}-generate")
        self.assertEqual(code, 0, err)
        code, _, err = self.queue("next", "--finish", "pr-up-11-generate", self.named("pr-up-11")["generation"])
        self.assertEqual(code, 1)
        self.assertIn(f"belongs to the family {one}, which is parked (the active family is {two}", err)
        self.poll()
        self.assertEqual((self.turns(), [(row["from"], row["to"]) for row in self.logged("family")]),
                         ([one, families.BAU, two], [(one, families.BAU), (families.BAU, two)]), "saved with the refusal, and not logged again")

    def test_a_handoff_that_failed_once_leaves_no_problem_that_keeps_the_brief_from_its_return(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.end(one)
        self.poll(finished=True)
        single_run.record_handoff(single_run.Run(self.root, one), "await-round", "the round waits")
        path = str(rounds.folder(one, "1") / "declaration.json")
        held = self.line_files.pop(path)
        self.assertIn("has no declaration", self.poll(finished=True)["problem"])
        self.assertIn("checkpoint: ", self.named(one)["problem"])
        self.line_files[path] = held
        self.poll(finished=True)
        self.assertIsNone(self.named(one).get("problem"), "the handoff went through: what failed before is not a problem any more")
        self.drain()
        # Its round drained and the brief behind it has its turn; the return is due and ready, and is made when that turn ends.
        self.assertEqual((self.turns(), families.stand(self.root, self.data(), self.named(one), brief_queue), families.ready(self.root, self.data(), one, brief_queue)),
                         ([one, two], "startable", True))
        self.hand_off(two, "stop")
        self.drain()
        self.assertEqual((single_run.Run(self.root, one).running(), self.turns()), (True, [one, two, one]))
        # Only the return's own failure is for a person: a problem of an earlier step is not (it would never be cleared).
        settled = {"awaiting": {"round": "1", "settled": {"sealSha256": "0" * 64}}}
        self.assertEqual([families.stand(self.root, {}, {**settled, "problem": said}, brief_queue) for said in ("checkpoint: no declaration", "domain-start: no prompt")],
                         ["startable", "person"])

    def test_a_stale_word_is_refused_also_when_the_active_family_has_nothing_to_start(self):
        alone = self.standalone(21)
        self.poll()
        run = "pr-up-21-generate"
        self.end(run, status=1)
        one = self.product("campaign-brief.md")
        self.poll()
        self.assertEqual(families.active(self.data()), one)
        self.delegate(one, "1", [position("alpha", 11)])
        with mock.patch.object(round_handoff, "release", lambda *a, **k: []):   # the round is out, and nothing of it is in the queue yet
            self.hand_off(one)
            code, out, err = self.queue("next", "--finish", run, self.named(alone)["generation"])
        self.assertEqual(code, 1, out)
        self.assertIn(f"belongs to the family {families.BAU}, which is parked", err)

    def test_a_case_that_waits_for_a_parked_familys_writer_gives_its_familys_turn_up(self):
        adapter = "lib/python/kafka_adapter.py"
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11, workType="shared-change", writes=[adapter])])
        self.hand_off(one)
        run = "pr-up-11-generate"
        self.end(run, status=1)   # it takes a person: the family gives its turn up, and the second brief begins
        self.poll()
        self.assertEqual(families.active(self.data()), two)
        self.delegate(two, "1", [position("beta", 12, workType="shared-change", writes=[adapter])])
        self.hand_off(two)
        for _ in range(3):
            self.poll()
        data = self.data()
        self.assertEqual(families.standing(self.root, data, two, brief_queue)["by"], {"awaiting": [two], "prerequisite": ["pr-up-12"]})
        self.assertIn("prerequisite: pr-up-12", data["families"]["blocked"][two]["why"],
                      "held by a writer whose family is parked, it holds the queue for nobody")
        self.assertEqual(self.named("pr-up-12")["runs"], {})
        # The first family is asked for and its run continued: its round comes back, and the second one's writer follows.
        code, _, err = self.queue("families", "next", one)
        self.assertEqual(code, 0, err)
        self.poll()
        self.assertEqual(families.active(self.data()), one)
        single_run.Run(self.root, run).update(loop={"pid": os.getpid(), "started": self.tick()})
        self.drain()
        self.assertEqual(self.named(one)["rounds"]["1"]["state"], "sealed")
        self.hand_off(one, "stop")
        self.drain()
        self.assertEqual((self.named(two)["rounds"]["1"]["state"], single_run.Run(self.root, two).running()), ("sealed", True))

    def test_a_return_the_budget_kept_back_is_due_again_as_soon_as_the_limit_allows(self):
        self.policy(generate=1, setup=1, domain=1, maxSpendCents=3000, generateReserveCents=1000, setupReserveCents=1000, domainReserveCents=1000,
                    limitScope="lifetime", bauQuantum=1)
        parent = self.product("campaign-brief.md")
        for number in (21, 22, 23):
            self.standalone(number)
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        for run in ("pr-up-11-generate", "pr-up-11-brief-setup", "pr-up-11-brief"):
            self.spend[run] = 1000
        self.drain()
        self.assertEqual((self.named(parent)["awaiting"]["blocked"]["kind"], families.stand(self.root, self.data(), self.named(parent), brief_queue)),
                         ("budget", "budget"))
        self.policy(maxSpendCents="unlimited")
        self.assertEqual((families.stand(self.root, self.data(), self.named(parent), brief_queue), families.ready(self.root, self.data(), parent, brief_queue)),
                         ("startable", True), "the mark is asked of the budget as it is now")
        self.drain()
        self.assertTrue(single_run.Run(self.root, parent).running(), "the brief has its results before business as usual's later turns")
        self.assertEqual([bool(self.named(f"pr-up-{n}")["runs"]) for n in (22, 23)], [False, False])

    def test_a_return_that_fails_gives_the_turn_to_who_is_ready_and_is_made_when_its_turn_comes(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        real = brief_queue.prompt_files

        def broken(root, entry, s):
            if entry["name"] == one:
                raise brief_queue.Problem("the continue message of the brief cannot be read")
            return real(root, entry, s)
        with mock.patch.object(brief_queue, "prompt_files", broken):
            self.drain()
            late = self.standalone(21)
            for _ in range(3):
                self.poll()
            entry = self.named(one)
            self.assertIn("cannot be read", entry["problem"])
            self.assertEqual((families.stand(self.root, self.data(), entry, brief_queue), families.active(self.data()), bool(self.named(late)["runs"])),
                             ("person", families.BAU, True), "a return that fails each time holds the queue for nobody")
        self.drain()
        self.assertEqual((single_run.Run(self.root, one).running(), self.named(one).get("problem")), (True, None))

    def test_a_round_that_can_neither_be_released_nor_settled_gives_its_familys_turn_up_and_says_so(self):
        one = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        with mock.patch.object(round_handoff, "release", lambda *a, **k: []):
            self.hand_off(one)
            for _ in range(3):
                self.poll()
            self.assertEqual((families.active(self.data()), self.named(alone)["runs"]), (one, {}), "a moment between a handoff and its release is no reason")
            with mock.patch.object(families, "STALL_SECONDS", 0):
                self.poll()
            data = self.data()
            self.assertEqual(families.active(data), families.BAU)
            self.assertIn("awaiting: round 1 of campaign is out, nothing of it can start", data["families"]["blocked"][one]["why"])
        self.drain()   # its release works again: the round's case is in the queue, and the family is ready for its next turn
        self.assertEqual(self.named(one)["rounds"]["1"]["state"], "sealed")

    def test_a_ready_family_that_was_passed_over_as_often_as_the_limit_goes_first(self):
        self.policy(familyPassLimit=1)
        one = self.product("campaign-brief.md")
        self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.drain()
        # The round drained and business as usual took its turn, passing the second brief over once. By the queue's
        # order the first brief's return would be next; passed over as often as the limit says, the second goes first.
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running(), single_run.Run(self.root, one).running()),
                         ([one, families.BAU, two], True, False))
        self.assertIn("passed over 2 times (familyPassLimit 1)", self.data()["families"]["turn"]["why"])

    def test_a_family_that_waits_only_for_its_own_jobs_gives_its_turn_up_when_the_policy_says_so(self):
        self.policy(familyYield="jobs")
        parent = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        self.job_out["pr-up-11-generate"] = ["job-1"]
        self.end("pr-up-11-generate")
        self.poll()
        self.poll()
        self.assertEqual((families.active(self.data()), bool(self.named(alone)["runs"])), (families.BAU, True))
        self.assertIn("familyYield=jobs", self.data()["families"]["blocked"][parent]["why"])

    def test_business_as_usual_is_not_a_briefs_family_and_a_case_that_began_keeps_its_family_in_both_its_entries(self):
        code, _, err = self.queue("add", self.briefs / "campaign-brief.md", "kind=product", f"family={families.BAU}")
        self.assertEqual(code, 1)
        self.assertIn("is the family of pull requests submitted by themselves", err)
        # The brief a generation wrote is the same case, which began with the generation: its family is not changed
        # either, though no run or step of its own is on record yet.
        written = {"name": "pr-up-21-brief", "project": self.case_folder(21, None), "generatedBy": "pr-up-21", "runs": {}, "done": [], "state": "queued"}
        with self.assertRaisesRegex(families.Problem, f"has begun in the family {families.BAU}"):
            families.assign(written, "tooling", method="named", by="a person", at="t")


class WithMoreThanOneProductAgent(Campaign):
    kinds = TWO    # an operator's own choice (`defaults --kind product agents=2`): the default is one

    def test_a_further_agent_works_within_the_head_briefs_family_and_a_brief_of_another_family_waits(self):
        one = self.product("campaign-brief.md")
        named = self.add("other-brief.md", "kind=product", "family=tooling")["name"]
        self.poll()
        self.assertEqual(self.running(cases_only=False), [one], "a brief that was given another family is no further agent of this one")
        code, _, err = self.queue("remove", named)
        self.assertEqual(code, 0, err)
        joins = self.add("more-brief.md", "kind=product")["name"]
        self.poll()
        joined = self.named(joins)
        self.assertEqual(sorted(self.running(cases_only=False)), sorted([one, joins]))
        self.assertEqual((joined["family"]["key"], joined["family"]["method"], joined["family"]["by"]),
                         (one, f"it began as a further agent beside {one}", "the queue"))
        self.assertEqual((families.active(self.data()), self.gate()["parked"]), (one, []), "still one family at work")


    def test_a_further_agent_that_delegated_a_round_holds_no_session_and_is_returned_to_once(self):
        one = self.product("campaign-brief.md")
        joins = self.add("more-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(joins, "1", [position("alpha", 11)])
        self.end(joins)
        single_run.record_handoff(single_run.Run(self.root, joins), "await-round", "the round waits")
        brief_queue.cmd_next(self.root, joins)
        self.poll()
        waits = self.named(joins)
        self.assertEqual((waits["state"], [d for d in waits["done"] if d == "domain-start"], [e["name"] for e in brief_queue.lane(self.data())]),
                         ("awaiting", [], [one]), "a brief that waits for its round is not in the lane, whichever agent it began as")
        # The head brief concludes; the round's case runs, the round comes back, and the brief that declared it is started again.
        self.hand_off(one, "stop")
        self.drain()
        after = self.named(joins)
        self.assertEqual((after["rounds"]["1"]["state"], after["rounds"]["1"]["resumed"]["run"], len(single_run.Run(self.root, joins).read()["legs"]),
                          single_run.Run(self.root, joins).running()), ("sealed", joins, 2, True))
        self.assertIn("Round 1 of this brief is back", self.prompts[joins][-1])


    def test_a_product_brief_a_generation_wrote_has_not_begun_and_starts_as_a_further_agent(self):
        one = self.product("campaign-brief.md")
        joins = self.add("more-brief.md", "kind=product")["name"]
        with brief_queue.locked(self.root) as data:
            next(e for e in data["entries"] if e["name"] == joins)["generatedBy"] = "more"   # as the brief of a list or a handoff is marked
        out = self.poll()
        self.assertNotIn("problem", out)
        self.assertEqual((sorted(self.running(cases_only=False)), self.named(joins)["family"]["key"]), (sorted([one, joins]), one))
        # Before it starts it may be given a family, as any brief; the brief of a case began with the case's generation.
        written = {"name": "list-brief", "generatedBy": "list", "runs": {}, "done": [], "state": "queued"}
        self.assertEqual(families.assign(written, "tooling", method="named by `set`", by="a person", at="t")["key"], "tooling")
        self.assertEqual((families.has_begun(written), families.has_begun({**written, "project": "verification/projects/made/up/1/a"})), (False, True))

    def test_a_seal_that_cannot_be_committed_keeps_no_other_briefs_round_from_its_seal(self):
        one = self.product("campaign-brief.md")
        joins = self.add("more-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.delegate(joins, "1", [position("beta", 12)])
        for run in (one, joins):
            self.end(run)
            single_run.record_handoff(single_run.Run(self.root, run), "await-round", "the round waits")
            brief_queue.cmd_next(self.root, run)
        real = brief_queue.commit

        def fails(root, paths, title, body):
            if title == f"Seal round 1 of {one}":
                raise brief_queue.Problem("the line could not be written")
            return real(root, paths, title, body)
        with mock.patch.object(brief_queue, "commit", fails):
            reports = self.drain()
        states = lambda: [self.named(name)["rounds"]["1"]["state"] for name in (one, joins)]
        self.assertEqual((states(), single_run.Run(self.root, joins).running()), (["released", "sealed"], True))
        self.assertTrue(any(f"settle: {one}: the line could not be written" in said for r in reports for said in r.get("roundProblems") or []))
        self.drain()
        self.assertEqual((states(), len(self.logged("settled"))), (["sealed", "sealed"], 2))


class WhatASiblingMayWrite(Campaign):
    """Increment 3: declared write scopes at admission."""

    def test_two_disjoint_cases_run_together_a_second_writer_of_one_resource_waits_and_a_third_case_goes_on(self):
        self.policy(generate=4, setup=4, domain=4, sessions=8)
        parent = self.product("campaign-brief.md")
        self.poll()
        adapter = "lib/python/kafka_adapter.py"
        self.delegate(parent, "1", [
            position("alpha", 11, workType="shared-change", writes=[adapter]),
            position("beta", 12, workType="shared-change", writes=["lib/python"]),          # the same resource, named by its folder
            position("gamma", 13),
            position("delta", 14, workType="shared-change", writes=["examples/tools/kafka_index.json"])])
        out = self.hand_off(parent)
        self.assertEqual(sorted(r["run"] for r in out["startedRuns"]), ["pr-up-11-generate", "pr-up-13-generate", "pr-up-14-generate"],
                         "the two disjoint cases and the first writer are at work at once")
        held = self.named("pr-up-12")
        self.assertEqual((held["runs"], held["scopeHeld"]), ({}, {"by": "pr-up-11", "scope": adapter, "mine": "lib/python"}))
        self.assertIn("waits for pr-up-11 to land its write to lib/python/kafka_adapter.py", out["blocked"]["pr-up-12"])
        code, seen, _ = self.queue("rounds", "--json")
        waits = {p["slot"]: p.get("waitsFor") for p in seen[0]["awaiting"]["positions"]}
        self.assertEqual(waits["beta--original"]["by"], "pr-up-11", "status names the owner of the conflicting write")
        # The writer's case goes through all its phases; only then is the second writer admitted. The others never waited.
        order = []
        for _ in range(40):
            for run in self.running():
                self.end(run)
            took = self.poll()
            order += [r["run"] for r in took.get("startedRuns") or []]
            if "pr-up-12-generate" in order:
                break
        self.assertEqual(self.named("pr-up-11-brief")["state"], "done", "the first writer has landed everything")
        self.assertLess(order.index("pr-up-13-brief"), order.index("pr-up-12-generate"), "the disjoint case went on meanwhile")
        self.assertNotIn("scopeHeld", self.named("pr-up-12"))
        scope = json.loads(single_run.Run(self.root, "pr-up-12-generate").read()["scope"])
        self.assertEqual(scope["writes"], ["lib/python"], "what it declared goes with its worker, for its landing to check")

    def test_a_position_that_comes_after_another_waits_for_it_to_settle(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("first", 11), position("second", 12, after=["first"])])
        out = self.hand_off(parent)
        self.assertEqual([r["run"] for r in out["startedRuns"]], ["pr-up-11-generate"])
        self.assertIn("comes after first--original of its round", out["blocked"]["pr-up-12"])
        self.drain()
        self.assertLess(self.case_steps.index(("pr-up-11-brief", "checkpoint")), self.case_steps.index(("pr-up-12", "generate-start")),
                        "the second position began when the first one's review was landed, not when its generation was")
        self.assertEqual(self.named(parent)["rounds"]["1"]["state"], "sealed")


class ARoundThatDoesNotComeBackWhole(Campaign):
    def test_a_blocked_case_returns_with_its_blocker_once_its_siblings_have_finished(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.refuse_step["pr-up-12", "brief"] = "the brief names no pull request of its list"
        self.hand_off(parent)
        self.drain()
        state = self.named(parent)["rounds"]["1"]
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"blocked": 1, "reported": 1})
        blocker = receipt["blockers"][0]
        self.assertEqual((blocker["slot"], blocker["state"], blocker["blocker"]), ("beta--original", "blocked", "step"))
        self.assertIn("names no pull request", blocker["why"])
        self.assertTrue(single_run.Run(self.root, parent).running(), "the evaluator is given the exact blocker, with the sibling's review")
        # The seal stands: the case's later recovery does not rewrite the round, and the brief is not returned to again.
        del self.refuse_step["pr-up-12", "brief"]
        code, _, err = self.queue("release", "pr-up-12")
        self.assertEqual(code, 0, err)
        before = (self.root / state["results"]).read_bytes()
        self.end(parent)
        self.drain()
        self.assertEqual(((self.root / state["results"]).read_bytes(), sorted(p.name for p in (self.root / state["results"]).parent.glob("*.json"))),
                         (before, [Path(state["results"]).name]))
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == parent), 2)

    def test_a_case_whose_landing_is_refused_returns_as_blocked_with_the_refusal_and_nothing_of_it_on_the_line(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.refuse_step["pr-up-12-brief", "domain-land"] = "pr-up-12-brief cannot land lib/shared.py directly; keep the source patch and base in its proposals/"
        self.hand_off(parent)
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"blocked": 1, "reported": 1})
        blocker = receipt["blockers"][0]
        self.assertEqual((blocker["slot"], blocker["stage"]), ("beta--original", "domain"))
        self.assertIn("cannot land lib/shared.py directly", blocker["why"])
        self.assertNotIn(self.case_folder(12, None) + "/review.json", self.line_files, "a refused landing put nothing of the phase on the line")
        self.assertTrue(single_run.Run(self.root, parent).running())

    def test_a_case_whose_setup_did_not_serve_the_plans_task_returns_as_blocked_with_its_setup_kept(self):
        """VF-108 as it met three of transfer-20's twelve: the setup lands complete and the domain stage then refuses."""
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.refuse_step["pr-up-12-brief", "domain-start"] = "observation: the requested task has no passed readiness receipt"
        self.hand_off(parent)
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"blocked": 1, "reported": 1})
        blocker = receipt["blockers"][0]
        self.assertEqual((blocker["slot"], blocker["blocker"], blocker["stage"]), ("beta--original", "start", "domain"))
        self.assertIn("no passed readiness receipt", blocker["why"])
        member = next(m for m in receipt["members"] if m["slot"] == "beta--original")
        self.assertEqual(sorted(member["outcome"]["effective"]["runs"]), ["generate", "setup"],
                         "what ran for it before the block is its own evidence and cost")
        self.assertIn(("pr-up-12-brief", "setup-land"), self.case_steps, "its setup landed before the block and stays as it is")
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == parent), 2, "the evaluator is returned to once, with the blocker")

    def test_a_case_that_waits_for_its_own_jobs_keeps_the_round_open_until_they_are_back(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        run = "pr-up-11-generate"
        self.job_out[run] = ["job-1"]
        self.end(run)
        out = self.poll()
        self.assertIn("waiting for 1 job(s) of its own", out["waiting"]["pr-up-11"])
        for _ in range(3):
            self.poll()
        starts = lambda: sum(1 for c, name, _ in self.started if c == "start" and name == parent)
        self.assertEqual((self.named(parent)["state"], starts(), families.active(self.data()), self.named(parent)["awaiting"]["progress"]["pending"]),
                         ("awaiting", 1, parent, 1), "a job that is late is not a reason to return to the brief, or to turn to another family")
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual(seen["families"][0]["stands"], {"awaiting": 1, "jobs": 1})
        # The job is back after the run's leg ended: the case is continued in its own session, and the round then comes back.
        self.job_out[run], self.job_back[run] = [], ["job-1"]
        self.poll()
        self.assertEqual((single_run.Run(self.root, run).running(), len(single_run.Run(self.root, run).read()["legs"])), (True, 2))
        self.job_back.pop(run)
        self.drain()
        self.assertEqual((self.named(parent)["rounds"]["1"]["state"], starts()), ("sealed", 2))

    def test_a_round_that_is_abandoned_closes_its_brief_and_takes_its_unbegun_cases_off_the_queue(self):
        self.policy(generate=1)
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        code, out, err = self.queue("rounds", "abandon", parent, "--reason", "the campaign was called off")
        self.assertEqual((code, out["withdrawn"], out["leftAtWork"]), (0, ["pr-up-12"], ["pr-up-11"]), err)
        entry = self.named(parent)
        self.assertEqual((entry["state"], entry["rounds"]["1"]["state"], self.named("pr-up-12")["state"]), ("done", "abandoned", "removed"))
        self.assertIn("abandoned with round 1", self.named("pr-up-12")["disposition"])
        self.drain()
        self.assertEqual((self.named("pr-up-11-brief")["state"], sum(1 for c, run, _ in self.started if c == "start" and run == parent)), ("done", 1))

    def test_a_round_abandoned_while_its_seal_is_written_is_not_settled_and_nothing_is_given_to_its_brief(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        real = brief_queue.commit

        def called_off(root, paths, title, body):
            if title == f"Seal round 1 of {parent}":
                round_handoff.abandon(brief_queue, root, parent, "the campaign was called off")
            return real(root, paths, title, body)
        with mock.patch.object(brief_queue, "commit", called_off):
            reports = self.drain()
        entry = self.named(parent)
        self.assertEqual((entry["state"], entry["rounds"]["1"]["state"], entry.get("awaiting")), ("done", "abandoned", None))
        self.assertEqual(([r.get("settledRounds") for r in reports if r.get("settledRounds")], [r.get("roundProblems") for r in reports if r.get("roundProblems")]),
                         ([], []), "no round is reported as settled, and nothing is raised for it")
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == parent), 1, "and its brief is not returned to")

    def test_a_release_that_fails_half_way_starts_no_case_of_its_round(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        real, calls = brief_queue.submit_member, []

        def once(root, declaration, member, get=None):
            calls.append(member["slot"])
            if len(calls) == 2:
                raise OSError("the comparison could not be written")
            return real(root, declaration, member, get)
        with mock.patch.object(brief_queue, "submit_member", once):
            report = self.hand_off(parent)
        self.assertEqual(report["roundProblems"], [f"release: {parent}: the comparison could not be written"])
        self.assertEqual((self.named("pr-up-11")["runs"], self.running(), self.named(parent)["rounds"]["1"].get("membersOnLine")), ({}, [], None),
                         "alpha has its entry, and nothing of the round is started before beta has one too")
        code, out, err = self.queue("rounds", parent, "--json")
        waits = out[0]["awaiting"]
        self.assertEqual((code, waits["problems"], [p["slot"] for p in waits["positions"]]),
                         (0, [f"release: {parent}: the comparison could not be written"], ["alpha--original"]), err)
        self.assertEqual([(r["step"], r["why"]) for r in self.logged("round-problem")], [("release", "the comparison could not be written")])
        self.drain()   # the next call finishes the release, and the round goes on as any other
        entry = self.named(parent)
        self.assertEqual((entry["rounds"]["1"]["state"], json.loads((self.root / entry["rounds"]["1"]["results"]).read_text())["denominator"]["byOutcome"]),
                         ("sealed", {"reported": 2}))

    def test_an_outage_while_a_round_is_released_refuses_nobody_and_is_asked_again_and_logged_once(self):
        parent = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)])
        real, asked = brief_queue.submit_member, []

        def outage(root, declaration, member, get=None):
            asked.append(member["slot"])
            if member["slot"].startswith("beta"):
                raise brief_queue.project_pr.Unreachable("GitHub metadata up/stream/pulls/12 returned HTTP 403")
            return real(root, declaration, member, get)
        records = [str(round_handoff.member_path(parent, "1", slot)) for slot in ("alpha--original", "beta--original", "gamma--original")]
        with mock.patch.object(brief_queue, "submit_member", outage):
            reports = [self.hand_off(parent), *[self.poll() for _ in range(3)]]
            said = f"release: {parent}: round 1 is not released yet: beta--original could not be submitted (GitHub metadata up/stream/pulls/12 returned HTTP 403)"
            self.assertTrue(all(any(p.startswith(said) for p in r.get("roundProblems") or []) for r in reports), reports[-1])
            self.assertEqual(asked, ["alpha--original", "beta--original", "beta--original", "beta--original", "beta--original"],
                             "the member that could not be asked for is asked for again at each call, and the one behind it waits")
            self.assertEqual(([r in self.line_files for r in records], [(self.root / r).is_file() for r in records]),
                             ([True, False, False], [True, False, False]), "no record says beta was refused: a record is for good")
            self.assertEqual((self.running(), self.named("pr-up-11")["runs"], families.active(self.data()), self.named(alone)["runs"]),
                             ([], {}, parent, {}), "nothing of the round is started, and a moment of it costs its family no turn")
            self.assertEqual(len(self.logged("round-problem")), 1, "one line in the queue's log, not one a poll")
            self.assertEqual([title for _, title in self.commits if "memberships of round 1" in title], [f"Record the memberships of round 1 of {parent} so far"],
                             "what the first call wrote is on the line, and the calls that wrote nothing commit nothing")
            self.assertIn("beta--original could not be submitted", self.named(parent)["awaiting"]["held"])
            with mock.patch.object(families, "STALL_SECONDS", 0):
                self.poll()
            data = self.data()
            self.assertEqual(families.active(data), families.BAU, "an outage that lasts gives the turn up, with its reason")
            self.assertIn("nothing of it can start", data["families"]["blocked"][parent]["why"])
            self.assertIn("beta--original could not be submitted", data["families"]["blocked"][parent]["why"])
        self.drain()
        entry = self.named(parent)
        self.assertEqual((entry["rounds"]["1"]["state"], json.loads((self.root / entry["rounds"]["1"]["results"]).read_text())["denominator"]["byOutcome"]),
                         ("sealed", {"reported": 3}), "GitHub answers again: every member is worked, none was refused")
        self.assertEqual(len(self.logged("round-problem")), 1)
        real_locked, writes = brief_queue.locked, []
        with mock.patch.object(brief_queue, "locked", lambda root, what=None: writes.append(1) or real_locked(root, what)):
            round_handoff._problem(brief_queue, self.root, parent, "release", None)
        self.assertEqual(writes, [], "with nothing wrong and nothing on record, a poll does not write the queue for it")

    def test_a_round_declared_to_seal_on_a_budget_stop_returns_with_what_it_has_and_the_evaluator_waits_for_the_budget(self):
        # The limit is for the queue's lifetime here: one counted by wave begins again when the round's last case closes.
        self.policy(generate=1, setup=1, domain=1, maxSpendCents=3000, generateReserveCents=1000, setupReserveCents=1000, domainReserveCents=1000,
                    limitScope="lifetime")
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12, after=["alpha"])], policy={"budget": "seal"})
        self.hand_off(parent)
        for run in ("pr-up-11-generate", "pr-up-11-brief-setup", "pr-up-11-brief"):
            self.spend[run] = 1000
        self.drain()
        entry = self.named(parent)
        receipt = json.loads((self.root / entry["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"budget-stopped": 1, "reported": 1})
        self.assertIn("budget exhausted", receipt["blockers"][0]["why"])
        self.assertEqual(self.named("pr-up-12")["state"], "removed", "a budget stop authorizes no spend: the case that had not begun is not run")
        self.assertEqual((single_run.Run(self.root, parent).running(), entry["awaiting"]["blocked"]["kind"]), (False, "budget"))
        self.assertIn("its summary is kept", entry["awaiting"]["blocked"]["why"])
        code, seen, _ = self.queue("rounds", "--json")
        self.assertIn("reserves 1000 cents", seen[0]["next"])
        # The limit is raised: the summary that was kept is what the evaluator is started with.
        self.policy(maxSpendCents=9000)
        self.drain()
        self.assertTrue(single_run.Run(self.root, parent).running())
        self.assertIn(entry["awaiting"]["settled"]["summary"], self.prompts[parent][-1])

    def test_a_case_the_budget_stops_between_two_phases_keeps_what_it_landed_and_goes_on_outside_the_seal(self):
        self.policy(generate=1, setup=1, domain=1, maxSpendCents=4000, generateReserveCents=1000, setupReserveCents=1000, domainReserveCents=1000)
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)], policy={"budget": "seal"})
        self.hand_off(parent)
        for run in ("pr-up-11-generate", "pr-up-11-brief-setup", "pr-up-11-brief", "pr-up-12-generate"):
            self.spend[run] = 1000
        self.drain()
        entry = self.named(parent)
        receipt = json.loads((self.root / entry["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"budget-stopped": 1, "reported": 1})
        stopped = self.named("pr-up-12-brief")
        self.assertEqual((stopped["state"], stopped["budgetStop"]["before"]), ("queued", "setup-start"), "it had begun: it keeps its place")
        self.assertIn("outside this round's seal", receipt["blockers"][0]["note"])
        sealed = (self.root / entry["rounds"]["1"]["results"]).read_bytes()
        self.policy(maxSpendCents="unlimited")
        self.drain()
        self.assertEqual((single_run.Run(self.root, parent).running(), self.running()), (True, []), "the brief evaluates first; the case waits for it")
        self.hand_off(parent, "stop")
        self.drain()
        self.assertEqual((self.named("pr-up-12-brief")["state"], (self.root / entry["rounds"]["1"]["results"]).read_bytes()), ("done", sealed),
                         "its later review is ordinary evidence, and the seal is as it was")
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == parent), 2, "the brief was returned to once")


class LimitsThatAreEachBatchsOwn(Campaign):
    def case_entry(self, case, name, generation, pull, assessment, view=None):
        entry = super().case_entry(case, name, generation, pull, assessment, view)
        if generation:
            entry["submission"] = {"batch": hashlib.sha256(name.encode()).hexdigest(), "position": 1}   # a batch a case, as `prove URL` makes them
        return entry

    def spent_out(self, **policy) -> str:
        # A case's three phases fit its batch's limit; the first case's generation alone spends most of its own.
        self.policy(generate=1, setup=1, domain=1, maxSpendCents=3500, generateReserveCents=1000, setupReserveCents=1000, domainReserveCents=1000,
                    limitScope="batch")
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)], **policy)
        self.hand_off(parent)
        self.spend["pr-up-11-generate"] = 3000
        self.end("pr-up-11-generate")
        return parent

    def test_a_budget_stop_is_for_the_member_whose_own_batch_is_spent(self):
        self.spent_out(policy={"budget": "seal"})
        out = self.poll()
        self.assertEqual(out["budgetStopped"], ["pr-up-11-brief"], "the member whose next start its batch's budget refuses, and no other")
        waits = self.named("pr-up-13")
        self.assertEqual((waits["state"], waits.get("budgetStop"), self.named("pr-up-12").get("budgetStop")), ("queued", None, None),
                         "a member of another batch, which only waits for a slot, is not stopped for it")
        self.drain()
        receipt = json.loads((self.root / self.named("campaign")["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"budget-stopped": 1, "reported": 2})

    def test_a_budget_stop_is_for_the_round_of_the_family_that_was_dispatched(self):
        self.spent_out(policy={"budget": "seal"})
        asked, real = [], round_handoff.budget_stop

        def as_another_family(q, root, data, why):
            # The dispatcher spoke for another family: this round is asked in its own turn.
            asked.append(real(q, root, {**json.loads(json.dumps(data)), "families": {**data["families"], "active": families.BAU}}, why))
            return real(q, root, data, why)
        with mock.patch.object(round_handoff, "budget_stop", as_another_family):
            out = self.poll()
        self.assertEqual((bool(asked), [a for a in asked if a], out["budgetStopped"]), (True, [], ["pr-up-11-brief"]))

    def test_a_round_that_parks_on_the_budget_stops_no_member_and_its_family_gives_the_turn_up_to_one_that_can_go_on(self):
        parent = self.spent_out()
        alone = self.standalone(21)
        out = self.poll()
        self.assertNotIn("budgetStopped", out)
        self.drain()
        data = self.data()
        self.assertEqual((self.named(parent)["rounds"]["1"]["state"], self.named("pr-up-11-brief").get("budgetStop"), self.named(alone + "-brief")["state"]),
                         ("released", None, "done"), "the round stays out with its member parked, and business as usual was worked meanwhile")
        self.assertIn("budget: configured model budget of the batch", json.dumps([h["why"] for h in data["families"]["history"]]))


class HistoryReadAsAFamily(Campaign):
    """Increment 5: a batch and a brief's own submissions from before rounds, projected and never rewritten."""

    def test_a_submitted_batch_is_projected_with_its_holds_first_attempts_and_cost_and_nothing_is_written(self):
        batch = "b" * 64
        names = [self.standalone(n) for n in (81, 82, 83)]
        with brief_queue.locked(self.root) as data:
            for place, entry in enumerate(data["entries"], 1):
                entry["submission"] = {"batch": batch, "position": place}
        self.refuse_step[names[1], "brief"] = "the brief names no pull request of its list"
        self.policy(generate=2)
        self.poll()
        for run in self.running():
            self.charge(run, 2.5)
        self.drain()
        (self.root / "llm-dlc/loops/dead-letter-holds.json").write_text(json.dumps({"batches": {batch: {
            "by": "a made-up study", "reason": "its first attempts are not restarted", "until": "the study has frozen its ledger"}}}))
        before = ((self.root / brief_queue.QUEUE).read_bytes(), (self.root / brief_queue.LOG).read_bytes(), dict(self.line_files), len(self.commits))
        code, seen, err = self.queue("rounds", "project", "--batch", batch, "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual((seen["schema"], seen["readOnly"], seen["denominator"]), (round_handoff.PROJECTION, True, {
            "positions": 3, "byOutcome": {"reported": 2, "blocked": 1}}))
        rows = {row["position"]: row for row in seen["positions"]}
        self.assertEqual([(rows[n]["entry"], rows[n]["attempt"], rows[n]["outcome"]["state"]) for n in (1, 2, 3)],
                         [(names[0], "first", "reported"), (names[1], "first", "blocked"), (names[2], "first", "reported")])
        self.assertIn("names no pull request", rows[2]["outcome"]["why"], "the blocker, exactly as the line recorded it")
        self.assertEqual(rows[2]["batchHold"]["reason"], "its first attempts are not restarted", "the hold is shown, and stays")
        self.assertEqual(rows[1]["outcome"]["evidence"]["review"], self.case_folder(81, None) + "/review.json")
        totals = seen["costs"]["totals"]
        self.assertEqual((totals["actualUsd"], totals["executions"], totals["referenced"]), (5.0, 7, 0), "historical cost, each execution once")
        self.assertEqual(len(seen["missing"]), 3)
        self.assertIn("ordinary, exposed attempts", seen["missing"][0])
        after = ((self.root / brief_queue.QUEUE).read_bytes(), (self.root / brief_queue.LOG).read_bytes(), dict(self.line_files), len(self.commits))
        self.assertEqual(before, after, "the queue, its log and the line are as they were: a projection writes nothing")
        code, text, _ = self.queue("rounds", "project", "--batch", batch)
        self.assertIn("3 position(s): 1 blocked, 2 reported", text)
        self.assertIn(f"2. {names[1]} [first attempt, blocked, held]", text)
        self.assertEqual(self.queue("rounds", "project", "--batch", "c" * 64)[0], 1)

    def test_what_a_briefs_own_run_submitted_is_shown_as_references_when_its_reviews_were_landed_already(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.charge(parent, 7.0)
        ran, referred = self.standalone(84), self.standalone(85)
        with brief_queue.locked(self.root) as data:
            for entry in data["entries"]:
                if entry.get("project"):
                    entry["generatorRun"] = {"run": parent, "workspace": "a stand-in"}
            settled = next(e for e in data["entries"] if e["name"] == referred)   # as settle_reported leaves an entry
            settled.update(state="done", disposition="reported", reported={"review": self.case_folder(85, None) + "/review.json", "commit": "c" * 40})
        code, seen, err = self.queue("rounds", "project", parent, "--json")
        self.assertEqual(code, 0, err)
        by = {row["entry"]: row for row in seen["positions"]}
        self.assertEqual((seen["family"], by[referred]["outcome"]["state"], by[referred]["runs"], by[ran]["outcome"]["state"], by[ran]["submittedBy"]),
                         (parent, "observed", [], "pending", parent))
        self.assertEqual((seen["costs"]["totals"]["referenced"], seen["costs"]["totals"]["executions"], seen["ownRuns"]["actualUsd"]), (1, 0, 7.0),
                         "a reference costs nothing new, and the brief's own run is where its work was counted")


if __name__ == "__main__":
    unittest.main()
