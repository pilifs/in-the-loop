#!/usr/bin/env python3
"""Tests for fork_record.py, the committed record of a family's past fork sessions: an entry's facts from the
records, a fork's story added once when its turn has landed, the parent's curation at a round's return, the text a
new fork is given, a question fork of a past session over stand-ins for both clients, and the record seeded from
the concurrency library's rounds 1 to 3. Everything is written under a folder of the test's own.
Run: cd llm-dlc/tools && python3 -m unittest test_fork_record -v"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import fcntl
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

import fork_record  # noqa: E402
import session_costs  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FAMILY, PARENT, KEY = "made-up-library", "made-up-library", "made-up-library/claude"
PARENT_SESSION = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
FORK = "11111111-1111-4111-8111-111111111111"
LATER = "22222222-2222-4222-8222-222222222222"
THREAD = "01a00000-0000-7000-8000-00000000beef"
CASE_A = "verification/projects/acme/widget/7/aaaa-bbbb/assessments/order-1"
CASE_B = "verification/projects/acme/gadget/9/cccc-dddd/assessments/order-1"
RUN_A, RUN_B = "pr-widget-7-aaaa-brief", "pr-gadget-9-cccc-brief"
WORKSPACE = "proof-line-proving-0123456789ab"
STORY_A = """## What I set out to do, the approach I took, and what worked

Bind the widget's reorder to the frozen model. The serial harness worked first time.

## Major snags

- The JDK pin: solved by the exact launcher, about 20 minutes, at the heading `Launcher` of the snapshot.

## What to reuse

- `verification/experiments/made-up/harness.py`

## What I would tell the next fork, and open questions

Start from the harness.
"""

# A stand-in for `claude`, for one question turn: a fork of a session whose transcript it finds under the folder
# it runs in, as Claude Code does. It writes the question session's transcript and a folder beside it, and reports
# the session's running total, as Claude Code reports a cost.
CLAUDE = r'''#!/usr/bin/env python3
import json, os, re, sys, time
from pathlib import Path

args = sys.argv[1:]
value = lambda flag: args[args.index(flag) + 1] if flag in args else None
projects = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
past, new = value("--resume"), value("--session-id")
visible = (projects / (past + ".jsonl")).is_file()
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps({"args": args, "cwd": os.getcwd(), "parentVisible": visible, "pid": os.getpid(),
                        "parentBytes": (projects / (past + ".jsonl")).read_text() if visible else None,
                        "identity": sorted(k for k in os.environ if k in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID"))}) + "\n")
if not visible or "--fork-session" not in args:
    print("No conversation found with that session ID", file=sys.stderr)
    sys.exit(1)
(projects / (new + ".jsonl")).write_text((projects / (past + ".jsonl")).read_text() + "{}\n")
(projects / new).mkdir(exist_ok=True)
(projects / new / "notes.txt").write_text("the question session's own folder\n")
if os.environ.get("STANDIN_SPOIL"):   # a client that writes into a transcript that is not its question's
    open(os.environ["STANDIN_SPOIL"], "a").write("{}\n")
time.sleep(float(os.environ.get("STANDIN_SLEEP", "0")))   # an answer that takes its time
print(json.dumps({"type": "system", "subtype": "init", "session_id": new}), flush=True)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1, "duration_ms": 1,
                  "result": "The exact launcher solved it: pin the JDK by its release string.\n\nThe rest is in the harness.",
                  "total_cost_usd": float(os.environ.get("STANDIN_TOTAL", "10.4")), "session_id": new, "uuid": "question-1"}), flush=True)
'''


# A stand-in for `codex exec fork --ephemeral` as the real client is expected to behave: it keeps no log of the
# question's thread, and reports the thread's tokens when the turn ends.
CODEX_EPHEMERAL = r'''#!/usr/bin/env python3
import json, os, sys

argv = sys.argv[1:]
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps({"argv": argv}) + "\n")
say = lambda event: print(json.dumps(event), flush=True)
say({"type": "thread.started", "thread_id": "01a00000-0000-7000-8000-00000000cafe"})
say({"type": "item.completed", "item": {"type": "agent_message", "text": "By its release string."}})
open(argv[argv.index("-o") + 1], "w").write("By its release string.\n")
say({"type": "turn.completed", "usage": {"input_tokens": 1300000, "cached_input_tokens": 0, "output_tokens": 15000}})
'''


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def facts(text: str, name: str) -> str:
    span = fork_record._block(text, name)
    assert span is not None, f"no block {name}"
    return text[span[0]:span[1]]


def outside(text: str) -> str:
    """TEXT without what stands inside the tooling's blocks: what the parent and the forks wrote, and the markers."""
    return re.sub(r"(^<!-- facts (\S+) -->\n).*?(^<!-- /facts \2 -->)", r"\1\3", text, flags=re.S | re.M)


class Fixture(unittest.TestCase):
    """A made-up checkout with one family: a parent brief whose round 4 has two cases, worked in turn by one fork of
    the parent's session."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "checkout"
        self.root.mkdir()
        self.record = self.root / fork_record.path_of(FAMILY)
        for case, slot, url in ((CASE_A, "widget--order-1", "https://github.com/acme/widget/pull/7"),
                                (CASE_B, "gadget--order-1", "https://github.com/acme/gadget/pull/9")):
            write(self.root / case / "comparison.json", json.dumps({"url": url}))
            write(self.root / f"llm-dlc/loops/rounds/{PARENT}/4/members/{slot}.json", json.dumps({"url": url, "assessment": "order-1"}))
        self.a_run(RUN_A, [1.5, 0.25])
        self.a_run(RUN_B, [2.0])
        self.data = {
            "entries": [
                {"name": PARENT, "state": "domain", "rounds": {"4": {"state": "released"}}},
                self.entry(RUN_A, CASE_A, "widget--order-1"), self.entry(RUN_B, CASE_B, "gadget--order-1")],
            "proving": {KEY: {"client": "claude", "family": FAMILY, "workspace": WORKSPACE, "generation": 0, "since": "2026-12-07T10:00:00Z",
                              "session": FORK, "turns": [], "sessions": [self.session(FORK)]}},
            "sessions": {PARENT_SESSION: {"client": "claude", "kind": "product", "worked": [
                {"entry": "earlier-brief", "phase": "domain", "run": "earlier-brief", "started": "2026-12-01T00:00:00Z"},
                {"entry": PARENT, "phase": "domain", "run": PARENT, "started": "2026-12-06T00:00:00Z"}]}},
        }

    def a_run(self, name: str, costs: list[float], **record) -> Path:
        folder = self.root / "llm-dlc/loop-summaries" / f"single-{name}"
        write(folder / "watch.json", json.dumps({"session": FORK, "client": "claude", "model": "claude-fable-5-2", "effort": "xhigh",
                                                 "workspace": WORKSPACE, **record}))
        write(folder / "turns.jsonl", "".join(json.dumps({"schema": "turn-cost/v1", "key": f"{name}-{i}", "turnUsd": usd, "sessionUsd": usd,
                                                          "session": FORK, "client": "claude"}) + "\n" for i, usd in enumerate(costs)))
        return folder

    def entry(self, run: str, case: str, slot: str) -> dict:
        return {"name": run, "project": case, "state": "domain", "done": ["setup-start", "setup-land", "notes", "domain-start"],
                "runs": {"domain": run},
                "member": {"parent": PARENT, "round": "4", "slot": slot, "assessment": "order-1", "family": FAMILY, "proving": KEY,
                           "record": f"llm-dlc/loops/rounds/{PARENT}/4/members/{slot}.json"}}

    def session(self, name: str, **more) -> dict:
        return {"session": name, "client": "claude", "start": "parent-fork",
                "forkOf": {"session": PARENT_SESSION, "entry": PARENT, "run": PARENT, "at": "2026-12-07T10:00:00Z"},
                "life": "round", "model": "claude-fable-5-2", "effort": "xhigh", "workspace": WORKSPACE, "generation": 0,
                "since": "2026-12-07T10:00:05Z", "rounds": [{"parent": PARENT, "round": "4"}],
                "turns": [{"entry": RUN_A, "project": CASE_A, "run": RUN_A, "at": "2026-12-07T10:01:00Z", "parent": PARENT, "round": "4",
                           "slot": "widget--order-1"},
                          {"entry": RUN_B, "project": CASE_B, "run": RUN_B, "at": "2026-12-07T12:00:00Z", "parent": PARENT, "round": "4",
                           "slot": "gadget--order-1"}], **more}

    def land(self, run: str, case: str, story: str | None, change: str) -> None:
        """A case turn has ended and landed: its story and its reported review are on the line."""
        entry = next(e for e in self.data["entries"] if e["name"] == run)
        entry.update(state="done", done=[*entry["done"], "domain-land"], landed={run: f"{change} Merge the single-agent run {run} into the line"})
        write(self.root / case / "review.json", json.dumps({"state": "reported", "summary": "made up"}))
        write(self.root / case / "review.md", "# made up\n")
        if story is not None:
            write(self.root / fork_record.story_path(case), story)

    def seal(self) -> None:
        self.data["entries"][0]["rounds"]["4"]["state"] = "sealed"

    def refresh(self) -> str | None:
        return fork_record.refresh(self.root, self.data, FAMILY)

    def text(self) -> str:
        return self.record.read_text()


class AForkWithTwoCaseTurns(Fixture):
    def test_facts_come_from_the_records_and_each_story_is_added_at_its_turns_end(self):
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        told = facts(self.text(), FORK)
        for said in (f"**Session** `{FORK}` on claude (model `claude-fable-5-2`, effort xhigh)",
                     f"a fork of the parent session `{PARENT_SESSION}` (the brief `{PARENT}`, its run `{PARENT}`), taken 2026-12-07T10:00:00Z",
                     "fork life `round`", f"**Rounds**: 4 of `{PARENT}`", f"**Workspace** `{WORKSPACE}`, generation 0",
                     "**Began** 2026-12-07T10:00:05Z", "not ended: it is its key's session",
                     "**Cost**: $3.75 over 3 turn(s) of 2 case run(s)", "**Case turns**: 2.",
                     f"case `{CASE_A}`; pull request https://github.com/acme/widget/pull/7, assessment `order-1`",
                     "outcome **at work: its turn has not landed**; nothing landed",
                     f"`llm-dlc/loop-summaries/single-{RUN_A}/loop.log`, `llm-dlc/loop-summaries/single-{RUN_A}/events.jsonl`",
                     f"member record `llm-dlc/loops/rounds/{PARENT}/4/members/widget--order-1.json`",
                     f"no story yet (`{CASE_A}/fork-story.md`)",
                     f"summary `llm-dlc/traces/{FORK}/summary.md`; redacted log snapshots `llm-dlc/traces/{FORK}/logs/`",
                     "**Curation**: nothing to curate yet"):
            self.assertIn(said, told)
        self.assertNotIn("Story of", self.text())
        # The facts are not counted in an entry's length: with nothing but them it is one line long, its heading.
        self.assertEqual(fork_record.outside_lines(self.text(), FORK), 1)

        # The first case's turn ends and lands: its story is in the entry, and its facts say what landed.
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        text = self.text()
        self.assertEqual(text.count(f"#### Story of `{RUN_A}`"), 1)
        self.assertIn("##### Major snags", text)   # the story's headings stand under the entry's
        self.assertIn("The JDK pin: solved by the exact launcher", text)
        self.assertIn(f"outcome **reported**; landed as `kkkkwwww`; results `{CASE_A}/review.md`, `{CASE_A}/review.json`", facts(text, FORK))
        digest = hashlib.sha256(STORY_A.encode()).hexdigest()
        self.assertIn(f"story added (sha256 `{digest[:12]}`)", facts(text, FORK))
        self.assertNotIn(f"Story of `{RUN_B}`", text)

        # The second case's turn ends: its story follows the first one's, in the same entry.
        self.land(RUN_B, CASE_B, STORY_A.replace("widget", "gadget"), "ppppqqqq")
        self.refresh()
        text = self.text()
        entry = text[text.index(f"<!-- entry {FORK} -->"):text.index(f"<!-- /entry {FORK} -->")]
        self.assertLess(entry.index(f"Story of `{RUN_A}`"), entry.index(f"Story of `{RUN_B}`"))
        self.assertLess(entry.index(f"<!-- /facts {FORK} -->"), entry.index(f"Story of `{RUN_A}`"))

        # Nothing changed in the records: a second refresh writes nothing.
        before = self.record.read_bytes()
        self.assertIsNone(self.refresh())
        self.assertEqual(self.record.read_bytes(), before)

    def test_the_parents_curation_at_the_rounds_return(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.land(RUN_B, CASE_B, STORY_A, "ppppqqqq")
        self.refresh()
        self.assertEqual(fork_record.check(self.root, self.data, FAMILY)["problems"], [])
        self.seal()   # the round is back
        self.refresh()
        self.assertIn(f"**Curation**: waits for the parent, since round 4 of `{PARENT}` is back", facts(self.text(), FORK))
        report = fork_record.check(self.root, self.data, FAMILY)
        self.assertEqual(len(report["problems"]), 1)
        self.assertIn(f"the entry of {FORK} waits for the parent's curation ({PARENT}/4 is back)", report["problems"][0])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.main("check", FAMILY), 1)
        self.assertIn("waits for curation", out.getvalue())

        # The parent trims the story and says so: the entry holds it, with the time, and nothing waits.
        trimmed = self.text().replace("Bind the widget's reorder to the frozen model. The serial harness worked first time.", "Settled: the serial harness binds it.")
        self.record.write_text(trimmed)
        said = fork_record.curated(self.root, FAMILY, FORK[:8], by="the parent's session", at="2026-12-07T15:00:00Z")
        self.assertEqual(said, {"session": FORK, "at": "2026-12-07T15:00:00Z", "by": "the parent's session", "rounds": [f"{PARENT}/4"]})
        self.assertIn(f"**Curation**: curated 2026-12-07T15:00:00Z by the parent's session, for round 4 of `{PARENT}`.", facts(self.text(), FORK))
        self.assertEqual(outside(self.text()), outside(trimmed))   # `curated` changed the entry's own block alone
        self.assertEqual(fork_record.check(self.root, self.data, FAMILY)["problems"], [])
        # The queue's next refresh keeps the mark and the trimmed story, and has nothing to write.
        self.assertIsNone(self.refresh())
        self.assertIn("Settled: the serial harness binds it.", self.text())
        self.assertNotIn("The serial harness worked first time", self.text())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.main("check", FAMILY), 0)

    def main(self, *argv) -> int:
        write(self.root / "llm-dlc/loop-summaries/queue.json", json.dumps(self.data))
        return fork_record.main(list(argv), repo=self.root)

    def test_the_command_line_reads_the_queues_file(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.main("refresh", FAMILY), 0)
        self.assertIn("was brought up to the records", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.main("refresh", FAMILY), 0)
        self.assertIn("nothing changed", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.main("show", FAMILY), 0)
        self.assertIn(f"- {FORK} (claude; 2 case turn(s)): 1 line(s) outside its facts; nothing waits", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(self.main("curated", FAMILY, "99999999"), 2)
        self.assertIn("is not one session of the family", err.getvalue())

    def test_a_landed_turn_with_no_story_is_said(self):
        self.land(RUN_A, CASE_A, None, "kkkkwwww")
        self.refresh()
        problems = fork_record.check(self.root, self.data, FAMILY)["problems"]
        self.assertEqual(len(problems), 1)
        self.assertIn(f"the landed turn of {RUN_A} in {FORK} has no story: `{CASE_A}/fork-story.md` is not on this line", problems[0])
        # A story that is on the line and not in the record yet is the record's to take: the facts differ.
        write(self.root / fork_record.story_path(CASE_A), STORY_A)
        problems = fork_record.check(self.root, self.data, FAMILY)["problems"]
        self.assertEqual(len(problems), 1)
        self.assertIn(f"the facts of {FORK} differ from the records", problems[0])


class WhatIsNotTheToolings(Fixture):
    def test_text_before_between_and_after_the_blocks_is_kept_byte_for_byte(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.refresh()
        text = self.text()
        edited = (text.replace("# Fork record:", "A line the parent put before everything.\r\n\n# Fork record:", 1)
                  .replace("*(the parent writes this)*", "Prove the reorder on both pins.  \n\ttabbed, with trailing spaces   ", 1)
                  .replace("##### Major snags", "##### Major snags (checked against the review)", 1)
                  .replace("<!-- /entries -->", "<!-- /entries -->\n\nA closing note of the parent's, after the last entry.\n", 1))
        self.assertNotEqual(edited, text)
        self.record.write_bytes(edited.encode())
        # The records move on: the first run cost more, the second case landed, the round came back.
        self.a_run(RUN_A, [1.5, 0.25, 4.0])
        self.land(RUN_B, CASE_B, None, "ppppqqqq")
        self.seal()
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        after = self.record.read_bytes().decode()
        self.assertNotEqual(facts(after, FORK), facts(edited, FORK))
        self.assertIn("**Cost**: $7.75 over 4 turn(s)", facts(after, FORK))
        self.assertEqual(outside(after), outside(edited))

    def test_a_new_session_gets_an_entry_after_the_others_and_nothing_else_moves(self):
        self.refresh()
        before = self.text()
        self.data["proving"][KEY]["sessions"][0]["ended"] = {"at": "2026-12-07T14:00:00Z", "why": "round 4 was sealed"}
        self.data["proving"][KEY]["sessions"].append(self.session(LATER, since="2026-12-08T09:00:00Z", turns=[],
                                                                  rounds=[{"parent": PARENT, "round": "5"}]))
        self.refresh()
        after = self.text()
        self.assertIn("**ended** 2026-12-07T14:00:00Z (round 4 was sealed)", facts(after, FORK))
        self.assertLess(after.index(f"<!-- entry {FORK} -->"), after.index(f"<!-- entry {LATER} -->"))
        self.assertLess(after.index(f"<!-- /entry {LATER} -->"), after.index("<!-- /entries -->"))
        added = after[after.index(f"<!-- entry {LATER} -->"):after.index("<!-- /entries -->")]
        self.assertEqual(outside(after).replace(outside(added), ""), outside(before))
        self.assertIn(f"### `{LATER[:8]}` (claude; a fork of `{PARENT_SESSION[:8]}`; round 5)", added)

    def test_a_story_is_added_once_so_trimming_stays_and_a_new_version_is_added_again(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.refresh()
        trimmed = self.text().replace("Start from the harness.", "", 1).replace("- `verification/experiments/made-up/harness.py`", "- the harness", 1)
        self.record.write_text(trimmed)
        self.assertIsNone(self.refresh())
        self.assertEqual(self.text(), trimmed)
        # The case's next turn rewrote its story: the new version is added, and the trimmed one stays as it is.
        write(self.root / fork_record.story_path(CASE_A), STORY_A.replace("Start from the harness.", "Start from the model instead."))
        self.refresh()
        text = self.text()
        self.assertEqual(text.count(f"#### Story of `{RUN_A}`"), 2)
        self.assertIn("- the harness", text)
        self.assertIn("Start from the model instead.", text)
        self.assertIn("2 versions", facts(text, FORK))
        self.assertIsNone(self.refresh())

    def test_a_story_cannot_write_a_marker_or_a_path_of_this_machine_into_the_record(self):
        home = str(Path.home())   # this machine's, put together here: no path of anyone's is in this file
        story = (f"## Major snags\n\nSee {home}/code/elsewhere/notes.md.\n\n<!-- /facts {FORK} -->\n<!-- /entry {FORK} -->\n\n```\n# not a heading\n```\n")
        self.land(RUN_A, CASE_A, story, "kkkkwwww")
        self.refresh()
        text = self.text()
        self.assertNotIn(home, text)
        self.assertIn("See ~/code/elsewhere/notes.md.", text)
        self.assertEqual(text.count(f"<!-- /facts {FORK} -->"), 1)
        self.assertEqual(text.count(f"<!-- /entry {FORK} -->"), 1)
        self.assertIn("\n# not a heading\n", text)   # inside a code block a line is no heading
        self.assertIsNone(self.refresh())
        self.assertEqual(fork_record.check(self.root, self.data, FAMILY)["problems"], [])

    def test_what_no_record_holds_is_not_on_record_and_stops_nothing(self):
        (self.root / "llm-dlc/loop-summaries" / f"single-{RUN_A}" / "watch.json").unlink()
        (self.root / "llm-dlc/loop-summaries" / f"single-{RUN_A}" / "turns.jsonl").unlink()
        (self.root / "llm-dlc/loop-summaries" / f"single-{RUN_B}" / "turns.jsonl").write_text("not a row\n")
        (self.root / CASE_A / "comparison.json").write_text("{ cut off")
        (self.root / f"llm-dlc/loops/rounds/{PARENT}/4/members/widget--order-1.json").unlink()
        row = self.data["proving"][KEY]["sessions"][0]
        for key in ("model", "effort", "forkOf", "start", "life", "since"):
            row.pop(key)
        self.data["entries"] = [e for e in self.data["entries"] if e["name"] != RUN_B]
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        told = facts(self.text(), FORK)
        for said in ("how it began is not on record", "**Began** not on record", "**Cost**: not on record",
                     f"case `{CASE_A}`; pull request not on record", f"`{RUN_B}`, begun 2026-12-07T12:00:00Z (round 4, slot `gadget--order-1`): "
                     f"case `{CASE_B}`; pull request https://github.com/acme/gadget/pull/9, assessment `order-1`; outcome not on record"):
            self.assertIn(said, told)

    def test_a_record_that_cannot_be_read_or_whose_markers_are_damaged_is_left_as_it_is(self):
        self.refresh()
        good = self.record.read_bytes()
        broken = good.replace(f"<!-- /facts {FORK} -->".encode(), b"")
        self.record.write_bytes(broken)
        self.data["proving"][KEY]["sessions"][0]["life"] = "brief"
        fork_record.refresh(self.root, self.data, FAMILY)
        after = self.record.read_bytes().decode()
        self.assertEqual(after.count(f"<!-- facts {FORK} -->"), 1)   # no second entry for a session that has one
        self.assertIn("fork life `round`", after)                    # and its facts were not guessed at
        problems = fork_record.check(self.root, self.data, FAMILY)["problems"]
        self.assertTrue(any(f"the markers of `{FORK}` are damaged" in p for p in problems), problems)
        self.record.write_bytes(b"\xff\xfe not text \xff")
        self.assertIsNone(fork_record.refresh(self.root, self.data, FAMILY))
        self.assertEqual(self.record.read_bytes(), b"\xff\xfe not text \xff")

    def test_an_entry_well_over_its_length_is_said(self):
        self.land(RUN_A, CASE_A, STORY_A + "".join(f"- another line, number {i}\n" for i in range(70)), "kkkkwwww")
        self.refresh()
        report = fork_record.check(self.root, self.data, FAMILY)
        self.assertEqual(report["problems"], [])
        self.assertEqual(len(report["notes"]), 1)
        self.assertRegex(report["notes"][0], rf"the entry of {FORK} holds \d+ lines outside its facts, well over the 40 an entry aims at")
        self.assertGreater(report["entries"][0]["lines"], fork_record.LINES_OVER)

    def test_a_record_from_before_the_sessions_list_has_its_sessions_read_off_its_turns(self):
        rec = self.data["proving"][KEY]
        rec.pop("sessions")
        rec.update(session=LATER, turns=[{"entry": RUN_A, "run": RUN_A, "session": FORK, "at": "2026-12-06T02:00:00Z", "workspace": WORKSPACE},
                                         {"entry": RUN_B, "run": RUN_B, "session": LATER, "at": "2026-12-06T03:00:00Z", "workspace": WORKSPACE + "-g1"}],
                   replaced=[{"from": FORK, "to": LATER, "at": "2026-12-06T02:30:00Z", "why": "the provider flagged the session"}],
                   flags=[{"session": FORK, "workspace": WORKSPACE, "entry": RUN_A, "at": "2026-12-06T02:30:00Z", "why": "a filter stop"}])
        self.refresh()
        text = self.text()
        self.assertIn(f"case `{CASE_A}`", facts(text, FORK))
        self.assertIn(f"**Flagged by the provider** 2026-12-06T02:30:00Z, while it worked `{RUN_A}`", facts(text, FORK))
        self.assertIn(f"case `{CASE_B}`", facts(text, LATER))
        self.assertNotIn("Flagged", facts(text, LATER))


class AFlaggedSession(Fixture):
    def setUp(self):
        super().setUp()
        self.data["proving"][KEY]["sessions"][0].update(
            ended={"at": "2026-12-07T11:00:00Z", "why": "the provider flagged the session"},
            flagged={"at": "2026-12-07T11:00:00Z", "entry": RUN_A, "why": "a filter stop, with words of the case that are not for this page"})
        self.refresh()

    def test_its_entry_carries_the_mark_and_the_summary_alone(self):
        told = facts(self.text(), FORK)
        self.assertIn(f"**Flagged by the provider** 2026-12-07T11:00:00Z, while it worked `{RUN_A}`: it is never continued or forked (VF-046)", told)
        self.assertIn(f"**Deeper**: its trace summary alone, `llm-dlc/traces/{FORK}/summary.md`.", told)
        for kept_out in ("loop.log", "events.jsonl", "/logs/", "adopt-logs", "words of the case"):
            self.assertNotIn(kept_out, told)
        self.assertIn("**Curation**: nothing to curate: the session was flagged", told)

    def test_it_is_never_asked(self):
        write(self.root / "question.md", "How did you pin the JDK?\n")
        with mock.patch("subprocess.run", side_effect=AssertionError("nothing may be started")), \
                self.assertRaisesRegex(fork_record.Problem, "was flagged by its provider: a flagged session is never forked"):
            fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=CASE_A, findings=lambda text: [])
        # Also when only the queue knows of the flag: the record here was written before it.
        self.record.write_text(self.text().replace('"flagged":true', '"flagged":false'))
        with self.assertRaisesRegex(fork_record.Problem, "was flagged by its provider"):
            fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=CASE_A, data=self.data, findings=lambda text: [])

    def test_proving_flag_of_is_asked_when_it_is_there(self):
        import proving
        self.data["proving"][KEY]["sessions"][0].pop("flagged")
        with mock.patch.object(proving, "flag_of", lambda data, session: {"at": "2026-12-07T11:30:00Z", "entry": RUN_B, "why": "x"} if session == FORK else None,
                               create=True):
            self.refresh()
        self.assertIn(f"**Flagged by the provider** 2026-12-07T11:30:00Z, while it worked `{RUN_B}`", facts(self.text(), FORK))


class WhatAForkIsTold(Fixture):
    def told(self, **more) -> str:
        return fork_record.first_text(self.root, self.data, FAMILY, parent_session=PARENT_SESSION, parent_entry=PARENT,
                                      checkout=Path.home() / "code" / f"in-the-loop-{WORKSPACE}", parent_checkout=Path.home() / "code" / "in-the-loop-parent",
                                      **more)

    def test_the_first_text_names_the_record_the_checkouts_and_the_three_things(self):
        self.data["proving"][KEY]["sessions"] = []
        self.refresh()
        text = self.told()
        self.assertIn(f"Your own checkout is `~/code/in-the-loop-{WORKSPACE}`. Work only there.", text)
        self.assertIn("the parent's workspace (`~/code/in-the-loop-parent`): read there if you must, and never edit, commit or run anything that "
                      "writes there", text)
        self.assertIn(f"The family's record of its past fork sessions is `llm-dlc/loops/forks/{FAMILY}.md`", text)
        for thing in ("Read it before your first case.", "It is guidance, not a script: choose your own approach.",
                      "before you solve a major snag, check whether an earlier fork met it"):
            self.assertIn(thing, text)
        self.assertIn("Never read a raw transcript or a Codex rollout.", text)
        self.assertIn("python3 llm-dlc/tools/sync.py adopt-logs --session SESSION", text)
        self.assertIn(f"python3 llm-dlc/tools/fork_record.py ask {FAMILY} SESSION --question-file FILE --case CASE_FOLDER", text)
        self.assertNotIn(str(Path.home()), text)

    def test_the_first_fork_of_a_brief_is_given_the_records_of_the_briefs_its_parent_session_served_before(self):
        self.data["proving"][KEY]["sessions"] = []
        write(self.root / fork_record.path_of("earlier-brief"), "# the earlier brief's record\n")
        # A record with an entry forked from the same parent session, of a brief the sessions record does not name.
        write(self.root / fork_record.path_of("older-brief"), f"- **Session** `x`: a fork of the parent session `{PARENT_SESSION}` (the brief `older-brief`)\n")
        write(self.root / fork_record.path_of("someone-elses"), "- **Session** `y`: a fork of the parent session `another`\n")
        text = self.told()
        self.assertIn("You are the first fork of this brief. The parent session served other briefs before it, and their fork records hold what "
                      "their forks learned: `llm-dlc/loops/forks/earlier-brief.md`, `llm-dlc/loops/forks/older-brief.md`.", text)
        self.assertNotIn("someone-elses", text)
        # A session that was only just made for this fork, with no turn yet, is not an earlier fork of the brief.
        self.data["proving"][KEY]["sessions"] = [self.session(FORK, turns=[])]
        self.assertIn("You are the first fork of this brief.", self.told())
        # Once a fork of this brief has worked a case, the next one is not the first.
        self.data["proving"][KEY]["sessions"] = [self.session(FORK)]
        self.assertNotIn("earlier-brief", self.told())

    def test_a_flagged_session_is_not_named_to_a_new_fork(self):
        self.data["proving"][KEY]["sessions"][0]["flagged"] = {"at": "2026-12-07T11:00:00Z", "entry": RUN_A, "why": "a filter stop"}
        self.refresh()
        text = self.told()
        self.assertNotIn(FORK, text)
        self.assertNotIn(FORK[:8], text)
        self.assertIn("An entry marked as flagged by the provider gives its summary only: do not read its logs.", text)
        self.assertIn("A flagged session is never asked.", text)

    def test_a_family_with_no_record_yet_is_told_so(self):
        self.assertIn(f"The family's record of its fork sessions will be `llm-dlc/loops/forks/{FAMILY}.md`: no session has left an entry yet", self.told())

    def test_the_story_and_the_curation_texts(self):
        text = fork_record.story_text(CASE_A)
        self.assertIn(f"`{CASE_A}/fork-story.md`", text)
        heads = fork_record.story_headings()
        self.assertEqual(len(heads), 4)
        self.assertEqual([h for h in heads if h in text], heads)
        self.assertEqual(heads, [line[3:] for line in STORY_A.splitlines() if line.startswith("## ")])
        text = fork_record.curation_text(FAMILY, PARENT, "4")
        self.assertIn(f"Round 4 of {PARENT} is back.", text)
        self.assertIn(f"`llm-dlc/loops/forks/{FAMILY}.md`", text)
        self.assertIn(f"python3 llm-dlc/tools/fork_record.py curated {FAMILY} SESSION", text)
        for word in ("check each story against the records", "trim it: keep an entry near 40 lines", "mark what is settled", "your own section",
                     "you may remove whole, from its `entry` marker to the end one: it is not added again, and neither are its stories"):
            self.assertIn(word, text)

    def test_the_paths(self):
        self.assertEqual(fork_record.path_of(FAMILY), f"llm-dlc/loops/forks/{FAMILY}.md")
        self.assertEqual(fork_record.story_path(CASE_A + "/"), f"{CASE_A}/fork-story.md")
        with self.assertRaises(ValueError):
            fork_record.path_of("../elsewhere")


class Asking(Fixture):
    """A family whose first fork has ended and whose later session has a case's turn open: the case that asks."""

    def setUp(self):
        super().setUp()
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.data["proving"][KEY]["sessions"][0]["ended"] = {"at": "2026-12-07T14:00:00Z", "why": "round 4 was sealed"}
        self.data["proving"][KEY]["sessions"].append(self.session(LATER, since="2026-12-08T09:00:00Z", rounds=[{"parent": PARENT, "round": "5"}], turns=[
            {"entry": "pr-gizmo-3-eeee-brief", "project": "verification/projects/acme/gizmo/3/eeee-ffff/assessments/order-1",
             "run": "pr-gizmo-3-eeee-brief", "at": "2026-12-08T09:01:00Z", "parent": PARENT, "round": "5", "slot": "gizmo--order-1"}]))
        self.asking = "verification/projects/acme/gizmo/3/eeee-ffff/assessments/order-1"
        (self.root / self.asking).mkdir(parents=True)
        self.asking_run = self.a_run("pr-gizmo-3-eeee-brief", [3.0])
        self.land(RUN_B, CASE_B, None, "ppppqqqq")
        self.data["entries"].append(self.entry("pr-gizmo-3-eeee-brief", self.asking, "gizmo--order-1"))   # the session's open turn
        self.refresh()

    def row(self, **more) -> dict:
        return {"schema": "fork-question/v1", "key": "k1", "at": "2026-12-08T09:30:00Z", "family": FAMILY, "session": FORK, "client": "claude",
                "case": self.asking, "run": "pr-gizmo-3-eeee-brief", "by": "Claude Code session " + LATER,
                "question": {"firstLine": "How did you pin the JDK?", "sha256": "ab" * 32, "chars": 24}, "status": "answered",
                "answer": {"gist": "The exact launcher solved it.", "sha256": "cd" * 32, "chars": 29}, "usd": 0.4, "costBasis": "cost-state", **more}


class Questions(Asking):
    """A question fork, with every client call stood in for."""

    def test_a_question_is_listed_in_the_asked_sessions_entry_and_counted_once_in_the_asking_cases_run(self):
        write(self.root / self.asking / "fork-questions.jsonl", json.dumps(self.row()) + "\n")
        self.assertEqual(session_costs.spent(self.asking_run), {"turns": 1, "unknownTurns": 0, "usd": 3.0, "cents": 300, "sessions": {FORK: 3.0}})
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        self.assertIsNone(self.refresh())   # the question's cost was in the facts at once: nothing is left to write
        told = facts(self.text(), FORK)
        self.assertIn("**Questions asked of this session**: 1.", told)
        self.assertIn("**Cost**: $3.40 over 2 turn(s) of 1 case run(s)", facts(self.text(), LATER))
        self.assertIn(f"2026-12-08T09:30:00Z, by `{self.asking}`: \"How did you pin the JDK?\" (sha256 `abababababab`); the answer's gist: "
                      f"\"The exact launcher solved it.\"; $0.40.", told)
        self.assertNotIn("Questions asked", facts(self.text(), LATER))
        spent = session_costs.spent(self.asking_run)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"], spent["cents"]), (2, 0, 3.4, 340))
        self.refresh()
        self.assertEqual(fork_record.count_questions(self.root, self.data, FAMILY), [])
        self.assertEqual(session_costs.spent(self.asking_run)["usd"], 3.4)
        # The asked session's own runs are not charged for it.
        self.assertEqual(session_costs.spent(self.root / "llm-dlc/loop-summaries" / f"single-{RUN_A}")["usd"], 1.75)

    def test_a_question_whose_cost_nobody_knows_is_a_turn_of_unknown_cost_and_one_not_landed_is_counted_from_the_runs_folder(self):
        workspace = self.root.parent / "workspace"
        write(workspace / self.asking / "fork-questions.jsonl", json.dumps(self.row(usd=None, costBasis="no-cost")) + "\n")
        self.a_run("pr-gizmo-3-eeee-brief", [3.0], folder=str(workspace))
        self.assertEqual([c["usd"] for c in fork_record.count_questions(self.root, self.data, FAMILY)], [None])
        spent = session_costs.spent(self.asking_run)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"]), (2, 1, 3.0))

    def test_a_question_is_refused_for_a_session_that_is_not_the_familys_and_for_a_text_that_may_not_leave(self):
        with self.assertRaisesRegex(fork_record.Problem, "is not one session of the family"):
            fork_record.ask(self.root, FAMILY, PARENT_SESSION, "a question", case=self.asking, findings=lambda text: [])
        with self.assertRaisesRegex(fork_record.Problem, f"the family other-family has no fork record here"):
            fork_record.ask(self.root, "other-family", FORK, "a question", case=self.asking, findings=lambda text: [])
        with self.assertRaisesRegex(fork_record.Problem, "is not a folder of this checkout"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case="verification/projects/nowhere", findings=lambda text: [])
        with mock.patch("subprocess.run", side_effect=AssertionError("nothing may be started")):
            out = fork_record.ask(self.root, FAMILY, FORK, "a question with a made-up key in it", case=self.asking,
                                  findings=lambda text: ["a made-up finding"])
        self.assertEqual((out["status"], out["findings"]), ("refused", ["a made-up finding"]))
        self.assertFalse((self.root / self.asking / "fork-questions.jsonl").exists())

    def test_a_cases_workspace_must_say_which_case_asks(self):
        elsewhere = self.root.parent / "in-the-loop-proof-line-proving-0123456789ab"
        write(elsewhere / fork_record.path_of(FAMILY), self.text())
        with self.assertRaisesRegex(fork_record.Problem, "say which case asks"):
            fork_record.ask(elsewhere, FAMILY, FORK, "a question", findings=lambda text: [])

    def test_the_command_says_how_a_question_ended(self):
        import ask_codex
        write(self.root / "llm-dlc/loop-summaries/queue.json", json.dumps(self.data))
        question = write(self.root.parent / "question.md", "How did you pin the JDK?\n")
        reply = {"status": "answered", "text": "By its release string.", "usd": 0.25, "costBasis": "fork", "seconds": 1.0,
                 "unchanged": {"transcript": True}, "gone": True}
        argv = ["ask", FAMILY, FORK, "--question-file", str(question), "--case", self.asking + "/", "--out", str(self.root.parent / "reply.json")]
        with mock.patch.object(ask_codex, "findings", lambda text: []), mock.patch.object(fork_record, "_ask_claude", return_value=reply) as asked, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(fork_record.main(argv, repo=self.root), 0)
        _, past, prompt, model, effort, timeout, made, _ = asked.call_args.args
        self.assertEqual((past, model, effort, timeout, made["past"]), (FORK, "claude-fable-5-2", "xhigh", 540, FORK))
        self.assertTrue(prompt.endswith("How did you pin the JDK?"))
        said = json.loads(out.getvalue())
        self.assertEqual((said["status"], said["text"], said["recorded"]), ("answered", "By its release string.", f"{self.asking}/fork-questions.jsonl"))
        self.assertEqual(said["run"], "pr-gizmo-3-eeee-brief")   # resolved from the queue's file, which the command read itself
        self.assertEqual(json.loads((self.root.parent / "reply.json").read_text())["answer"]["gist"], "By its release string.")
        self.assertEqual(json.loads((self.root / self.asking / "fork-questions.jsonl").read_text())["usd"], 0.25)
        # A past session that did not stay as it was is an error of its own, whatever was answered.
        with mock.patch.object(ask_codex, "findings", lambda text: []), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(fork_record, "_ask_claude", return_value={**reply, "unchanged": {"transcript": False}}), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(fork_record.main(argv, repo=self.root), 1)
        self.assertIn("the past session did not stay as it was", err.getvalue())
        with mock.patch.object(ask_codex, "findings", lambda text: ["a made-up finding"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fork_record.main(argv, repo=self.root), 4)
        # An ask that was told to stop ends as the signal would have ended it, with its row written.
        stopped = {"status": "interrupted", "usd": None, "costBasis": "interrupted", "signal": int(signal.SIGTERM), "unchanged": {"transcript": True}, "gone": True}
        with mock.patch.object(ask_codex, "findings", lambda text: []), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(fork_record, "_ask_claude", return_value=stopped):
            self.assertEqual(fork_record.main(argv, repo=self.root), 128 + signal.SIGTERM)
        self.assertEqual(json.loads((self.root / self.asking / "fork-questions.jsonl").read_text().splitlines()[-1])["status"], "interrupted")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(fork_record.main(["ask", FAMILY, "99999999", "--question-file", str(question)], repo=self.root), 2)
        self.assertIn("is not one session of the family", err.getvalue())

    def test_the_price_of_a_codex_question_by_its_tokens_needs_the_past_threads_totals(self):
        usage = {"input_tokens": 1_300_000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0, "output_tokens": 15_000}
        was = {"input_tokens": 1_100_000, "cached_input_tokens": 0, "output_tokens": 5_000}
        pricing = json.loads((TOOLS.parent / "pricing.json").read_text())["models"]["gpt-6.2-astra"]
        self.assertAlmostEqual(fork_record._token_price(usage, was, "gpt-6.2-astra"), (200_000 * pricing["input"] + 10_000 * pricing["output"]) / 1e6)
        self.assertIsNone(fork_record._token_price(usage, None, "gpt-6.2-astra"))
        self.assertIsNone(fork_record._token_price(usage, was, "a-model-with-no-price"))

    def test_a_question_fork_of_a_claude_session(self):
        config, log = self.root.parent / "claude-config", self.root.parent / "standin.jsonl"
        bin_ = self.root.parent / "bin"
        write(bin_ / "claude", CLAUDE).chmod(0o755)
        # The past session's transcript is another folder's (the workspace it worked in), with its last cost state.
        past = write(config / "projects/-somewhere-else" / f"{FORK}.jsonl", json.dumps({"type": "cost-state", "totalCostUSD": 10.0}) + "\n{}\n")
        was = past.read_bytes()
        here = config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        env = {"PATH": f"{bin_}:{os.environ['PATH']}", "CLAUDE_CONFIG_DIR": str(config), "STANDIN_LOG": str(log),
               "CLAUDE_CODE_SESSION_ID": LATER, "CLAUDECODE": "1"}
        with mock.patch.dict(os.environ, env):
            out = fork_record.ask(self.root, FAMILY, FORK[:8], "How did you pin the JDK?\nI see two launchers.", case=self.asking,
                                  data=self.data, findings=lambda text: [], at="2026-12-08T09:30:00Z")
        call = json.loads(log.read_text().splitlines()[0])
        args = call["args"]
        # The same client, as a fork of the past session, with no tools and none of the asking session's identity.
        self.assertEqual(args[args.index("--resume") + 1], FORK)
        self.assertIn("--fork-session", args)
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual((args[args.index("--model") + 1], args[args.index("--effort") + 1]), ("claude-fable-5-2", "xhigh"))
        self.assertEqual((call["cwd"], call["parentVisible"], call["identity"]), (str(self.root), True, []))
        self.assertTrue(args[args.index("-p") + 1].endswith("How did you pin the JDK?\nI see two launchers."))
        # The past session is the same bytes, its copy is gone, and so is the question session.
        self.assertEqual(past.read_bytes(), was)
        self.assertEqual(sorted(p.name for p in config.glob("projects/*/*")), [f"{FORK}.jsonl"])
        self.assertEqual(list(here.iterdir()), [])
        self.assertEqual((out["status"], out["unchanged"], out["questionSessionGone"]), ("answered", {"transcript": True}, True))
        self.assertTrue(out["text"].startswith("The exact launcher solved it"))
        # What it cost is the question's own share: the fork's total less the past session's.
        self.assertEqual((out["usd"], out["costBasis"]), (0.4, "cost-state"))
        row = json.loads((self.root / self.asking / "fork-questions.jsonl").read_text())
        self.assertEqual((row["session"], row["client"], row["case"], row["by"]), (FORK, "claude", self.asking, f"Claude Code session {LATER}"))
        self.assertEqual(row["run"], "pr-gizmo-3-eeee-brief")
        self.assertEqual(sorted(p.name for p in (self.root / fork_record.ASK_STATE).iterdir()), ["lock"])   # nothing of the ask is left
        self.assertEqual(row["question"], {"firstLine": "How did you pin the JDK?", "chars": 45,
                                           "sha256": hashlib.sha256(b"How did you pin the JDK?\nI see two launchers.").hexdigest()})
        self.assertEqual(row["answer"]["gist"], "The exact launcher solved it: pin the JDK by its release string.")
        self.assertNotIn("text", row)
        # It is in the asked session's entry, and counted in the asking case's cost.
        self.refresh()
        self.assertIn("\"How did you pin the JDK?\"", facts(self.text(), FORK))
        self.assertIn("the answer's gist: \"The exact launcher solved it: pin the JDK by its release string.\"; $0.40.", facts(self.text(), FORK))
        self.assertEqual(session_costs.spent(self.asking_run)["usd"], 3.4)

    def test_a_question_fork_of_a_codex_session(self):
        state, home, log = self.root.parent / "agent-sessions", self.root.parent / "codex-home", self.root.parent / "codex.jsonl"
        # The past session ran on Codex: its run's record names its thread, and its binding and its thread's log are here.
        record = write(self.root.parent / "loop-record.md", f"# Feature loop: made up\n\nCodex thread {THREAD} carries session {FORK}.\n")
        self.data["proving"][KEY]["sessions"][0].update(client="codex", model="gpt-6.2-astra", effort="high")
        self.a_run(RUN_A, [1.5, 0.25], client="codex", model="gpt-6.2-astra", effort="high", legs=[{"record": str(record)}])
        self.refresh()
        self.assertIn(f"Codex thread `{THREAD}`", facts(self.text(), FORK))
        self.assertIn(f"summary `llm-dlc/traces/{THREAD}/summary.md`", facts(self.text(), FORK))
        binding = write(state / f"{FORK}.json", json.dumps({"client": "codex", "thread": THREAD, "session": FORK}) + "\n")
        thread_log = write(home / "sessions/2026/01/01" / f"rollout-2026-01-01T00-00-00-{THREAD}.jsonl", '{"made-up": "the past thread"}\n')
        was = (binding.read_bytes(), thread_log.read_bytes())
        env = {"AGENT_CLIENT_CODEX": str(TOOLS / "codex_standin.py"), "CODEX_STANDIN_STATE": str(self.root.parent / "standin"),
               "CODEX_STANDIN_LOG": str(log), "CODEX_STANDIN_MODES": "ok", "CODEX_STANDIN_USAGE": "200000,10000", "CODEX_HOME": str(home),
               "AGENT_CLIENT_STATE": str(state), "XDG_CACHE_HOME": str(self.root.parent / "cache")}
        with mock.patch.dict(os.environ, env):
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [])
        argv = json.loads(log.read_text().splitlines()[0])["argv"]
        # The same client: an ephemeral, read-only fork of the past session's thread.
        self.assertEqual(argv[:3], ["exec", "fork", "--ephemeral"])
        self.assertEqual(argv[-2], THREAD)
        self.assertIn('sandbox_mode="read-only"', argv)
        self.assertIn('model_reasoning_effort="high"', argv)
        self.assertEqual(argv[argv.index("-m") + 1], "gpt-6.2-astra")
        self.assertTrue(argv[-1].endswith("How did you pin the JDK?"))
        # The past thread's log and the session's binding are the same bytes, and no log of the question's thread is left.
        self.assertEqual((binding.read_bytes(), thread_log.read_bytes()), was)
        self.assertEqual([p.name for p in home.glob("sessions/*/*/*/*.jsonl")], [thread_log.name])
        self.assertEqual((out["status"], out["unchanged"], out["questionSessionGone"]), ("answered", {"thread": True, "binding": True}, True))
        pricing = json.loads((TOOLS.parent / "pricing.json").read_text())["models"]["gpt-6.2-astra"]
        self.assertAlmostEqual(out["usd"], (200_000 * pricing["input"] + 10_000 * pricing["output"]) / 1e6)
        self.assertEqual(out["costBasis"], "the question thread's log")
        self.refresh()
        self.assertIn("\"How did you pin the JDK?\"", facts(self.text(), FORK))
        self.assertAlmostEqual(session_costs.spent(self.asking_run)["usd"], 3.0 + out["usd"])


class AfterTheReview(Fixture):
    """What an independent review of 2026-12-06 found in the record, each as the scenario that showed it."""

    def test_no_word_of_a_flags_reason_reaches_the_page(self):
        import proving
        # The session's record as proving.py itself writes it: a turn began, and its session was flagged.
        data = {"entries": self.data["entries"], "proving": {}, "sessions": {}}
        case = data["entries"][1]
        origin = {"start": "parent-fork", "forkOf": {"session": PARENT_SESSION, "entry": PARENT, "run": PARENT, "client": "claude"},
                  "life": "round", "model": "claude-fable-5-2", "effort": "xhigh"}
        proving.began(data, KEY, case, RUN_A, FORK, client="claude", family=FAMILY, at="2026-12-07T10:00:00Z", workspace=WORKSPACE, origin=origin)
        reason = "Filter stop: stopped as possible MADE-UP-RISK-WORD while reading MADE-UP-CASE-DETAIL of the case"
        self.assertIsNotNone(proving.flagged(data, case, why=reason, at="2026-12-07T11:00:00Z"))
        row = data["proving"][KEY]["sessions"][0]
        self.assertIn("MADE-UP-RISK-WORD", row["ended"]["why"])   # the queue's own record holds the reason: the page must not
        self.assertIn("MADE-UP-RISK-WORD", proving.flag_of(data, FORK)["why"])
        # Its case is also set aside with a blocker that gives the same words, and no hold: what a flagged session's case is
        # blocked by is not quoted either way.
        case["deadLetter"] = {"blocker": {"kind": "person", "stage": "domain", "why": reason}}
        fork_record.refresh(self.root, data, FAMILY)
        page = self.text()
        for word in ("MADE-UP-RISK-WORD", "MADE-UP-CASE-DETAIL", "Filter stop", "while reading"):
            self.assertNotIn(word, page)
        told = facts(page, FORK)
        self.assertIn("**ended** 2026-12-07T11:00:00Z: flagged by the provider.", told)
        self.assertIn(f"**Flagged by the provider** 2026-12-07T11:00:00Z, while it worked `{RUN_A}`", told)
        self.assertIn("outcome **set aside** in the dead-letter list (person at domain: held there: its reason is in the queue's entry)", told)

    def test_a_holds_reason_is_not_quoted_and_a_tools_blocker_is(self):
        entries = {e["name"]: e for e in self.data["entries"]}
        entries[RUN_A]["deadLetter"] = {"blocker": {"kind": "person", "stage": "domain", "why": "MADE-UP words of a person about the case"},
                                        "hold": {"reason": "MADE-UP words of a person about the case"}}
        entries[RUN_B]["deadLetter"] = {"blocker": {"kind": "handoff", "stage": "domain", "why": "observation: needs 21.0.13+9-LTS (exact)"}}
        self.refresh()
        self.assertNotIn("MADE-UP words", self.text())
        self.assertIn("(handoff at domain: observation: needs 21.0.13+9-LTS (exact))", facts(self.text(), FORK))

    def test_an_entry_the_parent_removed_stays_removed_with_its_stories(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.refresh()
        text = self.text()
        self.assertIn(FORK, json.loads(re.search(r"<!-- state (.*) -->", facts(text, "family")).group(1))["entries"])
        a, b = text.index(f"<!-- entry {FORK} -->"), text.index(f"<!-- /entry {FORK} -->") + len(f"<!-- /entry {FORK} -->\n")
        # The parent folds the entry into its own section: it keeps a line of the story, and drops the entry whole.
        folded = text[:a] + "The parent's digest of the old fork: the serial harness binds it.\n" + text[b:]
        self.record.write_text(folded)
        self.a_run(RUN_A, [9.0])   # the records move on all the same
        self.assertIsNone(self.refresh())
        self.assertEqual(self.text(), folded)
        report = fork_record.check(self.root, self.data, FAMILY)
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["notes"], [f"the parent removed the entry of {FORK}: it is not added again, and neither are its stories"])
        # A session the family has after that still gets its entry, and the removed one stays out.
        # It works the removed entry's case again, with the same story file there: that story was given once, and is not given again.
        again = {"entry": RUN_A, "project": CASE_A, "run": RUN_A, "at": "2026-12-08T09:01:00Z", "parent": PARENT, "round": "5", "slot": "widget--order-1"}
        self.data["proving"][KEY]["sessions"].append(self.session(LATER, since="2026-12-08T09:00:00Z", turns=[again], rounds=[{"parent": PARENT, "round": "5"}]))
        self.refresh()
        self.assertEqual(fork_record._named(self.text()), [LATER])
        self.assertNotIn("#### Story of", self.text())

    def test_a_record_from_before_the_list_of_entries_has_every_entry_listed_at_its_first_refresh(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.refresh()
        text = self.text()
        state = re.search(r"^<!-- state (.*) -->$", facts(text, "family"), re.M)
        older = text.replace(state.group(0), "<!-- state {} -->")   # as a record written before the list
        self.record.write_text(older)
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))
        self.assertEqual(self.text(), text)                       # the list is back, and no story was added a second time
        a, b = text.index(f"<!-- entry {FORK} -->"), text.index(f"<!-- /entry {FORK} -->") + len(f"<!-- /entry {FORK} -->\n")
        self.record.write_text(text[:a] + text[b:])
        self.assertIsNone(self.refresh())
        self.assertNotIn(FORK, fork_record._named(self.text()))

    def test_a_story_closes_its_code_block_and_keeps_its_lines_short(self):
        self.land(RUN_A, CASE_A, "## Major snags\n\n```\nsome log, and the block is never closed\n", "kkkkwwww")
        self.data["proving"][KEY]["sessions"].append(self.session(LATER, since="2026-12-08T09:00:00Z", turns=[], rounds=[{"parent": PARENT, "round": "5"}]))
        self.refresh()
        text = self.text()
        story = text[text.index("#### Story of"):text.index(f"<!-- /entry {FORK} -->")]
        self.assertEqual(sum(1 for line in story.splitlines() if line.startswith("```")), 2)   # the next entry's facts are not in a code block
        self.assertEqual(fork_record._story_body("~~~\nx\n```\nstill inside\n", None).splitlines()[-1], "~~~")
        self.assertEqual(fork_record._story_body("```\nclosed\n```\n", None), "```\nclosed\n```")
        script = "~~~\n```\n# a comment of a script, in a block that another kind of mark does not close\n~~~"
        self.assertEqual(fork_record._story_body(script + "\n", None), script)
        # A line of 300,000 characters is cut, and says so.
        body = fork_record._story_body("Title\n=====\n\n   ## indented heading\n\n" + "x" * 300_000 + "\n", None)
        self.assertLess(len(body), fork_record.STORY_LINE + 300)
        self.assertIn("(a line of 300000 characters, cut: the file it came from has the rest)", body)
        self.assertEqual(body.splitlines()[0], "##### Title")            # a heading written as an underlined line
        self.assertIn("##### indented heading", body.splitlines())      # and one that is indented
        self.assertNotIn("=====", body)
        # A long story is cut at its lines, with an open code block closed there.
        long = fork_record._story_body("```\n" + "line\n" * 500, None).splitlines()
        self.assertEqual((long[fork_record.STORY_LINES], long[-1]), ("```", f"*(cut at {fork_record.STORY_LINES} lines: the file it came from has the rest)*"))

    def test_a_story_or_a_questions_file_that_is_a_link_is_not_read(self):
        row = {"schema": "fork-question/v1", "key": "kx", "at": "2026-12-08T09:30:00Z", "family": FAMILY, "session": FORK, "client": "claude",
               "case": CASE_A, "run": RUN_A, "question": {"firstLine": "a question from outside", "sha256": "ab" * 32, "chars": 23},
               "status": "answered", "answer": None, "usd": 5.0}
        outside = write(self.root.parent / "outside.txt", "a line of a file outside the checkout\n" + json.dumps(row) + "\n")
        self.land(RUN_A, CASE_A, None, "kkkkwwww")
        os.symlink(outside, self.root / fork_record.story_path(CASE_A))
        os.symlink(outside, self.root / CASE_A / "fork-questions.jsonl")
        # A case whose folder is reached through a link is not read either.
        (self.root / "elsewhere").mkdir()
        write(self.root / "elsewhere" / "fork-story.md", "## Major snags\n\na story reached through a linked folder\n")
        linked = "verification/projects/acme/linked"
        os.symlink(self.root / "elsewhere", self.root / linked)
        self.data["proving"][KEY]["sessions"][0]["turns"][1]["project"] = linked
        self.refresh()
        self.assertEqual(fork_record.count_questions(self.root, self.data, FAMILY), [])
        self.assertEqual(session_costs.spent(self.root / "llm-dlc/loop-summaries" / f"single-{RUN_A}")["usd"], 1.75)
        self.assertNotIn("a question from outside", self.text())
        self.assertNotIn("a line of a file outside the checkout", self.text())
        self.assertNotIn("reached through a linked folder", self.text())
        report = fork_record.check(self.root, self.data, FAMILY)
        self.assertEqual(len(report["problems"]), 1)
        self.assertIn(f"the landed turn of {RUN_A} in {FORK} has no story: `{CASE_A}/fork-story.md` is not a regular file (a symbolic link is not "
                      f"followed): it is not read", report["problems"][0])
        self.assertIn(f"`{CASE_A}/fork-questions.jsonl` is not a regular file (a symbolic link is not followed): it is not read", report["notes"])
        self.assertEqual(fork_record._case_file(self.root, f"{linked}/fork-story.md")[0], None)
        self.assertIn("reached through a symbolic link", fork_record._case_file(self.root, f"{linked}/fork-story.md")[1])

    def test_a_marker_the_parent_quotes_is_text(self):
        self.refresh()
        quoted = self.text().replace("*(the parent writes this)*", "Leave what stands between\n<!-- facts ... -->\nand its end alone, "
                                     f"as in `<!-- facts {FORK} -->`.\n<!-- facts SESSION -->\n<!-- /facts the-fork -->\n"
                                     f"<!-- facts {FORK} --> begins an entry's facts and\n<!-- /facts {FORK} --> ends them.", 1)
        self.record.write_text(quoted)
        self.assertEqual(fork_record._named(quoted), [FORK])
        self.assertEqual(fork_record.check(self.root, self.data, FAMILY)["problems"], [])
        self.a_run(RUN_A, [9.0])
        self.assertEqual(self.refresh(), fork_record.path_of(FAMILY))   # the entry is still found, and its facts move
        self.assertIn("**Cost**: $11.00", facts(self.text(), FORK))
        self.assertEqual(outside(self.text()), outside(quoted))
        # What the tooling itself tells a session holds no line the parser would take for a marker.
        for text in (fork_record.curation_text(FAMILY, PARENT, "4"), fork_record.story_text(CASE_A),
                     fork_record.first_text(self.root, self.data, FAMILY, parent_session=PARENT_SESSION, parent_entry=PARENT, checkout="a", parent_checkout="b")):
            self.assertEqual(re.findall(r"^<!-- .* -->\s*$", text, re.M), [])
            self.assertEqual(fork_record._named(text), [])

    def test_a_sessions_thread_is_the_one_its_own_run_names(self):
        other = "55555555-5555-4555-8555-555555555555"
        row = self.data["proving"][KEY]["sessions"][0]
        row.update(client="codex", model="gpt-6.2-astra")
        # The case's first run was carried by another session (it was flagged), whose record names that session's thread.
        theirs = write(self.root.parent / "theirs.md", f"# Feature loop\n\nCodex thread 01a00000-0000-7000-8000-00000000dead carries session {other}.\n")
        self.a_run(RUN_A, [1.0], session=other, client="codex", legs=[{"record": str(theirs)}])
        # A record of this session's own run that names a thread for another session says nothing of this one either.
        self.a_run(RUN_B, [1.0], session=FORK, client="codex", legs=[{"record": str(theirs)}])
        self.refresh()
        self.assertNotIn("00000000dead", self.text())
        odd = write(self.root.parent / "odd.md", f"# Feature loop\n\nCodex thread 01a00000-0000-7000-8000-00000000dead carries session {FORK}.\n")
        self.a_run(RUN_A, [1.0], session=other, client="codex", legs=[{"record": str(odd)}])
        self.a_run(RUN_B, [1.0], session=FORK, client="codex", legs=[])
        self.refresh()
        self.assertNotIn("00000000dead", self.text())
        self.assertIn(f"its trace is not on record", facts(self.text(), FORK))
        mine = write(self.root.parent / "mine.md", f"# Feature loop\n\nCodex thread {THREAD} carries session {FORK}.\n")
        self.a_run(RUN_B, [1.0], session=FORK, client="codex", legs=[{"record": str(mine)}])
        self.refresh()
        self.assertIn(f"Codex thread `{THREAD}`", facts(self.text(), FORK))
        # A binding of the session that names another thread than the entry: no question is put to either.
        state = self.root.parent / "agent-sessions"
        write(state / f"{FORK}.json", json.dumps({"client": "codex", "thread": "01a00000-0000-7000-8000-00000000dead", "session": FORK}))
        (self.root / CASE_B).mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {"AGENT_CLIENT_STATE": str(state)}), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("nothing may be started")), \
                self.assertRaisesRegex(fork_record.Problem, "it is not clear which is the session's, and no question is put to either"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=CASE_B, data=self.data, findings=lambda text: [])
        self.assertEqual(sorted(p.name for p in (self.root / fork_record.ASK_STATE).iterdir()), ["lock"])

    def test_a_curation_made_before_the_record_shows_the_round_as_back_is_kept(self):
        self.land(RUN_A, CASE_A, STORY_A, "kkkkwwww")
        self.land(RUN_B, CASE_B, STORY_A, "ppppqqqq")
        self.refresh()
        # The seal's refresh did not reach the parent's checkout: it curates on the record as it has it.
        said = fork_record.curated(self.root, FAMILY, FORK, by="the parent", at="2026-12-07T15:00:00Z")
        self.assertEqual(said["rounds"], [f"{PARENT}/4"])
        self.assertIsNone(self.refresh())
        self.seal()
        self.refresh()
        self.assertIn(f"**Curation**: curated 2026-12-07T15:00:00Z by the parent, for round 4 of `{PARENT}`.", facts(self.text(), FORK))
        self.assertEqual(fork_record.check(self.root, self.data, FAMILY)["problems"], [])
        # A round the session works after that is not curated by it.
        row = self.data["proving"][KEY]["sessions"][0]
        row["rounds"].append({"parent": PARENT, "round": "5"})
        self.data["entries"][0]["rounds"]["5"] = {"state": "sealed"}
        self.refresh()
        self.assertIn(f"**Curation**: waits for the parent, since round 5 of `{PARENT}` is back", facts(self.text(), FORK))

    def test_a_session_that_began_fresh_is_not_told_it_is_a_fork(self):
        self.refresh()
        write(self.root / fork_record.path_of("earlier-brief"), "# the earlier brief's record\n")
        text = fork_record.first_text(self.root, self.data, FAMILY, parent_session=None, parent_entry=PARENT,
                                      checkout=Path.home() / "code" / f"in-the-loop-{WORKSPACE}", parent_checkout=None)
        for word in ("You are a fork", "compacted", "conversation above", "parent's workspace", "first fork of this brief"):
            self.assertNotIn(word, text)
        self.assertIn(f"You are a new session, made to prove the cases of the family `{FAMILY}` of the brief `{PARENT}`. You know nothing of that "
                      f"brief's own session: what the brief knows is in the repository and in the family's record, named below.", text)
        self.assertIn(f"Your own checkout is `~/code/in-the-loop-{WORKSPACE}`. Work only there.", text)
        self.assertIn(f"The family's record of its past fork sessions is `llm-dlc/loops/forks/{FAMILY}.md`", text)
        for thing in ("Read it before your first case.", "It is guidance, not a script: choose your own approach.",
                      "before you solve a major snag, check whether an earlier fork met it", "Never read a raw transcript or a Codex rollout.",
                      f"fork_record.py ask {FAMILY} SESSION --question-file FILE --case CASE_FOLDER"):
            self.assertIn(thing, text)
        self.assertNotIn("begins new instead", text)
        # When the caller says why it is no fork, the text says it, in the same paragraph and still with no word of a fork's.
        why = f"the brief {PARENT} has no domain session yet: there is nothing to fork"
        told = fork_record.first_text(self.root, self.data, FAMILY, parent_session=None, parent_entry=PARENT, checkout="a", parent_checkout=None,
                                      fresh=why + ".")
        self.assertIn(f"named below. The session was to begin as a copy of the brief's own and begins new instead: {why}.\n\nYour own checkout", told)
        self.assertEqual(told.replace(f" The session was to begin as a copy of the brief's own and begins new instead: {why}.", ""),
                         fork_record.first_text(self.root, self.data, FAMILY, parent_session=None, parent_entry=PARENT, checkout="a", parent_checkout=None))
        for word in ("You are a fork", "compacted", "conversation above"):
            self.assertNotIn(word, told)
        # A reason changes nothing in what a fork is told.
        self.assertEqual(*(fork_record.first_text(self.root, self.data, FAMILY, parent_session=PARENT_SESSION, parent_entry=PARENT, checkout="a",
                                                  parent_checkout="b", **more) for more in ({}, {"fresh": why})))
        # A fork is still told what it is, and either is told that an answer takes time.
        forked = fork_record.first_text(self.root, self.data, FAMILY, parent_session=PARENT_SESSION, parent_entry=PARENT, checkout="a", parent_checkout="b")
        self.assertIn("You are a fork of the session that works the brief", forked)
        for said in (text, forked):
            self.assertIn("An answer can take minutes (the command gives up after 540 seconds): run it as a background task when your client has one", said)


class QuestionsAfterTheReview(Asking):
    """What the same review found in a question fork: what it leaves, whom it charges, when it must refuse."""

    def claude(self, **more) -> dict:
        """The environment of a question to a Claude Code session, with the stand-in first on the path."""
        self.config, self.log = self.root.parent / "claude-config", self.root.parent / "standin.jsonl"
        bin_ = self.root.parent / "bin"
        write(bin_ / "claude", CLAUDE).chmod(0o755)
        self.here = self.config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        return {"PATH": f"{bin_}:{os.environ['PATH']}", "CLAUDE_CONFIG_DIR": str(self.config), "STANDIN_LOG": str(self.log), **more}

    def rows(self) -> list[dict]:
        path = self.root / self.asking / "fork-questions.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def left(self) -> list[str]:
        """What an ask left in its checkout's own state: its lock, and nothing else when it cleaned up."""
        return sorted(p.name for p in (self.root / fork_record.ASK_STATE).iterdir())

    def test_a_transcript_in_the_asking_checkouts_own_folder_is_forked_as_it_is_and_stays(self):
        env = self.claude()
        # The past session ran in this very checkout: its transcript is here, where its client keeps it.
        original = write(self.here / f"{FORK}.jsonl", json.dumps({"type": "cost-state", "totalCostUSD": 10.0}) + "\n{\"the\": \"original\"}\n")
        # A copy of an earlier state of it is in another checkout's folder, touched later.
        other = write(self.config / "projects/-another-checkout" / f"{FORK}.jsonl", json.dumps({"type": "cost-state", "totalCostUSD": 9.0}) + "\n")
        os.utime(other, (original.stat().st_mtime + 50,) * 2)
        same = write(self.config / "projects/-a-third-checkout" / f"{FORK}.jsonl", original.read_text())   # and one of its very bytes
        os.utime(same, (original.stat().st_mtime - 50,) * 2)
        unrelated = write(self.here / "66666666-6666-4666-8666-666666666666.jsonl", "another session of this checkout\n")
        # An earlier ask of this checkout was killed outright: its note names what it had made.
        stale = "77777777-7777-4777-8777-777777777777"
        state = self.root / fork_record.ASK_STATE
        write(self.here / f"{stale}.jsonl", "{}\n")
        write(self.here / stale / "notes.txt", "x\n")
        write(state / f"ask-{stale}" / "stdout.jsonl", "")
        write(state / "made.json", json.dumps({"client": "claude", "past": FORK, "new": stale, "copied": False, "work": f"ask-{stale}"}))
        was = (original.read_bytes(), other.read_bytes())
        with mock.patch.dict(os.environ, env):
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [])
        call = json.loads(self.log.read_text())
        self.assertEqual(call["parentBytes"], was[0].decode())   # the fork was of the checkout's own transcript, not of the later copy
        self.assertEqual((original.read_bytes(), other.read_bytes()), was)
        self.assertEqual((out["status"], out["unchanged"], out["questionSessionGone"]), ("answered", {"transcript": True}, True))
        self.assertEqual(out["usd"], 0.4)
        self.assertEqual(sorted(p.name for p in self.here.iterdir()), sorted([original.name, unrelated.name]))
        self.assertEqual((same.read_bytes(), self.left()), (was[0], ["lock"]))

    def test_every_transcript_of_the_past_session_is_compared_and_not_the_forked_one_alone(self):
        env = self.claude()
        write(self.here / f"{FORK}.jsonl", json.dumps({"type": "cost-state", "totalCostUSD": 10.0}) + "\n")
        other = write(self.config / "projects/-another-checkout" / f"{FORK}.jsonl", "an earlier state of it\n")
        with mock.patch.dict(os.environ, {**env, "STANDIN_SPOIL": str(other)}):   # a client that wrote into the other one
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [])
        self.assertEqual((out["status"], out["unchanged"]), ("answered", {"transcript": False}))
        self.assertEqual(self.rows()[0]["unchanged"], {"transcript": False})

    def test_what_a_killed_ask_left_is_removed_and_nothing_else(self):
        env = self.claude()
        past = write(self.config / "projects/-somewhere-else" / f"{FORK}.jsonl", "the past session\n")
        stale, state = "77777777-7777-4777-8777-777777777777", self.root / fork_record.ASK_STATE
        note = {"client": "claude", "past": FORK, "new": stale, "copied": True, "work": f"ask-{stale}"}

        def leave(copy: str, **more):
            write(self.here / f"{FORK}.jsonl", copy)
            write(self.here / f"{stale}.jsonl", "{}\n")
            write(self.here / stale / "notes.txt", "x\n")
            write(state / f"ask-{stale}" / "stdout.jsonl", "")
            write(state / "made.json", json.dumps({**note, **more}))

        with mock.patch.dict(os.environ, env):
            leave("the past session\n")
            unnamed = write(self.here / "66666666-6666-4666-8666-666666666666.jsonl", "a session the note does not name\n")
            fork_record._sweep(self.root, {FORK})
            self.assertEqual(sorted(p.name for p in self.here.iterdir()), [unnamed.name])
            self.assertEqual(past.read_text(), "the past session\n")
            self.assertFalse(state.joinpath("made.json").exists() or state.joinpath(f"ask-{stale}").exists())
            # A copy that is the only one with its bytes is no copy: it stays.
            leave("the past session, as nowhere else\n")
            fork_record._sweep(self.root, {FORK})
            self.assertEqual(sorted(p.name for p in self.here.iterdir()), sorted([unnamed.name, f"{FORK}.jsonl"]))
            # A note cannot name a session of the family's record as the question session, nor a folder outside the ask's own.
            leave("the past session\n", new=LATER, work="../../..")
            write(self.here / f"{LATER}.jsonl", "a session the record names\n")
            fork_record._sweep(self.root, {FORK, LATER})
            self.assertTrue((self.here / f"{LATER}.jsonl").exists())
            self.assertTrue((self.root / "llm-dlc").is_dir())

    @cost("tool")
    def test_an_ask_that_is_told_to_stop_cleans_up_and_leaves_its_row(self):
        env = self.claude(STANDIN_SLEEP="60")
        past = write(self.config / "projects/-somewhere-else" / f"{FORK}.jsonl", json.dumps({"type": "cost-state", "totalCostUSD": 10.0}) + "\n")
        was = past.read_bytes()
        queue = write(self.root.parent / "queue.json", json.dumps(self.data))
        code = (f"import sys, json; sys.path.insert(0, {str(TOOLS)!r}); import fork_record\n"
                f"out = fork_record.ask({str(self.root)!r}, {FAMILY!r}, {FORK!r}, 'How did you pin the JDK?', case={self.asking!r}, "
                f"data=json.load(open({str(queue)!r})), findings=lambda text: [])\n"
                f"print(json.dumps({{k: out.get(k) for k in ('status', 'signal', 'usd', 'unchanged', 'questionSessionGone')}}))\n")
        child = subprocess.Popen([sys.executable, "-c", code], env={**os.environ, **env, "PYTHONDONTWRITEBYTECODE": "1"},
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            until = time.monotonic() + 30   # until the client is at work: the copy and the question session are there
            while time.monotonic() < until and not (self.here.is_dir() and len(list(self.here.glob("*.jsonl"))) == 2):
                time.sleep(0.05)
            self.assertEqual(len(list(self.here.glob("*.jsonl"))), 2, child.poll())
            child.send_signal(signal.SIGTERM)
            said, err = child.communicate(timeout=60)
        finally:
            child.kill()
        out = json.loads(said)
        self.assertEqual(out, {"status": "interrupted", "signal": int(signal.SIGTERM), "usd": None, "unchanged": {"transcript": True},
                               "questionSessionGone": True}, err)
        self.assertEqual(list(self.here.iterdir()), [])    # no copy, no question transcript, no folder of it
        self.assertEqual(past.read_bytes(), was)
        self.assertEqual(self.left(), ["lock"])
        client = json.loads(self.log.read_text())["pid"]
        self.assertFalse(Path(f"/proc/{client}").exists())   # the client did not go on by itself
        row, = self.rows()
        self.assertEqual((row["status"], row["usd"], row["costBasis"], row["answer"], row["run"]),
                         ("interrupted", None, "interrupted", None, "pr-gizmo-3-eeee-brief"))
        # Its cost is not known: a turn of unknown cost in the asking run.
        fork_record.count_questions(self.root, self.data, FAMILY)
        spent = session_costs.spent(self.asking_run)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"]), (2, 1, 3.0))

    def test_an_ask_that_runs_out_of_time_ends_its_client_and_leaves_its_row(self):
        env = self.claude(STANDIN_SLEEP="60")
        past = write(self.config / "projects/-somewhere-else" / f"{FORK}.jsonl", "the past session\n")
        began, alive, clear = time.monotonic(), [], fork_record._clear

        def cleared(root, made, protected):   # was the client still there when the ask began to clear up?
            alive.append(Path(f"/proc/{made['client_pid']}").exists())
            return clear(root, made, protected)

        with mock.patch.dict(os.environ, env), mock.patch.object(fork_record, "_clear", side_effect=cleared):
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [], timeout=1)
        self.assertLess(time.monotonic() - began, 30)
        self.assertEqual(alive, [False, False])   # ended, and waited for, by the run of the client itself
        self.assertEqual((out["status"], out["usd"], out["unchanged"], out["questionSessionGone"]), ("timeout", None, {"transcript": True}, True))
        self.assertEqual((list(self.here.iterdir()), past.read_text(), self.left()), ([], "the past session\n", ["lock"]))
        self.assertFalse(Path(f"/proc/{json.loads(self.log.read_text())['pid']}").exists())
        self.assertEqual([(r["status"], r["usd"]) for r in self.rows()], [("timeout", None)])
        import inspect
        self.assertEqual(inspect.signature(fork_record.ask).parameters["timeout"].default, 540)

    @cost("tool")
    def test_a_client_is_ended_with_whatever_it_started(self):
        code = ("import subprocess, sys, time\n"
                "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                "print(p.pid, flush=True)\ntime.sleep(60)\n")
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, start_new_session=True)
        try:
            started = int(child.stdout.readline())
            fork_record._end_group(child)
            self.assertIsNotNone(child.poll())
            def gone():
                try:
                    status = Path(f"/proc/{started}/stat").read_text()
                except (FileNotFoundError, ProcessLookupError):
                    return True  # The child was reaped before or during the read.
                return status.rsplit(")", 1)[1].split()[0] == "Z"
            until = time.monotonic() + 10
            while not gone() and time.monotonic() < until:
                time.sleep(0.02)
            self.assertTrue(gone())
        finally:
            child.stdout.close()
            for pid in (child.pid, locals().get("started")):
                try:
                    os.kill(pid, signal.SIGKILL) if pid else None
                except OSError:
                    pass

    def test_an_ask_stopped_between_two_of_its_own_steps_leaves_its_row_too(self):
        with mock.patch.object(fork_record, "_ask_claude", side_effect=fork_record._Stopped(int(signal.SIGHUP))):
            out = fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, data=self.data, findings=lambda text: [])
        self.assertEqual((out["status"], out["signal"], out["usd"], out["text"]), ("interrupted", int(signal.SIGHUP), None, None))
        self.assertEqual([(r["status"], r["usd"], r["answer"]) for r in self.rows()], [("interrupted", None, None)])
        self.assertEqual(self.left(), ["lock"])

    def test_one_question_at_a_time_in_a_checkout(self):
        lock = write(self.root / fork_record.ASK_STATE / "lock", "process 1, a made-up asker, since 2026-12-08T09:00:00Z\n")
        with open(lock) as held, mock.patch.object(fork_record, "ASK_WAIT", 0.3), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("nothing may be started")):
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaisesRegex(fork_record.Problem, r"another question is being asked from this checkout \(process 1, a made-up asker, since "
                                                             r"2026-12-08T09:00:00Z\): one is asked at a time. This one waited 0.3 seconds"):
                fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, data=self.data, findings=lambda text: [])
        self.assertEqual(self.rows(), [])

    def test_a_question_is_not_put_when_the_queue_cannot_say_whether_the_session_is_flagged(self):
        import brief_queue
        import proving
        (self.root / ".jj").mkdir()   # a jj workspace of the repository: the queue's file is the watcher's checkout's
        refused = dict(findings=lambda text: ["a made-up finding"])   # an ask that gets as far as its text is refused there: nothing starts
        with mock.patch.object(fork_record.queue_state, "watcher_root", side_effect=brief_queue.Problem("cannot locate the default workspace")), \
                self.assertRaisesRegex(fork_record.Problem, "cannot tell whether the session is flagged: the queue's file of this repository could not be read"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, **refused)
        with mock.patch.object(fork_record.queue_state, "watcher_root", return_value=self.root.parent / "no-queue-here"), \
                self.assertRaisesRegex(fork_record.Problem, "cannot tell whether the session is flagged"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, **refused)
        with mock.patch.object(fork_record.queue_state, "watcher_root", side_effect=AssertionError("the caller gave the queue's data")):
            self.assertEqual(fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, data=self.data, **refused)["status"], "refused")
        # With the watcher's file readable, it is what says: here it knows of a flag the checkout's record does not.
        home = self.root.parent / "watcher"
        proving.flag_session(self.data, FORK, entry=RUN_A, why="a made-up reason", at="2026-12-08T10:00:00Z")
        write(home / brief_queue.QUEUE, json.dumps(self.data))
        self.assertNotIn('"flagged":true', facts(self.text(), FORK))
        with mock.patch.object(fork_record.queue_state, "watcher_root", return_value=home), \
                self.assertRaisesRegex(fork_record.Problem, "was flagged by its provider: a flagged session is never forked"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, **refused)

    def test_the_whole_answer_is_read_before_its_gist_is_cut(self):
        key = "MADEUP" + "K" * 60   # no key of anyone's: put together here
        finds = lambda text: ["a made-up key"] if re.search("MADEUPK{60}", text) else []
        answer = "a" * 270 + " " + key + " and more"
        self.assertEqual(finds(answer[:fork_record.GIST]), [])   # the cut runs through the key: no rule knows the part
        self.assertEqual(fork_record._gist(answer, self.root, finds), "(withheld: the redaction rules found something in the answer)")
        self.assertEqual(fork_record._gist("A short answer.\n\n" + key, self.root, finds), "(withheld: the redaction rules found something in the answer)")
        self.assertEqual(fork_record._gist("A short answer.\n\nMore.", self.root, finds), "A short answer.")
        reply = {"status": "answered", "text": answer, "usd": 0.25, "costBasis": "fork", "seconds": 1.0, "unchanged": {"transcript": True}, "gone": True}
        with mock.patch.object(fork_record, "_ask_claude", return_value=reply):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=self.asking, data=self.data,
                            findings=lambda text: [] if text.startswith("A question from") else finds(text))
        self.assertNotIn("MADEUPK", (self.root / self.asking / "fork-questions.jsonl").read_text())

    def test_a_question_is_counted_in_the_run_that_asked_it_and_in_no_other(self):
        # The asking case was worked under a second run as well: a second turn with the same case folder.
        again = self.a_run("pr-gizmo-3-eeee-again", [1.0])
        self.data["proving"][KEY]["sessions"][1]["turns"].append({"entry": "pr-gizmo-3-eeee-again", "project": self.asking, "run": "pr-gizmo-3-eeee-again",
                                                                  "at": "2026-12-08T11:00:00Z", "parent": PARENT, "round": "5", "slot": "gizmo--order-1"})
        rows = [self.row(), self.row(key="k2", run=None), self.row(key="k3", run=RUN_A), self.row(key="k4", run="pr-gizmo-3-eeee-again", usd=0.1)]
        write(self.root / self.asking / "fork-questions.jsonl", "".join(json.dumps(r) + "\n" for r in rows))
        counted = fork_record.count_questions(self.root, self.data, FAMILY)
        self.assertEqual([(c["key"], c["run"]) for c in counted], [("k1", "pr-gizmo-3-eeee-brief"), ("k4", "pr-gizmo-3-eeee-again")])
        self.assertEqual((session_costs.spent(self.asking_run)["usd"], session_costs.spent(again)["usd"]), (3.4, 1.1))
        self.assertEqual(session_costs.spent(self.root / "llm-dlc/loop-summaries" / f"single-{RUN_A}")["usd"], 1.75)   # not a run of that case
        self.assertEqual(fork_record.count_questions(self.root, self.data, FAMILY), [])   # as often as wanted
        self.refresh()
        notes = fork_record.check(self.root, self.data, FAMILY)["notes"]
        self.assertEqual([n for n in notes if "names no run" in n],
                         [f"the question of 2026-12-08T09:30:00Z in `{self.asking}/fork-questions.jsonl` names no run: its cost is in no run's cost"])

    def test_a_rows_cost_counts_only_when_it_is_a_cost(self):
        bad = [-50.0, True, "1.0", float("nan"), float("inf"), [1]]
        write(self.root / self.asking / "fork-questions.jsonl", "".join(json.dumps(self.row(key=f"k{i}", usd=usd)) + "\n" for i, usd in enumerate(bad)))
        self.assertEqual([c["usd"] for c in fork_record.count_questions(self.root, self.data, FAMILY)], [None] * len(bad))
        spent = session_costs.spent(self.asking_run)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"]), (1 + len(bad), len(bad), 3.0))
        self.refresh()
        self.assertEqual(facts(self.text(), FORK).count("cost not on record."), len(bad))
        self.assertIn("**Cost**: $3.00 over 7 turn(s) of 1 case run(s), 6 of them of unknown cost.", facts(self.text(), LATER))
        self.assertEqual([fork_record.usd_of(v) for v in (0, 0.4, 3)], [0.0, 0.4, 3.0])

    def test_the_asking_run_is_the_open_turn_of_the_cases_proving_session(self):
        self.assertEqual(fork_record.asking_run(self.data, self.asking), "pr-gizmo-3-eeee-brief")
        self.assertIsNone(fork_record.asking_run(self.data, CASE_A))      # landed: it asks nothing now
        self.assertIsNone(fork_record.asking_run(self.data, None))
        entry = self.data["entries"][-1]
        other = self.data["entries"][2]
        other.update(state="domain", done=[d for d in other["done"] if d != "domain-land"])   # another case of the session has the turn
        self.assertIsNone(fork_record.asking_run(self.data, self.asking))
        other.update(state="done", done=[*other["done"], "domain-land"])
        self.assertEqual(fork_record.asking_run(self.data, self.asking), "pr-gizmo-3-eeee-brief")
        entry["done"].append("domain-land")
        self.assertIsNone(fork_record.asking_run(self.data, self.asking))
        # A case with a session of its own asks in its run while its domain phase is open, and in none once it has landed.
        solo = {"name": "solo", "project": "verification/projects/acme/solo", "state": "domain", "done": ["domain-start"], "runs": {"domain": "solo-run"}}
        self.data["entries"].append(solo)
        self.assertEqual(fork_record.asking_run(self.data, "verification/projects/acme/solo"), "solo-run")
        solo["done"].append("domain-land")
        self.assertIsNone(fork_record.asking_run(self.data, "verification/projects/acme/solo"))

    def test_a_question_from_a_cases_workspace_is_that_cases(self):
        write(self.root / fork_record.MARKER, json.dumps({"case": self.asking, "producer": "pr-gizmo-3-eeee-brief"}))
        (self.root / CASE_B).mkdir(parents=True, exist_ok=True)
        with mock.patch("subprocess.Popen", side_effect=AssertionError("nothing may be started")), \
                self.assertRaisesRegex(fork_record.Problem, f"this checkout works the case {self.asking}: a question from it is that case's"):
            fork_record.ask(self.root, FAMILY, FORK, "a question", case=CASE_B, data=self.data, findings=lambda text: [])
        # With no --case it is the case the checkout works.
        reply = {"status": "answered", "text": "By its release string.", "usd": 0.25, "costBasis": "fork", "seconds": 1.0, "unchanged": {"transcript": True}, "gone": True}
        with mock.patch.object(fork_record, "_ask_claude", return_value=reply):
            out = fork_record.ask(self.root, FAMILY, FORK, "a question", data=self.data, findings=lambda text: [])
        self.assertEqual((out["case"], out["run"], out["recorded"]), (self.asking, "pr-gizmo-3-eeee-brief", f"{self.asking}/fork-questions.jsonl"))

    def codex(self, tokens: dict | None) -> dict:
        """A past session on Codex with its binding, and a client that keeps no log of a question's thread."""
        state, self.log = self.root.parent / "agent-sessions", self.root.parent / "codex.jsonl"
        record = write(self.root.parent / "loop-record.md", f"# Feature loop: made up\n\nCodex thread {THREAD} carries session {FORK}.\n")
        self.data["proving"][KEY]["sessions"][0].update(client="codex", model="gpt-6.2-astra", effort="high")
        self.a_run(RUN_A, [1.5, 0.25], client="codex", model="gpt-6.2-astra", effort="high", legs=[{"record": str(record)}])
        self.refresh()
        self.binding = write(state / f"{FORK}.json", json.dumps({"client": "codex", "thread": THREAD, "session": FORK, **({"tokens": tokens} if tokens else {})}))
        client = write(self.root.parent / "bin" / "codex-ephemeral", CODEX_EPHEMERAL)
        client.chmod(0o755)
        return {"AGENT_CLIENT_CODEX": str(client), "STANDIN_LOG": str(self.log), "CODEX_HOME": str(self.root.parent / "codex-home"),
                "AGENT_CLIENT_STATE": str(state), "XDG_CACHE_HOME": str(self.root.parent / "cache")}

    def test_an_ephemeral_codex_question_is_priced_by_its_tokens_over_the_past_threads_totals(self):
        env = self.codex({"input_tokens": 1_100_000, "cached_input_tokens": 0, "output_tokens": 5_000})
        was = self.binding.read_bytes()
        with mock.patch.dict(os.environ, env):
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [])
        argv = json.loads(self.log.read_text())["argv"]
        self.assertEqual((argv[:3], argv[-2]), (["exec", "fork", "--ephemeral"], THREAD))
        pricing = json.loads((TOOLS.parent / "pricing.json").read_text())["models"]["gpt-6.2-astra"]
        self.assertAlmostEqual(out["usd"], (200_000 * pricing["input"] + 10_000 * pricing["output"]) / 1e6)
        self.assertEqual(out["costBasis"], "the tokens the turn reported, over the past thread's totals, at list price")
        self.assertEqual((out["status"], out["text"], out["unchanged"], out["questionSessionGone"]),
                         ("answered", "By its release string.", {"thread": None, "binding": True}, True))   # no log of the past thread is here to compare
        self.assertEqual((self.binding.read_bytes(), self.left()), (was, ["lock"]))
        self.refresh()
        self.assertAlmostEqual(session_costs.spent(self.asking_run)["usd"], 3.0 + out["usd"])

    def test_an_ephemeral_codex_question_with_no_totals_on_record_is_of_unknown_cost(self):
        with mock.patch.dict(os.environ, self.codex(None)):
            out = fork_record.ask(self.root, FAMILY, FORK, "How did you pin the JDK?", case=self.asking, data=self.data, findings=lambda text: [])
        self.assertEqual((out["status"], out["usd"], out["costBasis"]), ("answered", None, "no-cost"))
        self.refresh()
        spent = session_costs.spent(self.asking_run)
        self.assertEqual((spent["turns"], spent["unknownTurns"], spent["usd"]), (2, 1, 3.0))
        self.assertIn("the answer's gist: \"By its release string.\"; cost not on record.", facts(self.text(), FORK))


class TheSeed(unittest.TestCase):
    """A record built from sealed rounds whose cases ran one fresh session each."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        done, stopped = "33333333-3333-4333-8333-333333333333", "44444444-4444-4444-8444-444444444444"
        self.done, self.stopped = done, stopped
        review = write(self.root / CASE_A / "review.json", json.dumps({
            "state": "reported", "summary": "Bind the reorder to the model.", "primaryOutcome": "covered", "limitation": "One actor only.",
            "questions": ["Is the second order intended?"], "priorWork": "Example 650's model.", "evidenceNotes": {"path": "evidence-notes.md"},
            "findings": [{"role": "Remaining defect", "claim": "q6", "statement": "The fix reaches the outer handler."}]}))
        write(self.root / CASE_A / "review.md", "# made up\n")
        self.review = hashlib.sha256(review.read_bytes()).hexdigest()
        member = lambda slot, case, entry, outcome: {"slot": slot, "url": f"https://github.com/acme/{slot.split('--')[0]}/pull/7", "assessment": "order-1",
                                                     "case": case, "entry": entry, "outcome": outcome}
        receipt = {"schema": "round-results/v1", "parent": PARENT, "round": "1", "sealedAt": "2026-12-06T02:36:38Z", "members": [
            member("widget--order-1", CASE_A, "pr-widget-7-aaaa", {"state": "reported", "entry": RUN_A, "effective": {
                "landed": {RUN_A: f"kkkkwwww Merge the single-agent run {RUN_A} into the line"},
                "runs": {"domain": {"client": "claude", "model": "claude-fable-5-2", "run": RUN_A, "session": done, "legs": 1}}}}),
            member("gadget--order-1", CASE_B, "pr-gadget-9-cccc", {"state": "blocked", "entry": RUN_B, "blocker": "person", "stage": "domain",
                                                                  "why": "Filter stop: words of the case that are not for this page", "held": {"since": "x"},
                                                                  "effective": {"runs": {"domain": {"client": "codex", "model": "gpt-6.2-astra", "run": RUN_B,
                                                                                                     "session": stopped, "legs": 1}}}}),
            member("gizmo--order-1", None, None, {"state": "refused", "blocker": "view", "why": "its view cannot be given as declared"})],
            "costs": {"executions": [{"run": RUN_A, "phase": "domain", "actualUsd": 19.695628, "turns": 3, "unknownTurns": 0},
                                     {"run": RUN_B, "phase": "domain", "actualUsd": 2.484166, "turns": 1, "unknownTurns": 0}]}}
        write(self.root / f"llm-dlc/loops/rounds/{PARENT}/1/results/{'ab' * 32}.json", json.dumps(receipt))
        write(self.root / f"llm-dlc/loops/rounds/{PARENT}/1/members/widget--order-1.json", json.dumps({"view": {"assets": [
            {"path": "verification/experiments/made-up/hint.md", "role": "hint"}, {"path": "verification/batches/x.json", "role": "setup-batch"}]}}))
        self.held = "verification/made-up-stops/gadget/dead-letter-entry.json"
        write(self.root / self.held, json.dumps({
            "name": RUN_B, "project": CASE_B, "runs": {"domain": RUN_B}, "member": {"parent": PARENT, "round": "1", "slot": "gadget--order-1"},
            "ranWith": {"domain": {"settings": {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"}}},
            "deadLetter": {"blocker": {"kind": "person", "why": "Filter stop: words of the case that are not for this page"},
                           "hold": {"since": "2026-12-06T02:34:58Z"}}}))

    def seed(self, text=None) -> str:
        return fork_record.seed(self.root, FAMILY, PARENT, ["1"], [self.held], text=text)

    def test_it_names_each_cases_session_and_outcome(self):
        text = self.seed()
        told = facts(text, self.done)
        for said in (f"**Session** `{self.done}` on claude (model `claude-fable-5-2`, effort not on record): a fresh session of its own for this "
                     f"one case, not a fork.", f"**Rounds**: 1 of `{PARENT}` (sealed 2026-12-06T02:36:38Z)",
                     "**Cost**: $19.70 over 3 turn(s) (the round's receipt).",
                     f"`{RUN_A}` (round 1, slot `widget--order-1`): case `{CASE_A}`; pull request https://github.com/acme/widget/pull/7, assessment "
                     f"`order-1`; outcome **reported**; landed as `kkkkwwww`; results `{CASE_A}/review.md`, `{CASE_A}/review.json`",
                     f"story seeded from its review (sha256 `{self.review[:12]}`)", f"summary `llm-dlc/traces/{self.done}/summary.md`",
                     f"round results `llm-dlc/loops/rounds/{PARENT}/1/results/{'ab' * 32}.md`", "**Curation**: seeded from history"):
            self.assertIn(said, told)
        # The reported summary is its story, under the template's headings, and said to be the review's words.
        entry = text[text.index(f"<!-- entry {self.done} -->"):text.index(f"<!-- /entry {self.done} -->")]
        for said in (f"#### Story of `{RUN_A}`", "the case's reported review and not the session's own words", "Bind the reorder to the model.",
                     "Primary outcome: covered.", f"`{CASE_A}/evidence-notes.md`", "`verification/experiments/made-up/hint.md`",
                     "Remaining defect (`q6`): The fix reaches the outer handler.", "Open, for the maintainer: Is the second order intended?",
                     *(f"##### {head}" for head in fork_record.story_headings())):
            self.assertIn(said, entry)
        self.assertNotIn("verification/batches/x.json", entry)
        # The family's block names the case that never had a session, with its outcome.
        self.assertIn("round 1, slot `gizmo--order-1`: pull request https://github.com/acme/gizmo/pull/7, assessment `order-1`; outcome **refused** (view): "
                      "its view cannot be given as declared; no session: its proof never began.", facts(text, "family"))
        self.assertIn("2 have an entry below, 1 of them flagged by the provider", facts(text, "family"))

    def test_a_case_a_filter_stopped_is_named_with_its_mark_and_nothing_of_its_content(self):
        text = self.seed()
        told = facts(text, self.stopped)
        self.assertIn(f"**Session** `{self.stopped}` on codex (model `gpt-6.2-astra`, effort max)", told)
        self.assertIn(f"**Flagged by the provider**: a provider's filter stopped it, and its case is held by policy since 2026-12-06T02:34:58Z "
                      f"(the queue's entry as it stood: `{self.held}`)", told)
        self.assertIn("outcome **held by policy**; round 1 was sealed with it blocked; nothing landed", told)
        self.assertIn("**Deeper**: its trace summary alone, not on record.", told)
        self.assertNotIn("words of the case", text)
        self.assertNotIn(f"Story of `{RUN_B}`", text)
        self.assertNotIn("review", told)
        self.assertEqual(fork_record.outside_lines(text, self.stopped), 1)
        # It is refused a question, from the record alone.
        self.record = write(self.root / fork_record.path_of(FAMILY), text)
        with self.assertRaisesRegex(fork_record.Problem, "a flagged session is never forked"):
            fork_record.ask(self.root, FAMILY, self.stopped, "a question", findings=lambda text: [])

    def test_seeding_again_and_refreshing_change_nothing_and_keep_the_parents_text(self):
        text = self.seed()
        self.assertEqual(self.seed(text), text)
        queue = {"proving": {f"{FAMILY}/codex": {"family": FAMILY, "workspace": "case-worker"}}}
        live, _ = fork_record.bring(self.root, queue, FAMILY, text=text)
        self.assertIn("in the workspace `case-worker`", facts(live, "family"))
        self.assertEqual(self.seed(live), live)
        self.assertEqual(fork_record.bring(self.root, {}, FAMILY, text=live)[0], live)
        cleared, _ = fork_record.bring(self.root, {"proving": {}}, FAMILY, text=live)
        self.assertEqual(cleared, text)
        write(self.root / fork_record.path_of(FAMILY), text)
        self.assertIsNone(fork_record.refresh(self.root, {}, FAMILY))
        self.assertEqual(fork_record.check(self.root, {}, FAMILY)["problems"], [])
        self.assertEqual(len(fork_record.check(self.root, {}, FAMILY)["notes"]), 1)   # the one story nobody curated
        curated = text.replace("Bind the reorder to the model.", "Settled: the reorder is bound.")
        write(self.root / fork_record.path_of(FAMILY), curated)
        fork_record.curated(self.root, FAMILY, self.done, by="the parent", at="2026-12-07T15:00:00Z")
        after = (self.root / fork_record.path_of(FAMILY)).read_text()
        self.assertIn(f"**Curation**: curated 2026-12-07T15:00:00Z by the parent, for round 1 of `{PARENT}`.", facts(after, self.done))
        self.assertEqual(self.seed(after), after)
        self.assertIsNone(fork_record.refresh(self.root, {}, FAMILY))
        self.assertEqual(fork_record.check(self.root, {}, FAMILY)["notes"], [])
        # An entry the parent removed is not seeded again, and its story is not added to anything.
        a, b = after.index(f"<!-- entry {self.done} -->"), after.index(f"<!-- /entry {self.done} -->") + len(f"<!-- /entry {self.done} -->\n")
        removed = after[:a] + after[b:]
        self.assertEqual(fork_record._named(self.seed(removed)), [self.stopped])
        self.assertNotIn("#### Story of", self.seed(removed))
        write(self.root / fork_record.path_of(FAMILY), removed)
        self.assertIsNone(fork_record.refresh(self.root, {}, FAMILY))
        with self.assertRaisesRegex(fork_record.Problem, "round 2 of made-up-library has no results receipt"):
            fork_record.seed(self.root, FAMILY, PARENT, ["1", "2"])


LIBRARY = "in-the-loop-concurrency-proof-library"
HELD = ["verification/vf-061/kafka-24425-callback-ownership-1/dead-letter-entry.json",
        "verification/vf-061/reactor-core-3707-frozen-atomic-transfer-1/dead-letter-entry.json"]
REPO = fork_record.REPO


@unittest.skipUnless((REPO / fork_record.ROUNDS / LIBRARY / "3" / "results").is_dir() and all((REPO / h).is_file() for h in HELD),
                     "this checkout does not hold the concurrency library's sealed rounds 1 to 3")
class TheLibrarysRecord(unittest.TestCase):
    """The committed record of the concurrency library, llm-dlc/loops/forks/in-the-loop-concurrency-proof-library.md:
    built again, read-only, from the committed records of its rounds 1 to 3, and compared."""

    @classmethod
    def setUpClass(cls):
        cls.built = fork_record.seed(REPO, LIBRARY, LIBRARY, ["1", "2", "3"], HELD)
        cls.committed = (REPO / fork_record.path_of(LIBRARY)).read_text()

    def generated(self, text: str, name: str) -> list[str]:
        """A block's lines as the seed makes them: without the two that hold the parent's curation."""
        return [line for line in facts(text, name).splitlines() if not line.startswith(("- **Curation**", "<!-- state "))]

    def test_the_committed_record_is_what_the_committed_records_give(self):
        sessions = fork_record._named(self.built)
        self.assertEqual(len(sessions), 4)
        for session in sessions:
            self.assertEqual(self.generated(self.committed, session), self.generated(self.built, session), session)
        for line in self.generated(self.built, "family"):
            self.assertIn(line, facts(self.committed, "family"))
        self.assertNotIn(str(Path.home()), self.committed)
        # Built twice it is the same, and a refresh with nothing new in the queue leaves it alone.
        self.assertEqual(fork_record.seed(REPO, LIBRARY, LIBRARY, ["1", "2", "3"], HELD, text=self.built), self.built)
        self.assertEqual(fork_record.bring(REPO, {}, LIBRARY, text=self.built)[0], self.built)

    def test_the_committed_record_stays_as_it_is_under_its_seed_and_a_refresh(self):
        """The committed record is, to the byte, what its own seed and then a refresh give today, so the queue's first
        refresh after a landing changes nothing. When the tooling comes to keep something new in a block (as the list
        of entries and each entry's rounds, 2026-12-06), this fails until the record is seeded again, with the command
        its own block names: `fork_record.py seed FAMILY --parent ENTRY --rounds ... --held ...`."""
        own = fork_record._state_of(facts(self.committed, "family"))
        seed = own["seed"]
        self.assertEqual((seed["parent"], seed["rounds"], seed.get("held")), (LIBRARY, ["1", "2", "3"], list(HELD)))
        again = fork_record.seed(REPO, LIBRARY, seed["parent"], seed["rounds"], seed.get("held") or (), text=self.committed)
        self.assertEqual(again.splitlines(), self.committed.splitlines())
        self.assertEqual(again, self.committed)
        for home in (None, REPO):
            brought, info = fork_record.bring(REPO, {}, LIBRARY, home=home, text=self.committed)
            self.assertEqual(brought, self.committed)
            self.assertEqual({k: v for k, v in info.items() if k != "entries" and v}, {})
        self.assertEqual(fork_record.check(REPO, {}, LIBRARY, home=REPO)["problems"], [])
        # What the tooling keeps of each entry is there: the list the family's block has, and the rounds of each entry.
        named = fork_record._named(self.committed)
        self.assertEqual([s for s in named if s not in own["entries"]], [])
        self.assertEqual([s for s in named if not fork_record._state_of(facts(self.committed, s)).get("rounds")], [])

    def test_it_names_each_cases_session_and_outcome(self):
        members = fork_record.seeded_members(REPO, LIBRARY, ["1", "2", "3"], HELD)
        self.assertEqual(len(members), 7)
        named = {m["slot"]: (m["session"], m["flagged"], (m["row"]["outcome"] or {}).get("state")) for m in members}
        self.assertEqual(named, {
            "jackson-recycler--pool-link-coverage-1": (None, False, "blocked"),
            "kafka-owner--protocol-1": (None, False, "refused"),
            "kafka-owner--callback-ownership-1": ("441a91bf-520b-4554-ae76-893b49f28245", True, "blocked"),
            "jackson-recycler--pool-link-coverage-2": ("5aaddcee-537c-4239-86b7-87e9d666f609", False, "reported"),
            "reactor-current-connection--frozen-atomic-transfer-1": ("e5811846", True, "blocked"),
            "jackson-recycler--pool-link-coverage-3": ("62f4709d-cd0f-469f-8440-1afef7729d8f", False, "reported"),
            "reactor-current-connection--frozen-atomic-transfer-2": (None, False, "refused")})
        for member in members:
            if member["session"]:
                told = facts(self.committed, member["session"])
                self.assertIn(f"**Session** `{member['session']}`", told)
                self.assertIn("a fresh session of its own for this one case, not a fork", told)
                self.assertIn(f"slot `{member['slot']}`", told)
                self.assertIn(f"outcome **{'held by policy' if member['flagged'] else 'reported'}**", told)
                self.assertIn(f"case `{member['case']}`", told)
            else:
                line = next(line for line in facts(self.committed, "family").splitlines() if f"slot `{member['slot']}`" in line)
                self.assertIn(f"outcome **{member['row']['outcome']['state']}**", line)
                self.assertIn("no session: its proof never began", line)
        # The two reported cases have their trace and their story.
        for session, entry in (("5aaddcee-537c-4239-86b7-87e9d666f609", "pr-jackson-core-1825-0fd665985893-brief"),
                               ("62f4709d-cd0f-469f-8440-1afef7729d8f", "pr-jackson-core-1825-c56f36d76d7b-brief")):
            trace = re.search(r"summary `(llm-dlc/traces/[0-9a-f-]+/summary\.md)`", facts(self.committed, session))
            self.assertTrue(trace and (REPO / trace.group(1)).is_file(), session)
            self.assertIn(f"#### Story of `{entry}`", self.built)

    def test_the_two_cases_a_filter_stopped_have_their_mark_and_nothing_of_their_content(self):
        for session, entry in (("441a91bf-520b-4554-ae76-893b49f28245", "pr-kafka-24425-8bb0dfe85a66-brief"),
                               ("e5811846", "pr-reactor-core-3707-140bd9117d4d-brief")):
            for text in (self.committed, self.built):
                told = facts(text, session)
                self.assertIn("**Flagged by the provider**: a provider's filter stopped it, and its case is held by policy", told)
                self.assertIn("**Deeper**: its trace summary alone", told)
                self.assertNotIn("/logs/", told)
                self.assertNotIn("review", told)
                self.assertNotIn(f"Story of `{entry}`", text)
                self.assertEqual(fork_record.outside_lines(text, session), 1)   # its heading, and no story
        for kept_out in ("cybersecurity", "bytecode-inspection", "Filter stop:"):   # the words of the holds' reasons
            self.assertNotIn(kept_out, self.built)
            self.assertNotIn(kept_out, self.committed)


if __name__ == "__main__":
    unittest.main()
