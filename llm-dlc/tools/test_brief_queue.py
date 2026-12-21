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

import brief_queue
import project_pr
import proof_line
import test_single_run

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

TOOLS = Path(__file__).resolve().parent
# A setup record as `jobs/setup.py record` writes it into a setup run's page: one heading and its five sections.
NOTES = "## Setup record\n\n" + "\n\n".join(f"### {title}\n\n- Everything the brief names is ready under ~/.cache/in-the-loop/made-up."
                                             for title in ("What was asked", "What is ready, at which level, by which receipt", "What was withheld, and why",
                                                           "The judgment calls, and by whom", "What a domain agent may and may not rely on")) + "\n"


def a_case(ident: str, url: str, *rows: tuple[str, str]) -> str:
    """One case section of a made-up generated brief in the handoff's format, with a claim row for each (role, expectation)."""
    table = "".join(f"| {ident}.{n} · {role} | a made-up input | {expected} | a made-up basis | a made-up refutation |\n"
                    for n, (role, expected) in enumerate(rows, 1))
    return (f"## {ident} · A made-up behaviour\n\n**Change and revisions.** [Merged PR]({url}).\n\n### Claims\n\n"
            "| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |\n"
            f"|---|---|---|---|---|\n{table}\n**Technical notes.** A plain public call shows it.\n")


# Two cases for the count of the four case rules (VF-075): one keeps them, and one has no `Variation` row and leaves an
# order open.
KEPT = a_case("made/up#1", "https://github.com/made/up/pull/1", ("Intent", "a, then b"), ("Control", "unchanged"),
              ("Challenge", "the same"), ("Variation", "with the two calls reversed: b, then a"),
              ("Remaining defect", "still null on the merge"))
DROPPED = a_case("other/thing#22", "https://github.com/other/thing/pull/22", ("Intent", "a and b, in either order"),
                 ("Control", "unchanged"), ("Challenge", "the same"))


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

    def test_the_inbox_is_taken_in_the_order_its_briefs_were_put_there_and_the_log_names_the_session(self):
        # 2026-11-24: by name alone, "beyond-…" added after "trusted-kernel-…" would have run before it
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "originals").mkdir()
            for i, name in enumerate(("trusted-kernel-brief.md", "beyond-jbmc-brief.md", "a-copy-brief.md")):
                original = folder / "originals" / name
                original.write_text(f"# {name}\n")
                path = folder / name
                if name.startswith("a-copy"):
                    shutil.copy(original, path)
                else:
                    path.symlink_to(original)  # a link's own time counts, not its target's
                os.utime(path, (1000 + i, 1000 + i), follow_symlinks=False)
            os.utime(folder / "originals" / "trusted-kernel-brief.md", (5000, 5000))  # an edit to the original
            self.assertEqual([p.name for p in brief_queue.inbox_briefs(folder)],
                             ["trusted-kernel-brief.md", "beyond-jbmc-brief.md", "a-copy-brief.md"])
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

    def test_a_list_of_pull_requests_is_told_from_a_brief_and_becomes_a_generation_entry(self):
        listed = ("# Pull requests\n\n- [Merged PR #14732](https://github.com/apache/lucene/pull/14732)\n"
                  "2. <https://github.com/google/guava/pull/7784>\nhttps://github.com/Apache/Lucene/pull/14732/files\n")
        self.assertTrue(brief_queue.is_pull_request_list(listed))
        self.assertEqual(brief_queue.pull_requests(listed), ["apache/lucene#14732", "google/guava#7784"], "in order, each once")
        self.assertFalse(brief_queue.is_pull_request_list("# A brief\n\nIt fixes https://github.com/a/b/pull/1 and more.\n"),
                         "a brief that mentions a pull request in a sentence is a brief")
        self.assertFalse(brief_queue.is_pull_request_list("# Only a heading\n"))
        self.assertEqual(brief_queue.steps_of({**brief_queue.DEFAULTS, "generate": "gpt-6.2-astra"}),
                         brief_queue.STEPS_GENERATE + ("checkpoint",), "its brief is queued as an entry of its own")
        with tempfile.TemporaryDirectory() as tmp:
            root, analysis = Path(tmp) / "checkout", Path(tmp) / "analysis"
            analysis.mkdir()
            (analysis / "prs.md").write_text(listed)
            data = {"defaults": {}, "entries": []}
            entry = brief_queue.make_entry(root, data, analysis / "prs.md")
            self.assertEqual((entry["name"], entry["settings"]["generate"], entry["copy"], entry["brief"], entry["pullRequests"]),
                             ("prs", "gpt-6.3-astra", "llm-dlc/loops/prs.md", "llm-dlc/loops/prs-brief.md",
                              ["apache/lucene#14732", "google/guava#7784"]))
            self.assertEqual(Path(entry["beside"]).expanduser(), analysis / "prs-brief.md")
            self.assertEqual((root / "llm-dlc/loops/prs.md").read_text(), listed, "the list's copy, unchanged")
            (analysis / "brief.md").write_text("# A brief\n")
            with self.assertRaisesRegex(brief_queue.Problem, "names no GitHub pull request"):
                brief_queue.make_entry(root, data, analysis / "brief.md", over={"generate": "gpt-6.2-astra"})
            self.assertNotIn("brief", brief_queue.make_entry(root, data, analysis / "brief.md"), "a brief is a brief")
            (analysis / "more.md").write_text(listed)
            (analysis / "more-brief.md").write_text("# Someone's own brief\n")
            with self.assertRaisesRegex(brief_queue.Problem, "would overwrite it"):
                brief_queue.make_entry(root, data, analysis / "more.md")

    def test_what_a_written_brief_shows_of_the_four_case_rules_is_counted_for_a_person(self):
        brief = "# Made-up behaviour\n\n## Objective\n\nCallers may read these in any order: not a case.\n\n" + KEPT + "\n" + DROPPED
        rules = brief_queue.case_rules(brief)
        self.assertEqual(rules, {"cases": 2, "variation": 1, "withoutVariation": ["other/thing#22"], "remainingDefect": 1,
                                 "orderLeftOpen": ["other/thing#22"]})
        self.assertEqual(brief_queue.rules_note(rules),
                         "a `Variation` row in 1 of its 2 cases (none in other/thing#22), 1 `Remaining defect` row, and words "
                         "that leave an order open in 1 case (other/thing#22), which is right only where a contract leaves "
                         "the order unspecified")
        # The control: a brief that keeps the rules has nothing named, and a role with emphasis or a qualifier is its role.
        kept = brief_queue.case_rules("# Made-up behaviour\n\n" + KEPT.replace("· Variation", "· **Order variation**"))
        self.assertEqual(kept, {"cases": 1, "variation": 1, "withoutVariation": [], "remainingDefect": 1, "orderLeftOpen": []})
        self.assertEqual(brief_queue.rules_note(kept), "a `Variation` row in 1 of its 1 case, 1 `Remaining defect` row")
        many = brief_queue.case_rules("# Made-up behaviour\n\n" + "\n".join(DROPPED.replace("#22", f"#{n}") for n in range(10)))
        self.assertIn("(none in other/thing#0, other/thing#1, other/thing#2, other/thing#3, other/thing#4, other/thing#5, "
                      "other/thing#6, other/thing#7 and 2 more), 0 `Remaining defect` rows", brief_queue.rules_note(many))
        # What cannot be counted is said, not counted as none: a brief in another format has no case to count.
        prose = brief_queue.case_rules("# Made-up behaviour\n\n## made/up#1\n\nIt returns a, then b.\n")
        self.assertEqual(prose["cases"], 0)
        self.assertIn("could not be counted", brief_queue.rules_note(prose))
        # The roles counted are the roles the author is given, in the texts as `generate` renders them.
        template = (TOOLS.parent / "loops/brief-generation-template.md").read_text()
        fills = {key: f"`{key}.md`" for key in ("input", "output", "record", "handoff")}
        for text in test_single_run.single_run.template_texts(template, fills, test_single_run.single_run.GENERATE_TEMPLATE):
            for role in (brief_queue.VARIATION, brief_queue.REMAINING_DEFECT):
                self.assertIn(f"role `{role}`", text)

    def test_a_generated_brief_goes_right_after_its_list_unless_the_list_says_end(self):
        entry = {"name": "prs"}
        self.assertEqual(brief_queue.DEFAULTS["generatedBrief"], "next")
        self.assertEqual(brief_queue.brief_place({**brief_queue.DEFAULTS}, entry), ("after", "prs"))
        self.assertEqual(brief_queue.brief_place({**brief_queue.DEFAULTS, "generatedBrief": "end"}, entry), (None, None))
        self.assertEqual(brief_queue.checked({"generatedBrief": "end"}), {"generatedBrief": "end"})
        with self.assertRaisesRegex(brief_queue.Problem, "generatedBrief is next"):
            brief_queue.checked({"generatedBrief": "soon"})
        entries = [{"name": "prs", "state": "generate"}, {"name": "other", "state": "queued"}]
        brief_queue.placed(entries, {"name": "prs-brief", "state": "queued"}, *brief_queue.brief_place(brief_queue.DEFAULTS, entry))
        self.assertEqual([e["name"] for e in entries], ["prs", "prs-brief", "other"])

    def test_a_planning_handoff_is_planned_by_a_generation_of_its_own_kind_and_its_brief_is_product_work(self):
        # The user, 2026-12-04: a handoff that is not a list of pull requests goes to a planner on the same model.
        self.assertEqual(brief_queue.checked({"generateKind": "product-planning"}), {"generateKind": "product-planning"})
        with self.assertRaisesRegex(brief_queue.Problem, "generateKind is pull-requests or product-planning"):
            brief_queue.checked({"generateKind": "essays"})
        over = {"generate": "gpt-6.2-astra", "generateKind": "product-planning"}
        with tempfile.TemporaryDirectory() as tmp:
            root, analysis = Path(tmp) / "checkout", Path(tmp) / "analysis"
            analysis.mkdir()
            (analysis / "notes.md").write_text("# Where proofs stopped\n\nResearch notes that name no pull request.\n")
            data = {"defaults": {}, "entries": []}
            entry = brief_queue.make_entry(root, data, analysis / "notes.md", over=dict(over))
            self.assertEqual((entry["brief"], entry["pullRequests"], entry["kind"]),
                             ("llm-dlc/loops/notes-brief.md", [], "product"), "no pull request is asked of it")
            self.assertTrue(brief_queue.planned(entry))
            self.assertEqual(brief_queue.steps_of({**brief_queue.DEFAULTS, **over}), brief_queue.STEPS_GENERATE + ("checkpoint",))
            # Its brief keeps the handoff's settings but the generation's, and is product work unless they say otherwise.
            self.assertEqual(brief_queue.generated_settings(entry), {"generate": "none", "kind": "product"})
            self.assertEqual(brief_queue.generated_settings({"settings": {**over, "kind": "pull-requests", "setup": "none"}}),
                             {"generate": "none", "kind": "pull-requests", "setup": "none"})
            # The control: without the kind, the same file is still refused as a list that names no pull request,
            # and a list's brief takes no kind from here.
            with self.assertRaisesRegex(brief_queue.Problem, "names no GitHub pull request"):
                brief_queue.make_entry(root, data, analysis / "notes.md", "other", over={"generate": "gpt-6.2-astra"})
            listed = {"settings": {"generate": "gpt-6.2-astra"}}
            self.assertFalse(brief_queue.planned(listed))
            self.assertEqual(brief_queue.generated_settings(listed), {"generate": "none"})

    def test_previous_continues_the_last_generation_of_the_same_kind_only(self):
        author = {**brief_queue.DEFAULTS, "generate": "gpt-6.2-astra"}
        planner = {**author, "generateKind": "product-planning"}
        data = {"lastGenerateSession": "author-thread"}
        self.assertEqual(brief_queue.generate_session(data, author), "author-thread", "the pull-request author's, as before kinds")
        self.assertIsNone(brief_queue.generate_session(data, planner), "a planner never continues the author's thread")
        brief_queue.record_generate_session(data, planner, "planner-thread")
        self.assertEqual((brief_queue.generate_session(data, planner), brief_queue.generate_session(data, author)),
                         ("planner-thread", "author-thread"), "and the author never continues the planner's")
        brief_queue.record_generate_session(data, planner, None)
        self.assertEqual(brief_queue.generate_session(data, planner), "planner-thread", "a start that reported no session changes nothing")
        self.assertIsNone(brief_queue.generate_session(data, {**planner, "generateSession": "new"}))
        self.assertEqual(brief_queue.generate_session(data, {**planner, "generateSession": "given-id"}), "given-id")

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

        for p in (mock.patch.object(brief_queue, "step", step), mock.patch.object(brief_queue, "take_inbox", lambda root: []),
                  mock.patch.object(brief_queue, "commit", lambda *a: None),
                  mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.root / "no-inbox")})):
            p.start()
            self.addCleanup(p.stop)

    def queue(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(brief_queue.main(list(args), root=self.root), 0)
        return json.loads(out.getvalue()) if out.getvalue().lstrip().startswith("{") else out.getvalue()


class WhatAPhaseCost(HeldQueue):
    def test_the_queue_shows_what_each_phase_cost_by_its_own_turns_and_the_cap_as_it_stands(self):
        """A run's turns are recorded once each at their own cost (session_costs.py). The queue's listing gives each
        phase's sum, and `assembly` gives the spend cap against those sums, not against a flat charge a phase."""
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
            data["assemblyLedger"] = {"starts": 2, "admissions": {}, "charges": {}, "phases": {
                "ended-setup": {"stage": "setup", "reservedCents": 1600, "admissions": 1, "open": False},
                "ended": {"stage": "domain", "reservedCents": 7600, "admissions": 1, "open": True}}}
        with mock.patch.object(brief_queue, "run_state", lambda root, name: "stopped"):
            row = self.queue("list", "--json")["queue"][0]
        self.assertEqual(row["costs"], {"setup": {"usd": 94.08, "turns": 3}, "domain": {"usd": 105.5, "turns": 3}})
        budget = mock.Mock()
        with mock.patch.object(brief_queue.proof_line, "HostBudget", lambda root: budget):
            first = self.queue("assembly", "maxSpendCents=90000", "domainReserveCents=9000")
            again = self.queue("assembly", "--measured")
        self.assertEqual((first["policy"]["maxSpendCents"], first["policy"]["setup"]), (90000, 1))
        self.assertEqual({k: again["policy"][k] for k in ("maxSpendCents", "domainReserveCents", "setup", "cpus", "setupReserveCents")},
                         {"maxSpendCents": 90000, "domainReserveCents": 9000, "setup": 2, "cpus": 12, "setupReserveCents": 1600},
                         "the measured operating point changes its two controls and leaves a cap a person set")
        self.assertEqual({k: again["spend"][k] for k in ("chargedCents", "reportedCents", "capCents", "openPhases")},
                         {"chargedCents": 9408 + 10550, "reportedCents": 9408 + 10550, "capCents": 90000, "openPhases": 1})
        self.assertEqual(again["usage"]["phases"]["ended"]["turns"], 3)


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
        shutil.copy(MADE / "landed-brief_queue.py", ROOT / "llm-dlc/tools/brief_queue.py")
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


brief_queue.step, brief_queue.commit, brief_queue.take_inbox = step, commit, lambda root: []
brief_queue.AS_COMMAND = True  # this file is the command, as brief_queue.py is in a real checkout
sys.exit(brief_queue.main(sys.argv[1:]))
"""


@cost("tool")
class ANextThatLandsTheQueuesOwnCode(unittest.TestCase):
    """`next` runs the code it loaded, and one of its steps lands a run that may have changed that code. On 2026-12-03
    the `next` that landed in-the-loop-run-lessons-fast-follow at 17:03Z did not settle the fifteen entries that run's
    rule had just made settleable; the next `next` did, at 20:11Z. Here a checkout holds a copy of the queue's code
    with that rule taken out, the stand-in landing brings the code as it is, and one queued entry's review is landed
    and reported: only the landed code settles it."""

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.made = self.tmp / "checkout", self.tmp / "made"
        self.made.mkdir()
        for folder, pattern in (("llm-dlc/tools", "*.py"), ("llm-dlc/tools", "queue.schema.json"), ("llm-dlc/tools/sync_commands", "*.py"),
                                ("jobs", "*.py"), ("verification", "layout.py"), ("verification", "capture.py")):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
            for path in (TOOLS.parents[1] / folder).glob(pattern):
                if not path.name.startswith("test_"):
                    shutil.copy(path, self.root / folder / path.name)
        own = self.root / "llm-dlc/tools/brief_queue.py"
        shutil.copy(own, self.made / "landed-brief_queue.py")
        rule = "def settle_reported(root: Path) -> list[dict]:\n"
        text = own.read_text()
        self.assertEqual(text.count(rule), 1)
        own.write_text(text.replace(rule, rule + "    return []  # a line of before the rule: nothing is settled as reported\n")
                       + '\nSTANDIN_CODE = "the code before the landing"\n')
        (self.root / "llm-dlc/tools/next_standin.py").write_text(NEXT_STANDIN)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n__pycache__/\n")
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        self.entry = an_entry(self.root)
        (self.root / self.entry["project"] / "review.json").write_text(json.dumps(a_review()))
        self.env = {**{k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "ITL_QUEUE_NEXT_CARRY")},
                    "JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull, "HOME": str(self.tmp / "home"),
                    "BRIEF_QUEUE_INBOX": str(self.tmp / "inbox"), "XDG_STATE_HOME": str(self.tmp / "state"),
                    "STANDIN_MADE": str(self.made), "PYTHONDONTWRITEBYTECODE": "1"}
        self.jj("git", "init", "--colocate", str(self.root), cwd=self.tmp)
        self.jj("commit", "-m", "The made-up checkout: the queue's code of before the rule, and a landed, reported review")
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        (self.root / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [
            {"name": "ended", "state": "domain", "source": "a.md", "done": ["setup-start", "setup-land", "notes", "domain-start"], "runs": {}},
            self.entry]}))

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
    def test_the_steps_after_the_landing_are_the_landed_codes_and_it_settles_at_once(self):
        out = self.next("--finished")
        took = self.steps()
        self.assertEqual([(t["step"], t["code"]) for t in took],
                         [("ended: domain-land", "the code before the landing"), ("ended: checkpoint", "the code the run landed"),
                          ("ended: cleanup", "the code the run landed")], "and nothing is started for the entry whose review is landed")
        self.assertEqual(len({t["pid"] for t in took}), 1, "the same process, become the landed code")
        self.assertEqual(([r["name"] for r in out["reconciled"]], out["done"], out["next"]),
                         ([self.entry["name"]], ["ended"], "the queue is empty: nothing to start"))
        self.assertEqual(out["steps"], ["ended: domain-land", "ended: checkpoint", "ended: cleanup"], "one report of the whole call")
        handed, = self.logged("handover")
        self.assertEqual((out["handover"]["times"], out["handover"]["to"], handed["after"]), (1, handed["code"]["to"], "ended: domain-land"))
        self.assertNotEqual(handed["code"]["from"], handed["code"]["to"])
        self.assertEqual([e["name"] for e in self.logged("reported")], [self.entry["name"]])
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
                         ["ended: domain-land", "ended: checkpoint", "ended: cleanup", f"{self.entry['name']}: generate-start"])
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

    def test_the_proof_workflows_dispatch_stops_at_a_landing_of_the_queues_code_and_the_landed_code_admits_the_rest(self):
        data = json.loads((self.root / brief_queue.QUEUE).read_text())
        data.update(assembly=proof_line.configured({}), entries=[{"name": "x", "state": "generate", "source": "x.md", "project": "verification/projects/p/q/1/pins",
                                                                   "done": ["generate-start"], "runs": {"generate": "x-generate"}}])
        (self.root / brief_queue.QUEUE).write_text(json.dumps(data))
        calls, commits = [], []

        def admit(root, data, api, budget, **given):
            calls.append({k: v for k, v in given.items() if v and k != "only"})   # `only`: the active family's scope (families.py)
            if len(calls) == 1:
                self.own.write_text("# the code the run landed\n")
                data["entries"][0]["done"].append("generate-land")
                return {"workflow": "Proof Workflow", "startedRuns": [], "steps": ["x generate-land"], "done": [], "blocked": {},
                        **({"codeLanded": True} if api.code_landed() else {})}
            return {"workflow": "Proof Workflow", "startedRuns": [{"run": "x-setup"}], "steps": ["x brief"], "done": [], "blocked": {"y": "no slot"}}

        for p in (mock.patch.object(proof_line, "admit", admit), mock.patch.object(proof_line, "HostBudget", lambda root: None),
                  mock.patch.object(brief_queue, "settle_reported", lambda root: []),
                  mock.patch.object(brief_queue, "commit", lambda root, paths, *a: commits.append(paths))):
            p.start()
            self.addCleanup(p.stop)
        with self.assertRaises(HandedOver):
            brief_queue.main(["next", "--finish", "x-generate", "a-generation"], root=self.root)
        self.assertEqual(calls, [{"acknowledge": ["x-generate", "a-generation"]}])
        (argv, carry), = self.execs
        self.assertEqual((argv[2:], json.loads(Path(carry).read_text())["report"]["steps"], self.ended()["done"]),
                         (["next"], ["x generate-land"], ["generate-start", "generate-land"]))
        with mock.patch.dict(os.environ, {brief_queue.HANDOVER_ENV: carry}):
            out = self.queue("next")
        self.assertEqual(calls[1], {}, "the landed code admits with nothing left to acknowledge")
        self.assertEqual((out["steps"], out["startedRuns"], out["blocked"], out["handover"]["times"]),
                         (["x generate-land", "x brief"], [{"run": "x-setup"}], {"y": "no slot"}, 1))
        self.assertIn([brief_queue.LOG], commits, "the handover is a line of the log, and the log is committed")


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
        (briefs / "prs.md").write_text("- https://github.com/made/up/pull/1\n- https://github.com/made/up/pull/2\n")
        (briefs / "campaign-brief.md").write_text("# A campaign\n\nProve the lists of 2026-11-30, such as https://github.com/made/up/pull/7 in the first.\n")
        (briefs / "named-brief.md").write_text("---\nqueue.prompt: aspirational\n---\n# Product work that names its texts\n")
        (briefs / "said-brief.md").write_text("# Product work, said to prove pull requests\n")
        added = {}
        for name, more in (("product-brief.md", ()), ("prs.md", ()), ("campaign-brief.md", ()), ("named-brief.md", ()), ("said-brief.md", ("kind=pull-requests",))):
            code, out, err = self.run_queue("add", briefs / name, *more)
            self.assertEqual(code, 0, err)
            added[name] = json.loads(out)["texts"]
        self.assertEqual(added, {"product-brief.md": {"kind": "product", "prompt": "aspirational-product"},
                                 "prs.md": {"kind": "pull-requests", "prompt": "aspirational"},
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
        self.assertEqual(self.run_queue("set", "named", "proofMode=two-pr-fork", "first=Start {brief}.")[0], 0)
        self.assertIn("Delegate the full registered proof backlog", guidance("named", "domain"))
        self.assertIn("I trust you to carry this brief through in your own session.", guidance("product", "domain"))
        self.assertEqual([guidance("named", phase) for phase in ("setup", "generate")], ["", ""])
        # An entry from before kinds were recorded keeps the texts it had, and one that names a template keeps that.
        self.assertEqual((self.entry().get("settings", {}).get("prompt"), "kind" in self.entry(), brief_queue.effective(data, self.entry())["prompt"]),
                         (None, False, "aspirational"))
        self.assertEqual(brief_queue.effective(data, {"settings": {"prompt": "scaffold-first"}, "kind": "product"})["prompt"], "scaffold-first")
        self.assertEqual(brief_queue.effective(data, {"settings": {}, "generatedBy": "prs"})["prompt"], "project")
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
        self.queue("next")
        self.assertEqual(len(self.steps), 3, "while held, `next` starts nothing")

        self.assertTrue(self.queue("resume")["resumed"])
        self.assertFalse(self.queue("resume")["resumed"])
        self.assertEqual(self.queue("next")["started"], "waiting")
        self.assertEqual(self.steps[-1], "waiting: setup-start")
        actions = [json.loads(l)["action"] for l in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines() if json.loads(l)["action"] != "transition"]
        self.assertEqual([a for a in actions if a in ("hold", "held", "resume")], ["hold", "held", "held", "resume"])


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


# One made-up pull request at one pair of revisions, as the original question and as a named reassessment of it.
PR = "https://github.com/Example/Library/pull/17"
PARENT, FIX, ELSEWHERE = "1" * 40, "2" * 40, "3" * 40
SECOND = "second-look"


def a_pair(assessment=None, **over) -> dict:
    """A comparison.json: the question an entry asks."""
    return {"schema": "project-pr-comparison/v1", "url": project_pr.canonical(PR), "kind": "landed", "title": "A made-up change",
            "before": PARENT, "after": FIX, **({"assessment": assessment} if assessment else {}), **over}


def a_review(assessment=None, state="reported", **over) -> dict:
    """A review.json: the question a published review answers, and how far it is."""
    return {"schema": "project-pr-review/v1", "state": state, "url": project_pr.canonical(PR),
            "revisions": {"parent": PARENT, "fix": FIX}, "assessment": assessment, **over}


def an_entry(root: Path, assessment=None, position=1, **more) -> dict:
    """A queued Proof Workflow entry as `prove` leaves one, with its comparison written under ROOT."""
    pair = a_pair(assessment)
    folder, name = project_pr.folder(pair), project_pr.run_name(pair)
    (root / folder).mkdir(parents=True, exist_ok=True)
    seed = folder / f"{name}-urls.md"
    (root / seed).write_text(f"# Proof Workflow\n\n{pair['url']}\n")
    (root / folder / "comparison.json").write_text(json.dumps({**pair, "entry": name, "submittedAt": f"2026-12-01T00:00:0{position}+00:00"}))
    return {"name": name, "source": str(root / seed), "copy": str(seed), "settings": {"generate": "made-up-model"}, "state": "queued",
            "done": [], "runs": {}, "added": f"2026-12-01T00:00:0{position}Z", "kind": "pull-requests",
            "brief": f"llm-dlc/loops/{name}-brief.md", "project": str(folder), "projectFiles": [str(folder / "comparison.json"), str(seed)],
            "submission": {"batch": "b" * 64, "position": position, "queue": "a made-up queue"}, **more}


class AReportedReview(unittest.TestCase):
    """The rule a queued entry is settled by: the review is reported, and it is the review of the very same question."""

    def test_the_reported_review_of_the_same_pull_request_revisions_and_assessment_settles_an_entry(self):
        same, why = brief_queue.reported_for(a_pair(), a_review())
        self.assertEqual((same, why), ({"url": "https://github.com/example/library/pull/17", "parent": PARENT, "landed": FIX,
                                        "assessment": None}, ""))
        self.assertTrue(brief_queue.reported_for(a_pair(url=PR), a_review(url=PR + "/"))[0], "the pull request, however its URL is written")
        self.assertEqual(brief_queue.reported_for(a_pair(SECOND), a_review(SECOND))[0]["assessment"], SECOND)
        keyless = a_review()
        del keyless["assessment"]
        self.assertTrue(brief_queue.reported_for(a_pair(), keyless)[0], "the original has no key: absent and null are the same")
        # A review that is not reported yet settles nothing, whatever it is a review of, and neither does none.
        for state in ("waiting for jobs", "awaiting verification job", "awaiting setup", "blocked", "queued", None):
            same, why = brief_queue.reported_for(a_pair(), a_review(state=state))
            self.assertIsNone(same, state)
            self.assertIn(f"in state {state or 'unknown'}", why)
        self.assertEqual(brief_queue.reported_for(a_pair(), None), (None, "no review on the landed line"))
        self.assertIsNone(brief_queue.reported_for(None, a_review())[0], "a review with no comparison beside it on the line")
        self.assertIsNone(brief_queue.reported_for({"url": PR, "blocker": "no revisions"}, a_review())[0], "an unresolved comparison")
        same, why = brief_queue.reported_for(a_pair(), a_review(url="https://github.com/example/library/pull/18"))
        self.assertEqual((same, "another pull request" in why), (None, True))
        self.assertIn("may still hold open proof obligations", brief_queue.REPORTED_NOTE)

    def test_a_review_at_another_parent_does_not_settle_the_entry(self):
        same, why = brief_queue.reported_for(a_pair(), a_review(revisions={"parent": ELSEWHERE, "fix": FIX}))
        self.assertIsNone(same)
        self.assertIn("for another parent SHA: it does not settle this entry", why)
        self.assertIsNone(brief_queue.reported_for(a_pair(), a_review(revisions={"fix": FIX}))[0], "nor one that names no parent")

    def test_a_review_at_another_landed_commit_does_not_settle_the_entry(self):
        same, why = brief_queue.reported_for(a_pair(), a_review(revisions={"parent": PARENT, "fix": ELSEWHERE}))
        self.assertIsNone(same)
        self.assertIn("for another landed SHA: it does not settle this entry", why)
        self.assertIsNone(brief_queue.reported_for(a_pair(), a_review(revisions=None))[0], "nor one that names no revisions")

    def test_a_review_of_another_assessment_does_not_settle_the_entry_and_the_original_is_none_of_the_named_ones(self):
        for asked, given in ((None, SECOND), (SECOND, None), (SECOND, "third-look")):
            same, why = brief_queue.reported_for(a_pair(asked), a_review(given))
            self.assertIsNone(same, (asked, given))
            self.assertIn("for another assessment key: it does not settle this entry", why)
        self.assertIsNone(brief_queue.reported_for(a_pair(), a_review(assessment=0))[0], "0 is neither a key nor the absence of one")


class Line:
    """A landed line made up in memory: the files it holds, as data (brief_queue.Landed's stand-in)."""

    def __init__(self, held: dict, commit: str | None = "c" * 40):
        self.held, self.commit, self.why = held, commit, None if commit else "made up: no landed line"

    def files(self, paths):
        return {p for p in paths if p in self.held}

    def json(self, path):
        return self.held.get(path)


class Reconciling(unittest.TestCase):
    """The rule applied to a queue: a made-up landed line, and `next`'s starts recorded instead of made."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        self.original, self.named = an_entry(self.root), an_entry(self.root, SECOND, 2)
        self.line = Line({f"{e['project']}/comparison.json": a_pair(a) for e, a in ((self.original, None), (self.named, SECOND))})
        self.write({"defaults": {}, "lastSession": "a-product-session", "lastSessions": {"codex": "a-product-session"},
                    "entries": [self.original, self.named]})
        self.steps = []

        def step(root, data, entry, s, name, finished):
            self.steps.append(f"{entry['name']}: {name}")
            entry["state"] = name.split("-")[0]
            entry["runs"][name.split("-")[0]] = f"{entry['name']}-{entry['state']}"
            return {"started": f"{entry['name']}-{entry['state']}"}

        for p in (mock.patch.object(brief_queue, "step", step), mock.patch.object(brief_queue, "take_inbox", lambda root: []),
                  mock.patch.object(brief_queue, "commit", lambda *a: None), mock.patch.object(brief_queue, "Landed", lambda root: self.line),
                  mock.patch.object(brief_queue, "watcher_root", lambda root: root)):
            self.enterContext(p)

    def write(self, data):
        (self.root / brief_queue.QUEUE).write_text(json.dumps(data))

    def data(self):
        return json.loads((self.root / brief_queue.QUEUE).read_text())

    def logged(self):
        return [json.loads(line) for line in brief_queue.queue_state.journal_lines(self.root)]

    def queue(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(brief_queue.main(list(args), root=self.root), 0)
        return json.loads(out.getvalue()) if out.getvalue().lstrip().startswith("{") else out.getvalue()

    def land(self, entry, review):
        self.line.held[f"{entry['project']}/review.json"] = review

    def test_a_landed_reported_entry_is_settled_once_keeps_all_it_had_and_reads_as_no_attempt(self):
        self.land(self.original, a_review())
        out = self.queue("next")
        settled, other = self.data()["entries"]
        where = {"review": f"{self.original['project']}/review.json", "commit": "c" * 40, "url": "https://github.com/example/library/pull/17",
                 "parent": PARENT, "landed": FIX, "assessment": None, "note": brief_queue.REPORTED_NOTE}
        self.assertEqual((settled["state"], settled["disposition"], settled["reported"]), ("done", "reported", where))
        self.assertEqual({k: v for k, v in settled.items() if k not in ("state", "disposition", "reported", "ended")},
                         {k: v for k, v in self.original.items() if k != "state"}, "its batch, its position, its files and the rest are as they were")
        self.assertEqual((settled["runs"], settled["done"]), ({}, []), "nothing that reads as a first attempt")
        self.assertEqual(self.steps, [f"{self.named['name']}: generate-start"], "no session for the settled one, and the other is what runs")
        self.assertEqual((other["state"], other["submission"]), ("generate", self.named["submission"]))
        self.assertEqual([r["name"] for r in out["reconciled"]], [self.original["name"]])
        self.assertIn("may still hold open proof obligations", out["forTheUser"][0])
        self.assertEqual([(e["action"], e.get("name")) for e in self.logged() if e["action"] != "transition"], [("reported", settled["name"]), ("start", other["name"])])
        self.assertEqual({k: v for k, v in next(row for row in self.logged() if row["action"] == "reported").items() if k not in ("time", "action", "name", "by")}, where)
        data = self.data()
        self.assertEqual((brief_queue.queue_state.legacy_sessions(data)["lastSession"], brief_queue.queue_state.legacy_sessions(data)["lastSessions"], "assemblyLedger" in data),
                         ("a-product-session", {"codex": "a-product-session"}, False), "no session and no budget is touched")
        # A second look, by `next` and by `reconcile`, changes nothing and logs nothing.
        before, lines = self.data(), len(self.logged())
        self.steps.clear()
        with mock.patch.object(brief_queue, "step", lambda *a: {"underWay": "made up"}):
            self.assertNotIn("reconciled", self.queue("next"))
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [])
        self.assertEqual((self.data(), len(self.logged())), (before, lines))

    def test_a_held_queue_settles_what_is_landed_starts_nothing_and_keeps_its_hold(self):
        hold = {"since": "2026-12-03T00:00:00Z", "by": "a person, at their terminal", "reason": "work by hand", "source": "person"}
        self.write({**self.data(), "hold": hold})
        self.land(self.named, a_review(SECOND))
        out = self.queue("next")
        original, named = self.data()["entries"]
        self.assertEqual((named["state"], named["disposition"], named["reported"]["assessment"]), ("done", "reported", SECOND))
        self.assertEqual((original["state"], original["done"], original["runs"]), ("queued", [], {}), "the original is not the named one's")
        self.assertEqual((self.steps, self.data()["hold"], out["heldAt"]), ([], hold, "generate-start"))
        self.assertEqual(self.queue("reconcile", "--json")["hold"], hold)
        self.assertEqual((self.data()["hold"], self.steps), (hold, []))

    def test_an_entry_that_has_started_or_whose_review_is_another_questions_is_left_to_its_run(self):
        self.land(self.original, a_review(revisions={"parent": PARENT, "fix": ELSEWHERE}))  # reported, at another landed commit
        self.land(self.named, a_review(SECOND))
        data = self.data()
        data["entries"][1].update(state="generate", done=["generate-start"], runs={"generate": "made-up-generate"})
        self.write(data)
        rows = {r["name"]: r for r in self.queue("reconcile", "--dry-run", "--json")["entries"]}
        self.assertIn("for another landed SHA: it does not settle this entry: next is generation", rows[self.original["name"]]["next"])
        self.assertIn("started: generate run made-up-generate", rows[self.named["name"]]["next"])
        self.assertEqual(rows[self.named["name"]]["report"]["commit"], "c" * 40, "its landed report is named all the same")
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [])
        self.assertEqual([e["state"] for e in self.data()["entries"]], ["queued", "generate"])

    def test_reconcile_lists_every_entry_by_name_pull_request_and_assessment_and_a_dry_run_writes_nothing(self):
        self.land(self.original, a_review())
        self.land(self.named, a_review(SECOND, state="waiting for jobs"))
        data = self.data()
        data["entries"].append({**an_entry(self.root, "third-look", 3), "state": "removed", "disposition": "withdrawn"})
        self.write(data)
        before = (self.root / brief_queue.QUEUE).read_bytes()
        out = self.queue("reconcile", "--dry-run", "--json")
        self.assertEqual([(r["name"], r["url"], r["assessment"], r["state"]) for r in out["entries"]],
                         [(self.original["name"], "https://github.com/example/library/pull/17", "original", "queued"),
                          (self.named["name"], "https://github.com/example/library/pull/17", SECOND, "queued"),
                          (data["entries"][2]["name"], "https://github.com/example/library/pull/17", "third-look", "removed")])
        first, second, third = out["entries"]
        self.assertEqual((first["settles"], first["report"]["review"], first["report"]["commit"]),
                         (True, f"{self.original['project']}/review.json", "c" * 40))
        self.assertIn("review on the landed line in state waiting for jobs: next is generation", second["next"])
        self.assertEqual((third["next"], "report" in second), ("removed: withdrawn", False))
        self.assertEqual([r["name"] for r in out["wouldReconcile"]], [self.original["name"]])
        self.assertEqual(((self.root / brief_queue.QUEUE).read_bytes(), bool(brief_queue.queue_state.journal_bytes(self.root)),
                          (self.root / brief_queue.QUEUE).with_suffix(".lock").exists()), (before, False, False),
                         "a dry run takes no lock and writes neither the queue nor its log")
        text = self.queue("reconcile", "--dry-run")
        self.assertIn(f"- {self.original['name']} [queued] https://github.com/example/library/pull/17 · original: its review is landed and reported", text)
        self.assertIn(f"would settle as reported: {self.original['name']}; the landed line is cccccccccccc", text)
        # Applied, the same list says what was done, and where the report is.
        done = self.queue("reconcile", "--json")
        self.assertEqual([r["name"] for r in done["reconciled"]], [self.original["name"]])
        self.assertEqual(done["entries"][0]["next"], "done: reported, settled without a run by the review landed at cccccccccccc")

    def test_with_no_landed_line_nothing_is_settled(self):
        self.land(self.original, a_review())
        self.line.commit = None
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [])
        self.assertEqual(self.data()["entries"][0]["state"], "queued")


class TheGeneratorRun(unittest.TestCase):
    """A `prove` from inside a run names the run on the entry, and the queue starts nothing for it while that run
    has not landed. The runs are made-up records: one whose loop is this process, one that has ended."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.workspace = self.home / "a-run-workspace"
        self.workspace.mkdir()
        self.enterContext(mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *args: None))
        self.enterContext(mock.patch.dict(os.environ, {"BRIEF_QUEUE_INBOX": str(self.home / "no-inbox")}))

    def record(self, name="author", **fields):
        folder = self.home / "llm-dlc/loop-summaries" / f"single-{name}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "watch.json").write_text(json.dumps({"name": name, "session": "a-made-up-session", "workspace": "ws",
                                                       "folder": str(self.workspace), "loop": {"pid": os.getpid()}, **fields}))

    def test_the_run_a_prove_is_called_from_is_the_one_whose_loop_it_is_in_or_the_one_at_work_in_its_workspace(self):
        self.assertIsNone(brief_queue.enclosing_run(self.workspace, self.home), "no run is at work there: a person's session")
        self.record()
        self.assertEqual(brief_queue.enclosing_run(self.workspace, self.home), {"run": "author", "workspace": "ws"})
        self.assertIsNone(brief_queue.enclosing_run(self.home, self.home), "the watcher's own checkout, outside any loop")
        self.record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"})
        self.assertIsNone(brief_queue.enclosing_run(self.workspace, self.home), "a run that has ended there is not the caller")
        with mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *args: "feature-loop-single-author"):
            self.assertEqual(brief_queue.enclosing_run(self.home, self.home), {"run": "author", "workspace": "ws"}, "the loop it runs in")
        with mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *args: "feature-loop-single-unknown-here"):
            self.assertIsNone(brief_queue.enclosing_run(self.home, self.home), "a loop this checkout has no run of (a test's own)")

    def test_an_entry_waits_while_the_run_that_submitted_it_is_under_way_or_not_landed_and_no_longer(self):
        entry = {"name": "pr-made-up", "project": "verification/projects/p/q/1/pins", "state": "queued", "runs": {}, "done": [],
                 "generatorRun": {"run": "author", "workspace": "ws"}}
        self.assertIsNone(brief_queue.generator_wait(self.home, entry), "a run this checkout does not know is nothing to wait for")
        self.record()
        self.assertIn("awaiting the landing of run author, which submitted it: the run is under way", brief_queue.generator_wait(self.home, entry))
        self.assertIsNone(brief_queue.generator_released(self.home, entry))
        self.record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"})
        with mock.patch.object(brief_queue.landing, "merged_in", lambda root, workspace: False):
            waits = brief_queue.generator_wait(self.home, entry)
            self.assertIn("the run has stopped, and its commits are not landed", waits)
            self.assertIn("brief_queue.py set pr-made-up generatorRun=none", waits)
        with mock.patch.object(brief_queue.landing, "merged_in", lambda root, workspace: True):
            self.assertIsNone(brief_queue.generator_wait(self.home, entry), "its commits are on the line: nothing more can land")
        self.record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"}, landed="made-up")
        self.assertIsNone(brief_queue.generator_wait(self.home, entry))
        self.assertIn("the run author, which submitted it, has landed no reported review for it", brief_queue.generator_released(self.home, entry))
        self.record()
        self.assertIsNone(brief_queue.generator_wait(self.home, {**entry, "runs": {"generate": "x"}, "state": "generate"}),
                          "an entry the queue has started is its own run's")
        self.assertIsNone(brief_queue.generator_wait(self.home, {k: v for k, v in entry.items() if k != "generatorRun"}))

    def test_one_after_the_other_the_queue_waits_at_such_an_entry_and_set_gives_it_back(self):
        (self.home / "llm-dlc/loop-summaries").mkdir(parents=True, exist_ok=True)
        self.record()
        entry = an_entry(self.home, generatorRun={"run": "author", "workspace": "ws"})
        (self.home / brief_queue.QUEUE).write_text(json.dumps({"defaults": {}, "entries": [entry, {
            "name": "behind", "state": "queued", "source": "b.md", "done": [], "runs": {}, "settings": {"setup": "none"}}]}))
        steps = []

        def step(root, data, e, s, name, finished):
            steps.append(f"{e['name']}: {name}")
            e["state"] = name.split("-")[0]
            e["runs"][name.split("-")[0]] = e["name"]
            return {"started": e["name"]}

        def queue(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(brief_queue.main(list(args), root=self.home), 0)
            return json.loads(out.getvalue())

        for p in (mock.patch.object(brief_queue, "step", step), mock.patch.object(brief_queue, "take_inbox", lambda root: []),
                  mock.patch.object(brief_queue, "commit", lambda *a: None), mock.patch.object(brief_queue, "Landed", lambda root: Line({}))):
            self.enterContext(p)
        out = queue("next")
        self.assertEqual((out["brief"], out["waitingAt"], out["waitingFor"], steps), (entry["name"], "generate-start", "author", []),
                         "nothing starts for it, and nothing behind it either")
        self.assertIn("awaiting the landing of run author", out["next"])
        self.assertFalse(bool(brief_queue.queue_state.journal_bytes(self.home)), "a wait changes nothing, so the log gets no line")
        self.assertIn("awaiting the landing of run author", queue("status", "--json")["queue"][0]["waitingFor"])
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(brief_queue.main(["set", entry["name"], "generatorRun=author-2"], root=self.home), 1, "only `prove` names one")
            self.assertEqual(brief_queue.main(["set", entry["name"], "generatorRun=none"], root=self.home), 0)
        self.assertNotIn("generatorRun", brief_queue.read(self.home)["entries"][0])
        self.assertEqual((queue("next")["started"], steps), (entry["name"], [f"{entry['name']}: generate-start"]))
        logged = [json.loads(line) for line in brief_queue.queue_state.journal_bytes(self.home).decode().splitlines()]
        self.assertEqual((logged[0]["action"], logged[0]["generatorRunRemoved"]["run"]), ("set", "author"))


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
        for setting in brief_queue.HANDOVER:  # what cannot be known is not acted on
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
                mock.patch.object(brief_queue, "take_inbox", lambda root: []), mock.patch.object(brief_queue, "commit", lambda *a: None), \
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
    """A made-up jj repository for the queue's line: the default workspace, where the watcher keeps the queue, and a
    run's workspace `author` beside it. The queue holds the original question of one pull request and a named
    reassessment of it at the same revisions, both queued, their comparisons committed on the line. The dispatcher is
    a stand-in: a run the queue would start is recorded, and nothing is started."""
    ASSEMBLY = False  # the queue's mode: one after the other, or the Proof Workflow's bounded dispatch

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.ws = self.tmp / "checkout", self.tmp / "checkout-author"
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull, "HOME": str(self.tmp / "home"),
               "BRIEF_QUEUE_INBOX": str(self.tmp / "inbox"), "XDG_STATE_HOME": str(self.tmp / "state")}
        self.enterContext(mock.patch.dict(os.environ, env))
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        (self.root / ".gitignore").write_text("llm-dlc/loop-summaries/\n")
        self.original, self.named = an_entry(self.root), an_entry(self.root, SECOND, 2)
        self.jj("git", "init", "--colocate", str(self.root), cwd=self.tmp)
        self.jj("commit", "-m", "The made-up checkout, with two comparisons")
        self.jj("workspace", "add", "--name", "author", "-r", "@-", str(self.ws))
        (self.root / "llm-dlc/loop-summaries").mkdir(parents=True)
        self.write({"defaults": {}, "lastSession": "a-product-session", "lastSessions": {"codex": "a-product-session"},
                    **({"assembly": proof_line.configured({})} if self.ASSEMBLY else {}), "entries": [self.original, self.named]})
        self.starts, self.commits = [], []

        def run_tool(root, command, run, *args):
            self.starts.append((command, run))
            return {"session": f"a-made-up-session-{len(self.starts)}", "model": "made-up"}

        budget = SimpleNamespace(reserve=lambda *a: None, release=lambda *a: None, worker=lambda scope: contextlib.nullcontext())
        for p in (mock.patch.object(brief_queue, "run_tool", run_tool), mock.patch.object(brief_queue, "onto_line", lambda root, w: "a stand-in"),
                  mock.patch.object(brief_queue, "commit", self.commit), mock.patch.object(proof_line, "HostBudget", lambda root: budget),
                  mock.patch.object(brief_queue.run_common, "enclosing_loop", lambda *args: None)):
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

    def data(self):
        return json.loads((self.root / brief_queue.QUEUE).read_text())

    def entry(self, entry):
        return next(e for e in self.data()["entries"] if e["name"] == entry["name"])

    def logged(self):
        return [json.loads(line) for line in brief_queue.queue_state.journal_lines(self.root)]

    def queue(self, *args, root=None, status=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(brief_queue.main(list(args), root=root or self.root), status, err.getvalue() + out.getvalue())
        return json.loads(out.getvalue())

    def head(self, rev="@-"):
        return self.jj("log", "--no-graph", "-r", rev, "-T", "commit_id")

    def publish(self, entry, review, folder=None):
        """The run publishes a review in its own workspace, and commits it there: not landed."""
        path = (folder or self.ws) / entry["project"] / "review.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(review))
        self.jj("commit", "-m", "Publish a review", cwd=folder or self.ws)

    def land(self):
        """The run's commits come to the watcher's line: forward when the line has not moved, else by a merge."""
        ours, theirs = self.head(), self.head("author@-")
        if self.jj("log", "--no-graph", "-r", f"{ours} & ::{theirs}", "-T", "commit_id"):
            self.jj("rebase", "-s", "@", "-d", theirs)
        else:
            self.jj("new", ours, theirs)
            self.jj("commit", "-m", "Merge the run author into the line")
        self.assertEqual(self.jj("log", "--no-graph", "-r", "(@ | @-) & conflicts()", "-T", "commit_id"), "")
        return self.head()

    def run_record(self, name="author", **fields):
        """A run of the watcher's, made up: at work in the workspace (its loop is this process) unless FIELDS say it ended."""
        folder = self.root / "llm-dlc/loop-summaries" / f"single-{name}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "watch.json").write_text(json.dumps({"name": name, "session": "a-made-up-session", "workspace": "author",
                                                       "folder": str(self.ws), "loop": {"pid": os.getpid()}, **fields}))

    def generate(self, entry):
        return ("generate", f"{entry['name']}-generate")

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
class TheReplayOneAfterTheOther(Checkout):
    """The queue reconciliation replay (the run-lessons brief's acceptance), with the queue one after the other."""

    def settled(self, entry, landed, assessment=None):
        """ENTRY is settled as reported at the commit LANDED, kept all it had, and nothing was attempted for it."""
        now = self.entry(entry)
        self.assertEqual((now["state"], now["disposition"]), ("done", "reported"))
        self.assertEqual(now["reported"], {"review": f"{entry['project']}/review.json", "commit": landed,
                                           "url": "https://github.com/example/library/pull/17", "parent": PARENT, "landed": FIX,
                                           "assessment": assessment, "note": brief_queue.REPORTED_NOTE})
        for key in ("submission", "added", "projectFiles", "source", "copy", "settings", "brief", "kind", "project"):
            self.assertEqual(now[key], entry[key], key)
        self.assertEqual((now["runs"], now["done"]), ({}, []), "no run and no step: nothing that reads as a first attempt")
        self.assertFalse((self.root / entry["project"] / "assembly").exists(), "no event of a run, no receipt")
        self.assertNotIn(self.generate(entry), self.starts)
        ledger = self.data().get("assemblyLedger", {})
        self.assertFalse([run for run in ledger.get("charges", {}) if run.startswith(entry["name"])], "nothing is charged for it")

    def unchanged_by_a_second_look(self):
        before, lines = self.data(), len(self.logged())
        again = self.queue("next")
        self.assertNotIn("reconciled", again)
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [])
        self.assertEqual((self.data(), len(self.logged())), (before, lines), "a second check changes nothing and logs nothing")

    @cost("tool")
    def test_a_review_published_in_a_run_workspace_alone_is_not_landed_and_its_entry_is_dispatched(self):
        self.publish(self.original, a_review())
        line = self.head()
        (self.root / "not-snapshotted.txt").write_text("the watcher's own uncommitted file\n")
        before = (self.root / brief_queue.QUEUE).read_bytes()
        # Asked from the run's workspace, about the watcher's queue: a dry run reads, and writes nothing anywhere.
        out = self.queue("reconcile", "--dry-run", "--json", root=self.ws)
        self.assertEqual((out["queueFile"], out["landedCommit"], out["wouldReconcile"]), (str(self.root / brief_queue.QUEUE), line, []))
        self.assertEqual([(r["name"], r["assessment"], r["next"]) for r in out["entries"]],
                         [(self.original["name"], "original", "no review on the landed line: next is generation"),
                          (self.named["name"], SECOND, "no review on the landed line: next is generation")])
        self.assertEqual(((self.root / brief_queue.QUEUE).read_bytes(), bool(brief_queue.queue_state.journal_bytes(self.root)),
                          (self.root / brief_queue.QUEUE).with_suffix(".lock").exists()), (before, False, False))
        self.assertEqual(subprocess.run(["jj", "--ignore-working-copy", "diff", "-r", "@", "--name-only"], cwd=self.root, capture_output=True,
                                        text=True).stdout, "", "no working copy was snapshotted")
        (self.root / "not-snapshotted.txt").unlink()
        # A review in the watcher's own working copy that nobody committed is not landed either.
        (self.root / self.named["project"] / "review.json").write_text(json.dumps(a_review(SECOND)))
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [])
        self.assertEqual([e["state"] for e in self.data()["entries"]], ["queued", "queued"])
        (self.root / self.named["project"] / "review.json").unlink()
        # With the queue free, the original is dispatched as any entry is: nothing of it is landed.
        self.queue("next")
        self.assertEqual(self.starts, [self.generate(self.original)])
        self.assertNotIn("reported", self.entry(self.original))

    @cost("tool")
    def test_once_the_original_is_landed_no_session_starts_for_it_and_the_reassessment_is_what_runs(self):
        self.publish(self.original, a_review())
        self.assertEqual(self.queue("reconcile", "--json")["reconciled"], [], "in the run's workspace only: still awaiting its landing")
        landed = self.land()
        would = self.queue("reconcile", "--dry-run", "--json", root=self.ws)
        self.assertEqual(([r["name"] for r in would["wouldReconcile"]], would["entries"][0]["report"]["commit"], self.entry(self.original)["state"]),
                         ([self.original["name"]], landed, "queued"))
        out = self.queue("next")
        self.assertEqual([r["name"] for r in out["reconciled"]], [self.original["name"]])
        self.settled(self.original, landed)
        self.assertEqual(self.starts, [self.generate(self.named)], "zero sessions for the original; the unfinished reassessment runs")
        named = self.entry(self.named)
        self.assertEqual((named["state"], named["submission"], named["added"]), ("generate", self.named["submission"], self.named["added"]))
        reported, = [e for e in self.logged() if e["action"] == "reported"]
        self.assertEqual((reported["name"], reported["commit"], reported["assessment"], reported["note"]),
                         (self.original["name"], landed, None, brief_queue.REPORTED_NOTE))
        self.assertEqual(brief_queue.changed(self.root, [brief_queue.LOG]), [], "the log is committed with the handover")
        self.unchanged_by_a_second_look()
        self.assertEqual(self.starts, [self.generate(self.named)])

    @cost("tool")
    def test_entries_a_run_submitted_wait_for_its_landing_and_only_the_one_it_reported_is_settled(self):
        for entry in (self.original, self.named):
            entry["generatorRun"] = {"run": "author", "workspace": "author", "by": "a made-up session", "at": "2026-12-01T00:00:00Z"}
        self.write({**self.data(), "entries": [self.original, self.named]})
        self.run_record()
        self.publish(self.original, a_review())
        out = self.queue("next")  # the queue is free, and the run that submitted both is at work: nothing starts
        self.assertEqual(self.starts, [])
        waits = out["next"] if not self.ASSEMBLY else out["blocked"][self.original["name"]]
        self.assertIn("awaiting the landing of run author, which submitted it", waits)
        self.assertEqual([e["state"] for e in self.data()["entries"]], ["queued", "queued"])
        landed = self.land()
        self.run_record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"}, landed=landed)
        out = self.queue("next")
        self.settled(self.original, landed)
        self.assertEqual(self.starts, [self.generate(self.named)], "the run landed no review for the reassessment: the queue generates it")
        released = self.entry(self.named)["generatorRun"]["released"]["why"]
        self.assertIn("the run author, which submitted it, has landed no reported review for it", released)
        self.assertEqual([e.get("generatorRun") for e in self.logged() if e["action"] == "start"] if not self.ASSEMBLY else [released], [released])
        self.unchanged_by_a_second_look()

    @cost("tool")
    def test_when_only_the_named_assessment_is_reported_the_original_stays_eligible(self):
        self.publish(self.named, a_review(SECOND))
        landed = self.land()
        out = self.queue("next")
        self.assertEqual([r["name"] for r in out["reconciled"]], [self.named["name"]])
        self.settled(self.named, landed, SECOND)
        self.assertEqual(self.starts, [self.generate(self.original)], "the original is no one's but its own report's")
        original = self.entry(self.original)
        self.assertEqual((original["state"], original["submission"], "reported" in original), ("generate", self.original["submission"], False))
        self.unchanged_by_a_second_look()

    @cost("tool")
    def test_a_held_queue_settles_what_is_landed_starts_nothing_and_keeps_its_hold(self):
        hold = self.queue("hold", "--reason", "work by hand on the code")["hold"]
        self.publish(self.original, a_review())
        landed = self.land()
        out = self.queue("next")
        self.assertEqual([r["name"] for r in out["reconciled"]], [self.original["name"]])
        self.settled(self.original, landed)
        named = self.entry(self.named)
        self.assertEqual((self.starts, self.data()["hold"], named["state"], named["runs"], named["done"]), ([], hold, "queued", {}, []))
        data = self.data()
        self.assertEqual((brief_queue.queue_state.legacy_sessions(data)["lastSession"], brief_queue.queue_state.legacy_sessions(data)["lastSessions"], data.get("assemblyLedger", {}).get("starts", 0)),
                         ("a-product-session", {"codex": "a-product-session"}, 0))
        before, reported = self.data(), [e for e in self.logged() if e["action"] == "reported"]
        self.queue("next")
        self.assertEqual(self.queue("reconcile", "--json")["hold"], hold)
        self.assertEqual((self.data(), [e for e in self.logged() if e["action"] == "reported"], self.starts), (before, reported, []))


@cost("tool")
class TheReplayOnTheAssemblyLine(TheReplayOneAfterTheOther):
    """The same replay with the Proof Workflow's bounded dispatch (proof_line.admit) as the queue's mode."""
    ASSEMBLY = True


@cost("tool")
class AProveFromInsideARun(Checkout):
    @cost("tool")
    def test_a_prove_from_a_runs_workspace_leaves_no_generation_for_the_review_the_run_lands(self):
        from test_project_pr import A, B, D, api, metadata
        self.write({"defaults": {}, "entries": []})
        self.run_record()  # the run `author` is at work in its workspace, and calls `prove` there
        get = api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}})
        row, = brief_queue.submit_project(self.ws, PR, get)
        entry, = self.data()["entries"]
        self.assertEqual((entry["generatorRun"]["run"], entry["generatorRun"]["workspace"], entry["state"]), ("author", "author", "queued"))
        self.assertEqual([e.get("generatorRun", {}).get("run") for e in self.logged() if e["action"] == "add"], ["author"])
        out = self.queue("next")
        self.assertEqual((self.starts, out["waitingFor"]), ([], "author"), "the run produces the review: the queue generates nothing")
        # The run does the work, publishes its reported review in its workspace, ends, and is landed.
        self.publish(entry, {"schema": "project-pr-review/v1", "state": "reported", "url": row["url"], "assessment": None,
                             "revisions": {"parent": row["before"], "fix": row["after"]}})
        self.assertEqual(self.queue("next")["waitingFor"], "author", "published in its workspace only: still its to land")
        landed = self.land()
        self.run_record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"}, landed=landed)
        out = self.queue("next")
        now = self.entry(entry)
        self.assertEqual((self.starts, now["state"], now["disposition"], now["reported"]["commit"]), ([], "done", "reported", landed))
        self.assertEqual((out["next"], [r["name"] for r in out["reconciled"]]), ("the queue is empty: nothing to start", [entry["name"]]))
        # Asked again by URL, nothing is queued for it: the report is landed.
        self.assertEqual(brief_queue.submit_project(self.root, PR, get)[0]["report"], row["report"])
        self.assertEqual([e["state"] for e in self.data()["entries"]], ["done"])

    @cost("tool")
    def test_a_submission_replayed_from_a_runs_workspace_and_its_publication_land_with_no_conflict(self):
        # Three of three campaign landings on 2026-12-03 were taken back: `prove` committed a five-line placeholder
        # review.md on the watcher's line, and the run published its review at the same path in its own workspace.
        # A submission's own record is now what no publication writes (the comparison, the routing, the list).
        from test_project_pr import A, B, D, api, metadata
        self.write({"defaults": {}, "entries": []})
        self.run_record()
        get = api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}})
        row, = brief_queue.submit_project(self.ws, PR, get)
        entry, = self.data()["entries"]
        folder = self.root / entry["project"]
        self.assertTrue((folder / "comparison.json").is_file(), "the submission's record is on the watcher's line")
        self.assertEqual(sorted(p.name for p in folder.glob("review.*")), [], "and it is no file a publication writes")
        self.assertNotIn(f"{entry['project']}/review.md", entry["projectFiles"])
        self.assertEqual(self.jj("diff", "-r", "@", "--name-only"), "", "all of it is committed")
        # The run takes the submission's record into its workspace as it is, and publishes its review beside it.
        there = self.ws / entry["project"]
        there.mkdir(parents=True)
        for name in ("comparison.json", "routing.json"):
            shutil.copy(folder / name, there / name)
        (there / "review.md").write_text("# Proof Workflow review\n\nThe run's own review, in full.\n")
        self.publish(entry, {"schema": "project-pr-review/v1", "state": "reported", "url": row["url"], "assessment": None,
                             "revisions": {"parent": row["before"], "fix": row["after"]}})
        landed = self.land()  # fails on a conflict
        self.assertEqual((folder / "review.md").read_text(), "# Proof Workflow review\n\nThe run's own review, in full.\n")
        self.run_record(loop={"pid": os.getpid(), "ended": "2026-12-03T00:00:00Z"}, landed=landed)
        self.assertEqual([r["name"] for r in self.queue("next")["reconciled"]], [entry["name"]])
        # Before there is a review, `report` says where it will be and how the entry stands, as it did.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            brief_queue.main(["report", PR, "--json"], root=self.root)
        self.assertEqual(json.loads(out.getvalue())["state"], "reported")

    @cost("tool")
    def test_prove_queues_nothing_only_for_a_review_that_is_landed_reported_and_of_the_same_question(self):
        from test_project_pr import A, B, C, D, api, metadata
        self.write({"defaults": {}, "entries": []})
        pair = {"url": project_pr.canonical(PR), "before": A, "after": B, "kind": "proposed"}
        review = self.root / project_pr.folder(pair) / "review.json"
        review.parent.mkdir(parents=True)
        get = api({"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}})

        def prove(fix, landed):
            """`prove` on an empty queue, with this reported review.json in the comparison's folder, landed or left
            in the working copy: the entries it leaves."""
            review.write_text(json.dumps({"state": "reported", "url": pair["url"], "revisions": {"parent": A, "fix": fix}, "assessment": None}))
            if landed:
                self.jj("commit", "-m", "Land a reported review")
            self.write({"defaults": {}, "entries": []})
            brief_queue.submit_project(self.root, PR, get)
            return [e["state"] for e in self.data()["entries"]]

        self.assertEqual(prove(B, landed=False), ["queued"], "reported in the working copy only: nothing of it is landed")
        self.assertEqual(prove(B, landed=True), [], "landed and reported, for this pull request at these revisions: nothing to queue")
        self.assertEqual(prove(C, landed=False), [], "what is landed counts, not what the working copy says since")
        self.assertEqual(prove(C, landed=True), ["queued"], "a landed report of another landed commit does not answer this question")


@cost("tool")
class AConflictedLine(Checkout):
    """`next` and `reconcile` record nothing on a line with an unresolved conflict (run 44's handover went into one)."""

    def commits_made(self):
        return len(self.jj("log", "--no-graph", "-r", "all()", "-T", 'change_id ++ "\n"').split())

    @cost("tool")
    def test_next_and_reconcile_record_nothing_on_a_line_with_an_unresolved_conflict_and_say_which_files(self):
        (self.tmp / "inbox").mkdir()
        (self.tmp / "inbox" / "waiting-brief.md").write_text("---\nqueue.setup: none\n---\n# A brief that waits in the inbox\n")
        self.publish(self.original, a_review())
        self.land()  # a review that `next` would settle, were the line whole
        ours = self.conflict()
        before, made = (self.root / brief_queue.QUEUE).read_bytes(), self.commits_made()
        for command in (["next"], ["next", "--finished"], ["reconcile", "--json"]):
            with mock.patch.object(proof_line, "admit", side_effect=AssertionError("dispatched on a conflicted line")):
                out = self.queue(*command, status=1)
            self.assertIn("the watcher's line has an unresolved conflict in shared.txt", out["refused"])
            self.assertIn("records nothing on it", out["refused"])
            self.assertEqual((out["conflicted"], list(out["conflictedCommits"].values())), (["shared.txt"], [["shared.txt"]]))
            self.assertIn("Resolve the conflict, or take the merge back", out["next"])
            self.assertIn(f"brief_queue.py {command[0]}` again", out["next"])
        self.assertEqual(((self.root / brief_queue.QUEUE).read_bytes(), bool(brief_queue.queue_state.journal_bytes(self.root)), self.starts, self.commits,
                          self.commits_made(), (self.root / "llm-dlc/loops/waiting-brief.md").exists()),
                         (before, False, [], [], made, False), "no queue change, no log line, no step, no commit, and the inbox is left")
        # Reading is still allowed: a dry run lists the entries and what it would do once the line is whole.
        self.assertEqual(len(self.queue("reconcile", "--dry-run", "--json")["entries"]), 2)
        # The merge taken back, the same call goes through.
        self.jj("new", ours)  # jj drops the merge it leaves: nothing was written into it
        out = self.queue("next")
        self.assertNotIn("refused", out)
        self.assertEqual(([r["name"] for r in out["reconciled"]], self.starts, (self.root / "llm-dlc/loops/waiting-brief.md").exists()),
                         ([self.original["name"]], [self.generate(self.named)], True))


@cost("tool")
class AConflictedAssemblyLine(AConflictedLine):
    """The same refusal with the Proof Workflow's bounded dispatch as the queue's mode."""
    ASSEMBLY = True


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
    setUp_runs = test_single_run.SingleRunTest.setUp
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
        self.home, self.inbox = self.tmp / "home", self.tmp / "inbox"
        self.home.mkdir()
        self.inbox.mkdir()
        self.analysis = self.home / "code/scripts/analysis"
        self.analysis.mkdir(parents=True)
        self.checkpoints = []
        patches = [mock.patch.dict(os.environ, {"HOME": str(self.home), "BRIEF_QUEUE_INBOX": str(self.inbox),
                                                "STANDIN_MODES": "commit"}),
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
        (self.inbox / "made-up-thing-brief.md").write_text("# The made-up thing\n\nIt should work.\n")
        (self.analysis / "other.md").write_text("---\nqueue.setup: none\n---\n# The other thing\n")
        self.data("defaults", "client=claude", "model=claude-fable-5-2", "effort=high", "memory=none", "workspace=ws",
                  "session=new")
        self.assertEqual(self.data("inbox")["added"], ["made-up-thing"])
        self.assertEqual(self.data("inbox")["added"], [], "a brief comes in from the inbox once")
        added = self.data("add", self.analysis / "other.md", "cycles=2")
        self.assertEqual((added["name"], added["copy"], added["settings"]), ("other", "llm-dlc/loops/other.md",
                                                                             {"setup": "none", "cycles": "2"}))
        self.assertIn("is on the queue already", self.queue("add", self.analysis / "other.md", ok=False)[2])
        self.assertIn("unknown setting", self.queue("add", self.inbox / "made-up-thing-brief.md", "modle=x", ok=False)[2])
        self.data("move", "other", "--first")
        self.assertEqual([r["name"] for r in self.data("status", "--json")["queue"]], ["other", "made-up-thing"])
        self.assertTrue((self.root / "llm-dlc/loops/made-up-thing-brief.md").is_file())

        # 1. `other` has no setup phase: its domain run starts at once, with the template's texts.
        out = self.data("next")
        self.assertEqual((out["brief"], out["started"]), ("other", "other"))
        self.assertIn("started", self.queue("move", "other", "--after", "made-up-thing", ok=False)[2])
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
        for copy in (self.root / "llm-dlc/loops/made-up-thing-brief.md", self.inbox / "made-up-thing-brief.md"):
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
    def test_a_list_of_pull_requests_is_written_into_a_brief_in_a_session_of_its_own_and_the_brief_proved_next(self):
        loops = self.root / "llm-dlc/loops"
        for name in ("brief-generation-template.md", "brief-generation-handoff.md"):
            shutil.copy(TOOLS.parent / "loops" / name, loops / name)
        self.jj("commit", "-m", "The generation templates")
        (self.analysis / "prs.md").write_text("- [PR](https://github.com/made/up/pull/1)\n- [PR](https://github.com/other/thing/pull/22)\n")
        (self.analysis / "waiting.md").write_text("---\nqueue.setup: none\n---\n# A brief already waiting\n")
        # Claude Code stands in for Codex here, at an effort it has: the run's settings are what is tested.
        self.data("defaults", "client=claude", "model=claude-fable-5-2", "effort=high", "memory=none", "workspace=ws",
                  "session=new", "generateClient=claude", "generateEffort=high")
        added = self.data("add", self.analysis / "prs.md", "generate=claude-fable-5-2", "family=tooling")
        self.assertEqual((added["name"], added["copy"], added["brief"], added["pullRequests"]),
                         ("prs", "llm-dlc/loops/prs.md", "llm-dlc/loops/prs-brief.md", ["made/up#1", "other/thing#22"]))
        self.data("add", self.analysis / "waiting.md")
        self.assertIn("prs.md (2 pull requests) -> llm-dlc/loops/prs-brief.md", self.queue("list")[1])

        # 1. The brief author starts in a session of its own, compacting at 600k, with the template's texts.
        out = self.data("next")
        self.assertEqual((out["brief"], out["started"]), ("prs", "prs-generate"))
        run = json.loads((self.run_dir("prs-generate") / "watch.json").read_text())
        self.assertEqual((run["compactAt"], run["generate"]["output"]), ("600k", "llm-dlc/loops/prs-brief.md"))
        self.wait("prs-generate")
        first = self.prompts()[0]
        saved = (self.run_dir("prs-generate") / "continue.md").read_text().strip()
        self.assertNotIn(saved, first)
        outputs = brief_queue.single_run.phase_files("generate", added["brief"])
        for text in (first, saved):
            for path in (added["copy"], brief_queue.single_run.GENERATE_HANDOFF, *outputs.values()):
                self.assertIn(f"`{path}`", text)
            self.assertEqual(test_single_run.missing_case_rules(text), {}, "keep all four case rules (VF-075)")
            self.assertIn("`Intent`", text)
        self.assertIn("BRIEF AUTHOR", first)
        args = self.calls()[0]["args"]
        self.assertEqual(args[args.index("--autocompact") + 1], "600k")
        queue = json.loads((self.root / brief_queue.QUEUE).read_text())
        self.assertEqual(brief_queue.queue_state.legacy_sessions(queue)["lastGenerateSession"], run["session"])
        self.assertIsNone(queue.get("lastSession"), "the domain runs' session is another")

        # 2. A brief that leaves out a pull request is refused, and its landing is undone in the queue's record.
        self.tool("answer", "prs-generate", "stop", "--reason", "It says the brief is complete.")
        self.wait("prs-generate", kind="ended")
        folder = test_single_run.single_run.run_common.workspaces(self.root)["ws"]
        written = folder / "llm-dlc/loops/prs-brief.md"
        written.write_text("# Made-up behaviour\n\n" + KEPT)
        subprocess.run(["jj", "--quiet", "commit", "-m", "The brief, part of it"], cwd=folder, check=True, capture_output=True)
        out = self.data("next", "--finished")
        self.assertEqual(out["failedAt"], "brief")
        self.assertIn("does not name 1 of the list's pull requests by URL (other/thing#22)", out["problem"])
        self.assertIn("single_run.py generate prs-generate", out["problem"])
        self.assertFalse((self.analysis / "prs-brief.md").exists())

        # 3. Continued, it writes the rest; landed again and checked, the brief is queued right after its list, ahead
        #    of the brief already waiting, and runs as any: the list is generated, set up and proved before the next.
        self.tool("generate", "prs-generate")
        self.finish("prs-generate")
        self.assertEqual(sum(saved in p for p in self.prompts()), 1,
                         "the resumed author receives the complete saved continuation exactly once")
        written.write_text(written.read_text() + "\n" + DROPPED)
        import project_routing
        rows = []
        for pos,url in enumerate(("https://github.com/made/up/pull/1","https://github.com/other/thing/pull/22"),1):
            revisions = {"parent":"a"*40,"fix":"b"*40}
            disposition = project_routing.classify({"url":url,"revisions":revisions,"trees":{},"files":[],"packaging":{},
                                                   "unknown":"The stand-in needs its pinned trees."})
            rows.append({"position":pos,"url":url,"revisions":revisions,"routing":disposition,
                         "routingSha256":project_routing.digest(disposition)})
        written.with_suffix(".routing.json").write_text(json.dumps({"schema":"project-generation-routing/v1","positions":rows}))
        # The lookup of earlier work its texts told it to write (earlier_work.py), of which this brief names nothing.
        written.with_name("prs-brief.earlier-work.json").write_text(json.dumps({
            "schema": "itl-earlier-work/v1", "askTheRunToRecord": "Record what the run reused.", "repositories": [{
                "repository": "made/up", "examples": [{"folder": "examples/403-made-up", "bearsOn": [{"case": "made/up#1"}]}],
                "projects": [], "setups": [], "results": [], "other": [], "profile": None,
                "sharedFixtures": [{"id": "EW-1", "strength": "same-file", "cases": ["made/up#1", "other/thing#22"]}]}]}))
        subprocess.run(["jj", "--quiet", "commit", "-m", "The brief, whole"], cwd=folder, check=True, capture_output=True)
        out = self.data("next", "--finished")
        self.assertEqual(out["steps"], ["prs: generate-land", "prs: brief", "prs: checkpoint"], out)
        self.assertEqual((out["done"], out["queued"]), (["prs"], ["prs-brief"]))
        self.assertIn("queued right after it as prs-brief", out["forTheUser"][0])
        # What the brief shows of the four case rules is counted and said, and holds nothing up: its setup starts.
        self.assertEqual(out["caseRules"], {"prs-brief": {"cases": 2, "variation": 1, "withoutVariation": ["other/thing#22"],
                                                          "remainingDefect": 1, "orderLeftOpen": ["other/thing#22"]}})
        self.assertIn("prs-brief, by the four case rules its author was given: a `Variation` row in 1 of its 2 cases "
                      "(none in other/thing#22)", out["forTheUser"][1])
        # So is what it names of the lookup beside it (VF-097 item 6): a count for the watcher, and no refusal either.
        self.assertEqual(out["earlierWork"], {"prs-brief": {
            "proposals": 1, "proposalsNamed": 0, "proposalsNotNamed": ["EW-1"], "evidencePaths": 1, "evidencePathsNamed": 0,
            "bearingOnACase": 1, "bearingOnACaseNamed": 0, "asksTheRunToRecord": False}})
        self.assertIn("prs-brief, by the lookup of earlier work beside it: it names 0 of the lookup's 1 shared-fixture proposals",
                      out["forTheUser"][2])
        self.assertIn("does not ask the run to record what it reused", out["forTheUser"][2])
        self.assertEqual((self.analysis / "prs-brief.md").read_text(), (self.root / "llm-dlc/loops/prs-brief.md").read_text())
        self.assertEqual(out.get("started"), "prs-brief-setup", f"then the generated brief's setup phase, as for any brief: {out}")
        rows = self.data("status", "--json")["queue"]
        self.assertEqual([(r["name"], r["state"]) for r in rows], [("prs", "done"), ("prs-brief", "setup"), ("waiting", "queued")])
        self.assertEqual((rows[1]["source"], rows[1]["generatedBy"]), ("~/code/scripts/analysis/prs-brief.md", "prs"))
        self.assertEqual([r["family"] for r in rows], ["tooling", "tooling", "waiting"], "the brief a list's generation wrote is for whom its list was")
        setup = json.loads((self.run_dir("prs-brief-setup") / "watch.json").read_text())
        self.assertEqual(setup["setup"]["brief"], "llm-dlc/loops/prs-brief.md")
        actions = [json.loads(line)["action"] for line in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines() if json.loads(line)["action"] != "transition"]
        self.assertEqual(actions[:4], ["defaults", "add", "add", "start"])
        self.assertIn("brief", actions)
        logged = [json.loads(line) for line in brief_queue.queue_state.journal_bytes(self.root).decode().splitlines()]
        self.assertEqual([e["caseRules"]["variation"] for e in logged if e["action"] == "brief"], [1], "the count is in the queue's log")
        self.assertEqual([e["earlierWork"]["proposalsNotNamed"] for e in logged if e["action"] == "brief"], [["EW-1"]], "and so is the lookup's")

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

    def test_a_line_of_the_log_and_a_set_aside_entrys_blocker_and_event_name_no_home(self):
        brief_queue.log(self.tmp, "notes", "pr-x", changed=[f"{self.tmp}/llm-dlc/loops/pr-x-brief.md", f"{self.HOME}/code/briefs/pr-x.md"])
        entry = {"done": [], "runs": {}, "name": "pr-x-brief", "state": "setup", "project": "verification/projects/made/up/7/aaaa-bbbb", "generation": "7" * 64,
                 "toolRevision": "tool"}
        data, messages = {"entries": [entry]}, []
        with mock.patch.object(brief_queue, "line", lambda root: "line-1"), mock.patch.object(brief_queue, "who", lambda: "a test"):
            # A blocker as the queue's file held it before the rule, quoted again: each record it reaches is clean.
            mark = brief_queue.set_aside(self.tmp, data, entry, {"kind": "step", "stage": "notes", "step": "notes", "why": self.said},
                                         commit=lambda root, paths, title, body: messages.append((paths, title, body)))
        self.assertEqual(mark["blocker"]["why"], self.clean)
        self.assertEqual(data["deadLetter"][0]["deadLetter"]["blocker"]["why"], self.clean, "the queue's own file keeps it clean")
        log = brief_queue.queue_state.journal_bytes(self.tmp).decode()
        self.no_home(log)
        first, second = [json.loads(line) for line in log.splitlines()]
        self.assertEqual(first["changed"], ["llm-dlc/loops/pr-x-brief.md", "~/code/briefs/pr-x.md"])
        self.assertEqual(second["blocker"]["why"], self.clean)
        (paths, title, body), = messages
        event = json.loads((self.tmp / paths[1]).read_text())
        self.assertEqual((event["schema"], event["blocker"]["why"]), ("proof-line-event/v1", self.clean))
        self.no_home(title + body)
        self.assertIn(self.clean, body)
        # An event written for any other step is held to the same, whatever its fields quote.
        other = proof_line.event(self.tmp, entry, "refused", "domain", "pr-x-brief", operation="made-up", blocker={"why": self.said, "tried": [self.said]})
        self.assertEqual(json.loads((self.tmp / other).read_text())["blocker"], {"why": self.clean, "tried": [self.clean]})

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
