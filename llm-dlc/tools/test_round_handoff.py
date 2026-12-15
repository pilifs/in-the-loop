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
import queue_blockers
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import hashlib

import brief_queue
import families
import proof_line
import proving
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
        self.bad_handoff = set()                  # entries whose setup leaves a handoff the domain gate refuses
        self.case_starts = []                     # what each phase of a case was started with, as the dispatcher gave it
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
                if "--queue-record" in args:
                    record.update(queue=json.loads(args[args.index("--queue-record") + 1]))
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
                  mock.patch.object(brief_queue, "landed_holds", lambda root, commit, head=None: commit.startswith("line-") or commit == "c" * 40),
                  mock.patch.object(brief_queue, "line", lambda root: f"line-{self.line_n}"),
                  mock.patch.object(brief_queue.landing, "commit_id", lambda root, rev: f"tools-{self.line_n}"),
                  mock.patch.object(brief_queue, "commit", self.commit),
                  mock.patch.object(brief_queue, "submit_member", self.submit_member),
                  mock.patch.object(brief_queue, "step", lambda root, data, e, s, name, finished:
                                    self.case_step(root, data, e, s, name, finished) if e.get("project") else real_step(root, data, e, s, name, finished)),
                  mock.patch.object(worker_view, "blobs", lambda root, commit, prefix: listing(
                      self.line_files if commit == "HEAD" else self.snapshots.get(commit, {}), prefix)),
                  mock.patch.object(brief_queue, "landed_is_file", lambda root, path, commit=None: path in self.line_files),
                  mock.patch.object(brief_queue, "landed_reviews", lambda root, pull, commit=None: sorted(
                      f for f in self.line_files if f.startswith(f"verification/projects/made/up/{pull.rsplit('/', 1)[1]}/") and f.endswith("/review.json"))),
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
            continued = stage == "domain" and s.get("session") not in (None, "new", "previous")
            session = s["session"] if continued else session   # a turn of a session that is there (proving.py), or a new one
            who = {"generate": ("generateClient", "generate", "generateEffort"), "setup": (None, "setup", "setupEffort"), "domain": ("client", "model", "effort")}[stage]
            self.case_starts.append({"run": run, "stage": stage, "with": tuple(s.get(k) if k else None for k in who), "session": session,
                                     "fresh": not continued, "workspace": s.get("workspace")})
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
            return {"started": run, "session": session}
        if due.endswith("-land"):
            data["landings"] = {"n": brief_queue.dead_letter.landings(data) + 1, "commit": f"line-{self.line_n + 1}", "at": brief_queue.now()}
            self.land(f"{e['name']} {due}", [e["project"]])
        if due == "brief":
            child = self.case_entry(e["project"], e["name"] + "-brief", False, "", None)
            child["generatedBy"] = e["name"]
            child["settings"] = brief_queue.generated_settings(e)   # as the real step does: its list's own, but the generation's
            brief_queue.placed(data["entries"], child, "after", e["name"])
            e["queued"] = child["name"]
        if due == "notes":
            (folder / "lock").write_bytes(b"pins")
            pair = json.loads((folder / "comparison.json").read_bytes())
            (folder / "handoff.json").write_text(json.dumps({
                "url": pair["url"], "revisions": {"parent": PARENT_PIN, "fix": FIX_PIN}, "lock": str((folder / "lock").relative_to(self.root)),
                "lockSha256": immutable.digest(b"pins"),
                "tasks": [{"jobStatus": "failed" if e["name"] in self.bad_handoff else "passed", "receiptKey": "key", "jobReceiptSha256": "receipt"}]}))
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
        rows = [json.loads(line) for line in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines()]
        return [r for r in rows if not actions or r["action"] in actions]

    def gate(self) -> dict | None:
        return family_gate.read(brief_queue.gate_file(self.root))

    def fable(self, parent: str, *more: str) -> None:
        """The family's members are worked by Fable at xhigh, generation and proof (the user's routing of 2026-12-06)."""
        code, _, err = self.queue("families", "set", parent, *[f"members.{phase}.{field}={value}" for phase in ("generate", "domain")
                                                                for field, value in zip(("client", "model", "effort"), FABLE)], *more)
        self.assertEqual(code, 0, err)

    def began(self, run: str) -> dict:
        return next(row for row in self.case_starts if row["run"] == run)


FABLE = ("claude", "claude-fable-5-2", "xhigh")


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

    def test_what_a_rounds_hints_hold_that_the_precautions_name_is_said_when_the_round_is_staged_and_it_is_staged_all_the_same(self):
        # A hint is most of what a member's new session starts with (VF-061): a pasted listing in one is named in the
        # answer of `delegate`, as advice, and nothing is refused for it.
        parent = self.product("campaign-brief.md")
        self.poll()
        hint, plain = "verification/projects/made/up/hints.md", "verification/projects/made/up/owner-rule.md"
        listing = "# The pool\n\n" + "".join(f"      {n}: aload_0\n" for n in range(5))
        (self.root / hint).parent.mkdir(parents=True, exist_ok=True)
        (self.root / hint).write_text(listing)
        (self.root / plain).write_text("# One owner for each key\n\nRegister the public caller and its unchanged control.\n")
        self.land("the project's hints", [hint, plain])
        asset = lambda path: {"path": path, "sha256": hashlib.sha256((self.root / path).read_bytes()).hexdigest(), "role": "hint"}
        views = {"assisted": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": [asset(hint), asset(plain)]}}
        out = self.delegate(parent, "1", [position("groups", 41, members=[{"assessment": "owner-1", "view": "assisted"}])], views=views)
        self.assertTrue(out["staged"])
        (said,) = out["wording"]
        self.assertTrue(said.startswith(f"{hint}:3: 5 lines of bytecode instructions: keep it in a file and name the file by its path and SHA-256"))
        (self.root / hint).write_text("# The pool\n\nThe listing is `listings/Pool.javap.txt`, by its digest.\n")
        views["assisted"]["assets"][0] = asset(hint)
        self.assertNotIn("wording", self.delegate(parent, "1", [position("groups", 41, members=[{"assessment": "owner-1", "view": "assisted"}])], views=views))

    def test_two_arms_of_one_pull_request_are_two_assessments_with_their_own_entries_folders_and_workspaces(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        hint = "verification/projects/made/up/hints.md"   # an asset is a file of the landed line, named with its digest
        (self.root / hint).parent.mkdir(parents=True, exist_ok=True)
        (self.root / hint).write_text("try the epoch observer first\n")
        self.land("the project's hint", [hint])
        views = {"before": {"mode": "blind", "snapshot": "c" * 40, "assets": [], "narrow": True},
                 "assisted": {"mode": "assisted-assets", "snapshot": "c" * 40, "narrow": True, "assets": [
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
        self.assertIn(self.named(parent)["copy"], a["view"]["withheld"])
        self.assertIn(f"llm-dlc/loops/{Path(self.named(parent)['copy']).stem}-results.md", a["view"]["withheld"])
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
        why = receipt["members"][0]["outcome"]["why"]
        self.assertIn(f"is a reported review of {url(62)} under the assessment original. Looked for: the review as named", why)
        self.assertIn("There: no review of this pull request", why)
        self.assertIn(why, (self.root / self.named(third)["rounds"]["1"]["summary"]).read_text())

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
        for other in (record(url=url(62)), record(assessment="second"), record(pinned={"parent": PARENT_PIN, "fix": "d" * 40})):
            self.assertIsNone(facts.observed(other), other)
        # What was looked for and what is there, when nothing matches (until 2026-12-06: "not on the landed line as named").
        why = facts.missing(record(assessment="second", pinned={"parent": PARENT_PIN, "fix": FIX_PIN}))
        self.assertIn(f"is a reported review of {url(61)} at {PARENT_PIN[:12]}..{FIX_PIN[:12]} under the assessment second", why)
        self.assertIn(f"There: {review} (reported, assessment original, {PARENT_PIN[:12]}..{FIX_PIN[:12]})", why)
        self.assertIn(f"There: {review} (reported, of {url(61)}, assessment original", facts.missing(record(url=url(62))))
        self.assertIn("no review of this pull request", facts.missing(record(url=url(62), origin={"review": "verification/projects/made/up/62/x/review.json", "commit": "c" * 40})))

    def test_an_observed_review_is_found_by_what_identifies_it_when_the_commit_or_the_path_it_names_is_not_on_the_line(self):
        """Kafka #24425 on 2026-12-05 (kafka-owner--protocol-1): the member named the review's path at a commit that a
        rewrite of the line's history had replaced since. The review was on the line, reported for that very question,
        and the member was refused."""
        maker, other = self.standalone(61), self.standalone(63)
        self.drain()
        review = self.case_folder(61, None) + "/review.json"
        parent = self.product("campaign-brief.md")
        self.poll()
        gone = "e" * 40   # no commit of the landed line (the fixture's line knows `c...c` and its own)
        self.delegate(parent, "1", [position("seen", 61, revisions={"parent": PARENT_PIN, "fix": FIX_PIN},
                                             members=[{"operation": "observe", "review": review, "commit": gone}]),
                                    position("elsewhere", 63, members=[{"operation": "observe", "review": "verification/projects/made/up/63/old-name/review.json", "commit": gone}])])
        before = len(self.case_steps)
        self.hand_off(parent)
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        seen, moved = receipt["members"]
        self.assertEqual((seen["outcome"]["state"], seen["outcome"]["evidence"]["review"], seen["outcome"]["evidence"]["revisions"]),
                         ("observed", review, {"parent": PARENT_PIN, "fix": FIX_PIN}))
        self.assertIn("a commit that is not on the landed line", seen["outcome"]["evidence"]["foundBy"])
        self.assertTrue(seen["outcome"]["evidence"]["commit"].startswith("line-"), "it is read at the landed line's own commit")
        # The second names a path that never held the review: it is found where it is, by the same identity.
        self.assertEqual((moved["outcome"]["state"], moved["outcome"]["evidence"]["review"]), ("observed", self.case_folder(63, None) + "/review.json"))
        self.assertEqual((self.named(maker + "-brief")["state"], self.named(other + "-brief")["state"], len(self.case_steps)), ("done", "done", before),
                         "nothing ran for either")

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

    def test_a_drained_round_gives_the_turn_back_to_its_brief_and_the_next_turn_goes_by_the_queues_order(self):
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
        # The round drained: the brief that declared it is the one that can use its results, and is returned to in the
        # same turn. Business as usual and the second brief are ready, and wait for the brief ahead of them.
        self.assertEqual((self.turns(), single_run.Run(self.root, one).running()), ([one], True))
        self.assertEqual((self.named(first)["runs"], self.named(second)["runs"], self.named(two)["runs"]), ({}, {}, {}))
        self.assertEqual((self.gate()["active"], self.data()["families"].get("passedOver")), (one, {}), "waiting behind a round is not being passed over")
        self.hand_off(one, "stop")
        self.drain()
        # The brief is done: the next turns go by the queue's order, business as usual and then the second brief.
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running()), ([one, families.BAU, two], True))
        self.assertEqual((self.named(first + "-brief")["state"], self.named(second + "-brief")["state"]), ("done", "done"))
        self.assertEqual(self.peak["parents"], 1)
        self.assertTrue(all(len(names) <= 1 for names in self.peak["families"]), self.peak["families"])
        self.assertEqual(self.logged("family"), [], "a turn that only follows the queue's order is on its entries' start lines")
        starts = [(row["name"], row["family"], row["turn"]) for row in self.logged("start")]
        self.assertEqual([s[:2] for s in starts], [(one, one), (one, one), (two, two)], "each start names the family and the turn it was admitted in")

    def test_the_seal_of_a_round_gives_the_turn_to_its_brief_however_often_the_families_behind_it_waited(self):
        """2026-12-06 05:56: the `next` that sealed round 2 of the concurrency library gave the turn to proof-follow-ups,
        which had been "passed over" four times with a limit of three, and its generation ran out of the user's order;
        five more families stood at the limit. Those counts were of every switch ahead of them."""
        self.policy(familyPassLimit=3)
        one = self.product("campaign-brief.md")
        alone = self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        with brief_queue.locked(self.root) as data:   # the counts as the rule before had left them that morning
            data["families"]["passed"] = {two: 4, families.BAU: 5}
        self.drain()
        rec = self.data()["families"]
        self.assertEqual((self.turns(), single_run.Run(self.root, one).running(), self.named(two)["runs"], self.named(alone)["runs"]),
                         ([one], True, {}, {}), "the library was the only family that could act on the seal")
        self.assertEqual((rec.get("passed"), rec.get("passedOver")), (None, {}), "counts made of switches ahead of a family are dropped")
        self.assertEqual([row["round"] for row in self.logged("settled")], ["1"])

    def test_an_exclusive_span_keeps_other_briefs_out_between_two_rounds_and_business_as_usual_may_be_asked_for(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        alone = self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)], exclusive={"through": "2"})
        self.hand_off(one)
        # Between the two rounds no other brief may be asked for; business as usual may, and takes its turn at the seal.
        code, _, err = self.queue("families", "next", two)
        self.assertEqual(code, 1)
        self.assertIn("is kept from a turn by the exclusive span", err)
        self.assertEqual(self.queue("families", "next", families.BAU)[0], 0)
        self.drain()
        self.assertEqual((self.turns(), self.named(two)["runs"], self.named(alone + "-brief")["state"]), ([one, families.BAU, one], {}, "done"))
        self.assertIn(f"is sealed, and {families.BAU} was asked for", self.logged("family")[0]["why"])
        self.assertIn(f"kept out: {two} (the exclusive span of {one})", self.logged("family")[0]["why"])
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual([(sp["parent"], sp["from"], sp["through"]) for sp in seen["spans"]], [(one, "1", "2")])
        self.assertIn(f"no other family with a brief of its own is given a turn between its rounds 1 and 2",
                      next(row for row in seen["families"] if row["family"] == two)["parked"])
        code, text, _ = self.queue("families")
        self.assertIn(f"exclusive span: the exclusive span of {one}", text)
        # Round 2 is sealed: the span is over, and the second brief may be asked for again.
        self.delegate(one, "2", [position("beta", 12)])
        self.hand_off(one)
        self.drain()
        self.assertEqual((self.turns(), single_run.Run(self.root, one).running(), self.queue("families", "--json")[1]["spans"]),
                         ([one, families.BAU, one], True, []))
        self.assertEqual(self.queue("families", "next", two)[0], 0)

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
        self.assertEqual(self.queue("families", "next", families.BAU)[0], 0)   # its turn comes at the round's seal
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
        self.assertIn(f"{one} cannot go on (watcher: pr-up-11)", gave_up["why"])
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
        self.assertEqual((self.turns(), self.named(alone + "-brief")["state"]), ([one, families.BAU, one], "done"),
                         "the turn it gave up, business as usual's, and the rest of its round with the evaluation that follows it")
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
        self.assertEqual((after["active"], after["epoch"], after["blocked"][one]["why"]), (one, before["epoch"], "watcher: pr-up-11"))
        code, seen, _ = self.queue("families", "--json")
        self.assertEqual(seen["families"][0]["waitsFor"], {"watcher": ["pr-up-11"]})
        _, text, _ = self.queue("families")
        self.assertIn("waits for a watcher: pr-up-11", text)
        self.assertNotIn("waits for a person", text)
        # A genuine sign-in stop still classifies as waiting for a person.
        sign_in_entry = {**self.named("pr-up-11"),
                         "attention": {"run": "pr-up-11-generate", "actor": "person", "why": "pr-up-11-generate stopped because a person must sign in: expired"}}
        self.assertEqual(families.stand(self.root, self.data(), sign_in_entry, brief_queue), "person")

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
        # From there its turn was an ordinary one: its round drained and the brief was returned to, and the brief that
        # waited behind it has the turn when it is done.
        self.assertEqual((self.named(one)["rounds"]["1"]["state"], self.turns()[3:], single_run.Run(self.root, one).running(), self.named(two)["runs"]),
                         ("sealed", [], True, {}))
        self.assertFalse(any("holds" in row for row in self.queue("families", "--json")[1]["families"]))
        self.hand_off(one, "stop")
        self.drain()
        self.assertTrue(single_run.Run(self.root, two).running())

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
        # Its round drained, and the return was made in the same turn: nothing of the failed handoff stood in its way.
        self.assertEqual((single_run.Run(self.root, one).running(), self.turns(), self.named(two)["runs"]), (True, [one], {}))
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
                out = self.poll()
            data = self.data()
            self.assertEqual(families.active(data), families.BAU)
            # The switch says so, and names what it started.
            self.assertEqual((out["families"][-1]["to"], out["families"][-1]["started"]), (families.BAU, [alone + "-generate"]))
            self.assertIn(f"Started for {families.BAU} in this call: {alone}-generate", out["forTheUser"][-1])
            self.assertIn("the stuck-round rule", self.logged("family")[-1]["why"])
            self.assertIn("awaiting: the stuck-round rule: round 1 of campaign is out, nothing of it can start",
                          data["families"]["blocked"][one]["why"])
        self.drain()   # its release works again: the round's case is in the queue, and the family is ready for its next turn
        self.assertEqual(self.named(one)["rounds"]["1"]["state"], "sealed")


    def test_a_round_whose_last_member_was_just_set_aside_is_sealed_and_not_judged_stuck(self):
        """2026-12-06 02:36: the two members that were left of round 1 were set aside in one `next`. The round's last
        progress on record was ten hours old (its cases' landings had not counted), so the same `next` judged the round
        stuck, gave the turn to the brief behind the library and started that brief's setup, eighteen seconds before
        it sealed the round."""
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.refuse_step["pr-up-11", "brief"] = "the brief names no pull request of its list"
        self.hand_off(one)
        self.end("pr-up-11-generate")
        with mock.patch.object(families, "STALL_SECONDS", 0):
            out = self.poll()   # lands the generation, sets the case aside: the round's one member has its disposition
            self.assertEqual(([row["name"] for row in out["deadLettered"]], families.active(self.data()), self.named(two)["runs"]),
                             (["pr-up-11"], one, {}), "a look at the round as it stands now is due before it is judged")
            # That night the member was set aside by a `next` that took no other step, so the rule was asked in the
            # same call, on what the look before had seen. Asked here in the same way: nothing is at work, nothing can
            # start, the progress on record is as old as can be, and the round is still not stuck.
            data = self.data()
            self.assertFalse(round_handoff.looked_at(brief_queue, data, self.named(one)))
            self.assertIsNone(families.blocked(self.root, data, brief_queue, {"started": 0, "steps": 0}))
            self.drain()
        self.assertEqual((self.named(one)["rounds"]["1"]["state"], single_run.Run(self.root, one).running(), self.named(two)["runs"],
                          [row["to"] for row in self.logged("family")]), ("sealed", True, {}, []))

    def test_a_rounds_last_progress_is_the_last_time_a_member_of_it_moved(self):
        """2026-12-06: `rounds` read "last progress 04:14" after four phase landings, since only a change of the outcomes'
        counts was progress."""
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        clock = (f"2026-12-06T{4 + n // 60:02d}:{n % 60:02d}:00Z" for n in range(1200))
        with mock.patch.object(brief_queue, "now", lambda: next(clock)):
            self.hand_off(one)
            seen = [self.named(one)["awaiting"].get("lastProgress")]
            for _ in range(2):   # the generation lands and the setup starts, the setup lands: no outcome has changed
                for run in self.running():
                    self.end(run)
                self.poll()
                seen.append(self.named(one)["awaiting"]["lastProgress"])
            self.assertEqual(self.named(one)["awaiting"]["progress"]["byOutcome"], {"pending": 1})
            self.assertEqual(len(set(seen)), 3, seen)
            self.poll()   # this look sees what the poll before it started, after its own look
            quiet = self.named(one)["awaiting"]["lastProgress"]
            self.poll()
            self.poll()
            self.assertEqual(self.named(one)["awaiting"]["lastProgress"], quiet, "a poll in which nothing moved is no progress")

    def test_a_phase_that_has_ended_and_is_not_landed_says_for_how_long(self):
        """2026-12-05: Jackson's generation ended at 15:08 and Kafka #24425's setup at 16:48, and each sat for over an
        hour: nothing said that a run had ended and was not landed."""
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(one)
        self.job_out["pr-up-11-generate"] = ["job-1"]
        self.end("pr-up-11-generate")              # ended with a job of its own out: it waits, and is not landed
        self.end("pr-up-12-generate", status=1)    # did not end well: the watcher's to read
        self.poll()
        code, rows, _ = self.queue("rounds", one, "--json")
        by_slot = {pos["slot"]: pos for pos in rows[0]["awaiting"]["positions"]}
        waits, stopped = by_slot["alpha--original"]["ended"], by_slot["beta--original"]["ended"]
        self.assertEqual((waits["run"], stopped["run"], isinstance(waits["minutes"], int)), ("pr-up-11-generate", "pr-up-12-generate", True))
        self.assertIn("waiting for 1 job(s) of its own", waits["why"])
        self.assertIn("did not end well", stopped["why"])
        code, text, _ = self.queue("rounds", one)
        self.assertRegex(text, r"alpha--original .*; ended \S+, not landed for \d+ min \(waiting for 1 job")
        self.assertEqual([(row["entry"], row["stage"]) for row in round_handoff.unlanded(brief_queue, self.root, self.data())],
                         [("pr-up-11", "generate-land"), ("pr-up-12", "generate-land")])


    def test_a_phase_that_ends_while_its_round_is_out_is_landed_by_the_watchers_wait_and_by_a_watch_on_the_queue(self):
        """While a round is out its brief stands first in the queue and holds no run. The watcher's wait polled the
        dispatcher only when a Proof Workflow entry stood first, so no look landed a phase of the round."""
        self.enterContext(brief_queue.queue_dispatch.poll_with(brief_queue.nonblocking_next))
        import queue_keeping
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(one)
        watched = single_run.Run(self.root, "pr-up-12-generate")
        watched.update(workspace="proof-line-made-up", verification="on")
        self.end("pr-up-11-generate")   # one phase ends by itself while the watcher waits on the other
        with mock.patch.object(queue_keeping, "collect", return_value=None), mock.patch.object(queue_keeping, "queue", lambda root: None), \
                mock.patch.object(queue_keeping, "transfer_cases", lambda run: None):
            said = queue_keeping.tend(watched)
        self.assertIn(("pr-up-11", "generate-land"), self.case_steps, "the look landed it")
        self.assertEqual((said["kind"], [row["run"] for row in said["startedRuns"]]), ("assembly", ["pr-up-11-brief-setup"]))
        # A watch on the queue itself: for a watcher with no run of its own to wait on.
        self.end("pr-up-12-generate", status=1)
        self.job_out["pr-up-11-brief-setup"] = ["job-7"]
        self.end("pr-up-11-brief-setup")
        code, seen = brief_queue.cmd_watch(self.root, timeout=0)
        flagged = {row["entry"]: row for row in seen["flags"]["unlanded"]}
        self.assertEqual((code, seen["kind"], sorted(flagged)), (0, "queue", ["pr-up-12"]))
        waiting, = seen["jobObservations"]["pr-up-11-brief-setup"]
        self.assertEqual((waiting["job"], waiting["level"], waiting["source"]), ("job-7", "wait", "queue"))
        self.assertIn("did not end well", flagged["pr-up-12"]["why"])
        self.assertEqual(brief_queue.cmd_watch(self.root, timeout=0), (3, {"kind": "nothing", "note": "nothing yet: watch again"}),
                         "what stands is said once")
        # The job is back: the next look continues the phase by itself and says so; when it ends, a look lands it.
        self.job_out.pop("pr-up-11-brief-setup")
        self.job_back["pr-up-11-brief-setup"] = ["job-7"]
        code, seen = brief_queue.cmd_watch(self.root, timeout=0)
        self.assertEqual((code, [(row["run"], row.get("continued")) for row in seen["startedRuns"]]), (0, [("pr-up-11-brief-setup", "jobs-1")]))
        self.job_back.pop("pr-up-11-brief-setup")
        self.end("pr-up-11-brief-setup")
        code, seen = brief_queue.cmd_watch(self.root, timeout=0)
        self.assertIn("pr-up-11-brief setup-land", seen["steps"])
    def test_a_brief_that_holds_the_queue_after_it_keeps_the_turn_whatever_becomes_of_its_round(self):
        """2026-12-06 02:37: the user had set `holdAfter` on the concurrency library so that nothing new would start
        before a drive was installed. The queue judged the library's round stuck, gave the turn to the brief behind
        it, and started that brief's setup."""
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        alone = self.standalone(21)
        self.poll()
        self.assertEqual(self.queue("set", one, "holdAfter=yes")[0], 0)
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.end("pr-up-11-generate", status=1)   # the round's one case takes a person: the family cannot go on
        with mock.patch.object(families, "STALL_SECONDS", 0):
            out = self.poll()
            for _ in range(3):
                self.poll()
        rec = self.data()["families"]
        self.assertEqual((rec["active"], rec["kept"]["by"], self.named(two)["runs"], self.named(alone)["runs"], self.logged("family")),
                         (one, one, {}, {}, []), "nothing of another family started")
        self.assertIn(f"{one} cannot go on (watcher: pr-up-11)", rec["kept"]["instead"])
        code, seen, _ = self.queue("families", "--json")
        self.assertIn("holds the queue once it is done (holdAfter=yes)", seen["families"][0]["keeps"])
        code, _, err = self.queue("families", "next", two)
        self.assertEqual(code, 1)
        self.assertIn("holds the queue once it is done (holdAfter=yes)", err)
        # The person continues the run: the round comes back, the brief ends, and the queue then holds itself.
        single_run.Run(self.root, "pr-up-11-generate").update(loop={"pid": os.getpid(), "started": self.tick()})
        self.drain()
        self.assertTrue(single_run.Run(self.root, one).running())
        self.assertIsNone(self.data()["families"].get("kept"))
        done = self.hand_off(one, "stop")
        self.drain()
        self.assertEqual((done["heldAfter"], bool(self.data().get("hold")), self.named(two)["runs"], self.named(alone)["runs"]), (one, True, {}, {}))
        self.assertEqual(self.queue("resume")[0], 0)
        self.drain()
        self.assertTrue(single_run.Run(self.root, two).running(), "the hold is lifted: the next turn goes by the queue's order")

    def test_a_hold_a_person_sets_starts_nothing_in_any_family_and_lands_what_finishes(self):
        one = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.delegate(one, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(one)
        self.assertEqual(self.queue("hold", "--reason", "a drive is installed")[0], 0)
        started = len(self.started) + len([s for s in self.case_steps if s[1].endswith("-start")])
        self.drain()
        steps = [s for s in self.case_steps if s[1].endswith("-start")]
        self.assertEqual(sorted(s for s in self.case_steps if s[1].endswith("-land")), [("pr-up-11", "generate-land"), ("pr-up-12", "generate-land")],
                         "what was under way finished and landed")
        self.assertEqual((len(self.started) + len(steps), self.named(alone)["runs"], families.active(self.data())), (started, {}, one),
                         "no case of the round, no other family and no brief began anything")
        code, text, _ = self.queue("families")
        self.assertIn("the queue is held", text)
        self.assertEqual(self.queue("resume")[0], 0)
        self.drain()
        self.assertEqual(self.named(one)["rounds"]["1"]["state"], "sealed")

    def test_a_family_is_parked_until_an_entry_is_done_or_a_word_and_its_entries_move_meanwhile(self):
        """How turn order is changed without the dead-letter list, which is for blocked work: on 2026-12-06 the watcher
        kept transfer-10 and proof-follow-ups out of turn by setting them aside there, where `move` refuses an entry."""
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        three = self.add("more-brief.md", "kind=product")["name"]
        code, _, err = self.queue("families", "park", two, "--until", f"landed:{one}", "--reason", "it continues the library")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.queue("families", "park", three, "--until", "word")[0], 0)
        for bad, said in ((("families", "park", two, "--until", "soon"), "landed:NAME"), (("families", "park", two, "--until", f"landed:{two}"), "its own entry"),
                          (("families", "park", "nobody", "--until", "word"), "no family nobody"), (("families", "next", two), "cannot be asked for")):
            code, _, err = self.queue(*bad)
            self.assertEqual(code, 1, bad)
            self.assertIn(said, err)
        self.poll()
        self.assertEqual(self.queue("move", three, "--before", two)[0], 0, "a parked family's entry is in the queue, and moves")
        self.assertEqual([e["name"] for e in self.data()["entries"]], [one, three, two])
        code, text, _ = self.queue("families")
        self.assertIn(f"it is parked until {one} is done", text)
        self.assertIn("it is parked until a person's or the watcher's word", text)
        done = self.hand_off(one, "stop")
        self.drain()
        # The library is done: the park that waited for it is lifted by itself, and the other stands until its word.
        self.assertEqual((single_run.Run(self.root, two).running(), self.named(three)["runs"], sorted(self.data()["families"]["parks"])), (True, {}, [three]))
        lifted = [row for row in self.logged("family-unparked")]
        self.assertEqual([(row["family"], row["why"]) for row in lifted], [(two, f"{one} is done")])
        self.hand_off(two, "stop")
        self.drain()
        self.assertEqual((self.named(three)["runs"], families.active(self.data())), ({}, None), "every family that is left is parked: nothing starts")
        self.assertEqual(self.queue("families", "unpark", three, "--reason", "its turn")[0], 0)
        self.drain()
        self.assertTrue(single_run.Run(self.root, three).running())
        self.assertEqual([row["action"] for row in self.logged("family-parked", "family-unparked")],
                         ["family-parked", "family-parked", "family-unparked", "family-unparked"])
    def test_a_family_is_passed_over_when_one_behind_it_takes_the_turn_and_at_the_limit_it_goes_first(self):
        self.policy(familyPassLimit=1)
        one = self.product("campaign-brief.md")
        self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.assertEqual(self.queue("families", "next", two)[0], 0)
        self.drain()
        # At the seal the turn went to the brief that was asked for, which stands behind business as usual: that is
        # being passed over. The first brief's own wait is not: nothing behind it went before it by the queue's choice.
        self.assertEqual((self.turns(), single_run.Run(self.root, two).running(), self.data()["families"]["passedOver"]),
                         ([one, two], True, {families.BAU: 1}))
        self.hand_off(two, "stop")
        self.drain()
        # By the queue's order the first brief's return would be next; passed over as often as the limit says, business
        # as usual goes first, and the brief is returned to after it.
        self.assertEqual(self.turns(), [one, two, families.BAU, one])
        self.assertIn("passed over 1 times (familyPassLimit 1)", self.data()["families"]["history"][2]["why"])
        self.assertTrue(single_run.Run(self.root, one).running())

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


class WhatAReviewOfTheTurnRulesFound(Campaign):
    """An independent review of the rules of 2026-12-06 (holds, parks, the turn at a seal, the watch) found ways past
    each of them on stand-in queues. One test for each."""

    def turns(self):
        return [row["family"] for row in self.data()["families"]["history"]]

    def case_starts_since(self, n):
        return [s for s in self.case_steps[n:] if s[1].endswith("-start")]

    def test_a_watch_on_the_queue_seals_a_round_whose_last_member_has_landed_and_returns_to_its_brief(self):
        # Once the last member is done, nothing of the round is in the dispatcher's reach: a look that polled only for
        # that never made the seal, and the brief was returned to when someone ran `next`.
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        for _ in range(30):
            under_way = self.running()
            for run in under_way:
                if run != one:
                    self.end(run)
            code, _ = brief_queue.cmd_watch(self.root, timeout=0)
            if self.named(one)["rounds"]["1"]["state"] == "sealed" and single_run.Run(self.root, one).running():
                break
        self.assertEqual((self.named(one)["rounds"]["1"]["state"], single_run.Run(self.root, one).running()), ("sealed", True))
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == one), 2, "the brief is started again, by the watch alone")
        data = self.data()
        self.assertFalse(brief_queue.polls({**data, "entries": [e for e in data["entries"] if e["state"] == "done"]}), "an empty queue is not polled")

    def test_a_family_parked_in_the_middle_of_its_turn_starts_nothing_more_and_its_turn_ends_when_its_work_has_landed(self):
        self.policy(generate=1, setup=1, domain=1, sessions=1)
        self.standalone(21), self.standalone(22), self.standalone(23)
        two = self.product("other-brief.md")
        self.poll()
        self.assertEqual((families.active(self.data()), self.running()), (families.BAU, ["pr-up-21-generate"]))
        self.assertEqual(self.queue("families", "park", families.BAU, "--until", "word")[0], 0)
        code, text, _ = self.queue("families")
        self.assertIn("it starts nothing more, and its turn ends when what it has at work is landed", text)
        before = len(self.case_steps)
        out = self.poll()   # the generation still runs: nothing else is started beside it
        self.assertEqual(self.case_starts_since(before), [])
        self.end("pr-up-21-generate")
        self.drain()
        self.assertEqual(self.case_starts_since(before), [], "no phase of business as usual started after the park")
        self.assertEqual((self.turns()[-1], self.named("pr-up-21")["state"], self.named("pr-up-22")["state"]), (two, "done", "queued"))
        self.assertEqual(self.queue("families", "unpark", families.BAU)[0], 0)
        self.end(two)
        self.poll(finished=True)
        self.drain()
        self.assertEqual(self.named("pr-up-23-brief")["state"], "done", "unparked, it goes on where it stood")

    def test_a_brief_family_parked_while_its_round_runs_starts_no_further_case(self):
        self.policy(generate=1, setup=1, domain=1, sessions=1)
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11), position("beta", 12), position("gamma", 13)])
        self.hand_off(one)
        self.assertEqual(self.running(), ["pr-up-11-generate"])
        self.assertEqual(self.queue("families", "park", one, "--until", "word")[0], 0)
        before = len(self.case_steps)
        out = self.poll()
        self.assertIn(f"the family {one} is parked", out.get("next") or "")
        self.drain()
        self.assertEqual(self.case_starts_since(before), [])
        self.assertEqual((self.turns()[-1], self.named(one)["rounds"]["1"]["state"], bool(self.named(two)["runs"])), (two, "released", True))

    def test_a_brief_parked_while_its_rounds_last_case_runs_is_not_started_again_until_it_is_unparked(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        for _ in range(12):
            if self.running() == ["pr-up-11-brief"]:
                break
            for run in self.running():
                self.end(run)
            self.poll()
        self.assertEqual(self.running(), ["pr-up-11-brief"], "the round's one case is in its last phase")
        self.assertEqual(self.queue("families", "park", one, "--until", "word")[0], 0)
        self.end("pr-up-11-brief")
        for _ in range(4):
            self.poll()
        starts = lambda: sum(1 for c, run, _ in self.started if c == "start" and run == one)
        self.assertEqual((self.named(one)["rounds"]["1"]["state"], starts(), self.turns()[-1]), ("sealed", 1, two),
                         "what was at work is landed and sealed; the brief's return is something new, and waits")
        self.end(two)
        self.poll(finished=True)
        self.assertEqual(self.queue("families", "unpark", one)[0], 0)
        self.drain()
        self.assertEqual(starts(), 2)

    def test_parking_the_family_of_an_exclusive_span_starts_nothing_of_a_brief_the_span_keeps_out(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)], exclusive={"through": "2"})
        self.hand_off(one)
        self.assertEqual(self.queue("families", "park", one, "--until", "word")[0], 0)
        for run in self.running():
            self.end(run)
        self.drain()
        data = self.data()
        self.assertEqual((families.active(data), self.named(two)["runs"], families.scope(data)), (None, {}, []))
        out = self.poll()
        self.assertIn("nothing starts: no family has a turn", out["next"])
        self.assertIn(f"{one}: it is parked until", out["next"])

    def test_a_brief_that_holds_the_queue_after_it_does_so_from_another_familys_turn_and_when_it_is_set_aside(self):
        one = self.product("campaign-brief.md")
        self.standalone(21)
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.end("pr-up-11-generate", status=1)   # the round's case takes a person: the family gives its turn up
        self.poll()
        self.poll()
        self.assertEqual(families.active(self.data()), families.BAU)
        self.assertEqual(self.queue("set", one, "holdAfter=yes")[0], 0)      # said while another family has the turn
        code, _, err = self.queue("families", "next", two)
        self.assertEqual(code, 1)
        self.assertIn(f"{one} holds the queue once it is done (holdAfter=yes)", err)
        self.drain()
        self.assertEqual((self.turns(), self.named(two)["runs"]), ([one, families.BAU, one], {}), "the turn that ended went to the keeper's family alone")
        self.assertEqual(self.data()["families"]["kept"]["by"], one)
        # Set aside by a session (`hold NAME`): it is still the brief that nothing starts past.
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: False):
            self.assertEqual(self.queue("hold", one, "--reason", "out of the way")[0], 0)
            self.poll()
            self.poll()
        self.assertEqual((self.named(two)["runs"], [e["name"] for e in self.data()["deadLetter"] if not e.get("project")]), ({}, [one]))
        code, text, _ = self.queue("families")
        self.assertEqual(self.data()["families"]["kept"]["by"], one, text)
        # With nothing of the keeper's family left in the queue and no family active, nothing is in anyone's scope.
        data = self.data()
        data["families"]["active"] = None
        self.assertEqual(families.scope(data), [])

    def test_a_brief_that_holds_the_queue_after_it_holds_it_when_its_round_is_abandoned(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.assertEqual(self.queue("set", one, "holdAfter=yes")[0], 0)
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.end("pr-up-11-generate", status=1)
        self.poll()
        self.assertEqual(self.queue("rounds", "abandon", one, "--reason", "given up")[0], 0)
        self.poll()
        self.poll()
        self.assertEqual((self.named(one)["state"], self.named(two)["runs"]), ("done", {}))
        self.assertIn(f"after {one} (holdAfter=yes)", self.data()["hold"]["by"])

    def test_a_member_the_seal_recorded_as_stopped_by_the_budget_is_the_lines_to_return_when_it_is_set_aside_later(self):
        self.policy(generate=1, setup=1, domain=1, maxSpendCents=4000, generateReserveCents=1000, setupReserveCents=1000, domainReserveCents=1000)
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)], policy={"budget": "seal"})
        self.hand_off(parent)
        for run in ("pr-up-11-generate", "pr-up-11-brief-setup", "pr-up-11-brief", "pr-up-12-generate"):
            self.spend[run] = 1000
        self.drain()
        state = self.named(parent)["rounds"]["1"]
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual((receipt["denominator"]["byOutcome"], state["setAside"]), ({"budget-stopped": 1, "reported": 1}, []))
        self.assertEqual(self.queue("hold", "pr-up-12-brief", "--reason", "wait for the mirror")[0], 0)
        self.assertIsNone(brief_queue.dead_letter.closed_with_round(self.data(), self.named("pr-up-12-brief")))
        code, _, err = self.queue("release", "pr-up-12-brief")
        self.assertEqual(code, 0, err)
        # A round sealed before the seal kept its list: a member that was set aside by then, and no other.
        with brief_queue.locked(self.root) as data:
            entry = next(e for e in data["entries"] if e["name"] == "pr-up-12-brief")
            parent_ = next(e for e in data["entries"] if e["name"] == parent)
            parent_["rounds"]["1"].pop("setAside")
            entry["deadLetter"] = {"since": "2999-01-01T00:00:00Z", "blocker": {"kind": "step", "why": "x"}}
            self.assertIsNone(brief_queue.dead_letter.closed_with_round(data, entry))
            entry["deadLetter"]["since"] = "2000-01-01T00:00:00Z"
            self.assertEqual(brief_queue.dead_letter.closed_with_round(data, entry)["round"], "1")
            entry.pop("deadLetter")
            parent_["rounds"]["1"]["setAside"] = []

    def test_a_sessions_policy_hold_does_not_replace_a_persons_hold_and_a_run_ends_no_hold_a_person_set(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.delegate(one, "1", [position("alpha", 11), position("beta", 12)])
        self.refuse_step["pr-up-11", "brief"] = "the brief names no pull request of its list"
        self.hand_off(one)
        self.end("pr-up-11-generate")
        self.poll()
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: True):
            self.assertEqual(self.queue("hold", "pr-up-11", "--reason", "mine: wait for me")[0], 0)
            self.assertEqual(self.queue("hold", "--reason", "a drive is installed")[0], 0)
        self.assertTrue(self.data()["hold"]["by"].startswith("a person"))
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: False), \
                mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *a: "a-run"), \
                mock.patch.dict(os.environ, {brief_queue.run_common.NESTED_RUN_OK: ""}):
            code, _, err = self.queue("hold", "pr-up-11", "--policy", "provider-filter-stop", "--reason", "a filter stopped it")
            self.assertEqual(code, 1)
            self.assertIn("changing the hold a person set on pr-up-11 is a person's call", err)
            code, _, err = self.queue("resume")
            self.assertEqual(code, 1, "a run's own session does not end a person's hold")
            code, _, err = self.queue("set", one, "holdAfter=no")
            self.assertEqual(code, 1)
        mark = self.named("pr-up-11")["deadLetter"]
        self.assertEqual((mark["blocker"]["kind"], mark["hold"]["reason"], bool(self.data().get("hold"))), ("step", "mine: wait for me", True))
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: False):   # the watcher's session, outside any run
            self.assertEqual(self.queue("resume")[0], 0)
        # Said by the watcher of an entry it holds itself: the blocker is the policy from then on, and no reassessment is made.
        self.assertEqual(self.queue("hold", "pr-up-12", "--reason", "it stopped")[0], 1, "an entry with a run under way is not held")
        self.end("pr-up-12-generate", status=1)
        self.assertEqual(self.queue("hold", "pr-up-12", "--reason", "it stopped")[0], 0)
        self.assertEqual(self.queue("hold", "pr-up-12", "--policy", "provider-filter-stop", "--reason", "the provider's filter stopped its generation")[0], 0)
        self.assertEqual(self.named("pr-up-12")["deadLetter"]["blocker"]["kind"], "policy")
        code, _, err = self.queue("reassess", "pr-up-12", "second")
        self.assertEqual(code, 1)
        self.assertIn("pr-up-12 is not reassessed: it is held by policy after a provider filter stop", err)
        # Taken off the queue and reopened, it returns to the list with the policy's hold: a removal ends none.
        code, _, err = self.queue("remove", "pr-up-12", "--generation", self.named("pr-up-12")["generation"], "--run", "pr-up-12-generate")
        self.assertEqual(code, 0, err)
        removed = next(e for e in self.data()["entries"] if e["name"] == "pr-up-12")
        self.assertEqual((removed["state"], removed["blockedBefore"]["kind"]), ("removed", "policy"))
        report = brief_queue.cmd_reopen(self.root, "pr-up-12", removed["generation"], dry_run=True)
        self.assertEqual((report["returnsTo"], report["blocker"]["kind"]), ("the dead-letter list", "policy"))

    def test_a_watch_says_a_standing_thing_once_whatever_look_had_no_report(self):
        self.standalone(21)
        self.poll()
        said = {"attention": {"pr-up-21": "its run did not end well"}}
        reports = [dict(said), dict(said), {"busy": {"pid": 1}}, dict(said), dict(said), {"attention": {"pr-up-21": "another thing"}}]
        seen = []
        with mock.patch.object(brief_queue, "cmd_next", lambda root, finished, wait=None: reports.pop(0)):
            for _ in range(6):
                out = brief_queue.watch_look(self.root)
                seen.append(None if out is None else out.get("flags"))
        self.assertEqual(seen, [said, None, None, None, None, {"attention": {"pr-up-21": "another thing"}}])

    def test_a_family_is_not_parked_for_an_entry_that_will_not_be_done_and_a_cases_park_ends_when_its_brief_has_landed(self):
        one = self.product("campaign-brief.md")
        two = self.add("other-brief.md", "kind=product")["name"]
        three = self.add("more-brief.md", "kind=product")["name"]
        self.assertEqual(self.queue("remove", three)[0], 0)
        code, _, err = self.queue("families", "park", two, "--until", f"landed:{three}")
        self.assertEqual(code, 1)
        self.assertIn(f"no queue entry {three}", err)
        self.assertEqual(self.queue("families", "park", one, "--until", f"landed:{two}")[0], 0)
        code, _, err = self.queue("families", "park", two, "--until", f"landed:{one}")
        self.assertEqual(code, 1)
        self.assertIn("the two would wait for each other for ever", err)
        self.assertEqual(self.queue("families", "unpark", one)[0], 0)
        # A case is two entries. Its park ends when the brief its generation wrote has landed, not when the list is done.
        alone = self.standalone(21)
        self.assertEqual(self.queue("families", "park", two, "--until", f"landed:{alone}")[0], 0)
        self.assertEqual(self.queue("families", "park", one, "--until", "word")[0], 0)
        lifted_at = None
        for _ in range(14):
            self.poll()
            if two not in self.data()["families"].get("parks", {}):
                lifted_at = {e["name"]: e["state"] for e in self.data()["entries"]}
                break
            for run in self.running():
                self.end(run)
        self.assertEqual((lifted_at[alone], lifted_at[f"{alone}-brief"]), ("done", "done"))
        code, _, err = self.queue("families", "park", one, "--until", f"landed:{alone}")
        self.assertEqual(code, 1)
        self.assertIn("is done already", err)

    def test_a_views_pin_ends_when_its_round_is_abandoned_and_a_staged_round_pins_from_its_parents_own_checkout(self):
        member = {"name": "pr-y-brief", "state": "setup", "project": "verification/projects/x/y/1", "runs": {},
                  "member": {"parent": "campaign", "round": "2", "slot": "y--second"},
                  "view": {"name": "repaired", "assets": [{"path": "verification/projects/x/z/1/handoff.json", "sha256": "0" * 64}]},
                  "deadLetter": {"blocker": {"kind": "land", "why": "refused"}}}
        parent = {"name": "campaign", "state": "domain", "rounds": {"2": {"state": "released"}}}
        pinned = lambda: brief_queue.pinned_by_views(self.root, {"entries": [parent], "deadLetter": [member]})
        self.assertEqual(list(pinned()), ["verification/projects/x/z/1/handoff.json"])
        parent["rounds"]["2"]["state"] = "abandoned"
        self.assertEqual(pinned(), {})
        # A declaration is in its parent's own checkout until the parent's phase has landed: its views pin from there.
        one = self.product("campaign-brief.md")
        self.poll()
        case = self.case_folder(12, None)
        workspace = self.root.parent / "the-briefs-own-checkout"
        single_run.Run(self.root, one).update(folder=str(workspace))
        self.delegate(one, "1", [position("alpha", 11, members=[{"assessment": "second", "view": "repaired"}])],
                      views={"repaired": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": [{"path": case + "/handoff.json", "sha256": "0" * 64}]}})
        staged = self.named(one)["staged"]["declaration"]
        (workspace / staged).parent.mkdir(parents=True, exist_ok=True)
        (workspace / staged).write_bytes((self.root / staged).read_bytes())
        (self.root / staged).unlink()
        self.assertIn("(staged)", brief_queue.pinned_by_views(self.root, self.data())[case + "/handoff.json"])
        # `project-setup` asks the pins too before it writes a handoff that is there: the setup agent's own command.
        import project_evidence
        handoff = self.root / case / "handoff.json"
        handoff.parent.mkdir(parents=True, exist_ok=True)
        handoff.write_text("as the view pinned it")
        written = []
        with mock.patch.object(brief_queue.project_pr, "lookup", lambda *a: {}), mock.patch.object(brief_queue.project_pr, "folder", lambda pair: Path(case)), \
                mock.patch.object(project_evidence, "handoff", lambda *a: {"another": "handoff"}), \
                mock.patch.object(project_evidence, "write", lambda path, value: written.append(path)):
            code, _, err = self.queue("project-setup", "https://example.invalid/made/up/pull/12")
            self.assertEqual((code, written, handoff.read_text()), (1, [], "as the view pinned it"))
            self.assertIn("is pinned by the view repaired of round 1", err)
            self.assertIn("is not written again while that view is out", err)
            (workspace / staged).unlink()   # no declaration names it any more: an ordinary handoff, written as before
            code, _, err = self.queue("project-setup", "https://example.invalid/made/up/pull/12")
            self.assertEqual((code, written), (0, [handoff]), err)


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

    def test_no_further_agent_is_started_beside_a_brief_that_holds_the_queue_after_it(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.assertEqual(self.queue("set", one, "holdAfter=yes")[0], 0)
        joins = self.add("more-brief.md", "kind=product")["name"]
        self.poll()
        self.assertEqual((self.running(cases_only=False), self.named(joins)["runs"]), ([one], {}), "something new past the keeper")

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
        # The seal stands: the member stays with the round's record. It is not released, and a landing asks nothing of
        # it again, so the round is not rewritten and the brief is not returned to a second time.
        del self.refuse_step["pr-up-12", "brief"]
        code, _, err = self.queue("release", "pr-up-12")
        self.assertEqual(code, 1)
        self.assertIn("round 1 of campaign is sealed with this member set aside", err)
        self.assertIn("reassessed only through a new round", err)
        before = (self.root / state["results"]).read_bytes()
        self.end(parent)
        self.drain()
        self.assertEqual([e["name"] for e in self.data()["deadLetter"]], ["pr-up-12"])
        self.assertEqual(((self.root / state["results"]).read_bytes(), sorted(p.name for p in (self.root / state["results"]).parent.glob("*.json"))),
                         (before, [Path(state["results"]).name]))
        self.assertEqual(sum(1 for c, run, _ in self.started if c == "start" and run == parent), 2)
        # A landing asks the dead-letter list again. What blocked this member is gone, and it is not returned: the
        # brief repeats the case, if it wants it, as a reassessment in a round of its own.
        asked, steps = len(self.logged("unblocked")), len(self.case_steps)   # it was tried again while its round was out
        self.delegate(parent, "2", [position("gamma", 13)])
        self.hand_off(parent)
        self.drain()
        self.assertEqual(([e["name"] for e in self.data()["deadLetter"]], len(self.logged("unblocked")), ("pr-up-12", "brief") in self.case_steps[steps:]),
                         (["pr-up-12"], asked, False))


    def test_a_landing_neither_returns_nor_starts_a_member_of_a_sealed_round_and_rewrites_no_handoff_for_it(self):
        """2026-12-06 07:15: the `next` that landed the library asked the dead-letter list again. It wrote the handoff of
        Reactor's round 2 entry anew, returned the entry and started its domain run, though round 2 had sealed with it
        blocked, and the handoff it rewrote was the one round 3's view had pinned an hour before."""
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.bad_handoff.add("pr-up-12-brief")
        self.hand_off(parent)
        self.drain()
        state = self.named(parent)["rounds"]["1"]
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual((receipt["denominator"]["byOutcome"], receipt["blockers"][0]["blocker"]), ({"blocked": 1, "reported": 1}, "handoff"))
        handoff = self.root / self.case_folder(12, None) / "handoff.json"
        pinned = handoff.read_bytes()
        rewrites = []

        def refresh(root, entries):   # as the landing of 07:15 did: the handoff written again, and now one the gate takes
            rewrites.extend(e["name"] for e in entries)
            for e in entries:
                handoff.write_text(handoff.read_text().replace('"failed"', '"passed"'))
            return [str(handoff.relative_to(self.root)) for _ in entries]
        with mock.patch.object(brief_queue, "refresh_handoffs", refresh):
            self.delegate(parent, "2", [position("gamma", 13)])
            self.hand_off(parent)      # a landing: the dead-letter list is asked again
            self.drain()
        self.assertEqual((rewrites, handoff.read_bytes() == pinned), ([], True))
        self.assertEqual([e["name"] for e in self.data()["deadLetter"]], ["pr-up-12-brief"], "it stays with round 1's record")
        self.assertNotIn(("pr-up-12-brief", "domain-start"), self.case_steps)
        self.assertEqual(self.logged("unblocked"), [])
        code, listed, _ = self.queue("list", "--json")
        held = next(row for row in listed["deadLetter"] if row["name"] == "pr-up-12-brief")["held"]
        self.assertEqual((held["scope"], held["round"], held["parent"]), ("round", "1", parent))
        self.assertEqual(json.loads((self.root / state["results"]).read_text()), receipt, "a sealed first attempt is not rewritten")
        # And were its blocker gone by other means (a repaired handoff landed with someone else's work), the list would
        # still not return it: nothing the line lands reopens a sealed round's member.
        with brief_queue.locked(self.root) as data:
            entry = data["deadLetter"][0]
            handoff.write_text(handoff.read_text().replace('"failed"', '"passed"'))
            self.assertIsNone(queue_blockers.still_blocked(self.root, entry, brief_queue, "line-99"))
            self.assertEqual(queue_blockers.recheck(self.root, data, brief_queue, "line-99", brief_queue.now(), landings=99), [])
            self.assertEqual([e["name"] for e in data["deadLetter"]], ["pr-up-12-brief"])

    def test_a_handoff_a_view_that_is_out_names_with_its_digest_is_not_written_again(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        case = self.case_folder(12, None)
        (self.root / case).mkdir(parents=True)
        (self.root / case / "handoff.json").write_text("{}")
        digest = hashlib.sha256(b"{}").hexdigest()
        self.delegate(parent, "1", [position("alpha", 11, members=[{"assessment": "second", "view": "repaired"}])],
                      views={"repaired": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": [{"path": case + "/handoff.json", "sha256": digest}]}})
        with brief_queue.locked(self.root) as data:   # an entry of another family that waits on that very handoff
            waiting = self.case_entry(case, "pr-up-12-brief", False, url(12), None)
            data["entries"].append(waiting)
            brief_queue.dead_letter.put(self.root, data, waiting, {"kind": "handoff", "stage": "domain", "step": "domain-start", "why": "its setup served no task"},
                                        commit="line-0", at=brief_queue.now())
            data["landings"] = {"n": 5}
            self.assertIn("the view repaired of round 1 of campaign (staged)", brief_queue.pinned_by_views(self.root, data)[case + "/handoff.json"])
            asked, report = [], {}
            brief_queue.recheck(self.root, data, report, refresh=lambda root, entries: asked.extend(e["name"] for e in entries) or [])
        self.assertEqual((asked, report["handoffsKept"][0]["entry"], report["handoffsKept"][0]["path"]), ([], "pr-up-12-brief", case + "/handoff.json"))
        code, _, err = self.queue("release", "pr-up-12-brief")
        self.assertEqual(code, 1)
        self.assertIn("is not written again while that view is out", err)

    def test_a_member_a_providers_filter_stopped_is_sealed_as_held_by_policy_and_its_brief_is_told_so(self):
        """2026-12-06 02:30 (kafka-owner--callback-ownership-1): the member's domain run was stopped by the provider's
        filter. By the user's policy the case is recorded, held, and neither retried nor rerouted. Round 1's seal
        listed it among the blocked cases, which a brief repairs and declares again."""
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        for _ in range(40):
            self.poll()
            under_way = self.running()
            if "pr-up-12-brief" in under_way:
                break
            for run in under_way:
                self.end(run)
        self.end("pr-up-12-brief", status=1)   # the provider ended its turn: the run did not end by itself
        code, held, err = self.queue("hold", "pr-up-12-brief", "--policy", "provider-filter-stop",
                                     "--reason", "its domain run was stopped by the provider's filter after 110 steps")
        self.assertEqual((code, held["hold"]["policy"]), (0, "provider-filter-stop"), err)
        self.drain()
        state = self.named(parent)["rounds"]["1"]
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"held-by-policy": 1, "reported": 1})
        outcome = next(m for m in receipt["members"] if m["slot"] == "beta--original")["outcome"]
        self.assertEqual((outcome["state"], outcome["policy"]), ("held-by-policy", "provider-filter-stop"))
        self.assertTrue(outcome["why"].startswith("held by policy after a provider filter stop: its domain run was stopped"))
        # What its session was given is on record by digest, with what the wording checks name in it and no text:
        # the stopped cases and the others can be compared on it, and the material is never tried again.
        brief = self.named("pr-up-12-brief")["copy"]
        self.assertEqual([(row["path"], row["sha256"], row["named"]) for row in outcome["given"]],
                         [(brief, hashlib.sha256((self.root / brief).read_bytes()).hexdigest(), {})])
        summary = (self.root / state["summary"]).read_text()
        self.assertIn("**Held by policy.** Not blocked cases", summary)
        self.assertIn("neither retried nor rerouted", summary)
        self.assertNotIn("**Blockers returned to you.**", summary, "it is not listed as a blocked case")
        told = self.prompts[parent][-1]
        self.assertIn("1 of its memberships is held by policy after a provider filter stop", told)
        self.assertIn("a reassessment of the same material is not declared", told)
        code, _, err = self.queue("release", "pr-up-12-brief")
        self.assertEqual(code, 1)
        self.assertIn("held by policy after a provider filter stop", err)
        code, text, _ = self.queue("list")
        self.assertIn("it is held by policy, and is neither retried nor rerouted", text)
        self.assertEqual(self.queue("hold", "pr-up-11", "--policy", "because")[0], 1, "a policy is one the queue knows, with what happened")
        # In the receipt it stands apart from the blockers, and the queue's log counts the two apart.
        self.assertEqual(([row["slot"] for row in receipt["heldByPolicy"]], receipt["blockers"]), (["beta--original"], []))
        settled = self.logged("settled")[-1]
        self.assertEqual((settled["heldByPolicy"], settled["blockers"]), (1, 0))
        # What the brief was told is held to: a reassessment of that slot is refused when it is declared. With a
        # member's own settings it would be the reroute to another client that the policy rules out.
        code, _, err = self.queue("delegate", self.declaration(parent, "2", [position(
            "beta-again", 12, settings={"domain": dict(zip(("client", "model", "effort"), FABLE))},
            members=[{"assessment": "second", "attempt": "reassessment", "of": {"round": "1", "slot": "beta--original"},
                      "reason": "try it on another model"}])], requires=[{"round": "1"}]))
        self.assertEqual(code, 1)
        self.assertIn("repeats beta--original of round 1, which is held by policy after a provider filter stop", err)
        self.assertIn("No reassessment of the same material is declared", err)
        self.assertNotIn("staged", self.named(parent))

    def test_a_blocker_that_an_older_queue_file_holds_with_an_absolute_path_reaches_the_rounds_results_naming_no_home(self):
        # Round 1 of the concurrency library quoted a failing command's absolute path from the blocker into its
        # results, its summary and the log (2026-12-05). A blocker is made portable where it is set aside; one that
        # the queue's file already held as the command printed it is made so again on its way into the round's record.
        said = (f"single_run.py notes pr-up-12-setup: single_run.py: {self.root}/llm-dlc/loops/pr-up-12-setup.md has no `## Setup record` "
                f"section; {self.root}/llm-dlc/loops/pr-up-12.md names it")
        put = brief_queue.dead_letter.put

        def as_before_the_rule(root, data, entry, blocker, **more):
            mark = put(root, data, entry, blocker, **more)
            mark["blocker"] = {**mark["blocker"], "why": said}
            return mark
        parent = self.product("campaign-brief.md")
        self.poll()
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.refuse_step["pr-up-12", "brief"] = "the brief names no pull request of its list"
        with mock.patch.object(brief_queue.dead_letter, "put", as_before_the_rule):
            self.hand_off(parent)
            self.drain()
        self.assertEqual(self.named("pr-up-12")["deadLetter"]["blocker"]["why"], said, "the queue's file, as an older one holds it")
        state = self.named(parent)["rounds"]["1"]
        results, summary = (self.root / state["results"]).read_text(), (self.root / state["summary"]).read_text()
        clean = "single_run.py: llm-dlc/loops/pr-up-12-setup.md has no `## Setup record` section; llm-dlc/loops/pr-up-12.md names it"
        self.assertIn(clean, json.loads(results)["blockers"][0]["why"])
        self.assertIn(clean, summary)
        for text in (results, summary, brief_queue.queue_state.journal_bytes(self.root).decode()):
            self.assertNotIn(str(self.root), text)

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
        before = ((self.root / brief_queue.QUEUE).read_bytes(), brief_queue.queue_state.journal_bytes(self.root), dict(self.line_files), len(self.commits))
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
        after = ((self.root / brief_queue.QUEUE).read_bytes(), brief_queue.queue_state.journal_bytes(self.root), dict(self.line_files), len(self.commits))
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


class WhoWorksAMember(Campaign):
    """What a released member is started with (item 11 of in-the-loop-round-workflow-fixes): on 2026-12-06 the user
    routed concurrency transfer-10's proofs to Fable at xhigh, and the setting reached the brief's own run alone; each
    member had its kind's defaults until the watcher ran `set` on it by hand between two of its phases."""

    def test_a_released_member_takes_its_familys_settings_its_rounds_and_its_positions_with_no_hand_step(self):
        parent = self.product("campaign-brief.md")
        alone = self.standalone(21)
        self.poll()
        self.fable(parent)
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12, settings={"domain": {"effort": "max"}})],
                      settings={"setup": {"effort": "low"}})
        self.hand_off(parent)
        self.drain()
        self.assertEqual((self.began("pr-up-11-generate")["with"], self.began("pr-up-11-brief")["with"]), (FABLE, FABLE))
        self.assertEqual((self.began("pr-up-12-generate")["with"], self.began("pr-up-12-brief")["with"]), (FABLE, (*FABLE[:2], "max")),
                         "a position's own setting stands over the family's")
        self.assertEqual({self.began(run)["with"][2] for run in ("pr-up-11-brief-setup", "pr-up-12-brief-setup")}, {"low"}, "the round's own")
        self.assertEqual([c for c in self.commits if "Change the settings of pr-up" in c[1]], [], "no `set` was run on a member")
        self.assertEqual(self.named(parent)["rounds"]["1"]["state"], "sealed")
        member = self.named("pr-up-12-brief")["member"]
        self.assertEqual((member["settings"]["domain"], member["settingsFrom"]["domain"]["effort"], member["settingsFrom"]["domain"]["model"]),
                         ({"client": "claude", "model": "claude-fable-5-2", "effort": "max", "session": "fresh"}, "the round's declaration",
                          f"the family {parent}"))
        record = json.loads((self.root / round_handoff.member_path(parent, "1", "beta--original")).read_text())
        self.assertEqual((record["settings"], record["admitted"]["settings"]["domain"]["effort"], record["admitted"]["settings"]["generate"]["generate"]),
                         ({"setup": {"effort": "low"}, "domain": {"effort": "max"}}, "max", "claude-fable-5-2"))
        code, listed, _ = self.queue("list", "--json")
        self.assertEqual(next(row for row in listed["queue"] if row["name"] == "pr-up-12-brief")["member"]["settings"]["domain"]["effort"], "max")
        # The pull-requests kind's own defaults are where they were: a case submitted by itself is started with them.
        self.hand_off(parent, "stop")
        self.drain()
        self.assertNotEqual(self.began(alone + "-generate")["with"], FABLE)
        self.assertEqual(self.began(alone + "-brief")["with"], self.began(alone + "-brief")["with"])

    def test_the_resolved_settings_show_while_the_round_is_out_and_a_member_never_starts_on_others(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent)
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        code, rows, _ = self.queue("rounds", parent, "--json")
        self.assertEqual(rows[0]["awaiting"]["positions"][0]["settings"]["generate"], dict(zip(("client", "model", "effort"), FABLE)))
        self.assertIn("generate claude claude-fable-5-2 xhigh", self.queue("rounds", parent)[1])
        for _ in range(8):   # to the point where its domain phase is next
            for run in self.running():
                self.end(run)
            self.poll()
            if any(e["name"] == "pr-up-11-brief" and "setup-start" in e["done"] for e in self.data()["entries"]):
                break
        with brief_queue.locked(self.root) as data:   # a change nothing records: a default that moved under it, an edit by hand
            next(e for e in data["entries"] if e["name"] == "pr-up-11-brief")["settings"]["model"] = "another-model"
        for run in self.running():
            self.end(run)
        said = (self.poll().get("blocked") or {}).get("pr-up-11-brief")   # its setup lands, and its domain phase is due
        self.assertIn("would start its domain phase on other settings than its membership resolved (domain.model: 'another-model', resolved 'claude-fable-5-2')",
                      str(said))
        self.assertNotIn(("pr-up-11-brief", "domain-start"), self.case_steps)
        # `set` is the change that is on record: the member's resolved settings follow it, and say who made it.
        code, _, err = self.queue("set", "pr-up-11-brief", "model=another-model", "effort=low")
        self.assertEqual(code, 0, err)
        member = self.named("pr-up-11-brief")["member"]
        self.assertEqual((member["settings"]["domain"]["model"], member["settings"]["domain"]["effort"]), ("another-model", "low"))
        self.assertIn("`set` by", member["settingsFrom"]["domain"]["effort"])
        self.drain()
        self.assertEqual(self.began("pr-up-11-brief")["with"], ("claude", "another-model", "low"))

    def test_member_settings_say_exactly_what_is_wrong_with_them(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        for bad, said in (({"proof": {"model": "m"}}, "has the phases generate, setup, domain"), ({"setup": {"client": "codex"}}, "the setup phase has the settings model, effort"),
                          ({"domain": {"client": "someone"}}, "domain.client is one of claude, codex"), ({"domain": {"session": "previous"}}, "domain.session is `fresh`"),
                          ({"domain": {"model": ""}}, "domain.model is a text")):
            code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11)], settings=bad))
            self.assertEqual(code, 1, bad)
            self.assertIn(said, err)
        code, _, err = self.queue("delegate", self.declaration(parent, "1", [position("alpha", 11, settings={"domain": {"session": "family"}},
                                                                                           members=[{"view": "v", "assessment": "a"}])],
                                                                 views={"v": {"mode": "blind", "snapshot": "c" * 40, "assets": []}}))
        self.assertEqual(code, 1)
        self.assertIn("is assisted, and is labelled so: it cannot be `blind`", err)
        for bad, said in ((("families", "set", parent, "members.domain.client=someone"), "domain.client is one of"),
                          (("families", "set", parent, "members.setup.client=codex"), "the setup phase has the settings"),
                          (("families", "set", parent, "members.domain=codex"), "members.PHASE.FIELD=VALUE")):
            code, _, err = self.queue(*bad)
            self.assertEqual(code, 1, bad)
            self.assertIn(said, err)
        self.fable(parent, "members.setup.effort=low")
        self.assertEqual(self.queue("families", "set", parent, "members.setup.effort=")[0], 0)
        self.assertEqual(sorted(self.data()["families"]["settings"][parent]["members"]), ["domain", "generate"], "an empty value takes a setting back")
        plain = rounds.normalized({"parent": parent, "round": "1", "decision": "d", "positions": [position("alpha", 11)]})
        self.assertNotIn("settings", plain, "a declaration that names none has the digest it always had")

    def test_a_member_whose_settings_cannot_be_given_is_refused_before_anything_is_submitted_for_it(self):
        """Until 2026-12-06 a member's proving session was checked after its entry was made: a refused member's entry
        stayed in the queue as a case of nobody's, and was generated, set up and proved on its kind's defaults. And a
        phase that the family named in part (a client, with its kind's model and effort) failed at its own start."""
        parent = self.product("campaign-brief.md")
        self.poll()
        # A family that names a phase whole is asked at once whether the three go together.
        code, _, err = self.queue("families", "set", parent, "members.domain.client=claude", "members.domain.model=gpt-6.2-astra", "members.domain.effort=max")
        self.assertEqual(code, 1)
        self.assertIn("the domain phase would be worked by claude gpt-6.2-astra at max, and gpt-6.2-astra is not a Claude model", err)
        self.assertNotIn(parent, (self.data()["families"].get("settings") or {}), "nothing was changed")
        self.fable(parent)
        self.delegate(parent, "1", [position("alpha", 11),
                                    position("beta", 12, settings={"generate": {"effort": "ultra"}}),     # Codex's effort, on Claude Code
                                    position("gamma", 13, settings={"domain": {"session": "nobody/claude"}})])
        self.hand_off(parent)
        self.drain()
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        why = {m["slot"]: m["outcome"].get("why", "") for m in receipt["members"]}
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 2, "reported": 1})
        self.assertIn("the generate phase would be worked by claude claude-fable-5-2 at ultra, and 'ultra' is an effort of Codex's alone", why["beta--original"])
        self.assertIn("no proving session nobody/claude is on record", why["gamma--original"])
        # Nothing was submitted for either, so no entry is left to be worked on its kind's defaults.
        self.assertEqual(sorted(self.submitted_inputs), ["alpha--original"])
        self.assertEqual([e["name"] for e in brief_queue.dead_letter.everywhere(self.data()) if e["name"].startswith(("pr-up-12", "pr-up-13"))], [])
        self.assertEqual({row["run"].rsplit("-", 1)[0] for row in self.case_starts if row["stage"] == "generate"}, {"pr-up-11"})

    def test_an_entry_the_release_made_for_a_member_that_is_then_refused_leaves_the_queue(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent)
        self.delegate(parent, "1", [position("alpha", 11), position("gamma", 13, settings={"domain": {"session": "nobody/claude"}})])
        # The check before the submission is taken out: what it would have refused is refused when the entry is bound.
        with mock.patch.object(round_handoff, "settings_refusal", lambda *a: None):
            self.hand_off(parent)
        made = self.named("pr-up-13")
        self.assertEqual((made["state"], made.get("member")), ("removed", None))
        self.assertIn("refused: no proving session nobody/claude is on record", made["disposition"])
        self.drain()
        self.assertEqual([row["run"] for row in self.case_starts if row["run"].startswith("pr-up-13")], [], "nothing of it ran")
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 1, "reported": 1})

    def test_a_member_whose_view_narrows_its_checkout_shares_no_proving_session_whoever_names_one(self):
        """A proving session has one checkout and remembers the cases it worked. Until 2026-12-06 a `blind` member
        was refused only when its own round named the session: the family's settings gave it one unseen."""
        parent = self.product("campaign-brief.md")
        self.poll()
        views = {"hidden": {"mode": "blind", "snapshot": "c" * 40, "assets": [], "narrow": True},
                 "given": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": [], "narrow": True}}
        # Named by the round or the position: refused when it is declared, for any view that narrows its checkout.
        code, _, err = self.queue("delegate", self.declaration(parent, "1", [position(
            "alpha", 11, settings={"domain": {"session": "family"}}, members=[{"view": "given", "assessment": "a"}])], views={"given": views["given"]}))
        self.assertEqual(code, 1)
        self.assertIn("works under the view given, which is `assisted-assets`", err)
        self.assertIn("is not narrowed to a view", err)
        # Named by the family alone: the member works in a session of its own, and its record says why.
        self.fable(parent, "members.domain.session=family")
        self.snapshots["c" * 40] = dict(self.line_files)
        self.delegate(parent, "1", [position("alpha", 11, members=[{"view": "hidden", "assessment": "a"}]), position("beta", 12)], views={"hidden": views["hidden"]})
        self.hand_off(parent)
        blind, shared = self.named("pr-up-11-a")["member"], self.named("pr-up-12")["member"]
        self.assertEqual((blind["settings"]["domain"]["session"], blind.get("proving"), blind.get("label")), ("fresh", None, None))
        self.assertIn("its view hidden is `blind`: a session of its own", blind["settingsFrom"]["domain"]["session"])
        self.assertEqual((shared["settings"]["domain"]["session"], shared["proving"]), ("family", f"{parent}/claude"))
        record = json.loads((self.root / round_handoff.member_path(parent, "1", "alpha--a")).read_text())
        self.assertEqual((record["requested"]["mode"], record.get("label"), record.get("provingSession")), ("blind", None, None))
        # And a round that names it for a narrowed member all the same is refused when the member is resolved.
        declaration = rounds.normalized(json.loads(self.declaration(parent, "9", [position("alpha", 11, members=[{"view": "hidden", "assessment": "a"}])],
                                                                    views={"hidden": views["hidden"]}).read_text()))
        member = {**rounds.memberships(declaration)[0], "settings": {"domain": {"session": "family"}}}
        with self.assertRaisesRegex(families.Problem, "its round names the proving session `family` for it"):
            round_handoff.resolve_member(brief_queue, self.data(), round_handoff.prospective(brief_queue, self.data()), parent, member,
                                         declaration["views"]["hidden"])

    def test_a_member_under_a_view_that_does_not_narrow_may_share_a_proving_session_and_a_blind_one_still_shares_none(self):
        """Since 2026-12-06 a view hides nothing unless it asks to (`narrow: true`): the session's one checkout is what
        every member under such a view is shown anyway (in-the-loop-forked-proving-sessions, item 8). A `blind`
        member shares none whether its view narrows or not: the session knows the cases before it."""
        parent = self.product("campaign-brief.md")
        self.poll()
        hint = "verification/projects/made/up/hints.md"
        (self.root / hint).parent.mkdir(parents=True, exist_ok=True)
        (self.root / hint).write_text("try the epoch observer first\n")
        self.land("the project's hint", [hint])
        named = [{"path": hint, "sha256": hashlib.sha256(b"try the epoch observer first\n").hexdigest(), "role": "hint"}]
        views = {"given": {"mode": "assisted-assets", "snapshot": "c" * 40, "assets": named}, "hidden": {"mode": "blind", "snapshot": "c" * 40},
                 "named": {"mode": "ordinary", "assets": named}}
        self.fable(parent, "members.domain.session=family")
        # alpha's own position names the session, gamma's and delta's are given it by the family's settings, and beta is blind.
        self.delegate(parent, "1", [position("alpha", 11, settings={"domain": {"session": "family"}}, members=[{"view": "given", "assessment": "a"}]),
                                    position("beta", 12, members=[{"view": "hidden", "assessment": "b"}]),
                                    position("gamma", 13, members=[{"view": "given", "assessment": "c"}]),
                                    position("delta", 14, members=[{"view": "named", "assessment": "d"}])], views=views)
        out = self.hand_off(parent)
        self.assertEqual([r.get("refused") for r in out["released"]], [None] * 4)
        key = f"{parent}/claude"
        alpha, beta, gamma, delta = (self.named(f"pr-up-{n}-{k}")["member"] for n, k in ((11, "a"), (12, "b"), (13, "c"), (14, "d")))
        self.assertEqual([(m["settings"]["domain"]["session"], m.get("proving"), m.get("label")) for m in (alpha, gamma, delta)], [("family", key, "assisted")] * 3)
        self.assertEqual((alpha["settingsFrom"]["domain"]["session"], gamma["settingsFrom"]["domain"]["session"]), ("the round's declaration", f"the family {parent}"))
        self.assertEqual((beta["settings"]["domain"]["session"], beta.get("proving"), beta.get("label")), ("fresh", None, None))
        self.assertIn("its view hidden is `blind`: a session of its own", beta["settingsFrom"]["domain"]["session"])
        record = json.loads((self.root / round_handoff.member_path(parent, "1", "alpha--a")).read_text())
        self.assertEqual((record["requested"]["mode"], record["label"], record["provingSession"], "narrow" in record["view"]), ("assisted-assets", "assisted", key, False))
        self.drain()
        turns = {row["run"]: row for row in self.case_starts if row["stage"] == "domain"}
        shared = [turns[f"pr-up-{n}-{k}-brief"] for n, k in ((11, "a"), (13, "c"), (14, "d"))]
        self.assertEqual((len({row["session"] for row in shared}), len({row["workspace"] for row in shared}), sorted(row["fresh"] for row in shared)),
                         (1, 1, [False, False, True]), "three turns of the family's one session, in its one checkout")
        self.assertNotIn(turns["pr-up-12-b-brief"]["session"], {row["session"] for row in shared}, "the blind member worked in a session of its own")
        self.assertEqual(self.views_given, {}, "and no run of the round was given a list of what to hide")
        # A round that names a session for a blind member all the same is refused when the member is resolved, in its own words.
        declaration = rounds.normalized(json.loads(self.declaration(parent, "9", [position("alpha", 11, members=[{"view": "hidden", "assessment": "z"}])],
                                                                    views={"hidden": views["hidden"]}).read_text()))
        member = {**rounds.memberships(declaration)[0], "settings": {"domain": {"session": "family"}}}
        with self.assertRaisesRegex(families.Problem, "a session that is shared knows the cases before it, and a blind member works in one of its own"):
            round_handoff.resolve_member(brief_queue, self.data(), round_handoff.prospective(brief_queue, self.data()), parent, member,
                                         declaration["views"]["hidden"])

    def test_a_member_of_a_proving_session_is_not_given_another_client_by_a_set(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", [position("alpha", 11)])
        self.hand_off(parent)
        before = self.named("pr-up-11")
        code, _, err = self.queue("set", "pr-up-11", "client=codex", "model=gpt-6.2-astra", "effort=max")
        self.assertEqual(code, 1)
        self.assertIn(f"takes its turn in the proving session {parent}/claude, which is claude's", err)
        self.assertEqual(self.named("pr-up-11"), before, "nothing of it was changed")
        self.assertEqual(self.queue("set", "pr-up-11", "effort=high")[0], 0, "its model and effort are changed as any member's")
        self.assertEqual(self.named("pr-up-11")["member"]["settings"]["domain"]["effort"], "high")


class OneProvingSessionForAFamilysCases(Campaign):
    """Item 12 (VF-122): the proof (domain) runs of a family's cases go to one long proving session for each client,
    one turn at a time, each case with its own record."""

    def proving_runs(self) -> list[str]:
        return [run for e in self.data()["entries"] if (e.get("member") or {}).get("proving") and "domain-start" in e["done"]
                for run in [e["runs"].get("domain")] if run and single_run.Run(self.root, run).running()]

    def work(self, stop_at=None, limit: int = 80):
        """Drain as the watcher's wait does, checking at each poll that a proving session has one turn at a time."""
        most, waited = 0, []
        for _ in range(limit):
            report = self.poll()
            waited += [why for why in (report.get("blocked") or {}).values() if "waits in the inbox of the proving session" in str(why)]
            most = max(most, len(self.proving_runs()))
            if stop_at and (found := stop_at()):
                return most, waited, found
            under_way = self.running()
            for run in under_way:
                self.end(run)
            if not under_way and not report.get("startedRuns") and not report.get("steps") and not report.get("released") \
                    and not report.get("settledRounds") and "started" not in report:
                return most, waited, None
        self.fail("the queue did not come to rest")

    def test_two_members_whose_domain_phases_name_one_session_are_its_turns_one_after_the_other(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        most, waited, _ = self.work()
        key = f"{parent}/claude"
        first, second = [row for row in self.case_starts if row["stage"] == "domain"]
        self.assertEqual((most, bool(waited)), (1, True), "never two turns of the session at once: the second case waited in its inbox")
        self.assertIn(f"waits in the inbox of the proving session {key}", waited[0])
        self.assertEqual((first["fresh"], second["fresh"], second["session"], second["workspace"], first["workspace"].startswith("proof-line-proving-")),
                         (True, False, first["session"], first["workspace"], True), "the second case started no session: it is the next turn of the first one's")
        self.assertEqual(len({row["workspace"] for row in self.case_starts if row["stage"] != "domain"}), 2, "generation and setup stay each case's own")
        self.assertEqual({first["with"], second["with"]}, {FABLE})
        # Each case keeps its own record: its own run, its own review, its own row of the round's one receipt.
        state = self.named(parent)["rounds"]["1"]
        receipt = json.loads((self.root / state["results"]).read_text())
        self.assertEqual((receipt["denominator"]["byOutcome"], [m["outcome"]["effective"]["runs"]["domain"]["run"] for m in receipt["members"]],
                          [(m["label"], m["provingSession"]) for m in receipt["members"]]),
                         ({"reported": 2}, ["pr-up-11-brief", "pr-up-12-brief"], [("assisted", key)] * 2))
        self.assertEqual({m["outcome"]["effective"]["runs"]["domain"]["session"] for m in receipt["members"]}, {first["session"]})
        self.assertEqual([m["outcome"]["evidence"]["review"] for m in receipt["members"]],
                         [self.case_folder(11, None) + "/review.json", self.case_folder(12, None) + "/review.json"])
        code, listed, _ = self.queue("list", "--json")
        session = listed["provingSessions"][0]
        self.assertEqual((session["key"], session["session"], session["turns"], len(session["cases"]), session["inbox"]), (key, first["session"], 2, 2, []))
        record = json.loads((self.root / round_handoff.member_path(parent, "1", "beta--original")).read_text())
        self.assertEqual((record["label"], record["provingSession"], record["admitted"]["settings"]["domain"]["session"]), ("assisted", key, key))

    def test_a_flag_closes_the_session_and_the_cases_that_wait_go_on_in_a_new_one_from_their_own_records(self):
        """A flagged session is not continued (VF-046). The stopped case is held by policy, with no retry and no other
        model; the session's other cases are not held with it."""
        parent = self.product("campaign-brief.md")
        self.poll()
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12)])
        self.hand_off(parent)
        _, _, stopped = self.work(stop_at=lambda: next(iter(self.proving_runs()), None))
        other = "pr-up-12-brief" if stopped == "pr-up-11-brief" else "pr-up-11-brief"
        self.end(stopped, status=1)
        code, held, err = self.queue("hold", stopped, "--policy", "provider-filter-stop", "--reason", "its turn was stopped by the provider's filter")
        self.assertEqual(code, 0, err)
        key = f"{parent}/claude"
        flagged = self.began(stopped)["session"]
        self.assertEqual((held["provingSessionClosed"]["key"], held["provingSessionClosed"]["session"]), (key, flagged))
        self.assertEqual((held["provingSessionClosed"]["workspace"], held["provingSessionClosed"]["nextWorkspace"]),
                         (self.began(stopped)["workspace"], self.began(stopped)["workspace"] + "-g1"))
        most, _, _ = self.work()
        after = self.began(other)
        self.assertEqual((most, after["fresh"], after["session"] != flagged, after["workspace"]), (1, True, True, self.began(stopped)["workspace"] + "-g1"),
                         "the case that waited began a new session, in a workspace that holds nothing of the flagged turn")
        rec = self.data()["proving"][key]
        self.assertEqual((rec["workspace"], rec["generation"], rec["leftBehind"]), (after["workspace"], 1, [stopped]))
        self.assertEqual((rec["session"], [(r["from"], r["to"]) for r in rec["replaced"]], rec["flags"][0]["entry"]),
                         (after["session"], [(flagged, after["session"])], stopped))
        self.assertIn("the provider flagged the session", rec["replaced"][0]["why"])
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"held-by-policy": 1, "reported": 1})
        self.assertEqual([row["action"] for row in self.logged("proving-session-closed")], ["proving-session-closed"])

    def first_turn(self, parent: str, *positions: dict) -> tuple[str, str | None]:
        """A round of PARENT whose cases share the family's session, up to its first turn: the case that has it, and
        the other one of two."""
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", list(positions))
        self.hand_off(parent)
        _, _, first = self.work(stop_at=lambda: next(iter(self.proving_runs()), None))
        names = [f"pr-up-{p['url'].rsplit('/', 1)[1]}-brief" for p in positions]
        return first, next((n for n in names if n != first), None)

    def domain_starts(self, name: str) -> list[dict]:
        return [row for row in self.case_starts if row["run"] == name and row["stage"] == "domain"]

    def test_a_case_set_aside_with_its_turn_not_landed_keeps_the_session_until_it_is_taken_off_and_the_next_starts_apart(self):
        """Until 2026-12-06 only the queue's own entries were asked who has the turn: a case whose landing was refused
        left for the dead-letter list, and the next case was started over its unlanded work, in its session."""
        parent = self.product("campaign-brief.md")
        self.poll()
        first, other = self.first_turn(parent, position("alpha", 11), position("beta", 12))
        self.refuse_step[first, "domain-land"] = "the landing writes outside its case (made up)"
        self.end(first)
        _, waited, _ = self.work()
        key = f"{parent}/claude"
        self.assertEqual((self.named(first)["deadLetter"]["blocker"]["kind"], self.named(first)["done"][-1]), ("land", "domain-start"))
        self.assertEqual(self.domain_starts(other), [], "the session is not given another turn over work that may still land")
        self.assertIn(f"waits in the inbox of the proving session {key}: the turn of {first} has not landed, and {first} is set aside "
                      f"(the landing writes outside its case (made up))", waited[-1])
        # `rounds` and `list` say it, and the family does not read as able to go on.
        code, rows, _ = self.queue("rounds", parent, "--json")
        self.assertIn(f"{first} is set aside", next(p for p in rows[0]["awaiting"]["positions"] if p["entry"] == other)["inbox"])
        self.assertIn(f"the turn of {first} has not landed", self.queue("rounds", parent)[1])
        session = self.queue("list", "--json")[1]["provingSessions"][0]
        self.assertEqual((session["turn"]["entry"], session["turn"]["setAside"], session["inbox"]),
                         (first, "the landing writes outside its case (made up)", [other]))
        self.assertEqual(families.stand(self.root, self.data(), self.named(other), brief_queue), "prerequisite")
        # Taken off the queue, its turn will never land: the next case starts a new session in a fresh workspace.
        code, _, err = self.queue("remove", first, "--generation", self.named(first)["generation"], "--run", first)
        self.assertEqual(code, 0, err)
        most, _, _ = self.work()
        before, after = self.began(first), self.domain_starts(other)[0]
        self.assertEqual((most, after["fresh"], after["session"] != before["session"], after["workspace"]), (1, True, True, before["workspace"] + "-g1"))
        rec = self.data()["proving"][key]
        self.assertIn(f"left its work in the session's workspace ({first}: it was taken off the queue)", rec["replaced"][0]["why"])
        self.assertEqual(self.logged("proving-session-closed")[0]["workspace"], before["workspace"])
        receipt = json.loads((self.root / self.named(parent)["rounds"]["1"]["results"]).read_text())
        self.assertEqual(receipt["denominator"]["byOutcome"], {"reported": 1, "withdrawn": 1})

    def test_a_turn_that_was_held_before_its_stop_was_known_for_a_flag_is_not_continued_by_the_next_case(self):
        """The watcher holds a run that ended badly, and says a moment later that the provider's filter stopped it.
        Between the two the next case was started as a turn of the very session that was then closed as flagged."""
        parent = self.product("campaign-brief.md")
        self.poll()
        first, other = self.first_turn(parent, position("alpha", 11), position("beta", 12))
        self.end(first, status=1)
        self.work()
        self.assertEqual(self.queue("hold", first, "--reason", "the watcher reads how it ended")[0], 0)
        self.work()
        self.assertEqual(self.domain_starts(other), [], "held with its turn not landed: the session waits for a word on it")
        code, held, err = self.queue("hold", first, "--policy", "provider-filter-stop", "--reason", "the provider's filter stopped its turn")
        self.assertEqual((code, held["provingSessionClosed"]["session"]), (0, self.began(first)["session"]), err)
        most, _, _ = self.work()
        after = self.domain_starts(other)[0]
        self.assertEqual((most, after["fresh"], after["session"] != self.began(first)["session"], after["workspace"]),
                         (1, True, True, held["provingSessionClosed"]["nextWorkspace"]))

    def test_a_case_sealed_with_its_round_while_set_aside_leaves_its_workspace_to_no_later_case(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        first, _ = self.first_turn(parent, position("alpha", 11))
        self.refuse_step[first, "domain-land"] = "the landing writes outside its case (made up)"
        self.end(first)
        self.drain()
        self.assertEqual(self.named(parent)["rounds"]["1"]["state"], "sealed", "it is the round's blocker, returned to the brief")
        self.delegate(parent, "2", [position("beta", 12)], requires=[{"round": "1"}])
        self.hand_off(parent)
        self.work()
        before, after = self.began(first), self.began("pr-up-12-brief")
        self.assertEqual((after["fresh"], after["session"] != before["session"], after["workspace"]), (True, True, before["workspace"] + "-g1"))
        self.assertIn(f"{first}: round 1 of {parent} was sealed with it set aside", self.data()["proving"][f"{parent}/claude"]["replaced"][0]["why"])

    def test_a_family_whose_cases_wait_for_a_turn_that_waits_for_a_person_gives_its_turn_up(self):
        """Until 2026-12-06 a case in a proving session's inbox read as `startable`: its family kept the turn, with
        nothing of it able to go on, and the family behind it was not started."""
        parent = self.product("campaign-brief.md")
        self.poll()
        alone = self.standalone(21)
        first, other = self.first_turn(parent, position("alpha", 11), position("beta", 12))
        for _ in range(12):   # the other case comes to its domain phase, and waits for the turn
            for run in self.running():
                if run != first:
                    self.end(run)
            self.poll()
            if "notes" in self.named(other)["done"]:
                break
        self.end(first, status=1)   # the turn did not end well: the watcher's
        for _ in range(4):
            self.poll()
        by = families.standing(self.root, self.data(), parent, brief_queue)["by"]
        self.assertEqual((by.get("watcher"), by.get("prerequisite"), by.get("startable")), ([first], [other], None))
        self.assertEqual(self.data()["families"]["active"], families.BAU)
        self.assertTrue(any(row["run"].startswith(alone) for row in self.case_starts), "the family behind it was started")
        self.assertEqual(self.domain_starts(other), [])

    def test_a_first_turn_that_a_cut_off_next_started_is_the_keys_session_all_the_same(self):
        """A `next` cut off after it started a key's first turn and before the queue recorded the step: the step then
        finds the run there and names no session. The turn was recorded with none, and the next case started a second
        new session beside the one that had done the work."""
        parent = self.product("campaign-brief.md")
        self.poll()
        inner = self.case_step

        def step(root, data, e, s, due, finished):
            if due == "domain-start" and brief_queue.run_state(root, e["runs"].get("domain") or e["name"]) != "none":
                e["runs"]["domain"] = e["runs"].get("domain") or e["name"]    # brief_queue.step, for a run that is there already
                return None
            return inner(root, data, e, s, due, finished)
        self.case_step = step
        self.fable(parent, "members.domain.session=family")
        self.delegate(parent, "1", [position("alpha", 11), position("beta", 12, after=["alpha"])])
        self.hand_off(parent)
        first, lost, began = "pr-up-11-brief", "aaaaaaaa-0000-4000-8000-00000000cafe", self.tick()
        single_run.Run(self.root, first).update(name=first, session=lost, client="claude", model="m", legs=[{"started": began, "first": "the prompt"}],
                                                loop={"pid": os.getpid(), "started": began})
        self.transcript(lost).parent.mkdir(parents=True, exist_ok=True)
        self.transcript(lost).write_text("{}\n")
        self.work()
        rec = self.data()["proving"][f"{parent}/claude"]
        self.assertEqual([(turn["entry"], turn["session"]) for turn in rec["turns"]], [(first, lost), ("pr-up-12-brief", lost)])
        second = self.began("pr-up-12-brief")
        self.assertEqual((second["fresh"], second["session"], rec["session"]), (False, lost, lost), "the second case is the session's next turn")

    def test_a_later_family_goes_on_in_a_session_that_was_kept_by_its_key_and_a_key_nobody_keeps_is_refused(self):
        one = self.product("campaign-brief.md")
        self.poll()
        self.fable(one, "members.domain.session=family")
        self.delegate(one, "1", [position("alpha", 11)])
        self.hand_off(one)
        self.work()
        kept = self.began("pr-up-11-brief")["session"]
        self.hand_off(one, "stop")
        two = self.add("other-brief.md", "kind=product")["name"]
        self.poll()
        self.fable(two)
        self.delegate(two, "1", [position("beta", 12, settings={"domain": {"session": f"{one}/claude"}}),
                                 position("gamma", 13, settings={"domain": {"session": "nobody/claude"}}),
                                 position("delta", 14, settings={"domain": {"session": f"{one}/claude", "client": "codex"}})])
        self.hand_off(two)
        self.work()
        self.assertEqual((self.began("pr-up-12-brief")["session"], self.began("pr-up-12-brief")["fresh"]), (kept, False))
        receipt = json.loads((self.root / self.named(two)["rounds"]["1"]["results"]).read_text())
        why = {m["slot"]: m["outcome"].get("why", "") for m in receipt["members"]}
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 2, "reported": 1})
        self.assertIn("no proving session nobody/claude is on record", why["gamma--original"])
        self.assertIn("a session is continued by the client that keeps it", why["delta--original"])



class WhatTheRecordsOfARoundAndOfASessionSay(unittest.TestCase):
    """The rules of rounds.py, proving.py and single_run.py that need no queue: on data of this test's own."""

    HELD = {"name": "pr-x-brief", "state": "domain", "budgetStop": {"why": "the spend limit was reached", "at": "t1", "before": "setup-start"},
            "deadLetter": {"blocker": {"kind": "policy", "policy": "provider-filter-stop", "stage": "domain",
                                       "why": "the provider's filter stopped its domain run"}}}

    class Facts:
        @staticmethod
        def stopped(entry):
            return (entry.get("budgetStop") or {}).get("why")

        @staticmethod
        def reported(entry):
            return None

    def test_a_member_the_budget_stopped_and_a_filter_stopped_later_is_held_by_policy(self):
        """A member the budget stopped goes on when the limit allows. One that a provider's filter then stopped was
        sealed as `budget-stopped`, with the note that it goes on as an ordinary case: it does not."""
        outcome = rounds.outcome_of({"operation": "delegate"}, self.HELD, "deadLetter", self.Facts)
        self.assertEqual((outcome["state"], outcome["policy"]), ("held-by-policy", "provider-filter-stop"))
        self.assertTrue(outcome["why"].startswith("held by policy after a provider filter stop: the provider's filter stopped"))
        # A budget stop alone, and a blocker of another kind beside one, read as before.
        alone = {k: v for k, v in self.HELD.items() if k != "deadLetter"}
        self.assertEqual(rounds.outcome_of({"operation": "delegate"}, alone, "entries", self.Facts)["state"], "budget-stopped")
        blocked = {**alone, "deadLetter": {"blocker": {"kind": "land", "why": "refused"}}}
        self.assertEqual(rounds.outcome_of({"operation": "delegate"}, blocked, "deadLetter", self.Facts)["state"], "budget-stopped")

    def test_a_receipt_lists_what_is_held_by_policy_apart_from_its_blockers_and_one_from_before_reads_the_same(self):
        declaration = rounds.normalized({"parent": "campaign", "round": "1", "decision": "d", "positions": [
            position("alpha", 11), position("beta", 12), position("gamma", 13)]})
        outcomes = {"alpha--original": {"state": "reported", "evidence": {"review": "r/review.json", "commit": "c" * 40}},
                    "beta--original": {"state": "blocked", "blocker": "land", "why": "its landing was refused"},
                    "gamma--original": rounds.outcome_of({"operation": "delegate"}, self.HELD, "deadLetter", self.Facts)}
        receipt = rounds.results(declaration, {}, outcomes, family="campaign", at="t2", line="line-1")
        self.assertEqual(([b["slot"] for b in receipt["blockers"]], [b["slot"] for b in receipt["heldByPolicy"]]),
                         (["beta--original"], ["gamma--original"]))
        text = rounds.summary_text(receipt, "results/seal.json")
        held, back = text.index("**Held by policy.**"), text.index("**Blockers returned to you.**")
        self.assertTrue(held < text.index("- gamma--original") < back < text.index("- beta--original"), "each under its own heading")
        self.assertEqual(text.count("- gamma--original"), 1)
        # A receipt sealed before the two lists were apart has both kinds under `blockers`, and no `heldByPolicy`.
        before = {k: v for k, v in receipt.items() if k != "heldByPolicy"}
        before["blockers"] = [*receipt["blockers"], *receipt["heldByPolicy"]]
        self.assertEqual(rounds.summary_text(before, "results/seal.json"), text)
        self.assertEqual(([b["slot"] for b in rounds.blocked(before)], [b["slot"] for b in rounds.policy_held(before)]),
                         (["beta--original"], ["gamma--original"]))
        # A round with no such member has the receipt it always had.
        plain = rounds.results(declaration, {}, {**outcomes, "gamma--original": outcomes["alpha--original"]}, family="campaign", at="t2", line="line-1")
        self.assertNotIn("heldByPolicy", plain)

    def test_where_a_start_differs_from_what_a_membership_resolved_is_said_for_each_phase(self):
        resolved = {"generate": {"client": "claude", "model": "claude-fable-5-2", "effort": "xhigh"}, "setup": {"model": "claude-opus-5-5", "effort": "low"},
                    "domain": {"client": "claude", "model": "claude-fable-5-2", "effort": "max", "session": "family"}}
        same = {"generateClient": "claude", "generate": "claude-fable-5-2", "generateEffort": "xhigh", "setup": "claude-opus-5-5", "setupEffort": "low",
                "client": "claude", "model": "claude-fable-5-2", "effort": "max", "session": "a-session-id"}
        self.assertEqual([rounds.settings_differ(resolved, stage, same) for stage in ("generate", "setup", "domain")], [[], [], []],
                         "the session a turn continues is the dispatcher's own, and is not compared")
        self.assertEqual(rounds.settings_differ(resolved, "generate", {**same, "generateClient": "codex", "generateEffort": "ultra"}),
                         ["generate.client: 'codex', resolved 'claude'", "generate.effort: 'ultra', resolved 'xhigh'"])
        self.assertEqual(rounds.settings_differ(resolved, "generate", {**same, "generate": "gpt-6.2-astra"}), ["generate.model: 'gpt-6.2-astra', resolved 'claude-fable-5-2'"])
        self.assertEqual(rounds.settings_differ(resolved, "setup", {**same, "setup": "another", "setupEffort": "high"}),
                         ["setup.model: 'another', resolved 'claude-opus-5-5'", "setup.effort: 'high', resolved 'low'"])
        self.assertEqual(rounds.settings_differ(None, "setup", same), [], "an entry that is no member, or one released before settings were resolved")

    def test_three_that_do_not_go_together_are_said_for_the_phases_that_name_all_three(self):
        plan = single_run.agent_client.plan
        table = {"generate": {"client": "claude", "model": "claude-fable-5-2", "effort": "ultra"}, "setup": {"model": "gpt-6.2-sol", "effort": "low"},
                 "domain": {"client": "codex", "effort": "max"}}
        said = rounds.triple_problems(table, plan, "claude")
        self.assertEqual(len(said), 2, "the domain phase names no model: it is asked with its kind's, when a member is released")
        self.assertIn("the generate phase would be worked by claude claude-fable-5-2 at ultra, and 'ultra' is an effort of Codex's alone", said[0])
        self.assertIn("the setup phase would be worked by claude gpt-6.2-sol at low", said[1])
        self.assertEqual(len(rounds.triple_problems(table, plan, "claude", {"setup"})), 1)
        self.assertEqual(rounds.triple_problems({"domain": {"client": "codex", "model": "claude-fable-5-2", "effort": "ultra"}}, plan, "claude"), [])

    def session(self) -> dict:
        key = "campaign/claude"
        return {"entries": [{"name": "pr-a-brief", "state": "done", "done": ["domain-start", "domain-land"], "member": {"proving": key}},
                            {"name": "pr-b-brief", "state": "setup", "done": ["setup-start"], "member": {"proving": key}}],
                "proving": {key: {"client": "claude", "family": "campaign", "session": "s-1", "workspace": proving.workspace(key),
                                  "turns": [{"entry": "pr-a-brief", "run": "pr-a-brief", "session": "s-1", "at": "t1"}]}}}

    def test_a_flag_on_a_case_that_had_no_turn_in_the_session_closes_nothing(self):
        """A filter that stops a member's setup or generation stopped a session of the case's own: the family's
        proving session, which the case never had a turn in, goes on."""
        data = self.session()
        before = json.dumps(data, sort_keys=True)
        self.assertIsNone(proving.flagged(data, data["entries"][1], why="its setup was stopped", at="t2"))
        self.assertEqual(json.dumps(data, sort_keys=True), before)
        self.assertIsNone(proving.flagged(data, {"name": "pr-c-brief"}, why="w", at="t2"), "a case with a session of its own")
        # A case that ran in a session that was replaced since is not this session's either.
        data["proving"]["campaign/claude"]["session"] = "s-2"
        self.assertIsNone(proving.flagged(data, data["entries"][0], why="w", at="t2"))
        # The one that did have its turn in it closes it, with its workspace.
        data = self.session()
        closed = proving.flagged(data, data["entries"][0], why="the filter", at="t2")
        rec = data["proving"]["campaign/claude"]
        self.assertEqual((closed["session"], closed["nextWorkspace"], rec.get("session"), proving.workspace_of(data, "campaign/claude")),
                         ("s-1", proving.workspace("campaign/claude", 1), None, proving.workspace("campaign/claude", 1)))

    def test_who_has_the_turn_of_a_session_is_asked_of_the_dead_letter_list_too_and_a_turn_that_will_never_land_is_not_one(self):
        key = "campaign/claude"
        data = self.session()
        aside = {"name": "pr-c-brief", "state": "domain", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {"domain": "pr-c-brief"},
                 "member": {"proving": key, "parent": "campaign", "round": "1", "slot": "c--original"},
                 "deadLetter": {"blocker": {"kind": "land", "why": "its landing was refused"}}}
        data["deadLetter"] = [aside]
        data["proving"][key]["turns"].append({"entry": "pr-c-brief", "run": "pr-c-brief", "session": "s-1", "at": "t2", "workspace": proving.workspace(key)})
        waiting = data["entries"][1]
        self.assertIs(proving.open_turn(data, key), aside)
        self.assertIn("the turn of pr-c-brief has not landed, and pr-c-brief is set aside (its landing was refused)", proving.busy(data, waiting))
        self.assertEqual(proving.left_behind(data, key), [], "it may still return: nothing is closed for it")
        # Sealed with its round, held by policy, or taken off the queue, it will never land: the session is free, and
        # the next turn is prepared by closing it with the workspace that holds the unlanded work.
        for change, why in ((lambda: data["entries"].append({"name": "campaign", "state": "awaiting", "rounds": {"1": {"state": "sealed"}}}),
                             "round 1 of campaign was sealed with it set aside"),
                            (lambda: aside["deadLetter"]["blocker"].update(kind="policy"), "it is held by policy")):
            change()
            self.assertIsNone(proving.open_turn(data, key))
            self.assertIsNone(proving.busy(data, waiting))
            self.assertEqual(proving.left_behind(data, key), [("pr-c-brief", why)])
        closed = proving.prepare(data, key, at="t3")
        self.assertEqual((closed["session"], closed["workspace"], closed["nextWorkspace"]), ("s-1", proving.workspace(key), proving.workspace(key, 1)))
        self.assertIsNone(proving.prepare(data, key, at="t4"), "once: the workspace the next turn is given holds nothing of it")
        self.assertEqual((proving.session_for(data, key), proving.workspace_of(data, key)), (None, proving.workspace(key, 1)))

    def test_the_second_case_of_a_proving_session_passes_the_starts_check_of_whose_workspace_it_is(self):
        """`single_run.py start` keeps a `proof-line-` workspace to the case its marker names. A proving session's
        workspace is named so, and until 2026-12-06 the start of its second case was refused there (`this workspace
        belongs to a different project comparison`), which no test saw: each stood in for the start. Here the real
        start runs up to that check, in a folder of this test's, and is cut off behind it."""
        import argparse
        import subprocess
        import tempfile
        import assembly_records
        import run_common

        class Past(Exception):
            pass

        def past(*a, **k):
            raise Past()

        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        root, folder = tmp / "checkout", tmp / "workspace"
        root.mkdir(), folder.mkdir()
        marker = folder / "verification/.state/assembly-worker"
        case = lambda n: f"verification/projects/made/up/{n}/{PARENT_PIN}-{FIX_PIN}"     # noqa: E731
        at_work = []
        dirty = []
        self.enterContext(mock.patch.object(run_common, "jj", side_effect=lambda *a: subprocess.CompletedProcess(a, 0, stdout="\n".join(dirty))))

        def start(name: str, number: int, workspace: str) -> str:
            a = argparse.Namespace(prompt="prove it", prompt_file=None, continue_file=None, session=None, fork=None, workspace=workspace, brief=None,
                                   client="claude", model=None, effort=None, memory=None, cycles=None)
            setattr(a, "continue", None)
            scope = json.dumps({"case": case(number), "generation": "0" * 64, "producer": name, "family": "campaign"})
            with mock.patch.object(run_common, "nested_run_refusal", lambda what: None), mock.patch.object(run_common, "loops_in", lambda f: list(at_work)), \
                    mock.patch.object(single_run, "workspace_folder", lambda run, ws: (folder, False)), \
                    mock.patch.object(assembly_records, "outputs_text", past), mock.patch.dict(os.environ, {"ITL_PROOF_SCOPE": scope}):
                try:
                    single_run.cmd_start(single_run.Run(root, name), a)
                except Past:
                    return "passed"
                except single_run.Problem as exc:
                    return str(exc)
            return "started"   # never: the start is cut off where it would tell the phase its outputs

        shared = proving.workspace("campaign/claude")
        self.assertEqual(start("pr-up-11-brief", 11, shared), "passed")
        self.assertEqual(start("pr-up-12-brief", 12, shared), "passed", "the next turn of the session, for another case")
        self.assertEqual(json.loads(marker.read_text())["case"], case(12), "the marker is the turn's: its landing is held to it")
        self.assertEqual(start("pr-up-13-brief", 13, proving.workspace("campaign/claude", 1)), "passed", "and in the key's next workspace")
        # Not while a loop is at work in the folder: the marker is what that turn's landing is held to.
        at_work.append(4242)
        self.assertIn("is at work for another case (pid 4242): a proving session has one turn at a time", start("pr-up-14-brief", 14, shared))
        self.assertEqual(json.loads(marker.read_text())["case"], case(13))
        del at_work[:]
        dirty.append("unfinished-proof.py")
        self.assertIn("previous turn's work is not known to be clean", start("pr-up-14-brief", 14, shared))
        self.assertEqual(json.loads(marker.read_text())["case"], case(13))
        dirty.clear()
        # A case's own workspace belongs to that case, as before.
        self.assertEqual(start("pr-up-15-brief", 15, "proof-line-0123456789abcdef01"), "this workspace belongs to a different project comparison")
        self.assertEqual(json.loads(marker.read_text())["case"], case(13))


class AnObservedReviewIsFoundByWhatIdentifiesIt(Campaign):
    """round_handoff.Facts._observed, where the tests of WhoAPieceOfWorkIsFor leave off: two reviews that answer, a
    review that is there and not reported, and a named commit that is on the line with a path that is not."""

    def setUp(self):
        super().setUp()
        self.standalone(61)
        self.drain()
        self.review = self.case_folder(61, None) + "/review.json"
        self.later = f"verification/projects/made/up/61/{PARENT_PIN}-{'d' * 40}/review.json"
        self.pins = {"parent": PARENT_PIN, "fix": "d" * 40}

    def other(self, state: str) -> None:
        """The same pull request reviewed at a later fix, under the same assessment, in STATE."""
        self.line_files[self.later] = json.dumps({"state": state, "url": url(61), "revisions": self.pins}).encode()

    def record(self, commit: str = "e" * 40, **more) -> dict:
        return {"url": url(61), "assessment": None, "origin": {"review": "verification/projects/made/up/61/old-name/review.json", "commit": commit}, **more}

    def test_two_reviews_that_answer_a_member_with_no_pins_are_refused_with_both_named(self):
        self.other("reported")
        facts = round_handoff.Facts(brief_queue, self.root)
        self.assertIsNone(facts.observed(self.record()))
        why = facts.missing(self.record())
        self.assertIn(f"2 reviews on the landed line are a reported review of {url(61)} under the assessment original ({self.review}, {self.later})", why)
        self.assertIn("the position pins both revisions (`revisions`) to say which", why)
        seen = facts.observed(self.record(pinned=self.pins))
        self.assertEqual((seen["review"], seen["revisions"]), (self.later, self.pins), "with its pins, the one that is meant")
        self.assertIn("both revisions", seen["foundBy"])

    def test_a_review_of_the_same_question_that_is_not_reported_is_not_taken_and_is_listed_with_its_state(self):
        self.other("open")
        facts = round_handoff.Facts(brief_queue, self.root)
        self.assertEqual(facts.observed(self.record())["review"], self.review, "one review answers: the reported one")
        self.assertIsNone(facts.observed(self.record(pinned=self.pins)))
        self.assertIn(f"{self.later} (open, assessment original, {PARENT_PIN[:12]}..{'d' * 12})", facts.missing(self.record(pinned=self.pins)))

    def test_a_named_commit_that_is_on_the_line_with_a_path_that_does_not_hold_the_review_is_looked_up_on_the_line(self):
        facts = round_handoff.Facts(brief_queue, self.root)
        on_line = "c" * 40    # a commit the fixture's line knows
        seen = facts.observed(self.record(on_line))
        self.assertEqual(seen["review"], self.review)
        self.assertIn(f"the member names verification/projects/made/up/61/old-name/review.json at {on_line[:12]}", seen["foundBy"])
        self.assertNotIn("a commit that is not on the landed line", seen["foundBy"])
        # Named where it is, at a commit of the line: taken as named, and nothing is looked up.
        named = facts.observed({"url": url(61), "assessment": None, "origin": {"review": self.review, "commit": on_line}})
        self.assertEqual((named["review"], named["commit"], "foundBy" in named), (self.review, on_line, False))


if __name__ == "__main__":
    unittest.main()
