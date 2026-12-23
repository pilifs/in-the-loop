#!/usr/bin/env python3
"""Tests for merge_resolution.py and for the queue's log as a file a line. Run: python3 llm-dlc/tools/test_merge_resolution.py
Everything is made up: pages and logs in memory, and jj repositories in a temporary directory with a stand-in for
sync.py whose `regenerate` writes llm-dlc/index.json from the session files."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from factory.landing import merge_resolution as mr
from factory.briefs import queue_state

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def line(time, action, name):
    return json.dumps({"time": time, "action": action, "name": name})


PAGE = textwrap.dedent("""\
    # Verification findings and decisions

    What the runs turned up.

    ## Open

    ### VF-002: the second made-up finding

    - **Status**: open

    ### VF-001: the first made-up finding

    - **Status**: open

    ```bash
    # a comment in a fence, not a heading
    ```

    ## Closed

    ### VF-000: a closed one

    - **Status**: closed
    """)


def entry(key, words):
    return f"### {key}: {words}\n\n- **Status**: open\n\n"


def with_entry(page, text, after="## Open\n\n"):
    return page.replace(after, after + text, 1)


class TheRules(unittest.TestCase):
    def test_two_appended_logs_keep_what_they_share_and_interleave_their_new_lines_by_time(self):
        base = "\n".join([line("2026-12-07T22:00:00Z", "add", "a")]) + "\n"
        left = base + line("2026-12-07T22:13:34Z", "delegate", "t10") + "\n" + line("2026-12-07T22:20:00Z", "set", "x") + "\n"
        right = base + line("2026-12-07T22:14:14Z", "set", "t10") + "\n" + line("2026-12-07T22:20:00Z", "set", "x") + "\n"
        merged = mr.merged_journal(base, left, right).splitlines()
        self.assertEqual([json.loads(r)["action"] for r in merged], ["add", "delegate", "set", "set"])
        self.assertEqual(len(merged), 4, "the line both sides added is there once")
        self.assertEqual(merged[0], base.strip(), "what both sides share comes first, as it was")

    def test_a_log_a_side_rewrote_is_not_merged_by_rule(self):
        base = line("2026-12-07T22:00:00Z", "add", "a") + "\n" + line("2026-12-07T22:01:00Z", "add", "b") + "\n"
        taken_back = line("2026-12-07T22:00:00Z", "add", "a") + "\n"  # a withdrawn submission removes its line
        self.assertIsNone(mr.merged_journal(base, taken_back, base + line("2026-12-07T22:02:00Z", "set", "b") + "\n"))

    def test_entries_both_sides_added_are_both_kept(self):
        left = with_entry(PAGE, entry("VF-NEW-left-thing", "found on the left"))
        right = with_entry(PAGE, entry("VF-NEW-right-thing", "found on the right"))
        merged = mr.merged_sections(PAGE, left, right)
        self.assertIn("VF-NEW-left-thing", merged)
        self.assertIn("VF-NEW-right-thing", merged)
        self.assertLess(merged.index("VF-NEW-right-thing"), merged.index("VF-002"), "a new entry stays where its side put it")
        self.assertEqual(mr.merged_sections(PAGE, left, left), left, "the same change on both sides is taken once")

    def test_one_side_numbering_an_entry_the_other_left_alone_keeps_the_number(self):
        base = with_entry(PAGE, entry("VF-NEW-thing", "a finding"))
        numbered = base.replace("VF-NEW-thing", "VF-003")
        other = base.replace("- **Status**: closed", "- **Status**: closed, by job 1")
        merged = mr.merged_sections(base, numbered, other)
        self.assertIn("### VF-003: a finding", merged)
        self.assertNotIn("VF-NEW-thing", merged)
        self.assertIn("closed, by job 1", merged)

    def test_an_entry_both_sides_changed_differently_is_for_a_person(self):
        left = PAGE.replace("the first made-up finding\n\n- **Status**: open", "the first made-up finding\n\n- **Status**: decided")
        right = PAGE.replace("the first made-up finding\n\n- **Status**: open", "the first made-up finding\n\n- **Status**: closed")
        self.assertIsNone(mr.merged_sections(PAGE, left, right))

    def test_an_entry_one_side_moved_to_closed_goes_there_and_the_other_sides_new_entry_stays(self):
        first = "### VF-001: the first made-up finding\n\n- **Status**: open\n\n```bash\n# a comment in a fence, not a heading\n```\n\n"
        moved = PAGE.replace(first, "").replace("## Closed\n\n", "## Closed\n\n" + first.replace("open", "closed"))
        added = with_entry(PAGE, entry("VF-NEW-other", "found meanwhile"))
        merged = mr.merged_sections(PAGE, added, moved)
        self.assertGreater(merged.index("VF-001"), merged.index("## Closed"), "the move is the side that made it")
        self.assertLess(merged.index("VF-NEW-other"), merged.index("VF-002"))
        self.assertEqual(merged.count("### "), 4, "three entries and the new one, each once")

    def test_a_heading_inside_a_code_fence_does_not_cut_the_page(self):
        keys = [k for k, _ in mr.sections(PAGE)]
        self.assertEqual(keys, ["", "# Verification findings and decisions", "## Open", "VF-002", "VF-001", "## Closed", "VF-000"])

    def test_each_file_has_its_kind(self):
        kinds = {p: mr.kind(p) for p in ("llm-dlc/traces/s/manifest.json", "llm-dlc/index.json", "llm-dlc/README.md",
                                         "llm-dlc/decisions/x.md", "lib/tests/costs.json", "llm-dlc/loops/queue.jsonl",
                                         "verification/findings.md", "verification/scripts.json",
                                         "verification/review-candidates.md", "llm-dlc/tools/sync.py",
                                         "llm-dlc/decisions/x.jsonl")}
        self.assertEqual(kinds, {"llm-dlc/traces/s/manifest.json": "trace", "llm-dlc/index.json": "trace",
                                 "llm-dlc/README.md": "trace", "llm-dlc/decisions/x.md": "trace",
                                 "lib/tests/costs.json": "costs", "llm-dlc/loops/queue.jsonl": "journal",
                                 "verification/findings.md": "findings", "verification/scripts.json": "scripts",
                                 "verification/review-candidates.md": "candidates", "llm-dlc/tools/sync.py": "work",
                                 "llm-dlc/decisions/x.jsonl": "work"})


# sync.py's stand-in: `regenerate` writes llm-dlc/index.json from the session files, whatever it held.
STANDIN_SYNC = textwrap.dedent('''\
    import sys
    from pathlib import Path
    if sys.argv[1] == "regenerate":
        root = Path.cwd()
        Path(root, "llm-dlc/index.json").write_text("".join(p.name + "\\n" for p in sorted((root / "sessions").iterdir())))
        print("regenerated: llm-dlc/index.json")
    ''')


class InARepository(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.root = base / "root"
        (base / "jj-config.toml").write_text("")
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com", "JJ_CONFIG": str(base / "jj-config.toml"),
               "XDG_STATE_HOME": str(base / "state"), "TMPDIR": str(base)}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        files = {".gitignore": "llm-dlc/loop-summaries/\n", "llm-dlc/tools/sync.py": STANDIN_SYNC, "sessions/base": "",
                 "llm-dlc/index.json": "base\n", "lib.py": "value = 1\n", "verification/findings.md": PAGE,
                 queue_state.JOURNAL: line("2026-12-07T22:00:00Z", "add", "a") + "\n"}
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.jj(self.root, "git", "init", "--colocate")
        self.jj(self.root, "commit", "-m", "base: a made-up checkout")
        self.base = self.change("@-")

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def jj(self, where: Path, *args: str) -> str:
        r = subprocess.run(["jj", *args], cwd=where, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def change(self, rev, where=None):
        return self.jj(where or self.root, "log", "--no-graph", "-r", rev, "-T", "change_id").strip()

    def side(self, message, files, where=None):
        """A commit on the base with FILES written, from the working copy WHERE (the default one by default)."""
        where = where or self.root
        self.jj(where, "new", self.base)
        for path, text in files.items():
            (where / path).parent.mkdir(parents=True, exist_ok=True)
            (where / path).write_text(text)
        self.jj(where, "commit", "-m", message)
        return self.change("@-", where)

    def conflicts(self):
        r = subprocess.run(["jj", "resolve", "--list"], cwd=self.root, capture_output=True, text=True)
        return mr.listed_conflicts(r.stdout) if r.returncode == 0 else []

    @cost("tool")
    def test_two_sessions_logging_at_once_from_two_working_copies_merge_cleanly(self):
        """The race of 2026-12-07 22:14Z: a round's staging and a watcher's `set`, each a line of the queue's log,
        written from two working copies on one base. As files of their own they merge with no conflict, and the log
        reads both in time order; as lines of one file, they conflict."""
        other = self.root.parent / "other"
        self.jj(self.root, "workspace", "add", "--name", "other", "-r", self.base, str(other))
        moments = iter([1_796_681_614_000_000_000, 1_796_681_654_000_000_000])  # 22:13:34Z, then 22:14:14Z
        made = []
        for where, action in ((other, "delegate"), (self.root, "set")):
            self.jj(where, "new", self.base)
            with mock.patch.object(queue_state.time, "time_ns", return_value=next(moments)):
                queue_state.append_command(where, json.loads(line("2026-12-07T22:14:00Z", action, "t10")))
            self.jj(where, "commit", "-m", f"the {action} line")
            made.append(self.change("@-", where))
        self.jj(self.root, "new", *made)
        self.assertEqual(self.conflicts(), [])
        self.assertEqual([r["action"] for r in queue_state.journal_rows(self.root)], ["add", "delegate", "set"])
        # The same two lines appended to the one file, as until now: a conflict.
        frozen = (self.root / queue_state.JOURNAL).read_text()
        a = self.side("delegate, appended", {queue_state.JOURNAL: frozen + line("2026-12-07T22:13:34Z", "delegate", "t10") + "\n"})
        b = self.side("set, appended", {queue_state.JOURNAL: frozen + line("2026-12-07T22:14:14Z", "set", "t10") + "\n"})
        self.jj(self.root, "new", a, b)
        self.assertEqual(self.conflicts(), [queue_state.JOURNAL])

    @cost("tool")
    def test_resolve_settles_the_tools_files_and_leaves_real_work_untouched(self):
        page = (self.root / "verification/findings.md").read_text()
        frozen = (self.root / queue_state.JOURNAL).read_text()
        a = self.side("the left line", {
            "verification/findings.md": with_entry(page, entry("VF-NEW-left", "from the left")),
            queue_state.JOURNAL: frozen + line("2026-12-07T22:13:34Z", "delegate", "t10") + "\n",
            "llm-dlc/index.json": "left\n", "sessions/left": "", "lib.py": "value = 2\n"})
        b = self.side("the right line", {
            "verification/findings.md": with_entry(page, entry("VF-NEW-right", "from the right")),
            queue_state.JOURNAL: frozen + line("2026-12-07T22:14:14Z", "set", "t10") + "\n",
            "llm-dlc/index.json": "right\n", "sessions/right": "", "lib.py": "value = 3\n"})
        self.jj(self.root, "new", a, b)
        before = (self.root / "lib.py").read_text()
        planned = mr.resolve(self.root, dry_run=True)
        self.assertEqual({p: r["kind"] for p, r in planned["files"].items()},
                         {"llm-dlc/index.json": "trace", queue_state.JOURNAL: "journal", "verification/findings.md": "findings",
                          "lib.py": "work"})
        self.assertEqual(len(self.conflicts()), 4, "a dry run changes nothing")
        report = mr.resolve(self.root)
        self.assertEqual(self.conflicts(), ["lib.py"])
        self.assertEqual(report["left"], ["lib.py"])
        self.assertEqual((self.root / "lib.py").read_text(), before, "real work is left as jj left it")
        self.assertEqual(len(report["files"]["lib.py"]["sides"]), 2)
        self.assertTrue(report["files"]["lib.py"]["sides"][0].startswith(a[:12]), report["files"]["lib.py"]["sides"])
        self.assertEqual((self.root / "llm-dlc/index.json").read_text(), "base\nleft\nright\n")
        findings = (self.root / "verification/findings.md").read_text()
        self.assertIn("VF-NEW-left", findings)
        self.assertIn("VF-NEW-right", findings)
        self.assertNotIn("<<<<<<<", findings)
        self.assertEqual([json.loads(r)["action"] for r in (self.root / queue_state.JOURNAL).read_text().splitlines()],
                         ["add", "delegate", "set"])
        self.assertEqual(mr.main(["resolve", "--workspace", str(self.root)]), 1, "real work left: the command says so")


if __name__ == "__main__":
    unittest.main()
