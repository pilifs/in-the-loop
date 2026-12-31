#!/usr/bin/env python3
"""Tests for commits made from a working copy that several sessions share: `sync.py commit --only`, the queue's
commands that commit through it, and the paths a commit of results names.
Run: python3 llm-dlc/tools/test_shared_working_copy.py

A default checkout is written by the watcher, the queue's commands, the result collector and other sessions at once.
On 2026-12-04 three commits there took what another session had left: a `commit --only` of a brief kept its trace
manifests alone, an advisor's finding note went into a commit of verification results, and the watcher's merge of a
landed change became the commit of a queue `add`. Each test builds one of those states in a made-up jj repository
and runs the real code on it: sync.py's `commit --only` with its sync, its check and its nudge replaced by
stand-ins (the stand-in sync writes one manifest that names the commit being made, as the real one does), the
queue's `add` and `remove` through `brief_queue.main`, and `pipeline.py commit-paths`. No command
is refused or made to wait in any of them, and nothing touches this repository."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from factory.briefs import brief_queue

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))

# sync.py as a made-up checkout has it: the real `commit` (cmd_commit, with beside, traces_into and only_report),
# on the checkout it is in. What a commit's sync does that matters here is kept: it writes a manifest into the
# working copy that names the commit being made. STANDIN_DURING_SYNC=PATH=TEXT is another session writing a file
# while that sync runs.
SYNC = textwrap.dedent('''\
    import json, os, subprocess, sys
    from pathlib import Path
    sys.path.insert(0, %r)
    import sync
    ROOT = Path(__file__).resolve().parents[2]
    sync.TRACES, sync.INDEX, sync.CHANGES_README = (ROOT / p.relative_to(sync.REPO) for p in (sync.TRACES, sync.INDEX, sync.CHANGES_README))
    sync.REPO = ROOT
    sync.jj = lambda *a: subprocess.run(["jj", "--quiet", *a], cwd=ROOT, capture_output=True, text=True)

    def made_up_sync(args, **kw):
        at = sync.BESIDE["change"] if getattr(sync, "BESIDE", None) else sync.jj_commits("@")[0]["change_id"]
        manifest = ROOT / "llm-dlc/traces/made-up-session/manifest.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"commits": [at]}) + "\\n")
        path, _, text = os.environ.get("STANDIN_DURING_SYNC", "").partition("=")
        if path:
            (ROOT / path).write_text(text)

    sync.cmd_sync, sync.cmd_check = made_up_sync, lambda *a, **k: 0
    sync.note_commit_made, sync.nudge_queue = lambda *a: None, lambda *a: None
    sys.exit(sync.cmd_commit(sys.argv[2:]) if sys.argv[1] == "commit" else 0)
''') % str(TOOLS)

BRIEF, LOG, FINDINGS = "llm-dlc/loops/made-up-brief.md", "llm-dlc/loops/queue.jsonl", "verification/findings.md"


def logged_as_one(files):
    """A commit's files, with the lines of the queue's log (a file each, in its folder) as the folder's one name."""
    return sorted({brief_queue.LOG if f.startswith(brief_queue.LOG + "/") else f for f in files})
MANIFEST, RUN_MANIFEST = "llm-dlc/traces/made-up-session/manifest.json", "llm-dlc/traces/the-run/manifest.json"


class SharedCheckout(unittest.TestCase):
    """A made-up default checkout, with the line (`ours`) and a run's landed change (`theirs`) apart."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "checkout"
        env = mock.patch.dict(os.environ, {"JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull,
                                           "HOME": str(self.tmp / "home"), "XDG_STATE_HOME": str(self.tmp / "state")})
        env.start()
        self.addCleanup(env.stop)
        for key in ("STANDIN_DURING_SYNC", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID"):
            os.environ.pop(key, None)
        (self.tmp / "home").mkdir()
        for path, text in ((".gitignore", "llm-dlc/loop-summaries/\n"), ("llm-dlc/tools/sync.py", SYNC), ("lib/a.txt", "one\n"),
                           (LOG, '{"action": "defaults"}\n'), (FINDINGS, "# Findings\n"), (RUN_MANIFEST, "{}\n")):
            self.write(path, text)
        self.jj("git", "init", "--colocate")
        self.jj("commit", "-m", "base: a made-up checkout")
        base = self.at("@-")
        self.write("lib/run.txt", "the run's work\n")
        self.write("lib/a.txt", "one\nthe run's line\n")
        self.write(RUN_MANIFEST, '{"commits": ["the run\'s"]}\n')
        self.jj("commit", "-m", "The run's work")
        self.theirs = self.at("@-")
        self.jj("new", base)
        self.write("lib/line.txt", "the line moved on\n")
        self.jj("commit", "-m", "The line moved on")
        self.ours = self.at("@-")

    def jj(self, *args: str) -> str:
        r = subprocess.run(["jj", "--quiet", *args], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def at(self, rev: str, template: str = "commit_id") -> str:
        return self.jj("log", "--no-graph", "-r", rev, "-T", template)

    def files(self, rev: str) -> list[str]:
        return sorted(self.jj("diff", "-r", rev, "--name-only").split())

    def parents(self, rev: str) -> list[str]:
        return self.at(rev, 'parents.map(|p| p.commit_id()).join(" ")').split()

    def named(self, summary: str) -> str:
        """The one commit with this summary, by its change id."""
        found = [line.split("\t")[0] for line in self.at("all()", 'change_id ++ "\\t" ++ description.first_line() ++ "\\n"').splitlines()
                 if line.split("\t")[1:] == [summary]]
        self.assertEqual(len(found), 1, f"{summary!r}: {found}")
        return found[0]

    def merge_in_progress(self) -> str:
        """As landing.py leaves the working copy between making a merge and committing it: @ is the merge, with the
        trace file its regeneration wrote; and another session has a note of its own in the working copy."""
        self.jj("new", self.ours, self.theirs)
        self.write(RUN_MANIFEST, '{"commits": ["the run\'s"], "regenerated": true}\n')
        self.write(FINDINGS, "# Findings\n\nAnother session's note, not committed yet.\n")
        return self.at("@", "change_id")

    def commit_only(self, *args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.root / "llm-dlc/tools/sync.py"), "commit", "--only", *args],
                              cwd=cwd or self.root, capture_output=True, text=True, env={**os.environ, **(env or {})})

    def untouched(self, *paths: str):
        """A check, to call after a command, that it wrote none of these files: not their bytes, not their times."""
        before = {p: ((self.root / p).read_bytes(), (self.root / p).stat().st_mtime_ns, (self.root / p).stat().st_ino) for p in paths}

        def check():
            for p, was in before.items():
                st = (self.root / p).stat()
                self.assertEqual(((self.root / p).read_bytes(), st.st_mtime_ns, st.st_ino), was, f"{p} was written")
        return check

    def assert_merge_still_in_progress(self, merge: str, on: str) -> None:
        """@ is the same change, undescribed, a merge of the commit ON and the run's line, and holds what it held
        that was not committed: its regenerated trace file and the other session's note."""
        self.assertEqual(self.at("@", "change_id"), merge, "the merge in progress is no longer the working copy")
        self.assertEqual(self.at("@", "description"), "")
        self.assertEqual(self.parents("@"), [self.at(on), self.at(self.theirs)])
        self.assertEqual(self.files("@"), [RUN_MANIFEST, FINDINGS])
        self.assertEqual(self.at("conflicts()", "change_id"), "")
        self.assertNotIn("wip", self.at("all()", 'description.first_line() ++ "\\n"'))


class CommitOnlyBesideOthersWork(SharedCheckout):
    @cost("tool")
    def test_beside_a_merge_in_progress_it_commits_its_own_paths_on_the_line_and_leaves_the_merge_and_the_others_change(self):
        # 2026-12-04 (and 2026-11-16): the merge itself became the commit, under the command's message.
        merge = self.merge_in_progress()
        self.write(BRIEF, "# A made-up brief\n")
        self.write(LOG, '{"action": "defaults"}\n{"action": "add"}\n')
        untouched = self.untouched(FINDINGS, RUN_MANIFEST, BRIEF, LOG, "lib/run.txt", "lib/line.txt")
        r = self.commit_only(BRIEF, LOG, "-m", "Queue the made-up brief", "-m", "A body.")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        commit = self.named("Queue the made-up brief")
        self.assertEqual(self.parents(commit), [self.ours], "the commit stands on the line, and is no merge")
        self.assertEqual(self.files(commit), sorted([BRIEF, LOG, MANIFEST]), "its own paths and the manifest its sync wrote")
        self.assertEqual(json.loads(self.jj("file", "show", "-r", commit, MANIFEST)), {"commits": [commit]},
                         "the manifest in the commit's tree names the commit")
        self.assert_merge_still_in_progress(merge, on=commit)
        untouched()
        self.assertIn(f"in the commit: {BRIEF}\n", r.stdout)
        self.assertIn(f"in the commit: {LOG}\n", r.stdout)
        self.assertIn(f"left uncommitted, as outside --only: {FINDINGS}\n", r.stdout)
        self.assertIn("merge in progress", r.stdout)
        # The session that made the merge commits it as it would have, and the first commit is under it on the line.
        self.jj("commit", "-m", "Merge the run into the line", RUN_MANIFEST)
        self.assertEqual(self.parents(merge), [self.at(commit), self.at(self.theirs)])
        self.assertEqual(self.files("@"), [FINDINGS], "the other session's note is still nobody's commit")

    @cost("tool")
    def test_without_a_merge_the_others_files_are_never_in_a_commit_and_one_written_during_the_sync_stays_theirs(self):
        self.write(FINDINGS, "# Findings\n\nAnother session's note.\n")
        self.write("lib/a.txt", "one\ntheirs too\n")
        self.write(BRIEF, "# A made-up brief\n")
        working = self.at("@", "change_id")
        untouched = self.untouched(FINDINGS, "lib/a.txt", BRIEF)
        r = self.commit_only(BRIEF, "-m", "Queue the made-up brief", env={"STANDIN_DURING_SYNC": "lib/late.txt=written meanwhile\n"})
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        commit = self.named("Queue the made-up brief")
        self.assertEqual((self.parents(commit), self.files(commit)), ([self.ours], sorted([BRIEF, MANIFEST])))
        self.assertEqual((self.at("@", "change_id"), self.at("@", "description"), self.parents("@")), (working, "", [self.at(commit)]))
        self.assertEqual(self.files("@"), sorted([FINDINGS, "lib/a.txt", "lib/late.txt"]))
        untouched()
        ops = self.jj("op", "log", "--no-graph", "-T", 'description ++ "\\n"')
        self.assertNotIn("split", ops, "until 2026-12-04 the other files were split into a commit of their own for the moment")

    @cost("tool")
    def test_a_path_with_no_change_is_said_and_no_commit_of_trace_manifests_alone_is_made(self):
        # 2026-12-04: a commit that named a brief held its trace manifests alone, under the brief's message.
        self.write(FINDINGS, "# Findings\n\nAnother session's note.\n")
        commits = len(self.at("all()", 'change_id ++ "\\n"').splitlines())
        r = self.commit_only("lib/a.txt", "-m", "Change a file that has no change")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOT in the commit: lib/a.txt: it has no change in the working copy", r.stdout)
        self.assertIn("no commit was made", r.stderr)
        self.assertEqual(len(self.at("all()", 'change_id ++ "\\n"').splitlines()), commits)
        self.assertEqual(self.files("@"), [FINDINGS])
        # With one path that has a change and one that has none, the commit is made and says which is which. The
        # path with none was changed by the commit before, as on 2026-12-04, and the line says where to look.
        self.write("lib/a.txt", "two\n")
        self.jj("commit", "-m", "A commit that took the file first", "lib/a.txt")
        self.write(BRIEF, "# A made-up brief\n")
        r = self.commit_only("lib/a.txt", BRIEF, "-m", "Queue the made-up brief")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn(f"in the commit: {BRIEF}\n", r.stdout)
        self.assertRegex(r.stdout, r'NOT in the commit: lib/a\.txt: it has no change in the working copy; a commit just '
                                   r'before changed that path: [k-z]{12} "A commit that took the file first"')
        self.assertEqual(self.files(self.named("Queue the made-up brief")), sorted([BRIEF, MANIFEST]))

    @cost("tool")
    def test_a_path_is_the_same_file_however_it_is_written(self):
        # Until 2026-12-04 `./PATH`, an absolute path and a path from the folder the command ran in matched nothing:
        # the file was set aside as another session's and the commit held the manifest alone.
        for n, (given, cwd) in enumerate((("./lib/b.txt", None), (str(self.root / "lib/b.txt"), None), ("b.txt", self.root / "lib"),
                                          ("lib/", None))):
            self.write("lib/b.txt", f"edit {n}\n")
            r = self.commit_only(given, "-m", f"Edit {n}", cwd=cwd)
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertEqual(self.files(self.named(f"Edit {n}")), sorted(["lib/b.txt", MANIFEST]), given)
            self.assertEqual(self.files("@"), [])
        # A plain name that is a file from the root and another from the folder is not guessed at: the root's may be
        # another session's, and went into the commit under this command's words while the one meant stayed behind.
        self.write("b.txt", "another session's, at the root\n")
        self.write("lib/b.txt", "the one that is meant\n")
        r = self.commit_only("b.txt", "-m", "Edit the one here", cwd=self.root / "lib")
        self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)
        self.assertIn("b.txt names two files: b.txt from the repository's root and lib/b.txt from the folder", r.stderr)
        self.assertEqual(self.files("@"), ["b.txt", "lib/b.txt"], "no commit was made")
        r = self.commit_only("./b.txt", "-m", "Edit the one here", cwd=self.root / "lib")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual((self.files(self.named("Edit the one here")), self.files("@")), (sorted(["lib/b.txt", MANIFEST]), ["b.txt"]))

    @cost("tool")
    def test_of_llm_dlc_readme_only_a_change_to_its_session_table_goes_with_the_trace_files(self):
        from factory.older import sync
        readme = "llm-dlc/README.md"
        page = f"# Changes\n\n{sync.INDEX_BEGIN}\n| a session |\n{sync.INDEX_END}\n\nWritten by people.\n"
        self.write(readme, page)
        self.jj("commit", "-m", "the page with its table")
        # Another session's unfinished paragraph: until 2026-12-04 it went into the commit as a trace file, unsaid.
        edited = page.replace("Written by people.", "Written by people.\n\nAnother session's paragraph, unfinished.")
        self.write(readme, edited)
        self.write(BRIEF, "# A made-up brief\n")
        untouched = self.untouched(readme)
        r = self.commit_only(BRIEF, "-m", "Queue the made-up brief")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn(f"left uncommitted, as outside --only: {readme}", r.stdout)
        self.assertEqual((self.files(self.named("Queue the made-up brief")), self.files("@")), (sorted([BRIEF, MANIFEST]), [readme]))
        untouched()
        # With nothing but the table changed, as a sync leaves it, the page travels with the trace files as before.
        self.write(readme, page.replace("| a session |", "| a session |\n| another |"))
        self.write(BRIEF, "# A made-up brief, edited\n")
        r = self.commit_only(BRIEF, "-m", "Edit the made-up brief")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual((self.files(self.named("Edit the made-up brief")), self.files("@")), (sorted([BRIEF, MANIFEST, readme]), []))

    @cost("tool")
    def test_a_change_that_stands_on_the_merge_alone_is_held_back_and_said_and_nothing_is_left_in_conflict(self):
        merge = self.merge_in_progress()
        self.write("lib/a.txt", "one\nthe run's line, changed again in the working copy\n")  # a change to a line the run's side added
        self.write(BRIEF, "# A made-up brief\n")
        untouched = self.untouched("lib/a.txt", BRIEF, FINDINGS)
        r = self.commit_only("lib/a.txt", BRIEF, "-m", "Two files, one of them on the merge")
        self.assertEqual(r.returncode, 1, r.stdout)
        commit = self.named("Two files, one of them on the merge")
        self.assertEqual((self.parents(commit), self.files(commit)), ([self.ours], sorted([BRIEF, MANIFEST])))
        self.assertIn("NOT in the commit: lib/a.txt: its change is made on top of the merge in progress", r.stdout)
        self.assertIn("does NOT hold lib/a.txt", r.stderr)
        self.assertEqual(self.at("conflicts()", "change_id"), "")
        self.assertEqual((self.at("@", "change_id"), self.files("@")), (merge, sorted([RUN_MANIFEST, "lib/a.txt", FINDINGS])))
        untouched()
        # Alone, it makes no commit at all, and the working copy is back on the line as it was.
        r = self.commit_only("lib/a.txt", "-m", "Only the file on the merge")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Only the file on the merge", self.at("all()", 'description.first_line() ++ "\\n"'))
        self.assertEqual((self.at("@", "change_id"), self.parents("@")), (merge, [self.at(commit), self.at(self.theirs)]))
        untouched()


class TheSyncStampsTheCommitBeside(SharedCheckout):
    """The real link_commits, which the stand-in sync above replaces: with a commit made beside the working copy, the
    session's trailer and its manifest are that commit's, and the working copy is stamped for nobody."""

    @cost("tool")
    def test_the_trailer_and_the_manifest_are_the_commits_and_the_working_copy_with_the_others_files_is_left_alone(self):
        from factory.older import sync
        merge = self.merge_in_progress()
        self.write(BRIEF, "# A made-up brief\n")
        sid, log = "01a20c2d-0000-7000-8000-00000000beef", "c" * 64
        jj = lambda *args: subprocess.run(["jj", "--quiet", *args], cwd=self.root, capture_output=True, text=True)
        with mock.patch.object(sync, "jj", jj):
            made = sync.beside([BRIEF], "Queue the made-up brief")
            self.assertEqual((made["working"], made["merge"], made["own"], made["theirs"]), (merge, True, [BRIEF], [FINDINGS]))
            # A session whose span covers every commit here, the run's and the merge in progress included.
            m = {"started": "2000-01-01T00:00:00Z", "ended": "2100-01-01T00:00:00Z", "log": {"sha256": log}}
            with mock.patch.object(sync, "TRACES", self.tmp / "traces"), \
                    mock.patch.object(sync, "STATE", self.tmp / "state"), \
                    mock.patch.object(sync, "BESIDE", made):
                sync.link_commits(sid, m, current=True)
        trailer = f"{sync.TRAILER}: {sid} sha256:{log}"
        self.assertIn(trailer, self.at(made["change"], "description"))
        self.assertEqual(self.at("@", "description"), "", "the merge in progress, with another session's note in it, is nobody's commit")
        self.assertEqual(self.at("@", "change_id"), merge)
        self.assertIn(made["change"], [c["change_id"] for c in m["commits"]])
        self.assertNotIn(merge, [c["change_id"] for c in m["commits"]])
        self.assertEqual(json.loads((self.tmp / "traces" / sid / "manifest.json").read_text())["commits"], m["commits"])
        # Nor are the other line's commits, which the merge in progress reaches and the commit made is not built on:
        # until 2026-12-04 the run's commit was described again with this session's trailer and listed as its own.
        the_runs = 'description(substring:"The run\'s work")'  # the commit as it is now, not the one its old id still finds
        self.assertEqual(self.at(the_runs, "description"), "The run's work\n", "no trailer of this session on it")
        self.assertNotIn(self.at(self.theirs, "change_id"), [c["change_id"] for c in m["commits"]])
        # Earlier ancestors are not stamped by author-date overlap alone: only the scoped commit made beside @.
        self.assertEqual([c["change_id"] for c in m["commits"]], [made["change"]])
        # Explicit producer evidence in commits-made.jsonl allows stamping an earlier ancestor made by this session.
        parent = self.at(f"parents({made['change']})", "change_id")
        with mock.patch.object(sync, "jj", jj), \
                mock.patch.object(sync, "TRACES", self.tmp / "traces"), \
                mock.patch.object(sync, "STATE", self.tmp / "state"), \
                mock.patch.object(sync, "BESIDE", made):
            sync.note_commit_made(parent, sid)
            sync.link_commits(sid, m, current=True)
        self.assertIn(trailer, self.at(parent, "description"))
        self.assertEqual([c["change_id"] for c in m["commits"]], [parent, made["change"]])


class TheQueuesCommands(SharedCheckout):
    """`add`, `move` and `remove` as the queue runs them, committing through `sync.py commit --only` (brief_queue.commit)."""

    def queue(self, *args) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(brief_queue.single_run, "person_at_terminal", lambda: False):
            code = brief_queue.main([str(a) for a in args], root=self.root)
        return code, out.getvalue(), err.getvalue()

    @cost("tool")
    def test_add_move_and_remove_beside_a_merge_in_progress_commit_their_own_paths_and_are_not_refused(self):
        # 2026-12-04: the watcher's merge of a landed change went into an advisor's `add` commit, under its words.
        merge = self.merge_in_progress()
        source = self.tmp / "analysis" / "made-up-thing-brief.md"
        source.parent.mkdir()
        source.write_text("# The made-up thing\n\nIt should work.\n")
        untouched = self.untouched(FINDINGS, RUN_MANIFEST, "lib/run.txt")
        code, out, err = self.queue("add", source)
        self.assertEqual(code, 0, err + out)
        commit = self.named("Queue the brief made-up-thing")
        copy = json.loads(out)["copy"]
        self.assertEqual(self.parents(commit), [self.ours], "the add's commit is on the line, and is not the merge")
        self.assertEqual(logged_as_one(self.files(commit)), sorted([copy, brief_queue.LOG, MANIFEST]))
        self.assert_merge_still_in_progress(merge, on=commit)
        untouched()
        # `move` commits its own line of the queue's log and nothing else (until 2026-12-04 it committed nothing, and
        # the line went into whichever commit came next).
        code, out, err = self.queue("move", "made-up-thing", "--first")
        self.assertEqual(code, 0, err + out)
        moved = self.named("Move made-up-thing on the brief queue")
        self.assertEqual(self.parents(moved), [self.at(commit, "commit_id").strip()], "on the line, after the add's commit, and not the merge")
        self.assertEqual(logged_as_one(self.files(moved)), sorted([brief_queue.LOG, MANIFEST]))
        self.assert_merge_still_in_progress(merge, on=moved)
        untouched()
        # `remove`: whatever it commits is the queue's own, and the merge and the other session's note stay.
        before = set(self.at("all()", 'change_id ++ "\\n"').split())
        code, out, err = self.queue("remove", "made-up-thing")
        self.assertEqual(code, 0, err + out)
        for change in set(self.at("all()", 'change_id ++ "\\n"').split()) - before:
            self.assertLessEqual(set(logged_as_one(self.files(change))), {brief_queue.LOG, MANIFEST}, "a commit of `remove` holds the queue's log alone")
            self.assertEqual(len(self.parents(change)), 1)
        self.assertEqual(self.at("@", "change_id"), merge)
        self.assertEqual(len(self.parents("@")), 2)
        self.assertIn(FINDINGS, self.files("@"))
        untouched()


class WhatACommitOfResultsNames(unittest.TestCase):
    def named(self, *asked):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(self.pipeline.main(["commit-paths", *asked]), 0)
        return out.getvalue().split(), err.getvalue()

    @cost("tool")
    def test_the_findings_page_and_other_files_written_by_hand_are_left_out_unless_asked_for(self):
        # 2026-12-04: an advisor's note in verification/findings.md went into the queue keeper's "Record verification
        # results" commit, because `commit-paths` named the whole folder and the page is in it. So is every other
        # file a session writes there by hand: the folder is not named, the places the job tools write are.
        sys.path.append(str(TOOLS.parents[1] / "jobs"))
        import pipeline
        self.pipeline, root = pipeline, Path(self.enterContext(tempfile.TemporaryDirectory()))
        git = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=root, check=True, capture_output=True)
        write = lambda path, text: ((root / path).parent.mkdir(parents=True, exist_ok=True), (root / path).write_text(text))
        self.enterContext(mock.patch.object(pipeline, "ROOT", root))
        self.enterContext(mock.patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": "", "VERIFY_CONFIG": ""}))
        result = "verification/results/20261204-000000-made-up/result.json"
        write(result, "{}\n")
        write(FINDINGS, "# Findings\n")
        write("verification/pipeline.toml", '[runner]\nafter_collect = ["python3 examples/tools/build.py --index-only"]\n')    # as here
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "base")
        write(result, '{"status": "passed", "collected": {"applied": ["verification/projects/o/r/1/a-b/review.md", "lib/applied.txt"]}}\n')
        # Another session at work in the folder: its README, a case it is writing, a script of its own.
        others = ("verification/README.md", "verification/projects/o/r/2/c-d/plan.json", "verification/made-up/probe.sh")
        for path in others:
            write(path, "another session's, uncommitted\n")
        named, _ = self.named()
        under = lambda path: any(path == n or path.startswith(n + "/") for n in named)
        self.assertNotIn("verification", named, "the folder would take everything in it")
        self.assertEqual([p for p in others if under(p)], [], "nothing a session wrote by hand is named")
        for own in ("verification/results/20261204-000000-made-up/result.json", "verification/jobs/2026/12/04/x.json", "verification/priorities.json",
                    "verification/batches/b.json", "verification/readiness/k.json",
                    "verification/projects/o/r/1/a-b/review.md", "lib/applied.txt", "examples/README.md"):
            self.assertTrue(under(own), own)  # what the job tools write, and each output a collect applied, wherever it is
        write(FINDINGS, "# Findings\n\nAn advisor's note.\n")
        named, said = self.named()
        self.assertNotIn(FINDINGS, named)
        self.assertIn("is left out", said)
        asked, _ = self.named("--findings")
        self.assertEqual((FINDINGS in asked, "verification" in asked), (True, False), "the session that wrote the note asks for the page, and gets the page")
        write(result, '{"status": "passed", "collected": {"applied": ["verification/projects/o/r/1/a-b/review.md"]}}\n')
        self.assertNotIn("examples/README.md", self.named()[0], "that collect left the table alone, so an edit of it is another session's")
        write(result, '{"status": "passed", "collected": {"applied": ["lib/applied.txt"]}}\n')
        write("verification/pipeline.toml", "[runner]\nafter_collect = []\n")
        self.assertNotIn("examples/README.md", self.named()[0], "no hook in use writes the table")


if __name__ == "__main__":
    unittest.main()
