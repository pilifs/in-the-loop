#!/usr/bin/env python3
"""Tests of prune_workspaces.py, each on a throwaway colocated jj repository with a second
workspace. Run: python3 llm-dlc/tools/test_prune_workspaces.py"""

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
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from engine.python import itl_work  # noqa: E402
from factory.base import pairing  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.base.refs import key  # noqa: E402
from factory.landing import prune_workspaces  # noqa: E402
from factory.rules.campaigns import DISPATCHER  # noqa: E402
from factory.services import campaign_fixture as lab, campaign_retention, campaign_workspaces  # noqa: E402
from factory.services import pair_moves, pairs  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
COMMON_DIR = pairing.common_dir
SCRIPT = Path(__file__).resolve().with_name("prune_workspaces.py")    # the command
# The machine's own private archive is no part of these tests: off, except in the one test that gives it a home.
ENV = {**os.environ, "JJ_USER": "Test", "JJ_EMAIL": "test@example.invalid", "JJ_CONFIG": "/dev/null", "ITL_ORIGINALS_OFF": "1"}


def sh(cwd, *cmd):
    return subprocess.run(cmd, cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout


class PruneTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "repo"
        self.root.mkdir()
        sh(self.root, "jj", "git", "init", "--colocate")
        (self.root / ".gitignore").write_text("target/\n.env\nrecords/\n")
        (self.root / "a.txt").write_text("first\n")
        (self.root / "build").mkdir()
        (self.root / "build" / "tracked.txt").write_text("tracked in a dir named build\n")
        sh(self.root, "jj", "commit", "-m", "base")
        self.ws = base / "repo-side"
        sh(self.root, "jj", "workspace", "add", "--name", "side", "-r", "@-", str(self.ws))

    def tearDown(self):
        self.tmp.cleanup()

    def prune(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.root, env=ENV, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def delete(self, *args, answer="delete"):
        """--delete as a person runs it: at a terminal, typing answer at the prompt."""
        out = io.StringIO()
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            with mock.patch.dict(os.environ, ENV), mock.patch.object(prune_workspaces, "person_at_terminal", return_value=True), \
                    mock.patch("builtins.input", return_value=answer), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = prune_workspaces.main(["--delete", *args])
        finally:
            os.chdir(cwd)
        return code, out.getvalue()

    def merge_side(self):
        """Merge the side workspace's commits into the default line, as a reconcile does."""
        sh(self.root, "jj", "new", "@-", "side@-", "-m", "merge")
        sh(self.root, "jj", "new")

    @cost("tool")
    def test_a_merged_workspace_is_clear_and_deleted(self):
        (self.ws / "b.txt").write_text("side work\n")
        sh(self.ws, "jj", "commit", "-m", "side work")
        self.merge_side()
        code, out = self.prune()
        self.assertEqual(code, 0, out)
        self.assertIn("safe to delete", out)
        self.assertIn("python3 llm-dlc/tools/prune_workspaces.py --delete side", out)
        self.assertTrue(self.ws.exists())  # the report deletes nothing
        code, out = self.delete("side")
        self.assertEqual(code, 0, out)
        self.assertFalse(self.ws.exists())
        self.assertNotIn("side", sh(self.root, "jj", "workspace", "list"))
        self.assertNotIn("repo-side", sh(self.root, "git", "worktree", "list"))

    @cost("tool")
    def test_an_unmerged_commit_blocks(self):
        (self.ws / "b.txt").write_text("side work\n")
        sh(self.ws, "jj", "commit", "-m", "side work")
        code, out = self.delete("side")
        self.assertEqual(code, 1, out)
        self.assertIn("not in ::@-", out)
        self.assertTrue(self.ws.exists())

    @cost("tool")
    def test_an_edit_jj_never_snapshotted_blocks(self):
        self.merge_side()
        (self.ws / "a.txt").write_text("edited, never snapshotted\n")
        code, out = self.delete("side")
        self.assertEqual(code, 1, out)
        self.assertIn("a.txt", out)
        self.assertTrue((self.ws / "a.txt").exists())

    @cost("tool")
    def test_a_gitignored_file_found_nowhere_blocks_and_archive_keeps_it(self):
        (self.ws / ".env").write_text("TOKEN=made-up-value\n")
        code, out = self.prune("side")
        self.assertEqual(code, 1, out)
        self.assertIn(".env", out)
        self.assertIn("gitignored", out)
        self.assertIn("Choose a recovery directory", out)
        self.assertNotIn("--archive DIR", out)
        archive = Path(self.tmp.name) / "archive"
        code, out = self.prune("--archive", str(archive), "side")
        self.assertEqual(code, 2, out)  # it writes, so only with --delete
        code, out = self.delete("--archive", str(archive), "side")
        self.assertEqual(code, 0, out)
        self.assertEqual((archive / "side" / ".env").read_text(), "TOKEN=made-up-value\n")
        self.assertFalse(self.ws.exists())

    @cost("tool")
    def test_a_file_the_private_archive_holds_verified_in_the_store_is_recoverable_and_a_pending_one_is_not(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import artifacts
        base = Path(self.tmp.name)
        env = {"ITL_ORIGINALS_HOME": str(base / "originals"), "ITL_ORIGINALS_CACHE": str(base / "cache"), "ITL_ORIGINALS_OFF": "",
               "ITL_ORIGINALS_STORE": f"dir:{base / 'store'}", "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual"}
        work = self.ws / "records" / "run-1"   # gitignored, and nowhere else: a run's output left in its workspace
        work.mkdir(parents=True)
        (work / "prove.log").write_text("a made-up log\n" * 100)
        (work / "result.json").write_text('{"made-up": true}\n')
        with mock.patch.dict(os.environ, env), mock.patch.dict(ENV, env):
            archive = artifacts.Archive()
            self.addCleanup(archive.close)
            archive.capture(work, "job-run", "records/run-1", job="made-up")
            code, out = self.prune("side")
            self.assertEqual(code, 1, out)       # sealed on this machine only: its disk is still the last copy
            self.assertIn("2 file(s) recoverable from nowhere", out)
            archive.upload()
            (work / "later.txt").write_text("written after the capture\n")
            code, out = self.prune("side")
            self.assertEqual(code, 1, out)
            self.assertIn("1 file(s) recoverable from nowhere", out)
            self.assertIn("records/run-1/later.txt", out)
            self.assertNotIn("prove.log", out)
            (work / "later.txt").unlink()
            (work / "result.json").write_text('{"made-up": false}\n')   # the same length, other bytes
            self.assertIn("records/run-1/result.json", self.prune("side")[1])
            (work / "result.json").write_text('{"made-up": true}\n')
            code, out = self.prune("side")
            self.assertEqual(code, 0, out)
            self.assertIn("2 of them are kept by the private archive alone, verified in the store", out)
        code, out = self.prune("side")           # and with no archive to ask, they block as before
        self.assertEqual(code, 1, out)

    @cost("tool")
    def test_a_gitignored_file_copied_into_the_default_workspace_is_clear(self):
        (self.ws / "records").mkdir()
        (self.ws / "records" / "run.md").write_text("a run record\n")
        (self.root / "records").mkdir()
        (self.root / "records" / "side-run.md").write_text("a run record\n")  # copied in, another name
        code, out = self.prune("side")
        self.assertEqual(code, 0, out)

    @cost("tool")
    def test_ignored_build_output_is_regenerable(self):
        (self.ws / "target" / "debug").mkdir(parents=True)
        (self.ws / "target" / "debug" / "bin").write_bytes(os.urandom(4096))
        code, out = self.prune("side")
        self.assertEqual(code, 0, out)
        self.assertIn("build output not checked", out)

    @cost("tool")
    def test_a_tracked_directory_named_like_build_output_is_checked(self):
        self.merge_side()
        (self.ws / "build" / "new.txt").write_text("not ignored, not committed\n")
        code, out = self.prune("side")
        self.assertEqual(code, 1, out)
        self.assertIn("build/new.txt", out)

    @cost("tool")
    def test_a_forgotten_workspace_directory_is_found_and_checked(self):
        sh(self.root, "jj", "workspace", "forget", "side")
        code, out = self.prune()
        self.assertEqual(code, 0, out)
        self.assertIn("side (forgotten", out)
        (self.ws / "only-here.txt").write_text("nowhere else\n")
        code, out = self.delete("side")
        self.assertEqual(code, 1, out)
        self.assertIn("only-here.txt", out)
        self.assertTrue(self.ws.exists())

    @cost("tool")
    def test_a_workspace_in_use_blocks(self):
        proc = subprocess.Popen(["sleep", "30"], cwd=self.ws)
        try:
            code, out = self.delete("side")
        finally:
            proc.kill()
            proc.wait()
        self.assertEqual(code, 1, out)
        self.assertIn("in use by", out)
        self.assertTrue(self.ws.exists())

    @cost("tool")
    def test_a_git_directory_of_its_own_blocks(self):
        (self.ws / ".git").unlink(missing_ok=True)
        sh(self.ws, "git", "init", "-q")
        code, out = self.prune("side")
        self.assertEqual(code, 1, out)
        self.assertIn(".git directory", out)

    @cost("tool")
    def test_a_workspace_of_an_unfinished_loop_is_kept(self):
        sh(self.root, "jj", "workspace", "forget", "side")
        loops = self.root / "llm-dlc" / "loops"
        loops.mkdir(parents=True)
        brief = loops / "repo.md"  # the workspace "side" is repo-side: a stream of a brief "repo"
        sh(self.root, "jj", "workspace", "add", "--name", "repo-side", "-r", "@-", str(self.ws) + "2")
        brief.write_text("## Progress\n\n- Status: working\n")
        code, out = self.prune("repo-side")
        self.assertEqual(code, 1, out)
        self.assertIn("its loop is unfinished: llm-dlc/loops/repo.md (status: working)", out)
        brief.write_text("## Progress\n\n- Status: waiting on jobs 20261107-000000-x\n- Status: done\n")
        code, out = self.prune("repo-side")
        self.assertEqual(code, 0, out)

    @cost("tool")
    def test_delete_is_refused_in_an_agents_shell(self):
        code, out = self.prune("--delete", "side")  # no terminal, and CLAUDECODE when an agent runs the tests
        self.assertEqual(code, 1, out)
        self.assertIn("refused: a person must delete workspaces", out)
        self.assertTrue(self.ws.exists())

    @cost("tool")
    def test_delete_needs_names_and_the_typed_confirmation(self):
        self.assertEqual(self.delete()[0], 2)
        code, out = self.delete("side", answer="yes")
        self.assertEqual(code, 1, out)
        self.assertIn("nothing deleted", out)
        self.assertTrue(self.ws.exists())

    @cost("tool")
    def test_it_runs_only_from_the_default_workspace(self):
        r = subprocess.run([sys.executable, str(SCRIPT)], cwd=self.ws, env=ENV, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    @cost("tool")
    def test_prefix_age_json_audit_and_active_queue_ownership(self):
        active_name, stale_name = "early-setup-" + "a" * 32, "early-setup-" + "b" * 32
        active_ws = self.root.parent / f"repo-{active_name}"
        stale_ws = self.root.parent / f"repo-{stale_name}"
        sh(self.root, "jj", "workspace", "add", "--name", active_name, "-r", "@-", str(active_ws))
        sh(self.root, "jj", "workspace", "add", "--name", stale_name, "-r", "@-", str(stale_ws))
        # Backdate stale_ws so --older-than can distinguish it.
        old = 1_700_000_000
        for p in [stale_ws, stale_ws / ".jj", stale_ws / ".jj/working_copy", *stale_ws.iterdir()]:
            if p.exists():
                os.utime(p, (old, old))
        queue = self.root / "llm-dlc/loop-summaries/queue.json"
        queue.parent.mkdir(parents=True, exist_ok=True)
        entry = {"name": "batch-j01", "state": "queued", "preparation": {"state": "running", "workspace": active_name}}
        queue.write_text(json.dumps({"entries": [entry]}))
        code, out = self.prune("--prefix", "early-setup-", "--json")
        self.assertEqual(code, 1, out)
        report = json.loads(out)
        by_name = {w["name"]: w for w in report["workspaces"]}
        self.assertEqual(set(by_name), {active_name, stale_name})
        self.assertFalse(by_name[active_name]["safe"])
        self.assertTrue(any("active early setup batch-j01" in p for p in by_name[active_name]["problems"]))
        self.assertTrue(by_name[stale_name]["safe"])
        self.assertGreater(report["reclaimableBytes"], 0)
        self.assertIn(stale_name, report["deleteCommand"])
        self.assertNotIn(active_name, report["deleteCommand"])
        # --older-than selects only the aged stale workspace and exits 0.
        code, out = self.prune("--prefix", "early-setup-", "--older-than", "1", "--json")
        self.assertEqual(code, 0, out)
        aged = json.loads(out)
        self.assertEqual([w["name"] for w in aged["workspaces"]], [stale_name])
        # Once the queue entry is done, the workspace of its early setup becomes safe.
        queue.write_text(json.dumps({"entries": [{**entry, "state": "done"}]}))
        code, out = self.prune("--prefix", "early-setup-", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["safeCount"], 2)
        # --json cannot be combined with --delete.
        self.assertEqual(self.prune("--json", "--delete", stale_name)[0], 2)


class MadeUpQueue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.queue = self.root / "llm-dlc/loop-summaries/queue.json"
        self.queue.parent.mkdir(parents=True)
        self.enterContext(mock.patch.object(pairing, "common_dir", lambda root: root / ".git"))

    def write(self, data, **watches):
        self.queue.write_text(data if isinstance(data, str) else json.dumps(data))
        for run, watch in watches.items():
            path = self.queue.parent / f"single-{run}/watch.json"
            path.parent.mkdir(exist_ok=True)
            path.write_text(watch if isinstance(watch, str) else json.dumps(watch))


def journal(assigned, *looks, joined=()):
    """A shared journal with these assignments of pairs. Each of `looks` says which are active, the last one from then on.
    Those in `joined` come between the first list and the look that follows it."""
    looks, known = list(looks), {i: data for i, data in assigned.items() if i not in joined}

    def events(**_):
        return iter([{"seq": n, "event": {"id": i, "data": data}} for n, (i, data) in enumerate(known.items(), 1)])

    def ask(*questions):
        after, new = questions[-1]["list"]["after"], len(assigned) > len(known)
        known.update(assigned)
        active = {assigned[i]["seat"]: i for i in (looks.pop(0) if len(looks) > 1 else looks[0])}
        assert after == len(known) - len(joined) * new
        return {"answers": [*({"value": active.get(q["value"].rpartition("/")[2]), "generation": 1} for q in questions[:-1]),
                            {"events": [{}] * new}]}
    return mock.Mock(events=events, ask=ask)


def assignment(seat, round_, **more):
    return {"seat": seat, "team": "t", "round": round_, "role": "worker", "workspace": "ws-" + seat, "folder": key(f"/x/{seat}"), **more}


class QueueOwners(MadeUpQueue):
    """The queue's workspaces, read from its files alone: no repository is made."""

    def test_queue_owners_are_named_as_the_queue_names_its_workspaces(self):
        def entry(name, state, **more):
            return {"name": name, "state": state, "runs": {"domain": name}, "settings": {"workspace": "a-lane"}, **more}
        archived = {"blocker": {}, "archive": {"outcome": "superseded", "reason": "r"}}
        # A finished or archived entry owns nothing, so its run may have no record any more.
        self.write({"entries": [{"name": "chosen", "state": "queued", "settings": {"workspace": "a-lane"}}, entry("live", "domain"),
                                entry("finished", "done"), {"name": "ahead", "state": "queued", "preparation": {"workspace": "early-setup-x"}}],
                    "deadLetter": [entry("aside", "setup", deadLetter={"blocker": {}}), entry("archived", "domain", deadLetter=archived)]},
                   live={"workspace": "of-live"}, aside={"workspace": "of-aside"})
        owners = prune_workspaces.queue_owners(self.root)
        # A brief set aside keeps its workspace, where a release resumes it. Nobody resumes an archived one.
        # After its early setup, "ahead" runs where every brief does that names no workspace.
        self.assertEqual(owners.known, {"of-live": "active queue entry live (domain)", "a-lane": "active queue entry chosen (queued)",
                                        "early-setup-x": "active early setup ahead", "of-aside": "set-aside queue entry aside (setup)",
                                        "foundation-domain-streams": "active queue entry ahead (queued)"})
        self.assertEqual(owners.unknown, [])

    def test_a_brief_that_waits_owns_the_workspace_that_the_queue_will_give_it(self):
        from factory.briefs import queue_order
        own, pinned = {"settings": {"workspace": "own"}}, {"settingsBy": "durable", "durableBrief": {"pinnedSettings": {"workspace": "pinned"}}}
        for more in ({}, own, pinned, {**own, **pinned}, {**pinned, "settingsBy": "kind"}, {**pinned, "durableBrief": {"pinnedSettings": {}}},
                     {"settingsBy": "durable"}):
            for defaults in ({}, {"workspace": "usual"}):
                with self.subTest(more, defaults=defaults):
                    entry = {"name": "waits", "state": "queued", "runs": {}, "done": [], **more}
                    self.write({"version": 1, "defaults": defaults, "entries": [entry]})
                    self.assertEqual(list(prune_workspaces.queue_owners(self.root).known), [queue_order.workspace({"defaults": defaults}, entry)])

    def test_the_known_states_and_outcomes_are_those_of_the_queue(self):
        from factory.briefs import queue_state
        entry = queue_state.schema()["$defs"]["entry"]["properties"]
        self.assertEqual({"queued", *prune_workspaces.PHASES, "done", "removed"}, set(entry["state"]["enum"]))
        self.assertEqual(set(prune_workspaces.PHASES), set(entry["runs"]["properties"]))
        self.assertEqual(set(prune_workspaces.OUTCOMES), set(entry["deadLetter"]["properties"]["archive"]["properties"]["outcome"]["enum"]))

    def test_no_owner_and_no_answer_are_told_apart(self):
        live = {"name": "live", "state": "domain", "settings": {"workspace": "lane"}, "runs": {"domain": "r"}}
        aside = {**live, "deadLetter": {"blocker": {}}}
        done = {"name": "over", "state": "done", "runs": {"domain": "gone"}, "settings": 3}
        for data in ({}, {"entries": []}, {"version": 1, "defaults": {}, "entries": [], "deadLetter": []},
                     {"version": 1, "defaults": {}, "entries": [done]}):
            with self.subTest(data):
                self.write(data)
                self.assertEqual(prune_workspaces.queue_owners(self.root), prune_workspaces.Owners())
        record = {"name": "r", "queue": {"entry": "live", "phase": "domain"}, "memberGeneration": 0}
        self.write({"entries": [live]}, r={**record, "workspace": None})   # a run in the default workspace
        self.assertEqual(prune_workspaces.queue_owners(self.root).problems("other"), [])
        damaged = [("", "queue can't be read (no valid JSON)"), ('{"entries": [{"name": "li', "no valid JSON"), ("[]", "no JSON object"),
                   ("[" * 100_000, "no valid JSON"), ({"version": 2, "defaults": {}, "entries": [live]}, "unknown version"),
                   ({"version": 1, "defaults": {}}, "entries can't"), ({"version": 1, "entries": [live]}, "defaults can't be read"),
                   ({"entries": {"live": live}}, "entries can't be read"), ({"entries": [live], "deadLetter": 3}, "deadLetter can't be read"),
                   ({"entries": [live, "live"]}, "one of the brief queue's entries"), ({"entries": [live, {}]}, "no name or no known state"),
                   ({"entries": [live, {**live, "state": "typo"}]}, "no known state"), ({"entries": [live, {**live, "name": ["b"]}]}, "no name"),
                   ({"entries": [live, {**live, "runs": ["r"]}]}, "the runs of active queue entry live (domain) can't"),
                   ({"entries": [live, {**live, "settings": ["lane"]}]}, "the settings of active"),
                   ({"version": 1, "defaults": {}, "entries": [{"name": "live", "state": "domain", "settings": {}}]}, "the runs of active"),
                   ({"entries": [live, {**live, "settings": {"workspace": 3}}]}, "doesn't say which workspace"),
                   ({"entries": [live, {**live, "settings": {"workspace": " "}}]}, "doesn't say which workspace"),
                   ({"entries": [live, {**live, "preparation": {"state": "running"}}]}, "early setup live doesn't say"),
                   ({"entries": [live, {**live, "preparation": None}]}, "the preparation of active"),
                   ({"entries": [live, {**live, "settingsBy": ["durable"]}]}, "the settingsBy of active"),
                   ({"entries": [live, {**live, "durableBrief": "broken"}]}, "the durableBrief of active"),
                   ({"entries": [live, {**live, "durableBrief": {"pinnedSettings": 3}}]}, "the pinnedSettings of active"),
                   ({"entries": [live, {**live, "deadLetter": {"archive": {"reason": "r"}}}]}, "is set aside or archived in a way"),
                   ({"entries": [live], "deadLetter": [live]}, "is set aside or archived in a way"),
                   *(({"entries": [live], "deadLetter": [{**aside, "deadLetter": {"archive": broken}}]}, "is set aside or archived in a way")
                     for broken in ("broken", {"reason": "r"}, {"reason": "r", "outcome": "bad"}, {"reason": " ", "outcome": "recovered"})),
                   ({"entries": [live, {**live, "preparation": {"workspace": "early-setup-a", "generation": "b"}}]}, "another one's workspace")]
        for data, reason in damaged:
            with self.subTest(str(data)[:90]):
                self.write(data)
                owners = prune_workspaces.queue_owners(self.root)
                self.assertIn(reason, owners.problems("other")[0])
                if isinstance(data, dict) and isinstance(data.get("entries"), list) and live in data["entries"]:
                    self.assertEqual(owners.problems("lane"), ["owned by active queue entry live (domain)"])   # what is known stays known
        for watch, reason in (('{"works', "is damaged (no valid JSON)"), ("[]", "no JSON object"), ({}, "is incomplete"), (record, "is incomplete"),
                              ({**record, "workspace": ["w"]}, "doesn't say which"), ({**record, "workspace": "w", "name": "s"}, "another run"),
                              ({**record, "workspace": ""}, "doesn't say which"), ({**record, "workspace": "w", "queue": ["live"]}, "another run"),
                              ({**record, "workspace": "w", "queue": {"entry": "another"}}, "another run"),
                              ({**record, "workspace": "w", "queue": {"entry": "live", "phase": "setup"}}, "another run"),
                              ({**record, "workspace": "w", "memberGeneration": 1}, "another run")):
            with self.subTest(watch):
                self.write({"entries": [live]}, r=watch)
                self.assertIn(reason, prune_workspaces.queue_owners(self.root).problems("other")[0])
        for phase in ("typo", "queued"):
            self.write({"entries": [{**live, "runs": {phase: "r"}}]}, r={"name": "r", "workspace": "w"})
            self.assertIn("another run", prune_workspaces.queue_owners(self.root).problems("other")[0])
        (self.queue.parent / "single-r/watch.json").unlink()
        self.assertIn("(domain) is missing", prune_workspaces.queue_owners(self.root).problems("other")[0])
        self.write({"entries": ["x"] * 500 + [{**live, "name": "n" * 9000}]})
        self.assertLess(len(prune_workspaces.queue_owners(self.root).problems("other")[0]), 300)

    def test_a_queue_behind_a_broken_link_is_no_missing_queue(self):
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "Permission denied")):
            self.assertIn("Permission denied", prune_workspaces.queue_owners(self.root).unknown[0])
        self.queue.parent.rmdir()
        self.assertEqual(prune_workspaces.queue_owners(self.root), prune_workspaces.Owners())
        self.queue.parent.symlink_to(self.root / "a-drive-that-is-not-there")
        self.assertIn("leads nowhere", prune_workspaces.queue_owners(self.root).unknown[0])


class Audit(MadeUpQueue):
    """The command itself on made-up folders. Everything it could delete or forget with is replaced, and counted."""

    def setUp(self):
        super().setUp()
        self.spaces = {}
        for name in ("one", "two"):
            (folder := self.root.parent / f"repo-{name}").mkdir()
            (folder / "file").write_bytes(b"x" * 1000)
            self.spaces[name] = folder
        self.jj, self.rmtree, self.preserve = mock.Mock(return_value=""), mock.Mock(), mock.Mock()

    def main(self, *args, answer=None, confirmation="delete", lost=False):
        """Its exit code and what it said. `answer` runs while it waits for the person's word."""
        def typed(prompt):
            print(prompt, end="")
            answer()
            return confirmation
        repo = mock.Mock(root=self.root, intos=["c" * 40], into="c" * 40, into_label="@-", **{"reachable.return_value": mock.MagicMock(
            __contains__=lambda *_: not lost), "default_has.return_value": False, "archive_has.return_value": False})
        found = [prune_workspaces.Workspace(name, folder, listed=name not in getattr(self, "unlisted", ()))
                 for name, folder in self.spaces.items()]
        with mock.patch.multiple(prune_workspaces, Repo=lambda *_: repo, discover=lambda _: found, jj=self.jj, users=lambda _: [],
                                 run=lambda *_, **__: str(self.root).encode(), person_at_terminal=lambda: True, ignored=lambda *_: set(),
                                 sessions_dir=lambda _: None), \
                mock.patch.object(prune_workspaces.shutil, "rmtree", self.rmtree), mock.patch("builtins.input", typed), \
                mock.patch.dict(sys.modules, recording_archive=mock.Mock(preserve=self.preserve)), \
                contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(said):
            return prune_workspaces.main(list(args)), said.getvalue()

    def forgotten(self):
        return [call.args[-1] for call in self.jj.call_args_list if call.args[1:3] == ("workspace", "forget")]


class OwnersInTheAudit(Audit):
    def test_an_unknown_owner_keeps_every_workspace_out_of_the_suggestions(self):
        self.write({"entries": []})
        code, said = self.main("--json")
        sound = json.loads(said)
        self.assertEqual((code, sound["reclaimableBytes"], sound["safeCount"]), (0, 2000, 2))
        self.assertIn("--delete one two", self.main()[1])
        self.write('{"entries": [{"name": "li')
        code, said = self.main("--json")
        report = json.loads(said)
        self.assertEqual([code, *(report[k] for k in ("totalBytes", "reclaimableBytes", "safeCount", "blockedCount", "deleteCommand"))],
                         [1, 2000, 0, 0, 2, None])
        self.assertTrue(all(not w["safe"] and "its owner can't be established" in w["problems"][0] for w in report["workspaces"]))
        code, said = self.main()
        self.assertEqual(code, 1)
        self.assertIn("0 safe to delete (0 B reclaimable", said)
        self.assertNotIn("--delete", said)
        self.assertEqual(self.main("--delete", "one", "two")[0], 1)
        self.assertFalse(self.rmtree.called or self.preserve.called)

    def test_a_pair_keeps_its_workspace_out_of_the_suggestions(self):
        (self.root / ".git/itl/pairs").mkdir(parents=True)
        self.write({"entries": []})
        one = {"a": assignment("A", "r", workspace="one")}
        with mock.patch.object(itl_work, "Work", return_value=journal(one, {"a"})):
            said = json.loads(self.main("--json")[1])
            self.assertEqual((said["reclaimableBytes"], said["safeCount"], said["deleteCommand"].split()[-1]), (1000, 1, "two"))
        looks = [set(), {"a"}]   # it joins after the audit
        with mock.patch.object(itl_work, "Work", return_value=journal(one, *looks)):
            said = self.main("--delete", "one", answer=lambda: None)[1]
        self.assertIn("one: not deleted, owned by A in the open pairs round t/r", said)
        with mock.patch.object(itl_work, "Work", side_effect=itl_work.Unavailable("no journal")):
            said = json.loads(self.main("--json")[1])
            self.assertEqual((said["reclaimableBytes"], said["safeCount"], said["deleteCommand"]), (0, 0, None))
        self.assertFalse(self.rmtree.called or self.forgotten())

    def test_an_audit_and_a_refused_recovery_destination_write_nothing(self):
        self.write({"entries": []})
        with contextlib.chdir(self.root):
            before = set(self.root.parent.rglob("*"))
            code, text = self.main("--into", "a revision", "one", lost=True)
            self.assertEqual(code, 1)
            self.assertIn("Choose a recovery directory", text)
            self.assertIn("--into 'a revision'", text)
            self.assertNotIn("--archive DIR", text)
            self.assertNotIn("prune_workspaces.py --delete", text)
            report = json.loads(self.main("--json", "one", lost=True)[1])
            self.assertEqual((report["safeCount"], report["blockedCount"], report["deleteCommand"]), (0, 1, None))
            self.assertEqual(report["workspaces"][0]["lostCount"], 1)
            self.assertEqual(self.main("--archive", "unwritten", "one", lost=True)[0], 2)
            for args in (("--archive", "DIR"), ("--archive=DIR",)):
                code, text = self.main("--delete", *args, "one", lost=True)
                self.assertEqual(code, 2)
                self.assertIn("bare placeholder", text)
            for path in (self.spaces["one"], self.spaces["one"] / "inside"):
                code, text = self.main("--delete", "--archive", str(path), "one", "two", lost=True)
                self.assertEqual(code, 2)
                self.assertIn("outside", text)
            self.assertEqual(set(self.root.parent.rglob("*")), before)
        self.assertFalse(self.forgotten() or self.rmtree.called or self.preserve.called)

    def test_recovery_destination_precedes_copy_and_declining_keeps_both_files(self):
        self.write({"entries": []})
        source = self.spaces["one"] / "file"
        original = source.read_bytes()
        copy = shutil.copy2
        with contextlib.chdir(self.root):
            for chosen in ("../recovery files", "./DIR"):
                destination = Path(chosen).resolve()
                saved = destination / "one/file"

                def copying(src, dest):
                    self.assertIn(f"Recovery destination  {destination}", sys.stdout.getvalue())
                    self.assertEqual((src, dest), (source, saved))
                    return copy(src, dest)

                def deciding():
                    said = sys.stdout.getvalue()
                    self.assertIn(f"Already copied and verified 1 recovery file under {destination}", said)
                    self.assertIn("Copies remain if you decline", said)
                    self.assertIn('Type "delete"', said)
                    self.assertNotIn("each in history or the default workspace", said)
                    self.assertEqual(saved.read_bytes(), original)

                with mock.patch.object(shutil, "copy2", side_effect=copying) as copying_file:
                    code, text = self.main("--delete", "--archive", chosen, "one", lost=True, answer=deciding, confirmation="no")
                copying_file.assert_called_once()
                self.assertEqual(code, 1)
                self.assertIn("nothing deleted", text)
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(saved.read_bytes(), original)
        self.assertFalse(self.forgotten() or self.rmtree.called or self.preserve.called)

    def test_a_different_recovery_copy_is_reported_and_blocks_deletion(self):
        self.write({"entries": []})
        destination = self.root.parent / "attempt"
        with mock.patch.object(shutil, "copy2", side_effect=lambda src, dest: dest.write_bytes(b"changed")):
            code, text = self.main("--delete", "--archive", str(destination), "one", lost=True)
        self.assertEqual(code, 1)
        self.assertIn("the archived copy of file differs", text)
        self.assertNotIn("Recovery files copied and verified", text)
        self.assertFalse(self.forgotten() or self.rmtree.called or self.preserve.called)

    def test_an_owner_that_turns_up_after_the_audit_keeps_its_workspace(self):
        owned = {"entries": [{"name": "late", "state": "queued", "settings": {"workspace": "one"}}]}
        for change, reason in ((owned, "not deleted, owned by active queue entry late (queued)"), ("{", "not deleted, its owner can't be established")):
            for when in ("the person decides", "its recording is saved", "jj forgets it"):
                with self.subTest(reason, when=when):
                    self.write({"entries": []})
                    self.jj.reset_mock(), self.rmtree.reset_mock()
                    self.preserve.side_effect = lambda *_: when == "its recording is saved" and self.write(change)
                    self.jj.side_effect = lambda *args: (when == "jj forgets it" and "forget" in args and self.write(change)) or ""
                    code, said = self.main("--delete", "one", "two", answer=lambda: when == "the person decides" and self.write(change))
                    self.assertEqual(code, 1)
                    late = when == "jj forgets it"
                    self.assertIn(f"one: forgotten by jj, but {self.spaces['one']} was {reason}" if late else f"one: {reason}", said)
                    others = ["two"] if change == owned else []   # nobody owns it, as long as the queue can be read
                    self.assertEqual(self.forgotten(), ["one"] * late + others)
                    self.assertEqual([call.args[0] for call in self.rmtree.call_args_list], [self.spaces[name] for name in others])


@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the installed ITL and jj clients")
class CampaignReader(Audit):
    @cost("tool")
    def test_the_ordinary_reader_and_the_fixture_read_the_same_journal(self):
        work = lab.Journal(workspaces=True)
        self.addCleanup(work._temp.cleanup)
        self.root = work.root
        self.enterContext(mock.patch.object(pairing, "common_dir", COMMON_DIR))
        with lab.isolated(work), campaign_retention.rehearsal(work):
            here = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"],
                                  cwd=self.root, env=work.env, check=True, capture_output=True, text=True)
            self.assertEqual(Path(here.stdout.strip()).resolve(), self.root)
            code, said = self.main("--json")
            self.assertEqual(code, 0, said)
            # An incomplete acquisition in this disposable journal, invisible to a scan of admissions alone.
            itl_work.Work(self.root, by=itl_work.service("fixture")).apply(itl_work.put(pairing.reservation("workspace", "one"), "atlas", 0))
            self.assertIn("restore the campaign", self.main("--json", "one")[1])


class Ledger:
    """Invented journal records, including corrupt reads and precise pauses at the write. No ITL process."""
    def __init__(self):
        self.rows, self.values, self.head = [], {}, 1

    def send(self, request):
        if "expect" in request and request["expect"] != self.head:
            raise itl_work.Conflict("journal changed")
        for change in request["changes"]:
            if "put" in change:
                put = change["put"]
                self.values[put["name"]] = (put["value"], put["expect"] + 1)
            else:
                self.rows.append(dict(event=change["record"], seq=len(self.rows) + 1))
        self.head += 1

    def events(self, limit=None, **keys):
        rows = [row for row in self.rows if all(row["event"].get(k, row["event"]["data"].get(k)) == v for k, v in keys.items())]
        return iter(rows[:limit])

    def value(self, name):
        return self.values.get(name, (None, 0))

    def ask(self, *questions):
        answers = []
        for question in questions:
            if "list" in question:
                answers.append(dict(events=[]))
            elif "status" in question:
                answers.append(dict(paused=False, generation=1))
            else:
                name = question["value"]
                value, generation = self.value(name)
                answers.append(dict(name=name, value=value, generation=generation))
        return dict(head=self.head, answers=answers)


class CampaignRetention(Audit):
    """The ordinary command, the campaign protocol and a real file lock. Record jj and ITL effects in memory."""

    def setUp(self):
        super().setUp()
        self.book = Ledger()
        self.write({"entries": []})
        marks = self.root / ".git/itl"
        marks.mkdir(parents=True)
        (marks / "repository").write_text("invented")
        with mock.patch.object(lab.Journal, "__init__", itl_work.Work.__init__):
            work = self.work = lab.Journal(self.root)
        work.root, work.homes, work.real, work.base, work._enrolled = self.root, self.root, False, "a" * 40, False
        work.events, work.value, work.ask = self.book.events, self.book.value, self.book.ask
        self.client = itl_work.Work
        self.enterContext(mock.patch.object(self.client, "send", self.book.send))
        self.enterContext(mock.patch.object(itl_work, "Work", return_value=self.book))
        work.seed(lab.TEAMS[:2])
        self.proposal = lab.proposal(work, lab.TEAMS[:2])
        work.real = True
        for m in self.proposal["members"]:
            path = work.place(m["workspace"])
            (path / "file").write_text("edits")
            self.spaces[m["workspace"]] = path
        self.listed = self.spaces.copy()
        self.enterContext(mock.patch.object(pair_moves.run_common, "workspaces", return_value=self.listed))
        self.source = self.enterContext(campaign_retention.rehearsal(work))
        self.branch = campaign_workspaces.Branches(work)
        self.campaigns = self.branch.campaigns

    def admit(self):
        return self.campaigns.admit(DISPATCHER, self.proposal)

    def change(self, action, **fields):
        view = self.campaigns.inspect("atlas")
        self.campaigns.change(DISPATCHER, "atlas", view["head"], view["generation"], action, key("why"), **fields)

    def open_branch(self):
        with mock.patch.object(pair_moves, "available"), mock.patch.object(self.branch, "reconcile"):
            decision = self.branch.open(lab.agent("atlas"), "atlas", "integration", key("open"))
        path = self.work.place("integration")
        path.mkdir()
        self.spaces["integration"] = self.listed["integration"] = path
        return decision

    def blocked(self):
        report = json.loads(self.main("--json")[1])
        return {ws["name"] for ws in report["workspaces"] if not ws["safe"]}

    def test_idle_editors_and_integration_have_different_release_points(self):
        self.assertFalse(self.blocked())
        self.admit()
        editors = {"Ash-W", "Ash-R", "Birch-W", "Birch-R"}
        self.assertEqual(self.blocked(), editors)
        decision = self.open_branch()
        for action in (None, "pause", "abandon"):
            if action:
                self.change(action)
            self.assertEqual(self.blocked(), editors | {"integration"})
        self.change("release", team="Ash")
        self.assertEqual(self.blocked(), {"Birch-W", "Birch-R", "integration"})
        self.change("release", team="Birch")
        self.assertEqual(self.blocked(), {"integration"})
        self.write({"entries": [{"name": "job", "state": "queued", "settings": {"workspace": "integration"}}]})
        with mock.patch.object(self.branch, "_ref", return_value=self.work.base), mock.patch.object(self.branch, "_in", return_value=True), \
                mock.patch.object(pair_moves, "line"), mock.patch.object(pair_moves, "inspect", return_value=mock.Mock(dirty=False)):
            self.branch.retire(DISPATCHER, "atlas", decision, key("end"))
        self.assertIn("active queue entry job", self.main("integration")[1])
        self.assertIn("recoverable from nowhere", self.main("Ash-W", lost=True)[1])
        self.write({"entries": []})
        self.assertFalse(self.blocked())

    def test_a_move_and_its_close_do_not_free_the_pair(self):
        self.admit()
        # Supply an open round and interrupted move as observations. No campaign is started.
        seat, ref = "Ash-W", key("open")
        old = next(r["event"] for r in self.book.events(kind="PairAssigned", seat=seat))
        self.work.apply(itl_work.record(ref, "PairAssigned", 1, "pairs/open", dict(old["data"], round="one"),
                                        actor=old["actor"], inputs=[old["id"]]),
                        itl_work.record(key("round"), "CampaignRound", 1, "round", dict(member=ref, campaign="atlas"),
                                        actor=old["actor"], inputs=[ref]),
                        itl_work.put(pairing.active(seat), ref, 2), itl_work.put("pairs/moving/" + seat, key("move"), 0))
        self.assertEqual(self.campaigns.inspect("atlas")["rounds"], {seat: ref})
        self.assertEqual(self.blocked(), {"Ash-W", "Ash-R", "Birch-W", "Birch-R"})
        self.work.apply(itl_work.record(key(["closed", ref]), "PairHandoff", 1, "pairs/close", dict(member=ref, state="closed"),
                                        actor=old["actor"], inputs=[ref]),
                        itl_work.put(pairing.active(seat), None, 3), itl_work.put("pairs/moving/" + seat, None, 1))
        self.assertIn("campaign atlas", self.main(seat)[1])

    def test_name_or_canonical_folder_alone_prevents_archive_and_removal(self):
        self.admit()
        alias = self.root / "alias"
        alias.symlink_to(self.spaces.pop("Ash-W"))
        self.spaces["renamed"] = alias
        self.unlisted = {"renamed"}
        self.spaces["Ash-R"] = self.spaces.pop("two")
        self.assertEqual(self.blocked(), {"renamed", "Ash-R", "Birch-W", "Birch-R"})
        archive = self.root / "archive"
        self.assertEqual(self.main("--delete", "--archive", str(archive), "renamed", "Ash-R", lost=True)[0], 1)
        self.assertFalse(archive.exists() or self.forgotten() or self.rmtree.called or self.preserve.called)
        self.assertEqual(self.main("--delete", "--archive", str(alias), "one", lost=True)[0], 1)
        self.assertFalse((alias / "one").exists())
        self.assertEqual(self.main("--delete", "one", answer=lambda: None)[0], 0)
        self.assertEqual(self.forgotten(), ["one"])

    # guards: esc-73c29cd76c24447c95c4a6bb705bd437
    def test_the_recovery_target_itself_can_be_a_reserved_directory(self):
        self.admit()
        archive = self.root / "archive"
        target = archive / "one/file"
        target.parent.mkdir(parents=True)
        target.symlink_to(self.spaces["Ash-W"])
        args = ("--delete", "--archive", str(archive), "one")
        with mock.patch.object(shutil, "copy2") as copying:
            code, said = self.main(*args, lost=True)
            copying.assert_not_called()
        self.assertEqual(code, 1)
        self.assertIn("outside owned workspaces", said)
        self.assertTrue(target.is_symlink())
        target.unlink()
        self.main(*args, lost=True, answer=lambda: None, confirmation="no")
        self.assertEqual(target.read_bytes(), (self.spaces["one"] / "file").read_bytes())
        self.assertFalse(self.preserve.called or self.forgotten() or self.rmtree.called)

    def test_missing_stale_and_inconsistent_ownership_never_means_free(self):
        self.admit()
        self.open_branch()
        for broken in (mock.patch.object(self.work, "ask", return_value={"head": "stale"}),
                       mock.patch.object(self.work, "events", return_value=iter(())),
                       mock.patch.object(self.work, "events", side_effect=itl_work.Unavailable("lost")),
                       mock.patch.dict(self.book.values, {pairing.reservation("workspace", "integration"): (None, 2)}),
                       mock.patch.dict(self.book.values, {pairing.reservation("folder", key(str(self.spaces["one"]))): ("orphan", 1)})):
            with broken:
                self.assertIn("restore the campaign", self.main("--json")[1])
        token = prune_workspaces.campaign_source.set(None)
        try:
            self.assertEqual(self.blocked(), set(self.spaces))
        finally:
            prune_workspaces.campaign_source.reset(token)
        self.source.marker.unlink()
        self.assertEqual(self.blocked(), set(self.spaces))

    def test_admission_wins_during_confirmation_or_blocks_a_competing_cleanup(self):
        attempts = []
        original = self.book.send

        def allocate(_, request):
            attempts.append(self.main("--delete", "Ash-W", answer=lambda: None))
            original(request)

        with mock.patch.object(self.client, "send", allocate):
            code, said = self.main("--delete", "Ash-W", answer=self.admit)
        self.assertEqual(code, 1)
        self.assertIn("guard unavailable", attempts[0][1])
        self.assertIn("campaign atlas", said)
        self.assertFalse(self.preserve.called or self.forgotten() or self.rmtree.called)

    def test_cleanup_wins_through_copy_preservation_forget_and_removal(self):
        effects = []

        def race(effect):
            effects.append(effect)
            with self.assertRaisesRegex(Problem, "another pair operation"):
                self.admit()

        def remove(path):
            race("remove")
            self.listed.pop("Ash-W")  # record the removal, leaving the actual files in place

        copy = shutil.copy2
        self.preserve.side_effect = lambda *_: race("preserve")
        self.jj.side_effect = lambda *args: ("forget" in args and race("forget")) or ""
        self.rmtree.side_effect = remove
        with mock.patch.object(shutil, "copy2", side_effect=lambda src, dest: race("copy") or copy(src, dest)):
            code, said = self.main("--delete", "--archive", str(self.root / "archive"), "Ash-W", lost=True, answer=lambda: None)
        self.assertEqual(code, 0, said)
        self.assertEqual(effects, ["copy", "preserve", "forget", "remove"])
        with self.assertRaisesRegex(Problem, "restore the assigned workspace"):
            self.admit()

    def test_a_branch_cannot_take_a_forgotten_name_at_removal(self):
        self.admit()
        self.unlisted = {"one"}
        self.listed.pop("one")

        def remove(path):
            with mock.patch.object(pair_moves, "available"), mock.patch.object(self.branch, "reconcile"), \
                    self.assertRaisesRegex(Problem, "another pair operation"):
                self.branch.open(lab.agent("atlas"), "atlas", "one", key("branch"))

        self.rmtree.side_effect = remove
        self.assertEqual(self.main("--delete", "one", answer=lambda: None)[0], 0)
        self.rmtree.assert_called_once_with(self.spaces["one"])
        self.assertFalse(self.forgotten())
        self.assertIsNone(self.campaigns.lookup("workspace", "one"))

    def test_source_loss_during_preservation_or_forget_stops_the_next_effect(self):
        for when in ("preserve", "forget", "unlisted"):
            self.unlisted = {"Ash-W"} if when == "unlisted" else set()
            self.source.marker.write_bytes(self.source.identity)
            self.preserve.side_effect = lambda *_: when != "forget" and self.source.marker.unlink()
            self.jj.side_effect = lambda *args: ("forget" in args and self.source.marker.unlink()) or ""
            self.jj.reset_mock()
            code, said = self.main("--delete", "Ash-W", answer=lambda: None)
            self.assertEqual(code, 1)
            self.assertIn("restore the campaign", said)
            self.assertEqual(self.forgotten(), ["Ash-W"] if when == "forget" else [])
            self.assertFalse(self.rmtree.called)


class PairOwners(MadeUpQueue):
    """The workspaces of interactive pairs. No journal is opened."""

    def problems(self, name, work, path=None):
        with mock.patch.object(itl_work, "Work", return_value=work):
            return prune_workspaces.all_owners(self.root).problems(name, path)

    def test_an_open_round_keeps_the_workspaces_of_both_partners(self):
        assigned = {"a1": assignment("A", "old"), "a2": assignment("A", "new"), "b": assignment("B", "new"), "c": assignment("C", "old"),
                    "d": {"seat": "D", "team": "t", "round": "read", "role": "advisor"}}
        self.assertEqual(self.problems("ws-A", journal(assigned, {"a2"})), [])   # this repository has no shared journal
        (self.root / ".git/itl").mkdir(parents=True)
        (self.root / ".git/itl/repository").touch()
        kept = "owned by {} in the open pairs round t/{}"
        for active, owned in (({"a2", "b", "d"}, "AB"), ({"b"}, "AB"), ({"a2"}, "AB"), ({"a1"}, "AC"), ({"d"}, ""), (set(), "")):
            with self.subTest(active=active):
                for name in "ABC":
                    said = [kept.format(name, "old" if active == {"a1"} else "new")] if name in owned else []
                    self.assertEqual(self.problems("ws-" + name, journal(assigned, active)), said)
        self.assertEqual(self.problems("other-name", journal(assigned, {"b"}), Path("/x/A")), [kept.format("A", "new")])   # jj forgot the name
        self.assertEqual(self.problems("other-name", journal(assigned, {"b"}), Path("/x/E")), [])
        self.assertEqual(self.problems("ws-A", journal({}, set())), [])
        # Between the two questions, A joins B's round for the first time, and B closes it.
        first = journal({"b": assigned["b"], "a2": assigned["a2"]}, {"a2"}, joined=("a2",))
        self.assertEqual(self.problems("ws-B", first), [kept.format("B", "new")])
        self.write({"entries": [{"name": "b", "state": "queued", "settings": {"workspace": "ws-A"}}]})
        self.assertEqual(self.problems("ws-A", journal(assigned, {"b"})), ["owned by active queue entry b (queued)"])

    def test_pairs_that_cannot_be_read_leave_the_owner_unknown(self):
        unknown = ["its owner can't be established: the records of the pairs can't be read (`python3 factory pairs` says why)"]
        (marks := self.root / ".git/itl").parent.mkdir()
        sound = assignment("A", "r")
        marks.symlink_to(self.root / "a-drive-that-is-not-there")
        self.assertEqual(self.problems("other", journal({"a": sound}, {"a"})), unknown)
        marks.unlink(), marks.mkdir()
        self.assertEqual(self.problems("ws-A", journal({"a": sound}, {"a"})), [])   # itl is here for something else
        with mock.patch.object(prune_workspaces.os, "listdir", side_effect=PermissionError(13, "Permission denied")):
            self.assertEqual(self.problems("other", journal({"a": sound}, {"a"})), unknown)
        (marks / "pairs").mkdir()   # pairs were used here, whatever became of the journal's name
        unused = itl_work.Refused("undeclared", "nobody declared a kind PairAssigned in this journal")
        self.assertEqual(self.problems("ws-A", mock.Mock(**{"events.side_effect": unused})), [])
        row, active, quiet = {"seq": 1, "event": {"id": "a", "data": sound}}, {"value": "a", "generation": 1}, {"events": []}
        without = [{k: v for k, v in sound.items() if k != key} for key in ("workspace", "folder", "role", "team", "seat")]
        damaged = [*(journal({"a": data}, {"a"}) for data in ({**sound, "workspace": None}, {**sound, "folder": 3}, *without[:-1])),
                   *(mock.Mock(**{"events.side_effect": lambda rows=rows, **_: iter(rows), "ask.return_value": {"answers": answers}})
                     for rows, answers in (([row], [quiet]), ([row], []), ([row], [{**active, "value": "unlisted"}, quiet]),
                                           ([row], [{"value": None, "generation": 0}, quiet]), ([row], [active, {"events": [{}]}]),
                                           ([{**row, "event": {"id": "a", "data": without[-1]}}], [active, quiet]))),
                   *(mock.Mock(**{"events.side_effect": error}) for error in (
                       itl_work.Unavailable("no journal"), itl_work.Unrecorded("too slow"), itl_work.Refused("paused", "x"), OSError()))]
        for number, work in enumerate(damaged):
            with self.subTest(number):
                self.assertEqual(self.problems("other", work), unknown)
        self.write({"entries": [{"name": "b", "state": "queued", "settings": {"workspace": "lane"}}]})
        self.assertEqual(self.problems("lane", damaged[0]), ["owned by active queue entry b (queued)"])


@unittest.skipUnless(shutil.which("itl"), "requires the installed ITL client")
class PairOwnersInTheRealJournal(MadeUpQueue):
    """Pairs that never existed join and close in the shared journal of a made-up repository."""

    @cost("tool")
    def test_an_open_round_keeps_the_workspaces_of_both_partners(self):
        state = self.root.parent / "state"
        self.enterContext(mock.patch.dict(os.environ, XDG_STATE_HOME=str(state), ITL_HOOKS="off"))
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
            os.environ.pop(name, None)
        self.enterContext(mock.patch.object(pairing, "common_dir", COMMON_DIR))
        self.enterContext(mock.patch.object(pairing, "location", side_effect=lambda path: path.name))
        self.enterContext(mock.patch.object(pair_moves, "ready"))

        def run(*args):
            subprocess.run(args, cwd=self.root, check=True, stdout=subprocess.DEVNULL)

        def join(name, role):
            (folder := self.root / f"ws-{name}").mkdir()
            room = pairs.Pairs(folder, actor=itl_work.agent("codex", name))
            room.join(name, role, "team", "one")
            return room

        def problems(name, path=None):
            return prune_workspaces.all_owners(self.root).problems(name, path)
        run("git", "init", "-q")
        self.assertEqual(problems("ws-A"), [])
        run("itl", "work", "init")
        self.assertEqual(problems("ws-A"), [])        # no pair has used the journal
        (self.root / ".itl/events").mkdir(parents=True)
        shutil.copy(REPO / ".itl/events/pairs.toml", self.root / ".itl/events")
        run("itl", "work", "kinds", "update", "--by", "service:prune-test")
        a, b = join("A", "worker"), join("B", "reviewer")
        kept = ["owned by A in the open pairs round team/one"]
        self.assertEqual((problems("ws-A"), problems("forgotten", self.root / "ws-A"), problems("other")), (kept, kept, []))
        a.close()
        self.assertEqual(problems("ws-A"), kept)      # its reviewer still has the round
        b.close()
        self.assertEqual(problems("ws-A"), [])
        state.rename(self.root.parent / "elsewhere")
        self.assertIn("can't be read", problems("ws-A")[0])


if __name__ == "__main__":
    unittest.main()
