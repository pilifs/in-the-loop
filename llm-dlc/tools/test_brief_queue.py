#!/usr/bin/env python3
"""Tests for the brief queue (brief_queue.py): its own rules in process, and two briefs taken through the whole
handover for real, setup phase included, in test_single_run.py's made-up jj repository with its stand-in `claude`.
Run: python3 llm-dlc/tools/test_brief_queue.py
No model is called and nothing touches this repository, ~/.claude or ~/.cache: the commits, the develop checkpoint
and the archive's custody states are stand-ins, and HOME points into the test's own folder."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from factory.base import decided
from factory.briefs import brief_queue
from factory.briefs import planned_hold
from factory.briefs import queue_history
import test_single_run

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

TOOLS = Path(__file__).resolve().parent
# A setup record as `jobs/setup.py record` writes it into a setup run's page: one heading and its five sections.
NOTES = "## Setup record\n\n" + "\n\n".join(f"### {title}\n\n- Everything the brief names is ready under ~/.cache/in-the-loop/made-up."
                                             for title in ("What was asked", "What is ready, at which level, by which receipt", "What was withheld, and why",
                                                           "The judgment calls, and by whom", "What a domain agent may and may not rely on")) + "\n"


class TheQueuesRules(unittest.TestCase):
    def test_a_writer_launch_requires_the_acknowledged_selection_and_exact_brief(self):
        expected = dict(entry="one", phase="domain", definitionSha256="a" * 64, briefRevision=3,
                        settings=dict(client="codex", model="one", effort="high"))
        loop = dict(launchIntent="selected", pid=123, started="then")
        leg = dict(started="then", definitionSha256=expected["definitionSha256"], briefRevision=3)
        record = dict(name="one", queue=expected, workspace="main", memberGeneration=0, startRevision="base",
                      session="test", launchIntent="selected", loop=loop, legs=[leg], **expected["settings"])
        payload = dict(run="one", entry="one", parent="base", memberGeneration=0, phase="domain", leg="1")
        answer = dict(run="one", leg="1", pid=123, reservation="selected")
        command = dict(id="selected", kind="ContinueRun", state="started", payload=payload, answer=answer)
        def accepts(c, **changes):
            return brief_queue.queue_dispatch.acknowledged_start(dict(record, **changes), expected, "main", command=c)
        self.assertTrue(accepts(command))
        self.assertTrue(accepts(dict(command, state="completed",
                                     answer=dict(run="one", leg="1", kind="AgentLegEnded", cause="selected"))))
        for changed in (None, dict(command, state="launch_unknown"), dict(command, id="other"),
                        dict(command, answer=dict(answer, pid=99)), dict(command, payload=dict(payload, leg="2"))):
            self.assertFalse(accepts(changed))
        self.assertFalse(accepts(command, legs=[dict(leg, briefRevision=2)]))
        self.assertFalse(accepts(command, queue=dict(expected, definitionSha256="b" * 64)))


    def test_a_landed_file_is_read_as_its_committed_bytes_so_a_binary_asset_keeps_its_digest(self):
        # A zip's local header: byte 14 (0x95) is no UTF-8 start byte, which stopped round 6's release on 2026-12-07.
        archive = b"PK\x03\x04\x14\x00\x00\x00\x00\x00\x00\x00!\x00\x95_og\x91\x18\xff\xfe"
        calls = []

        def jj(argv, **kw):
            calls.append((argv, kw))
            return subprocess.CompletedProcess(argv, 0, stdout=archive, stderr=b"")
        with mock.patch.object(brief_queue, "Landed", return_value=SimpleNamespace(commit="landed-first")), \
                mock.patch.object(brief_queue.subprocess, "run", jj):
            self.assertEqual(brief_queue.landed_bytes(Path("/made/up"), "runs/made-up/return-classes.zip"), archive)
        argv, kw = calls[0]
        self.assertNotIn("text", kw, "the output is bytes, never decoded")
        self.assertEqual(argv[:3], ["jj", "--ignore-working-copy", "file"], "it leaves the working copy unread")
        self.assertIn("landed-first", argv)
        with mock.patch.object(brief_queue.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 1, b"", b"no such path")):
            self.assertIsNone(brief_queue.landed_bytes(Path("/made/up"), "gone.zip", "abc123"))

    def test_a_briefs_front_matter_and_settings_override_the_defaults_and_nothing_unknown_passes(self):
        text = "---\nqueue.setup: none\nqueue.session: new\ntitle: kept for the reader\n---\n# A brief\n"
        self.assertEqual(brief_queue.front_matter(text), {"setup": "none", "session": "new"})
        self.assertEqual(brief_queue.front_matter("# A brief\n---\nqueue.setup: none\n---\n"), {}, "only at the very top")
        self.assertEqual(brief_queue.settings(["cycles=3", "model = x"]), {"cycles": "3", "model": "x"})
        with self.assertRaisesRegex(brief_queue.Problem, "KEY=VALUE"):
            brief_queue.settings(["cycles"])
        with self.assertRaisesRegex(brief_queue.Problem, "unknown setting"):
            brief_queue.checked({"modle": "x"})
        with self.assertRaisesRegex(brief_queue.Problem, "a count"):
            brief_queue.checked({"cycles": "many"})
        self.assertEqual(brief_queue.checked({"run": "x"}, allow_run=True), {"run": "x"})
        data = {"defaults": {"effort": "high"}, "entries": []}
        s = brief_queue.effective(data, {"settings": {"setup": "none"}})
        self.assertEqual((s["setup"], s["effort"], s["client"]), ("none", "high", "codex"))
        self.assertEqual(brief_queue.steps_of(s), brief_queue.STEPS_DOMAIN)
        self.assertEqual(brief_queue.steps_of(brief_queue.DEFAULTS), brief_queue.STEPS_SETUP + brief_queue.STEPS_DOMAIN)

    def test_a_brief_is_named_for_its_file_and_placed_where_it_is_asked(self):
        self.assertEqual(brief_queue.name_for(Path("jbmc-Java-semantics-gap-brief.md"), set()), "jbmc-java-semantics-gap")
        self.assertEqual(brief_queue.name_for(Path("x-brief.md"), {"x"}), "x-2")
        entries = [{"name": "a", "state": "domain"}, {"name": "b", "state": "queued"}]
        brief_queue.placed(entries, {"name": "c", "state": "queued"}, "first", None)
        self.assertEqual([e["name"] for e in entries], ["a", "c", "b"], "first means before every brief still waiting")
        brief_queue.placed(entries, {"name": "d", "state": "queued"}, "after", "c")
        brief_queue.placed(entries, {"name": "e", "state": "queued"}, "before", "a")
        brief_queue.placed(entries, {"name": "f", "state": "queued"}, None, None)
        self.assertEqual([e["name"] for e in entries], ["e", "a", "c", "d", "b", "f"])
        with self.assertRaisesRegex(brief_queue.Problem, "no brief z"):
            brief_queue.placed(entries, {"name": "g"}, "after", "z")

    def test_the_log_names_the_session(self):
        clean = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID")}
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: False):
            with mock.patch.dict(os.environ, {**clean, "CLAUDE_CODE_SESSION_ID": "6c5c7798-made-up"}, clear=True):
                self.assertEqual(brief_queue.who(), "Claude Code session 6c5c7798-made-up")
            with mock.patch.dict(os.environ, {**clean, "CODEX_THREAD_ID": "thread-made-up"}, clear=True):
                self.assertEqual(brief_queue.who(), "Codex thread thread-made-up")
            with mock.patch.dict(os.environ, {**clean, "ANTIGRAVITY_CONVERSATION_ID": "conv-made-up"}, clear=True):
                self.assertEqual(brief_queue.who(), "Agy conversation conv-made-up")
            with mock.patch.dict(os.environ, clean, clear=True):
                self.assertEqual(brief_queue.who(), "a session")
        with mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: True):
            self.assertEqual(brief_queue.who(), "a person, at their terminal")

    def test_a_list_of_pull_requests_is_told_from_a_brief_and_refused(self):
        listed = ("# Pull requests\n\n- [Merged PR #14732](https://github.com/apache/lucene/pull/14732)\n"
                  "2. <https://github.com/google/guava/pull/7784>\nhttps://github.com/Apache/Lucene/pull/14732/files\n")
        self.assertTrue(brief_queue.is_pull_request_list(listed))
        self.assertEqual(brief_queue.pull_requests(listed), ["apache/lucene#14732", "google/guava#7784"], "in order, each once")
        self.assertFalse(brief_queue.is_pull_request_list("# A brief\n\nIt fixes https://github.com/a/b/pull/1 and more.\n"),
                         "a brief that mentions a pull request in a sentence is a brief")
        self.assertFalse(brief_queue.is_pull_request_list("# Only a heading\n"))
        with tempfile.TemporaryDirectory() as tmp:
            root, data = Path(tmp) / "checkout", {"defaults": {}, "entries": []}
            (source := Path(tmp) / "prs.md").write_text(listed)
            with self.assertRaisesRegex(brief_queue.Problem, "a list of pull requests, not a brief.*write the brief"):
                brief_queue.make_entry(root, data, source)
            self.assertEqual((data["entries"], root.exists()), ([], False), "and nothing is copied")

    def test_cleanup_is_the_pipelines_own_prune_and_reports_what_it_removed_and_kept(self):
        """The queue has no rule of its own for what may go: it asks the pipeline, which ties a work folder to the
        attempt whose original is verified (verification/test_capture.py tests the rule)."""
        report = {"schema": "itl-job-prune/v1", "dryRun": False, "bytes": 3 * 2**30,
                  "removed": [{"id": "a.001.abc", "bytes": 2**31}, {"id": "b", "bytes": 2**30}],
                  "kept": [{"id": "c.002.def", "why": "its originals are not sealed (failed)"}]}
        with mock.patch.object(brief_queue, "pruned", lambda root: report):
            self.assertEqual(brief_queue.cleanup(Path("/nowhere")), {"cleared": 2, "freedGB": 3.0, "keptNotYetSealed": 1})
        with mock.patch.object(brief_queue, "pruned", lambda root: None):
            out = brief_queue.cleanup(Path("/nowhere"))
        self.assertEqual((out["cleared"], out["keptNotYetSealed"]), (0, 0))
        self.assertIn("could not be asked", out["problem"])
        with tempfile.TemporaryDirectory() as tmp:   # no pipeline there: not asked, and nothing removed
            self.assertIsNone(brief_queue.pruned(Path(tmp)))

    def test_previous_continues_the_last_session_of_the_same_client_only(self):
        # backlog #10: a Codex brief after a Claude (Fable) run starts its own session, and the reverse
        claude, codex, other = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222", "3" * 32
        data = {}
        self.assertIsNone(brief_queue.previous_session(data, "codex"), "nothing yet: a new session")
        brief_queue.record_session(data, "claude", claude)
        self.assertEqual(brief_queue.previous_session(data, "claude"), claude)
        self.assertIsNone(brief_queue.previous_session(data, "codex"), "a Claude session is never a Codex run's previous")
        brief_queue.record_session(data, "codex", codex)
        brief_queue.record_session(data, "codex", None)  # a start that reported no session changes nothing
        self.assertEqual((brief_queue.previous_session(data, "claude"), brief_queue.previous_session(data, "codex")),
                         (claude, codex))
        self.assertEqual((brief_queue.queue_state.legacy_sessions(data)["lastSession"], brief_queue.queue_state.legacy_sessions(data)["lastSessionClient"]), (codex, "codex"))
        # a last session from before the queue kept one per client: its client is unknown, so it is refused
        with self.assertRaisesRegex(brief_queue.Problem, "recorded without its client"):
            brief_queue.previous_session({"lastSession": other}, "codex")


class HeldQueue(unittest.TestCase):
    """A queue with one ended run and one waiting brief, and `next`'s steps recorded instead of taken."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        # One brief whose domain run has ended (its landing, checkpoint and cleanup are due), one still waiting.
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "ended", "state": "domain", "source": "a.md", "done": ["setup-start", "setup-land", "notes",
                                                                             "domain-start"], "runs": {}},
            {"name": "waiting", "state": "queued", "source": "b.md", "done": [], "runs": {}}]}))
        self.steps = []

        def step(root, data, entry, s, name, finished):
            self.steps.append(f"{entry['name']}: {name}")
            if name in brief_queue.START_STEPS:
                entry["state"] = name.split("-")[0]
                entry["runs"][name.split("-")[0]] = entry["name"]
                return {"started": entry["name"]}
            return None

        for p in (mock.patch.object(brief_queue, "step", step), mock.patch.object(brief_queue, "commit", lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)

    def queue(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(brief_queue.main(list(args), root=self.root), 0)
        return json.loads(out.getvalue()) if out.getvalue().lstrip().startswith("{") else out.getvalue()


class TwoWorkspaces(HeldQueue):
    """Briefs `a` and `c` share a workspace and `b` has its own. A run is at work until `next --finished` names it."""

    def setUp(self):
        super().setUp()
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {"setup": "none", "review": "none"}, "entries": [
            {"name": name, "state": "queued", "source": name + ".md", "done": [], "runs": {}, "settings": {"workspace": workspace}}
            for name, workspace in (("a", "stream-1"), ("b", "stream-2"), ("c", "stream-1"))]}))
        take, self.broken = brief_queue.step, None

        def step(root, data, entry, s, name, finished):
            if f"{entry['name']}: {name}" == self.broken:
                raise brief_queue.Problem("made up")
            return {"underWay": entry["name"]} if name == "domain-land" and not finished else take(root, data, entry, s, name, finished)

        self.enterContext(mock.patch.object(brief_queue, "step", step))


class SideBySide(TwoWorkspaces):
    def test_one_next_starts_every_free_workspace_and_a_finish_speaks_for_its_own_brief(self):
        out = self.queue("next")
        self.assertEqual((out["started"], out["others"]), ("a", [{"brief": "b", "started": "b"}]), "c waits for its workspace")
        out = self.queue("next", "--finished", "a")
        self.assertEqual((out["done"], out["started"], out["others"]), (["a"], "c", [{"brief": "b", "underWay": "b"}]))
        out = self.queue("next", "--finished", "b")
        self.assertEqual((out["done"], out["underWay"], "others" in out), (["b"], "c", False))
        land = ["domain-land", "checkpoint", "cleanup"]
        self.assertEqual(self.steps, ["a: domain-start", "b: domain-start", *(f"a: {n}" for n in land), "c: domain-start", *(f"b: {n}" for n in land)])

    def test_a_brief_that_cannot_go_on_stops_no_other(self):
        self.broken = "a: domain-start"
        out = self.queue("next")
        self.assertEqual((out["brief"], out["failedAt"], out["others"]), ("a", "domain-start", [{"brief": "b", "started": "b"}]))
        self.broken = "b: domain-land"
        out = self.queue("next", "--finished", "b")
        self.assertEqual((out["brief"], out["failedAt"], out["others"]), ("b", "domain-land", [{"brief": "a", "started": "a"}]))
        self.assertIn("`brief_queue.py next --finished b`", out["next"], "a landing is repeated with its run")

    def test_a_finish_refuses_an_ambiguous_name_or_an_earlier_phase(self):
        runs = {"domain": "a", "review": "a-review"}
        a = {"name": "a", "state": "review", "runs": runs}
        with self.assertRaisesRegex(brief_queue.Problem, "earlier phase"):
            brief_queue.named_turn([a], "a")
        with self.assertRaisesRegex(brief_queue.Problem, "several briefs"):
            brief_queue.named_turn([a, {"name": "a-review"}], "a-review")
        self.assertIs(brief_queue.named_turn([a], "a-review"), a)

    def test_a_finish_names_its_run_while_several_briefs_are_at_work(self):
        self.queue("next")
        for command, refusal in ((["next", "--finished"], "2 briefs are at work (a, b): name the run"),
                                 (["set", "a", "workspace=stream-2"], "a has begun in its workspace")):
            said = io.StringIO()
            with contextlib.redirect_stderr(said):
                self.assertEqual(brief_queue.main(command, root=self.root), 1)
            self.assertIn(refusal, said.getvalue())
        self.assertEqual(self.queue("status", "--json")["turns"], {"stream-1": "a", "stream-2": "b"})
        self.assertIn("a in stream-1, b in stream-2", self.queue("list"))


class WhatAPhaseCost(HeldQueue):
    def test_the_queue_shows_what_each_phase_cost_by_its_own_turns(self):
        """A run's turns are recorded once each at their own cost (session_costs.py). The queue's listing gives each
        phase's sum."""
        costs = brief_queue.single_run.session_costs
        claude = lambda total, n: {"type": "result", "session_id": "a-continued-session", "uuid": f"made-up-{n}", "total_cost_usd": total}
        codex = lambda own, n: {"type": "result", "session_id": "a-codex-session", "client": "codex", "attempt": f"{n}.jsonl", "total_cost_usd": own}
        run = lambda name: brief_queue.single_run.Run(self.root, name).dir
        costs.account(self.root, claude(408.83, 0), fresh=True)  # what the session had spent before this run
        for n, total in enumerate((494.04, 500.46, 514.33), 1):
            costs.account(self.root, claude(total, n), run_dir=run("ended"), kind="cycle", cycle=n)
        for n, own in enumerate((75.81, 0.61, 17.66), 1):
            costs.account(self.root, codex(own, n), run_dir=run("ended-setup"), kind="cycle", cycle=n)
        with brief_queue.locked(self.root) as data:
            data["entries"][0]["runs"] = {"setup": "ended-setup", "domain": "ended"}
        with mock.patch.object(brief_queue, "run_state", lambda root, name: "stopped"):
            row = self.queue("list", "--json")["queue"][0]
        self.assertEqual(row["costs"], {"setup": {"usd": 94.08, "turns": 3}, "domain": {"usd": 105.5, "turns": 3}})


# The stand-in `next` of a made-up checkout that holds a copy of the queue's code: the command as it is, with its steps
# recorded instead of taken (one line a step: which code took it, in which process). Its landing step brings the code
# the run landed, as a commit of the checkout, which is all a landing is to the queue's own code.
NEXT_STANDIN = """
import json, os, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import brief_queue

ROOT, MADE = Path(__file__).resolve().parents[2], Path(os.environ["STANDIN_MADE"])


def jj(*args):
    return subprocess.run(["jj", "--quiet", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def step(root, data, entry, s, name, finished):
    with open(MADE / "steps.log", "a") as log:
        log.write(json.dumps({"step": f"{entry['name']}: {name}", "pid": os.getpid(),
                              "code": getattr(brief_queue, "STANDIN_CODE", "the code the run landed")}) + "\\n")
    if name == "domain-land":
        shutil.copy(MADE / "landed-brief_queue.py", ROOT / "build/orchestration/queue/brief_queue.py")
        if os.environ.get("STANDIN_LANDING") != "uncommitted":
            jj("commit", "-m", "Land the run, which changed the queue's own code")
    if name in brief_queue.START_STEPS:
        entry["state"] = name.split("-")[0]
        entry["runs"][name.split("-")[0]] = entry["name"]
        return {"started": entry["name"]}
    return None


def commit(root, paths, title, body):
    paths = brief_queue.changed(root, paths)
    if paths:
        jj("commit", "-m", title, "--", *paths)


brief_queue.step, brief_queue.commit = step, commit
brief_queue.AS_COMMAND = True  # this file is the command, as brief_queue.py is in a real checkout
sys.exit(brief_queue.main(sys.argv[1:]))
"""


class ItsOwnCode(unittest.TestCase):
    def test_the_queue_watches_every_folder_that_its_code_moved_into(self):
        # A forgotten folder says nothing: after a landing the queue would go on with the old code.
        moved = {folder.parent.relative_to(brief_queue.CODE_ROOT).as_posix() for folder in (brief_queue.CODE_ROOT / "factory").glob("*/__init__.py")}
        # The operational store has its own follower. The queue never imports it or starts it.
        self.assertEqual(moved - {"factory/commands", "factory/operational"} - {folder for folder, _ in brief_queue.OWN_CODE}, set())


@cost("tool")
class ANextThatLandsTheQueuesOwnCode(unittest.TestCase):
    """`next` runs the code it loaded, and one of its steps lands a run that may have changed that code. Until
    2026-12-03 the steps after such a landing were still the old code's. Here a checkout holds the queue's code with a
    later rule taken out (the queue holds after a brief that asks for it), the stand-in landing brings the code as it
    is, and the ended brief asks for the hold: only the landed code holds the queue."""

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.made = self.tmp / "checkout", self.tmp / "made"
        self.made.mkdir()
        for path in brief_queue.own_code_files():
            copy = self.root / path.relative_to(brief_queue.CODE_ROOT)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, copy)
        own = self.root / "build/orchestration/queue/brief_queue.py"
        shutil.copy(own, self.made / "landed-brief_queue.py")
        rule, text = 's.get("holdAfter") == "yes" and not data.get("hold")', own.read_text()
        self.assertEqual(text.count(rule), 1)
        own.write_text(text.replace(rule, "False") + '\nSTANDIN_CODE = "the code before the landing"\n')
        (self.root / "llm-dlc/tools/next_standin.py").write_text(NEXT_STANDIN)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n__pycache__/\n")
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        self.env = {**{k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ITL_QUEUE_NEXT_CARRY")},
                    "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull, "HOME": str(self.tmp / "home"),
                    "XDG_STATE_HOME": str(self.tmp / "state"),
                    "STANDIN_MADE": str(self.made), "PYTHONDONTWRITEBYTECODE": "1"}
        self.jj("git", "init", "--colocate", str(self.root), cwd=self.tmp)
        self.jj("commit", "-m", "The made-up checkout: the queue's code of before the rule")
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "ended", "state": "domain", "source": "a.md", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {},
             "settings": {"holdAfter": "yes"}},
            {"name": "waiting", "state": "queued", "source": "b.md", "done": [], "runs": {}, "settings": {"setup": "none"}}]}))

    def jj(self, *args, cwd=None):
        return subprocess.run(["jj", "--quiet", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True, env=self.env).stdout

    def next(self, *args, **env):
        done = subprocess.run([sys.executable, str(self.root / "llm-dlc/tools/next_standin.py"), "next", *args], cwd=self.root,
                              capture_output=True, text=True, env={**self.env, **env}, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return json.loads(done.stdout)

    def steps(self):
        return [json.loads(line) for line in (self.made / "steps.log").read_text().splitlines()]

    def logged(self, action):
        return [e for e in map(json.loads, brief_queue.queue_state.journal_bytes(self.root).decode().splitlines()) if e["action"] == action]

    @cost("tool")
    def test_the_steps_after_the_landing_are_the_landed_codes(self):
        out = self.next("--finished")
        took = self.steps()
        self.assertEqual([(t["step"], t["code"]) for t in took],
                         [("ended: domain-land", "the code before the landing"), ("ended: checkpoint", "the code the run landed"),
                          ("ended: cleanup", "the code the run landed")], "and the brief that waits is not started")
        self.assertEqual(len({t["pid"] for t in took}), 1, "the same process, become the landed code")
        self.assertEqual((out["done"], out["heldAfter"], out["heldAt"]), (["ended"], "ended", "domain-start"))
        self.assertEqual(out["steps"], ["ended: domain-land", "ended: checkpoint", "ended: cleanup"], "one report of the whole call")
        handed, = self.logged("handover")
        self.assertEqual((out["handover"]["times"], out["handover"]["to"], handed["after"]), (1, handed["code"]["to"], "ended: domain-land"))
        self.assertNotEqual(handed["code"]["from"], handed["code"]["to"])
        self.assertEqual(self.jj("diff", "-r", "@", "--name-only"), "", "the log is committed, the handover's line with it")
        self.assertEqual(list((self.root / "llm-dlc/loop-summaries").glob("queue-next-handover-*")), [], "what was carried is taken")
        # A second `next` has nothing to land and nothing to become.
        again = self.next()
        self.assertEqual((again.get("handover"), len(self.logged("handover")), len(self.steps())), (None, 1, 3))

    @cost("tool")
    def test_code_that_is_not_the_checkouts_last_commit_is_not_handed_over_to_and_the_call_goes_on(self):
        out = self.next("--finished", STANDIN_LANDING="uncommitted")  # an edit under way in the working copy is not a landing
        self.assertEqual({t["code"] for t in self.steps()}, {"the code before the landing"})
        self.assertEqual([t["step"] for t in self.steps()],
                         ["ended: domain-land", "ended: checkpoint", "ended: cleanup", "waiting: domain-start"])
        self.assertNotIn("handover", out)
        refused, = out["handoverRefused"]
        self.assertIn("it is not the checkout's last commit", refused)
        self.assertIn("this call goes on as it is", refused)
        self.assertEqual((len(self.logged("handover")), [e["why"] for e in self.logged("handover-refused")]),
                         (0, ["it is not the checkout's last commit (files of the queue's code are changed or new in the working copy)"]))


class HandedOver(Exception):
    """os.execv's stand-in: the process would be the landed code from here on."""


class TheHandoverToTheLandedCode(HeldQueue):
    """The rules of `next`'s handover to its own landed code, in process: the code is a made-up folder, the landing a
    step that rewrites a file of it, and os.execv a stand-in that ends the call."""

    def setUp(self):
        super().setUp()
        self.code = self.root / "code"
        for folder in ("llm-dlc/tools", "jobs"):
            (self.code / folder).mkdir(parents=True)
        self.own = self.code / "llm-dlc/tools/brief_queue.py"
        self.own.write_text("# the queue's code as this call loaded it\n")
        self.lands, self.committed, self.execs, recorded = ["# the code the run landed\n"], True, [], brief_queue.step

        def step(root, data, entry, s, name, finished):
            if name == "domain-land" and self.lands:
                self.own.write_text(self.lands.pop(0))
            return recorded(root, data, entry, s, name, finished)

        def execv(path, argv):
            self.execs.append((argv, os.environ.get(brief_queue.HANDOVER_ENV)))
            raise HandedOver()

        for p in (mock.patch.object(brief_queue, "step", step), mock.patch.object(brief_queue, "CODE_ROOT", self.code),
                  mock.patch.object(brief_queue, "AS_COMMAND", True), mock.patch.object(brief_queue.os, "execv", execv),
                  mock.patch.object(brief_queue, "own_code_committed", lambda root=None: self.committed),
                  mock.patch.object(brief_queue, "own_code_starts", lambda entry, root: brief_queue.own_code_digest()),
                  mock.patch.object(sys, "argv", [str(TOOLS / "brief_queue.py"), "next", "--finished"]),
                  mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k != brief_queue.HANDOVER_ENV}, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def logged(self, action):
        return [e for e in map(json.loads, brief_queue.queue_state.journal_lines(self.root)) if e["action"] == action]

    def ended(self):
        return json.loads((self.root / brief_queue.QUEUE).read_text())["entries"][0]

    def test_the_landed_code_reports_a_parallel_start_once_without_revisiting_it(self):
        with brief_queue.locked(self.root) as data:
            data["entries"].insert(0, {"name": "other", "state": "queued", "source": "other.md",
                                       "settings": {"workspace": "other", "setup": "none"}, "done": [], "runs": {}})
        take = brief_queue.step

        def step(root, data, entry, settings, name, finished):
            if entry["name"] == "other" and name == "domain-land":
                return {"underWay": "other"}
            return take(root, data, entry, settings, name, finished)

        with mock.patch.object(brief_queue, "step", step):
            with self.assertRaises(HandedOver):
                self.queue("next")
            result = self.queue("next")
        self.assertEqual([row.get("started") for row in (result, *result.get("others", ()))], ["other", "waiting"])
        self.assertEqual(result["done"], ["ended"])

    def test_a_landing_that_changed_the_code_ends_this_calls_steps_and_the_landed_code_is_started_with_what_was_done(self):
        loaded = brief_queue.own_code_digest()
        with self.assertRaises(HandedOver):
            brief_queue.main(["next", "--finished"], root=self.root)
        self.assertEqual(self.steps, ["ended: domain-land"], "the code that was loaded takes no step after the landing")
        self.assertIn("domain-land", self.ended()["done"], "and the queue is saved first: the landing is not taken twice")
        (argv, carry), = self.execs
        self.assertEqual(argv, [sys.executable, str(TOOLS / "brief_queue.py"), "next"], "no --finished: no run is left to speak for")
        left = json.loads(Path(carry).read_text())
        landed = brief_queue.own_code_digest()
        self.assertEqual((left["from"], left["to"], left["report"]["steps"], left["root"]), (loaded, [landed], ["ended: domain-land"], str(self.root)))
        self.assertEqual([(e["code"], e["after"]) for e in self.logged("handover")], [({"from": loaded, "to": landed}, "ended: domain-land")])
        # The landed code, the same process: it takes what was left, does the rest, and reports all of it once.
        with mock.patch.dict(os.environ, {brief_queue.HANDOVER_ENV: carry}):
            out = self.queue("next")
            self.assertNotIn(brief_queue.HANDOVER_ENV, os.environ, "taken once: no child and no later call inherits it")
        self.assertEqual(out["steps"], ["ended: domain-land", "ended: checkpoint", "ended: cleanup"])
        self.assertEqual((out["done"], out["started"], out["handover"]["from"], out["handover"]["to"], out["handover"]["times"]),
                         (["ended"], "waiting", loaded, landed, 1))
        self.assertFalse(Path(carry).exists())
        self.assertEqual(len(self.execs), 1)

    def test_a_handover_that_cannot_be_made_is_said_and_logged_and_the_call_goes_on_as_it_is(self):
        self.committed = False
        out = self.queue("next", "--finished")
        self.assertEqual(self.steps, ["ended: domain-land", "ended: checkpoint", "ended: cleanup", "waiting: setup-start"])
        self.assertEqual((self.execs, len(out["handoverRefused"]), len(self.logged("handover-refused"))), ([], 1, 1), "asked once, not at every step")
        self.assertIn("not the checkout's last commit", out["handoverRefused"][0])
        for answer, why in ((None, "git does not say"), (True, "does not start, or changed again")):
            self.committed = answer
            own = brief_queue.OwnCode(None)
            self.own.write_text(f"# another landing: {why}\n")
            with mock.patch.object(brief_queue, "own_code_starts", lambda entry, root: None):
                self.assertIn(why, brief_queue.hand_over(self.root, own, own.landed(), {"steps": []}))
            self.assertIsNone(own.landed(), "what was declined is not asked about again")

    def test_a_call_never_becomes_the_same_code_twice_nor_hands_over_without_end(self):
        own = brief_queue.OwnCode({"to": ["a" * 64]})
        self.own.write_text("# landed\n")
        landed = own.landed()
        own.chain.append(landed)
        self.assertIn("became that very code already", brief_queue.hand_over(self.root, own, landed, {}))
        own = brief_queue.OwnCode({"to": [f"{n:064x}" for n in range(brief_queue.HANDOVER_LIMIT)]})
        self.own.write_text("# landed again\n")
        self.assertIn(f"handed over {brief_queue.HANDOVER_LIMIT} times already", brief_queue.hand_over(self.root, own, own.landed(), {}))
        self.assertEqual(self.execs, [])

    def test_a_call_that_lands_no_code_of_the_queues_hands_nothing_over(self):
        self.lands = []
        (self.code / "llm-dlc/tools/test_brief_queue.py").write_text("# a test is no part of what `next` runs\n")
        out = self.queue("next", "--finished")
        self.assertEqual((self.execs, "handoverRefused" in out, "handover" in out, self.logged("handover")), ([], False, False, []))
        self.assertEqual(len(self.steps), 4)

    def test_a_caller_in_process_is_no_command_and_cannot_become_other_code(self):
        with mock.patch.object(brief_queue, "AS_COMMAND", False):  # a test, another tool that calls main()
            out = self.queue("next", "--finished")
        self.assertEqual((self.execs, "handoverRefused" in out, len(self.steps), self.logged("handover-refused")), ([], False, 4, []))


TEMPLATE = "# A made-up template\n\n## First text\n\nFirst of {name}: {{brief}}.\n\n## Continue message\n\nGo on, {name}: {{brief}}.\n"


class TextsAndKinds(HeldQueue):
    """A queued brief's texts: given inline with the entry, or the template of the brief's kind (2026-12-02: changing
    a queued brief's texts took a template file, a commit, a landing and a `set`, and `set` took any name)."""

    def setUp(self):
        super().setUp()
        for name in ("aspirational", "aspirational-product"):
            (self.root / f"llm-dlc/loops/domain-prompt-{name}.md").write_text(TEMPLATE.format(name=name))
        home = mock.patch.object(brief_queue.Path, "home", return_value=self.root / "home")  # where the texts' files are written
        home.start()
        self.addCleanup(home.stop)

    def run_queue(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = brief_queue.main([str(a) for a in args], root=self.root)
        return code, out.getvalue(), err.getvalue()

    def entry(self, name="waiting"):
        return next(e for e in brief_queue.read(self.root)["entries"] if e["name"] == name)

    def texts(self, name="waiting"):
        data = brief_queue.read(self.root)
        first, cont = brief_queue.prompt_files(self.root, self.entry(name), brief_queue.effective(data, self.entry(name)))
        return first.read_text(), cont.read_text()

    def test_texts_given_inline_are_kept_with_the_entry_checked_when_set_and_take_the_templates_place(self):
        self.assertEqual(self.texts(), ("First of aspirational: `b.md`.\n", "Go on, aspirational: `b.md`.\n"))
        code, out, err = self.run_queue("set", "waiting", "first=Implement {brief}, and say what you left out.", "continue=Go on with {brief}.")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.entry()["settings"], {"first": "Implement {brief}, and say what you left out.", "continue": "Go on with {brief}."})
        self.assertEqual(self.texts(), ("Implement `b.md`, and say what you left out.\n", "Go on with `b.md`.\n"))
        logged = json.loads(brief_queue.queue_state.journal_bytes(self.root).decode().splitlines()[-1])
        self.assertEqual((logged["action"], logged["settings"]["continue"]), ("set", "Go on with {brief}."))
        # One text of its own, the other the template's; and KEY= takes a text away again.
        self.assertEqual(self.run_queue("set", "waiting", "continue=")[0], 0)
        self.assertEqual((self.entry()["settings"], self.texts()[1]), ({"first": "Implement {brief}, and say what you left out."}, "Go on, aspirational: `b.md`.\n"))
        # Checked when it is set, and a refused text changes nothing.
        kept = self.entry()["settings"]
        for bad, why in (("first=Implement {breif}.", "{breif} is not filled in"),
                         ("continue=Carry on.", "does not name the brief"),
                         ("first=" + "Implement {brief}. " * 400, "over the 6,000"),
                         ("setupFirst=Set up {brief}.", "does not say where the setup is written down"),
                         ("setupContinue=Go on with {brief} and {recrod}.", "{recrod} is not filled in"),
                         ("prompt=no-such-template", "no prompt template llm-dlc/loops/domain-prompt-no-such-template.md: the templates here are "
                                                     "aspirational, aspirational-product"),
                         ("kind=research", "kind is pull-requests, product or auto")):
            code, out, err = self.run_queue("set", "waiting", bad)
            self.assertEqual((code, self.entry()["settings"]), (1, kept), bad)
            self.assertIn(why, err, bad)
        (self.root / "llm-dlc/loops/domain-prompt-half.md").write_text("# Half\n\n## First text\n\nOnly this: {brief}.\n")
        self.assertIn("needs two sections", self.run_queue("set", "waiting", "prompt=half")[2])
        # A text may name the brief's file itself, and a setup text is filled in with the record too.
        self.assertEqual(self.run_queue("set", "waiting", "continue=Go on with b.md.", "setupFirst=Set up {brief}; write {record}.")[0], 0)
        self.assertEqual(self.texts()[1], "Go on with b.md.\n")
        self.assertEqual(self.run_queue("set", "waiting", "prompt=aspirational-product")[0], 0)  # a template that is there

    def test_a_brief_gets_the_texts_of_its_kind_unless_something_names_others(self):
        briefs = self.root / "analysis"
        briefs.mkdir()
        (briefs / "product-brief.md").write_text("# Make the tool refuse what it cannot read\n\nIt should say why.\n")
        (briefs / "campaign-brief.md").write_text("# A campaign\n\nProve the lists of 2026-11-30, such as https://github.com/made/up/pull/7 in the first.\n")
        (briefs / "named-brief.md").write_text("---\nqueue.prompt: aspirational\n---\n# Product work that names its texts\n")
        (briefs / "said-brief.md").write_text("# Product work, said to prove pull requests\n")
        added = {}
        for name, more in (("product-brief.md", ()), ("campaign-brief.md", ()), ("named-brief.md", ()), ("said-brief.md", ("kind=pull-requests",))):
            code, out, err = self.run_queue("add", briefs / name, *more)
            self.assertEqual(code, 0, err)
            added[name] = json.loads(out)["texts"]
        self.assertEqual(added, {"product-brief.md": {"kind": "product", "prompt": "aspirational-product"},
                                 "campaign-brief.md": {"kind": "pull-requests", "prompt": "aspirational"},
                                 "named-brief.md": {"kind": "product", "prompt": "aspirational"},
                                 "said-brief.md": {"kind": "pull-requests", "prompt": "aspirational"}})
        self.assertEqual(self.texts("product")[0], f"First of aspirational-product: `{brief_queue.shown(briefs / 'product-brief.md')}`.\n")
        data = brief_queue.read(self.root)
        self.assertEqual(self.run_queue("set", "product", "proofMode=invented")[0], 1)
        self.assertEqual(self.run_queue("set", "product", "proofMode=single-parent")[0], 0)
        def guidance(name, phase):
            current = brief_queue.read(self.root)
            entry = self.entry(name)
            base, origin = brief_queue.resolved(current, entry)
            return brief_queue.single_run.proof_guidance(brief_queue.ran_with(entry, base, base, origin, phase))
        self.assertEqual(self.run_queue("set", "named", "proofMode=two-pr-fork")[0], 1, "a retired mode (llm-dlc/retired.md)")
        self.assertIn("I trust you to carry this brief through in your own session.", guidance("product", "domain"))
        self.assertEqual(guidance("product", "setup"), "")
        self.assertEqual(guidance("named", "domain"), brief_queue.single_run.JUDGE)
        for name in ("product", "campaign", "named"):
            self.assertIn("python3 factory result judge CASE", guidance(name, "domain"))
        # An entry from before kinds were recorded keeps the texts it had, and one that names a template keeps that.
        self.assertEqual((self.entry().get("settings", {}).get("prompt"), "kind" in self.entry(), brief_queue.effective(data, self.entry())["prompt"]),
                         (None, False, "aspirational"))
        self.assertEqual(brief_queue.effective(data, {"settings": {"prompt": "scaffold-first"}, "kind": "product"})["prompt"], "scaffold-first")
        # A default the user names for the queue is a name too: it stands for every brief that names none.
        self.assertEqual(self.run_queue("defaults", "prompt=aspirational")[0], 0)
        self.assertEqual(brief_queue.effective(brief_queue.read(self.root), self.entry("product"))["prompt"], "aspirational")
        self.assertIn("no prompt template", self.run_queue("defaults", "prompt=no-such-template")[2])

    def test_add_warns_of_a_brief_that_tells_its_agent_to_queue_it(self):
        briefs = self.root / "analysis"
        briefs.mkdir()
        (briefs / "self-brief.md").write_text("---\nqueue.setup: none\n---\n# A brief\n\nFirst run `python3 llm-dlc/tools/brief_queue.py add self-brief.md --first`.\n\n"
                                              "Then do the work.\n")
        (briefs / "plain-brief.md").write_text("# A brief\n\nQueue this without a setup phase. The work is in the tooling.\n")
        code, out, err = self.run_queue("add", briefs / "self-brief.md")
        self.assertEqual(code, 0, err)  # a warning, for the person who queues: the brief is still theirs to queue
        self.assertIn("warn: self: the brief tells whoever reads it to queue or start it (line 6: First run `python3 llm-dlc/tools/brief_queue.py add", err)
        self.assertIn("an agent never queues its own brief", err)
        self.assertEqual(len(json.loads(out)["warnings"]), 1)
        code, out, err = self.run_queue("add", briefs / "plain-brief.md")
        self.assertEqual((code, err, "warnings" in json.loads(out)), (0, "", False))


class TheHold(HeldQueue):
    """`hold` lets `next` land what has finished and start nothing; `resume` lets it start again."""

    def test_a_held_queue_lands_what_ended_and_starts_nothing_until_resumed(self):
        self.assertEqual(self.queue("hold", "--reason", "work by hand on the code")["hold"]["reason"], "work by hand on the code")
        self.assertTrue(self.queue("hold")["already"], "a second hold keeps the first")
        out = self.queue("next", "--finished")
        self.assertEqual(self.steps, ["ended: domain-land", "ended: checkpoint", "ended: cleanup"])
        self.assertEqual(out["done"], ["ended"])
        self.assertEqual((out["brief"], out["heldAt"]), ("waiting", "setup-start"))
        self.assertIn("brief_queue.py resume", out["next"])
        self.assertEqual(brief_queue.read(self.root)["entries"][1]["done"], [], "a held start is not marked done")
        self.assertIn("HELD since", self.queue("status"))
        with mock.patch.object(decided, "save", side_effect=OSError("disk full")):
            self.assertEqual(self.queue("next")["heldAt"], "setup-start")
        self.assertEqual(len(self.steps), 3, "while held, `next` starts nothing")

        self.assertTrue(self.queue("resume")["resumed"])
        self.assertFalse(self.queue("resume")["resumed"])
        self.assertEqual(self.queue("next")["started"], "waiting")
        self.assertEqual(self.steps[-1], "waiting: setup-start")
        actions = [json.loads(l)["action"] for l in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines() if json.loads(l)["action"] != "transition"]
        self.assertEqual([a for a in actions if a in ("hold", "held", "resume")], ["hold", "held", "held", "resume"])
        # What each step looked at is kept with its answer. The second look at the hold saw nothing new.
        kept = [(r["about"], r["basis"]["step"], bool(r["basis"]["queue"]["hold"]), r["answer"]["stop"])
                for r in decided.rows(decided.folder(self.root), "queue/next")]
        self.assertEqual(kept, [("ended", "domain-land", True, None), ("ended", "checkpoint", True, None), ("ended", "cleanup", True, None),
                                ("waiting", "setup-start", True, "held"), ("waiting", "setup-start", False, {"started": "waiting"})])

    def test_a_step_runs_although_what_it_looked_at_cannot_be_described(self):
        with mock.patch.object(brief_queue.queue_order, "standing", side_effect=KeyError("state")):
            self.assertEqual(self.queue("next", "--finished")["started"], "waiting")
        self.assertEqual(self.steps, ["ended: domain-land", "ended: checkpoint", "ended: cleanup", "waiting: setup-start"])
        self.assertEqual({(g["decision"], g["error"]) for g in decided.gaps(decided.folder(self.root))}, {("queue/next", "KeyError")})

    def test_a_change_and_its_row_in_the_log_are_saved_together_or_not_at_all(self):
        rows = lambda: [r["action"] for r in map(json.loads, brief_queue.queue_state.journal_lines(self.root))]
        with self.assertRaises(KeyboardInterrupt), brief_queue.locked(self.root) as data:
            brief_queue.queue_state.transition(data, "hold", "person", "test", record={"since": "now", "by": "someone", "reason": None})
            brief_queue.log(self.root, "hold", None)
            raise KeyboardInterrupt
        self.assertEqual((brief_queue.read(self.root).get("hold"), rows()), (None, []))
        with mock.patch.object(brief_queue.queue_state, "_put", wraps=brief_queue.queue_state._put) as put:
            self.queue("hold")
        self.assertEqual(put.call_count, 2, "both rows come from the intent of the one save")
        self.assertEqual((bool(brief_queue.read(self.root)["hold"]), rows()), (True, ["transition", "hold"]))
        self.assertTrue(all(json.loads(line)["by"] for line in brief_queue.queue_state.journal_lines(self.root)))
        other = self.root / "another"
        (other / "llm-dlc/loop-summaries").mkdir(parents=True)
        with brief_queue.locked(self.root):
            brief_queue.log(other, "hold", None)
        self.assertEqual(rows(), ["transition", "hold"])
        self.assertEqual([json.loads(line)["action"] for line in brief_queue.queue_state.journal_lines(other)], ["hold"])


class TheHoldAfter(HeldQueue):
    """A brief with holdAfter=yes holds the queue once it is done; the briefs before it run on."""

    def test_a_brief_that_asks_to_hold_after_it_stops_the_queue_once_it_is_done(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(brief_queue.main(["set", "ended", "holdAfter=maybe"], root=self.root), 1)
        self.queue("set", "ended", "holdAfter=yes")
        out = self.queue("next", "--finished")
        self.assertEqual(self.steps, ["ended: domain-land", "ended: checkpoint", "ended: cleanup"])
        self.assertEqual((out["done"], out["heldAfter"], out["heldAt"]), (["ended"], "ended", "setup-start"))
        hold = brief_queue.read(self.root)["hold"]
        self.assertIn("holdAfter=yes", hold["by"])
        self.assertIn("ended is done", hold["reason"])
        self.queue("resume")
        self.assertEqual(self.queue("next")["started"], "waiting", "the hold is ended as any other")


class ThePlannedHold(TwoWorkspaces):
    """`hold --after NAME` while briefs run (VF-139): nothing at work is interrupted, and nothing else starts."""

    LAND = ["domain-land", "checkpoint", "cleanup"]

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch("os.fsync", new=lambda fd: None))   # nothing here is about a power cut
        self.enterContext(mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *a: None))
        self.queue("next")
        self.steps.clear()

    def refused(self, *args):
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(brief_queue.main(list(args), root=self.root), 1)
        return said.getvalue()

    def stops(self, name, phase):
        data = brief_queue.read(self.root)
        return planned_hold.stops(data, next(e for e in data["entries"] if e["name"] == name), phase)

    def test_it_takes_effect_when_the_brief_has_landed_and_the_one_beside_it_still_lands(self):
        plan = self.queue("hold", "--after", "a", "--reason", "update itl")["plannedHold"]
        self.assertEqual((plan["awaited"], plan["goesOn"], plan["reason"]), (["a"], ["b"], "update itl"))
        said = self.queue("status")
        self.assertRegex(said, "HOLD PLANNED since .*: update itl; it takes effect when a has landed")
        self.assertIn("b goes on to the landing under the hold", said)
        self.assertNotIn("HELD since", said)
        self.assertNotIn("hold", self.queue("status", "--json"))
        self.assertEqual([self.stops(name, phase) for name in "ab" for phase in ("domain", "review", "final")], [None] * 6)

        out = self.queue("next", "--finished", "a")
        self.assertEqual((out["done"], out["heldAfter"], out["heldAt"], out["brief"]), (["a"], "a", "domain-start", "c"))
        self.assertRegex(out["hold"]["reason"], r"update itl \(planned .*, after a\)")
        self.assertRegex(self.queue("status"), "HELD since .*\n  b goes on to the landing under the hold")
        self.assertEqual([self.stops("b", phase) for phase in ("domain", "review", "final")], [None] * 3, "a restart and its review")
        self.assertEqual([self.stops("c", phase) for phase in ("domain", "review")], ["queue held"] * 2)
        data = brief_queue.read(self.root)
        self.assertEqual([planned_hold.goes_on(data, run) for run in ("b", "c", "another", None)], [True, False, False, False], "whose end wakes the queue")
        self.assertEqual(self.queue("next", "--finished", "b")["done"], ["b"])
        self.assertEqual(self.queue("next")["heldAt"], "domain-start")
        self.assertEqual(self.steps, [f"{name}: {step}" for name in "ab" for step in self.LAND], "nothing else has started")

        self.assertTrue(self.queue("resume")["resumed"])
        self.assertNotIn("plannedHold", brief_queue.read(self.root))
        self.assertEqual(self.queue("next")["started"], "c")

    def test_with_two_briefs_named_the_workspace_of_the_first_waits_for_the_other(self):
        self.queue("hold", "--after", "a", "b")
        out = self.queue("next", "--finished", "a")
        self.assertEqual((out["done"], "heldAfter" in out), (["a"], False))
        waits, = [row for row in [out, *out["others"]] if row["brief"] == "c"]
        self.assertEqual((waits["heldAt"], waits["plannedHold"]["over"], waits["plannedHold"]["awaited"]), ("domain-start", ["a"], ["b"]))
        self.assertIn("a is over, and the queue is to be held after b too", waits["next"])
        self.assertIn("takes effect when b has landed (a already is over)", self.queue("status"))
        out = self.queue("next", "--finished", "b")
        self.assertEqual((out["done"], out["heldAfter"], bool(out["hold"])), (["b"], "a, b", True))
        self.assertEqual(self.steps, [f"{name}: {step}" for name in "ab" for step in self.LAND])

    def test_a_brief_named_that_waits_behind_another_named_one_still_gets_its_turn(self):
        self.queue("hold", "--after", "a", "c")
        self.assertEqual(self.queue("next", "--finished", "a")["started"], "c")
        self.assertEqual(self.queue("next", "--finished", "c")["heldAfter"], "a, c")

    def test_a_brief_added_to_the_plan_during_the_landing_is_waited_for(self):
        self.queue("hold", "--after", "a")
        take = brief_queue.step

        def step(root, data, entry, s, name, finished):
            if (entry["name"], name) == ("a", "domain-land"):
                self.queue("hold", "--after", "b")
            return take(root, data, entry, s, name, finished)

        with mock.patch.object(brief_queue, "step", step):
            out = self.queue("next", "--finished", "a")
        self.assertEqual((out["done"], brief_queue.read(self.root).get("hold")), (["a"], None))
        self.assertEqual(planned_hold.awaited(brief_queue.read(self.root)), ["b"])
        self.assertNotIn("c: domain-start", self.steps)

    def test_a_brief_that_leaves_the_queue_instead_holds_it_as_well(self):
        for command in (("hold", "a", "--reason", "a look"), ("remove", "a")):
            with self.subTest(command[0]):
                before = (self.root / brief_queue.QUEUE).read_bytes()
                self.queue("hold", "--after", "a")
                answer = self.queue(*command)
                self.assertIn("after a", brief_queue.read(self.root)["hold"]["reason"])
                self.assertEqual("queueHeld" in answer, command[0] == "hold")
                (self.root / brief_queue.QUEUE).write_bytes(before)

    def _aside_by_policy(self):
        """Brief a waits for its final pass, set aside by policy, and the plan names a and b."""
        self.queue("hold", "--after", "a", "b")
        with brief_queue.locked(self.root) as data:
            data["entries"][0].update(state="review", done=["domain-start", "review-start"], runs={"domain": "a", "review": "a-review"})
        self.queue("hold", "a", "--policy", "provider-filter-stop", "--reason", "made up")
        self.enterContext(mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: True))
        self.enterContext(mock.patch.object(brief_queue.person, "actor", lambda: {"kind": "person", "known": "terminal"}))
        self.enterContext(mock.patch.object(brief_queue, "stopped_review", lambda *a: {"run": "a-review", "finished": 1, "planned": 3}))
        return lambda: self.queue("release", "a", "--end-review", "--reason", "an exception")

    def test_a_stopped_review_that_a_person_ends_is_waited_for_again(self):
        release = self._aside_by_policy()
        self.assertEqual(planned_hold.awaited(brief_queue.read(self.root)), ["b"])
        self.assertIn("takes effect when b has landed (a already is over)", self.queue("status"))
        release()
        self.assertEqual(planned_hold.awaited(brief_queue.read(self.root)), ["a", "b"])
        self.assertIn("takes effect when a and b have landed", self.queue("status"))
        self.assertIsNone(self.stops("a", "final"), "the plan stops neither its final pass")
        self.assertEqual(self.queue("next", "--finished", "b")["done"], ["b"])
        self.assertNotIn("hold", brief_queue.read(self.root), "nor its landing, when the other one lands first")
        self.assertIsNone(self.stops("a", "final"))

    def test_a_stopped_review_ended_after_the_hold_took_effect_waits_for_resume(self):
        release = self._aside_by_policy()
        self.assertEqual(self.queue("next", "--finished", "b")["heldAfter"], "a, b")
        release()
        self.assertEqual(self.stops("a", "final"), "queue held")
        self.queue("resume")
        self.assertIsNone(self.stops("a", "final"))

    def test_a_hold_by_hand_is_as_strict_as_ever_and_leaves_the_plan_standing(self):
        self.queue("hold", "--after", "a")
        answer = self.queue("hold", "--reason", "now")
        self.assertEqual(answer["stopsBriefs"], ["a", "b"])
        self.assertIn("`hold --after a b`", answer["next"][0], "it says how to let them land first")
        self.assertEqual(self.stops("a", "review"), "queue held")
        self.assertEqual(self.queue("resume")["stillPlanned"]["after"], ["a"])
        self.queue("next", "--finished", "a")
        self.assertIsNone(self.stops("b", "review"))
        self.assertTrue(self.queue("hold")["already"])
        self.assertEqual(self.stops("b", "review"), "queue held", "said again by hand, it stops the one at work too")

    def test_status_tells_a_hold_by_hand_from_the_plan_beside_it(self):
        self.queue("hold", "--after", "a")
        self.queue("hold", "--reason", "now")
        said = self.queue("status")
        self.assertIn("starts nothing until `resume`", said)
        self.assertIn("The first `resume` ends only the hold there is now, and a second one withdraws this plan", said)
        self.assertNotIn("goes on to the landing", said, "nothing does while the hold by hand stands")
        self.queue("resume")
        self.queue("next", "--finished", "a")
        self.assertIn("starts nothing else until `resume`", self.queue("status"))

    def test_a_brief_beside_it_that_is_still_in_its_setup_lands_that_and_waits_before_its_domain_run(self):
        with brief_queue.locked(self.root) as data:
            data["entries"][1].update(state="setup", done=["setup-start"], runs={"setup": "b-setup"}, settings={"workspace": "stream-2", "setup": "yes"})
        plan = self.queue("hold", "--after", "a")["plannedHold"]
        self.assertEqual((plan["goesOn"], plan["landsSetup"]), ([], ["b"]))
        out = self.queue("next", "--finished", "a")
        self.assertEqual(out["steps"][-2:], ["b: setup-land", "b: notes"])
        self.assertIn(("b", "domain-start"), [(row["brief"], row["heldAt"]) for row in [out, *out["others"]]])
        self.assertEqual((self.stops("b", "setup"), self.stops("b", "domain")), (None, "queue held"), "its setup may be continued")
        self.assertIn("b lands its setup under the hold. The domain run waits", self.queue("status"))

    def test_a_plan_that_older_code_left_due_holds_all_the_same(self):
        self.queue("hold", "--after", "a")
        stored = json.loads((self.root / brief_queue.QUEUE).read_bytes())
        stored["entries"][0]["state"] = "done"
        (self.root / brief_queue.QUEUE).write_text(json.dumps(stored))
        self.assertIn("it takes effect with the next change of the queue", self.queue("status"))
        self.assertEqual([self.stops("c", "domain"), self.stops("b", "review")], ["queue held", None])
        out = self.queue("next")
        self.assertIn(("c", "domain-start"), [(row["brief"], row.get("heldAt")) for row in [out, *out["others"]]])
        self.queue("set", "c", "effort=high")
        self.assertTrue(brief_queue.read(self.root)["hold"])

    def test_what_it_refuses_and_how_a_plan_is_withdrawn(self):
        self.assertIn("no brief nobody on the queue", self.refused("hold", "--after", "nobody"))
        self.assertIn("name the briefs behind them alone", self.refused("hold", "a", "--after", "b"))
        self.queue("hold", "--after", "a")
        self.assertEqual(self.queue("resume")["withdrawn"]["after"], ["a"])
        self.assertEqual(self.queue("next", "--finished", "a")["started"], "c")
        self.assertIn("a has landed already", self.refused("hold", "--after", "a"))
        self.queue("hold")
        self.assertIn("the queue is held already", self.refused("hold", "--after", "b"))
        rows = [row for row in map(json.loads, brief_queue.queue_state.journal_lines(self.root)) if not row.get("name")]
        self.assertEqual([row["action"] for row in rows], ["plan-hold", "withdraw-plan", "transition", "hold"])
        self.assertEqual(queue_history.replay(rows)["differences"], [], "the check of the log knows these lines")

    def test_the_file_has_no_field_that_the_code_of_a_running_brief_would_refuse(self):
        # Its controller and its workspace read the queue with the code that they started with. These are the fields of then.
        before = json.loads((self.root / brief_queue.QUEUE).read_bytes())
        known = {"version", "entries", "deadLetter", "defaults", "kinds", "hold", "earlySetup", "landings", "sessions",
                 "sessionHistory", "flaggedSessions", "watchSaid"}
        for command in (("hold", "--after", "a"), ("next", "--finished", "a")):
            self.queue(*command)
            stored = json.loads((self.root / brief_queue.QUEUE).read_bytes())
            self.assertEqual((stored.keys() - known, stored["landings"].keys()), (set(), {"plannedHold"}))
        self.assertEqual(stored["hold"].keys(), {"by", "since", "source", "reason"})
        self.queue("resume")
        self.assertEqual(json.loads((self.root / brief_queue.QUEUE).read_bytes()).keys(), before.keys() | {"entries"})


SESSION = "0a0a0a0a-1111-4222-8333-444455556666"


class TheHandoverOfASession(unittest.TestCase):
    """A domain start that continues a session: what is measured, and what is done when it is near its compaction point."""

    def test_near_its_compaction_point_a_session_is_compacted_first_or_left_for_a_new_one_as_the_setting_says(self):
        decide = brief_queue.handover_decision
        self.assertEqual((brief_queue.DEFAULTS["handover"], brief_queue.DEFAULTS["handoverCompactAt"]), ("compact", "450k"))
        for context, near in ((450_000, True), (585_691, True), (449_999, False), (0, False)):
            self.assertEqual(decide("compact", context, 450_000)[0], "compact-first" if near else "nothing", context)
            self.assertEqual(decide("new", context, 450_000)[0], "new-session" if near else "nothing", context)
            self.assertEqual(decide("off", context, 450_000), ("nothing", "handover=off: nothing is measured"), context)
        for setting in brief_queue.queue_settings.HANDOVER:  # what cannot be known is not acted on
            self.assertEqual(decide(setting, None, 450_000)[0], "nothing", setting)
        self.assertEqual(decide("compact", None, 450_000)[1], "the session's context is unknown")
        self.assertEqual(decide("new", None, 450_000, compacted=True), ("nothing", "the session was compacted after its last model call"))
        self.assertIn("at launch", decide("compact", 401_794, 450_000)[1])
        requested = decide("compact", 585_691, 450_000)[1]
        self.assertIn("585,691 tokens of context, at or over the 450,000", requested)
        self.assertIn("requests compaction", requested)
        self.assertEqual(brief_queue.checked({"handover": "new", "handoverCompactAt": "0.5M"}), {"handover": "new", "handoverCompactAt": "0.5M"})
        for bad, why in (({"handover": "sometimes"}, "handover is compact, new, off"), ({"handoverCompactAt": "lots"}, "not a count of tokens"),
                         ({"handoverCompactAt": "12"}, "leaves no room for a turn")):
            with self.assertRaisesRegex(brief_queue.Problem, why):
                brief_queue.checked(bad)

    def start(self, measured, **settings):
        """One `next` on a queue of one brief whose domain run is to continue SESSION: (its report, what the run
        was started with, the queue afterwards, the log's last line)."""
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (root / brief_queue.QUEUE).write_text(json.dumps({
            "defaults": {"client": "claude", "setup": "none", **settings}, "lastSessions": {"claude": SESSION}, "lastSession": SESSION,
            "lastSessionClient": "claude", "entries": [{"name": "thing", "state": "queued", "source": "t.md", "copy": "t.md", "done": [],
                                                        "runs": {}, "settings": {}}]}))
        started, asked = [], []

        def run_tool(root, *args):
            started.append(list(map(str, args)))
            return {"session": args[args.index("--session") + 1] if "--session" in args else "a-new-session", "model": "made-up"}

        def context(folder, client, session):
            asked.append((client, session))
            return measured

        with mock.patch.object(brief_queue, "run_tool", run_tool), mock.patch.object(brief_queue, "onto_line", lambda root, w: "a stand-in"), \
                mock.patch.object(brief_queue, "prompt_files", lambda root, e, s: (Path("first.txt"), Path("continue.txt"))), \
                mock.patch.object(brief_queue, "commit", lambda *a: None), \
                mock.patch.object(brief_queue.run_common, "workspaces", lambda root: {}), \
                mock.patch.object(brief_queue.single_run, "session_context", context):
            report = brief_queue.cmd_next(root, False)
        self.assertEqual(len(started), 1, report)
        logged = json.loads(brief_queue.queue_state.journal_bytes(root).decode().splitlines()[-1])
        return report, started[0], brief_queue.read(root), logged, asked

    def test_a_domain_start_compacts_a_near_session_first_and_says_what_it_measured(self):
        report, args, data, logged, asked = self.start({"contextTokens": 585_691, "basis": "the usage of its last model call"})
        self.assertEqual(asked, [("claude", SESSION)])
        self.assertEqual((args[args.index("--session") + 1], "--compact-first" in args), (SESSION, True))
        handed = report["handover"]
        self.assertEqual({k: handed[k] for k in ("session", "contextTokens", "threshold", "setting", "did")},
                         {"session": SESSION, "contextTokens": 585_691, "threshold": 450_000, "setting": "compact", "did": "compact-first"})
        self.assertEqual((logged["action"], logged["handover"], data["entries"][0]["handover"]), ("start", handed, handed))
        # Under the threshold, or unknown: continued as it always was, and that is said too.
        for measured, why in (({"contextTokens": 61_000}, "61,000 tokens of context, under the 450,000"),
                              ({"contextTokens": None, "basis": "no log of the session"}, "the session's context is unknown"),
                              ({"contextTokens": None, "compactedSince": True}, "compacted after its last model call")):
            report, args, data, logged, _ = self.start(measured)
            self.assertEqual((args[args.index("--session") + 1], "--compact-first" in args, report["handover"]["did"]), (SESSION, False, "nothing"))
            self.assertIn(why, logged["handover"]["why"])
            self.assertIs(logged["handover"]["compactedSince"], measured.get("compactedSince", False))
            with mock.patch.object(brief_queue.single_run, "session_context", return_value=measured):
                settings = dict(reviewCompactAt="450k", reviewHandover="compact", reviewClient="claude")
                self.assertEqual(brief_queue.review_handover(TOOLS, settings, TOOLS, SESSION), logged["handover"])
        report, args, _, _, _ = self.start({"contextTokens": 300_000}, handoverCompactAt="250k")
        self.assertEqual(("--compact-first" in args, report["handover"]["threshold"]), (True, 250_000))

    def test_under_handover_new_a_near_session_is_left_and_a_new_one_started_and_under_off_nothing_is_measured(self):
        report, args, data, logged, _ = self.start({"contextTokens": 585_691}, handover="new")
        self.assertEqual(("--session" in args, "--compact-first" in args), (False, False))
        self.assertEqual((report["handover"]["did"], report["handover"]["session"], report["session"]), ("new-session", SESSION, "a-new-session"))
        self.assertIn("this one is left as it is", logged["handover"]["why"])
        self.assertEqual(brief_queue.queue_state.legacy_sessions(data)["lastSessions"], {"claude": "a-new-session"}, "the next brief continues the new session")
        report, args, _, logged, asked = self.start({"contextTokens": 585_691}, handover="off")
        self.assertEqual((asked, args[args.index("--session") + 1], "--compact-first" in args), ([], SESSION, False))
        self.assertEqual((logged["handover"]["did"], logged["handover"]["contextTokens"]), ("nothing", None))
        # A run that starts a new session anyway has nothing to hand over.
        report, args, _, logged, asked = self.start({"contextTokens": 585_691}, session="new")
        self.assertEqual((asked, "--session" in args, "handover" in report, "handover" in logged), ([], False, False, False))


class Checkout(unittest.TestCase):
    """A made-up jj repository for the queue's line, with a brief waiting on the queue. A run the queue would start is
    recorded, and nothing is started."""

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.tmp / "checkout"
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull, "HOME": str(self.tmp / "home"),
               "XDG_STATE_HOME": str(self.tmp / "state")}
        self.enterContext(mock.patch.dict(os.environ, env))
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n__pycache__/\n")
        (self.root / "llm-dlc/loops/thing.md").write_text("# A thing\n")
        shutil.copy(TOOLS.parent / "loops/domain-prompt-aspirational.md", self.root / "llm-dlc/loops")
        self.jj("git", "init", "--colocate", str(self.root), cwd=self.tmp)
        self.jj("commit", "-m", "The made-up checkout")
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        self.write({"defaults": {}, "entries": [{"name": "thing", "state": "queued", "source": "thing.md", "copy": "llm-dlc/loops/thing.md",
                                                 "settings": {"setup": "none"}, "done": [], "runs": {}}]})
        self.starts, self.commits = [], []

        def run_tool(root, command, run, *args):
            self.starts.append((command, run))
            return {"session": f"a-made-up-session-{len(self.starts)}", "model": "made-up"}

        for p in (mock.patch.object(brief_queue, "run_tool", run_tool), mock.patch.object(brief_queue, "onto_line", lambda root, w: "a stand-in"),
                  mock.patch.object(brief_queue, "commit", self.commit), mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *args: None)):
            self.enterContext(p)

    def jj(self, *args, cwd=None):
        return subprocess.run(["jj", "--quiet", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True).stdout

    def commit(self, root, paths, title, body):
        """brief_queue.commit's stand-in: these files alone, as `sync.py commit --only` commits them."""
        paths = brief_queue.changed(root, paths)
        if paths:
            self.commits.append(title)
            self.jj("commit", "-m", title, "--", *paths)

    def write(self, data):
        (self.root / brief_queue.QUEUE).write_text(json.dumps(data))

    def logged(self):
        return [json.loads(line) for line in brief_queue.queue_state.journal_lines(self.root)]

    def queue(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(brief_queue.main(list(args), root=self.root), status, err.getvalue() + out.getvalue())
        return json.loads(out.getvalue())

    def head(self, rev="@-"):
        return self.jj("log", "--no-graph", "-r", rev, "-T", "commit_id")

    def conflict(self):
        """Two commits that write the same file, and the working copy a merge of them: an unresolved conflict."""
        base = self.head()
        (self.root / "shared.txt").write_text("the line's own\n")
        self.jj("commit", "-m", "The line writes a file")
        ours = self.head()
        self.jj("new", base)
        (self.root / "shared.txt").write_text("the run's\n")
        self.jj("commit", "-m", "A run writes the same file")
        self.jj("new", ours, self.head())
        return ours


@cost("tool")
class AConflictedLine(Checkout):
    """`next` records nothing on a line with an unresolved conflict (run 44's handover went into one)."""

    def commits_made(self):
        return len(self.jj("log", "--no-graph", "-r", "all()", "-T", 'change_id ++ "\n"').split())

    @cost("tool")
    def test_next_records_nothing_on_a_line_with_an_unresolved_conflict_and_says_which_files(self):
        ours = self.conflict()
        before, made = (self.root / brief_queue.QUEUE).read_bytes(), self.commits_made()
        for command in (["next"], ["next", "--finished"]):
            out = self.queue(*command, status=1)
            self.assertIn("the watcher's line has an unresolved conflict in shared.txt", out["refused"])
            self.assertIn("records nothing on it", out["refused"])
            self.assertEqual((out["conflicted"], list(out["conflictedCommits"].values())), (["shared.txt"], [["shared.txt"]]))
            self.assertIn("Resolve the conflict, or take the merge back", out["next"])
            self.assertIn("brief_queue.py next` again", out["next"])
        self.assertEqual(((self.root / brief_queue.QUEUE).read_bytes(), bool(brief_queue.queue_state.journal_bytes(self.root)), self.starts, self.commits,
                          self.commits_made()), (before, False, [], [], made), "no queue change, no log line, no step, no commit")
        # The merge taken back, the same call goes through.
        self.jj("new", ours)  # jj drops the merge it leaves: nothing was written into it
        out = self.queue("next")
        self.assertNotIn("refused", out)
        self.assertEqual(self.starts, [("start", "thing")])


@cost("tool")
class ALandingThatLeavesAConflict(Checkout):
    @cost("tool")
    def test_a_step_that_leaves_the_line_conflicted_is_not_followed_by_the_handover_commit(self):
        self.write({"defaults": {}, "entries": [{"name": "ended", "state": "domain", "source": "a.md", "copy": "a.md", "settings": {"setup": "none"},
                                                  "done": ["domain-start"], "runs": {"domain": "ended"}}]})

        def step(root, data, entry, s, name, finished):
            self.conflict()  # a landing that failed half-way and left its merge
            raise brief_queue.Problem("the merge conflicts in shared.txt")

        with mock.patch.object(brief_queue, "step", step):
            out = self.queue("next", "--finished")
        self.assertEqual((out["failedAt"], out["problem"]), ("domain-land", "the merge conflicts in shared.txt"))
        self.assertIn("the line has an unresolved conflict in shared.txt: the queue's log is left uncommitted", out["logNotCommitted"])
        self.assertEqual((self.commits, [e["action"] for e in self.logged() if e["action"] != "transition"], brief_queue.changed(self.root, [brief_queue.LOG])),
                         ([], ["failed"], [brief_queue.LOG]), "what failed is in the log, and no commit went into the conflicted merge")


class TheHandover(unittest.TestCase):
    """Two briefs, from the inbox and from `add`, run one after the other through `next`."""
    setUp_runs = test_single_run.SingleRunFixture.prepare_run
    jj = test_single_run.SingleRunTest.jj
    end = test_single_run.SingleRunTest.end
    tool = test_single_run.SingleRunTest.tool
    wait = test_single_run.SingleRunTest.wait
    calls = test_single_run.SingleRunTest.calls
    prompts = test_single_run.SingleRunTest.prompts
    run_dir = test_single_run.SingleRunTest.run_dir

    def setUp(self):
        self.setUp_runs()
        loops = self.root / "llm-dlc/loops"
        loops.mkdir(parents=True)
        for name in ("setup-agent-template.md", "domain-prompt-aspirational.md", "domain-prompt-aspirational-product.md"):
            shutil.copy(TOOLS.parent / "loops" / name, loops / name)
        # A stand-in sync.py for what a landing asks of it: a merge is committed with its message, adopting logs
        # answers that there is none to take, and the rest (the decisions check, regenerating trace files) has
        # nothing to do here.
        (self.root / "llm-dlc/tools/sync.py").write_text(
            "import subprocess, sys\n"
            "args = sys.argv[1:]\n"
            "if args[:1] == ['commit']:\n"
            "    sys.exit(subprocess.run(['jj', '--quiet', 'commit', '-m', args[args.index('-m') + 1]]).returncode)\n"
            "if args == ['check', '--trace-inputs', '--json']:\n"
            "    print('{\"counts\": {\"present\": 0, \"adopted\": 0, \"missing\": 0}, \"logs\": [], \"problems\": []}')\n")
        self.jj("describe", "-m", "The templates")
        self.jj("new")
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.analysis = self.home / "code/scripts/analysis"
        self.analysis.mkdir(parents=True)
        self.checkpoints = []
        patches = [mock.patch.dict(os.environ, {"HOME": str(self.home), "STANDIN_MODES": "commit"}),
                   mock.patch.object(brief_queue, "commit", self.commit),
                   mock.patch.object(brief_queue, "checkpoint", lambda root: self.checkpoints.append(1) or {"checkpoint": "made up"}),
                   mock.patch.object(brief_queue, "pruned", lambda root: {"removed": [], "kept": [], "bytes": 0})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def commit(self, root, paths, title, body):
        paths = brief_queue.changed(root, paths)
        if paths:
            self.jj("commit", "-m", title, "--", *paths)

    def queue(self, *args, ok=True):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = brief_queue.main([str(a) for a in args], root=self.root)
        if ok:
            self.assertEqual(status, 0, err.getvalue() + out.getvalue())
        return status, out.getvalue(), err.getvalue()

    def data(self, *args):
        return json.loads(self.queue(*args)[1])

    def finish(self, run):
        """The run's cycle has ended: the watcher stops it, as at a run's end."""
        self.wait(run)
        self.tool("answer", run, "stop", "--reason", "Its outcome is reached.")
        self.wait(run, kind="ended")

    @cost("tool")
    def test_two_briefs_run_one_after_the_other_with_setup_notes_landing_and_a_checkpoint_between(self):
        (self.analysis / "made-up-thing-brief.md").write_text("# The made-up thing\n\nIt should work.\n")
        (self.analysis / "other.md").write_text("---\nqueue.setup: none\n---\n# The other thing\n")
        self.data("defaults", "client=claude", "model=claude-fable-5-2", "effort=high", "memory=none", "workspace=ws",
                  "session=new")
        self.assertEqual(self.data("add", self.analysis / "made-up-thing-brief.md")["name"], "made-up-thing")
        added = self.data("add", self.analysis / "other.md", "cycles=2")
        self.assertEqual((added["name"], added["copy"], added["settings"]), ("other", "llm-dlc/loops/other.md",
                                                                             {"setup": "none", "cycles": "2"}))
        self.assertIn("is on the queue already", self.queue("add", self.analysis / "other.md", ok=False)[2])
        self.assertIn("unknown setting", self.queue("add", self.analysis / "made-up-thing-brief.md", "modle=x", ok=False)[2])
        self.data("move", "other", "--first")
        self.assertEqual([r["name"] for r in self.data("status", "--json")["queue"]], ["other", "made-up-thing"])
        self.assertTrue((self.root / "llm-dlc/loops/made-up-thing-brief.md").is_file())

        # 1. `other` has no setup phase: its domain run starts at once, with the template's texts.
        out = self.data("next")
        self.assertEqual((out["brief"], out["started"]), ("other", "other"))
        self.assertIn("its run other is under way", self.queue("move", "other", "--after", "made-up-thing", ok=False)[2])
        self.assertEqual(self.data("next")["underWay"], "other", "while the run is under way, nothing is handed over")
        self.finish("other")
        stopped = self.data("next")
        self.assertEqual(stopped["stopped"], "other")
        self.assertIn("--finished", stopped["next"])
        first = [p for p in self.prompts() if p.startswith("Review")][0]
        self.assertTrue(first.startswith("Review and implement `~/code/scripts/analysis/other.md`."), first[:90])
        self.assertNotIn("The last few runs have gone quite well", first)  # a product brief: the texts of its kind
        self.assertIn("The brief for this work is `llm-dlc/loops/other.md`.", first)

        # 2. Finished: landed, checkpointed, and the next brief's setup run started, in one call.
        out = self.data("next", "--finished")
        self.assertEqual(out.get("done"), ["other"], out)
        self.assertEqual(out["steps"], ["other: domain-land", "other: checkpoint", "other: cleanup"])
        self.assertEqual((out["brief"], out["started"]), ("made-up-thing", "made-up-thing-setup"))
        self.assertIn("yours to decide", out["forTheUser"][0])
        self.assertEqual(len(self.checkpoints), 1)
        landed = json.loads((self.run_dir("other") / "watch.json").read_text())["landed"].split()[0]
        self.assertTrue(self.jj("log", "-r", f"{landed} & ::ws@-", "--no-graph", "-T", "commit_id"),
                        "the setup run starts from the line with the landed brief")

        # 3. The setup agent writes its record in the workspace; `next --finished` lands it, puts the notes into both
        #    copies of the brief, and starts the domain run from the line that has them.
        self.finish("made-up-thing-setup")
        folder = test_single_run.single_run.run_common.workspaces(self.root)["ws"]
        (folder / "llm-dlc/loops/made-up-thing-brief-setup.md").write_text("# Setup\n\nDetail.\n\n" + NOTES)
        subprocess.run(["jj", "--quiet", "commit", "-m", "The setup record"], cwd=folder, check=True, capture_output=True)
        out = self.data("next", "--finished")
        self.assertEqual(out["steps"], ["made-up-thing: setup-land", "made-up-thing: notes"])
        self.assertEqual(out["started"], "made-up-thing")
        for copy in (self.root / "llm-dlc/loops/made-up-thing-brief.md", self.analysis / "made-up-thing-brief.md"):
            self.assertTrue(copy.read_text().endswith(NOTES), copy)
        self.assertTrue((folder / "llm-dlc/loops/made-up-thing-brief.md").read_text().endswith(NOTES),
                        "the domain run starts from the line with the notes")
        self.assertEqual(json.loads((self.run_dir("made-up-thing") / "watch.json").read_text())["workspace"], "ws")

        # 4. The last brief ends: the queue is empty, and the report and the log say what happened.
        self.finish("made-up-thing")
        out = self.data("next", "--finished")
        self.assertEqual((out["done"], out["next"]), (["made-up-thing"], "the queue is empty: nothing to start"))
        self.assertEqual(len(self.checkpoints), 2)
        report = self.data("report", "--json")
        self.assertEqual([(r["name"], r["state"], [x["run"] for x in r["runs"]]) for r in report],
                         [("other", "done", ["other"]), ("made-up-thing", "done", ["made-up-thing-setup", "made-up-thing"])])
        actions = [json.loads(line)["action"] for line in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines() if json.loads(line)["action"] != "transition"]
        self.assertEqual(actions, ["defaults", "add", "add", "move", "start", "done", "start", "notes", "start", "done"])
        self.assertEqual(brief_queue.changed(self.root, [brief_queue.LOG]), [], "the log is committed with the queue's commits")

    @cost("tool")
    def test_two_briefs_run_side_by_side_and_land_in_the_order_they_finish(self):
        self.data("defaults", "client=claude", "model=claude-fable-5-2", "effort=high", "memory=none", "setup=none", "session=new")
        for name in ("one", "two"):
            (self.analysis / f"{name}.md").write_text(f"# The thing {name}\n")
            self.data("add", self.analysis / f"{name}.md", f"workspace={name}-ws")
        with mock.patch.dict(os.environ, {"STANDIN_MODES": "idle"}):
            out = self.data("next")
        self.assertEqual((out["started"], [row["started"] for row in out["others"]]), ("one", ["two"]))
        for name in ("one", "two"):  # both runs are at work: their cycles end, and each waits for its own answer
            self.wait(name)
        for name in ("one", "two"):
            self.tool("answer", name, "stop", "--reason", "Its outcome is reached.")
        self.wait("two", kind="ended")
        folders = test_single_run.single_run.run_common.workspaces(self.root)
        for name in ("one", "two"):
            (folders[f"{name}-ws"] / f"{name}.txt").write_text(name)
            subprocess.run(["jj", "--quiet", "commit", "-m", f"The work of {name}"], cwd=folders[f"{name}-ws"], check=True, capture_output=True)
        out = self.data("next", "--finished", "two")
        self.assertEqual((out["done"], out["brief"]), (["two"], "one"), "the later one in the queue lands first")
        self.assertFalse((self.root / "one.txt").exists())
        self.wait("one", kind="ended")
        self.assertEqual(self.data("next", "--finished", "one")["done"], ["one"])
        self.assertEqual([(self.root / f"{name}.txt").read_text() for name in ("one", "two")], ["one", "two"])

    @cost("tool")
    def test_a_step_that_fails_is_named_and_the_next_call_carries_on_from_it(self):
        (self.analysis / "thing.md").write_text("# A thing\n")
        self.data("defaults", "client=claude", "model=claude-fable-5-2", "effort=high", "memory=none", "setup=none")
        # A template that is not there is refused when it is named (until 2026-12-03 the name was taken, and the
        # mistake showed when the run was to start). One that goes missing afterwards still fails the step.
        self.assertIn("no prompt template llm-dlc/loops/domain-prompt-missing.md", self.queue("defaults", "prompt=missing", ok=False)[2])
        self.data("add", self.analysis / "thing.md")
        (self.root / "llm-dlc/loops/domain-prompt-aspirational-product.md").unlink()
        out = self.data("next")
        self.assertEqual((out["failedAt"], out["brief"]), ("domain-start", "thing"))
        self.assertIn("no prompt template llm-dlc/loops/domain-prompt-aspirational-product.md", out["problem"])
        self.assertIn("PROBLEM domain-start", self.queue("list")[1])
        self.data("set", "thing", "prompt=aspirational")
        out = self.data("next")
        self.assertEqual(out["started"], "thing")
        self.assertNotIn("PROBLEM", self.queue("list")[1])
        self.assertIn("under way", self.queue("remove", "thing", ok=False)[2])
        self.assertIn("not a session id", self.queue("defaults", "--last-session", "nope", ok=False)[2])
        self.assertEqual(self.data("defaults", "--last-session", test_single_run.PARENT)["lastSession"], test_single_run.PARENT)
        named = self.data("defaults", "--last-session", test_single_run.PARENT, "--last-session-client", "codex")
        self.assertEqual(named["lastSessions"], {"claude": test_single_run.PARENT, "codex": test_single_run.PARENT},
                         "the defaults' client (claude here) unless another is named")



class TheQueuesRecordsNameNoHome(unittest.TestCase):
    """What the queue commits (its log, a blocker, an event, a commit's message) names files relative to the checkout
    or with `~`, whatever a failing command printed: on 2026-12-05/06 a blocker quoted an absolute path into all four,
    and `check` raised each commit message as an error that only a history rewrite settled."""

    HOME = "/home/made-up-reader"

    def setUp(self):
        self.enterContext(mock.patch.object(Path, "home", classmethod(lambda cls: Path(self.HOME))))
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.said = (f"single_run.py: {self.tmp}/llm-dlc/loops/pr-x-brief-setup.md has no `## Setup record` section; the "
                     f"brief was read from {self.HOME}/code/briefs/pr-x.md")
        self.clean = "single_run.py: llm-dlc/loops/pr-x-brief-setup.md has no `## Setup record` section; the brief was read from ~/code/briefs/pr-x.md"

    def no_home(self, text: str) -> None:
        self.assertNotIn(self.HOME, text)
        self.assertNotIn(str(self.tmp), text)

    def test_a_failing_run_tools_words_become_a_blocker_that_names_files_from_the_checkout(self):
        def failing(args, root=None):
            print(self.said, file=sys.stderr)
            return 1
        with mock.patch.object(brief_queue.single_run, "main", failing), self.assertRaises(brief_queue.Problem) as raised:
            brief_queue.run_tool(self.tmp, "notes", "pr-x-brief-setup")
        self.assertEqual(str(raised.exception), "single_run.py notes pr-x-brief-setup: " + self.clean)
        # The run tool itself says a problem that way, to a person as to the queue.
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(brief_queue.single_run.main(["status", "made-up"], root=self.tmp), 1)
        self.assertIn("single_run.py: no run made-up here (llm-dlc/loop-summaries/single-made-up)", err.getvalue())
        self.no_home(err.getvalue())

    def test_a_line_of_the_log_and_a_set_aside_entrys_blocker_name_no_home(self):
        brief_queue.log(self.tmp, "notes", "pr-x", changed=[f"{self.tmp}/llm-dlc/loops/pr-x-brief.md", f"{self.HOME}/code/briefs/pr-x.md"])
        entry = {"done": [], "runs": {}, "name": "pr-x-brief", "state": "setup"}
        data = {"entries": [entry]}
        with mock.patch.object(brief_queue, "line", lambda root: "line-1"), mock.patch.object(brief_queue, "who", lambda: "a test"):
            mark = brief_queue.set_aside(self.tmp, data, entry, {"kind": "person", "stage": "setup", "step": None, "why": self.said},
                                         {"since": "then", "by": "a test", "reason": "made up"})
        self.assertEqual((mark["blocker"]["why"], data["deadLetter"][0]["deadLetter"]["blocker"]["why"]), (self.clean, self.clean))
        log = brief_queue.queue_state.journal_bytes(self.tmp).decode()
        self.no_home(log)
        first, second = [json.loads(line) for line in log.splitlines()]
        self.assertEqual(first["changed"], ["llm-dlc/loops/pr-x-brief.md", "~/code/briefs/pr-x.md"])
        self.assertEqual(second["blocker"]["why"], self.clean)

    def test_the_queues_commit_gives_sync_a_message_that_names_no_home(self):
        given = []

        class Process:
            stdout, stderr, returncode = io.StringIO("in the commit: llm-dlc/loops/queue.jsonl\n"), io.StringIO(""), 0

            def __init__(self, command, **kwargs):
                given.append(command)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def wait(self):
                return 0
        changes = iter([["llm-dlc/loops/queue.jsonl"], []])
        with mock.patch.object(brief_queue, "changed", lambda root, paths: next(changes)), \
                mock.patch.object(brief_queue.subprocess, "Popen", Process):
            brief_queue.commit(self.tmp, ["llm-dlc/loops/queue.jsonl"], f"Set the blocked entry aside ({self.tmp}/x.md)",
                               f"pr-x-brief is blocked at notes: {self.said}.")
        (command,) = given
        self.assertEqual(command[2:5], ["commit", "--only", "llm-dlc/loops/queue.jsonl"])
        title, body = command[command.index("-m") + 1], command[-1]
        self.assertEqual((title, body), ("Set the blocked entry aside (x.md)", f"pr-x-brief is blocked at notes: {self.clean}."))
        self.no_home(" ".join(command[5:]))


if __name__ == "__main__":
    unittest.main()
