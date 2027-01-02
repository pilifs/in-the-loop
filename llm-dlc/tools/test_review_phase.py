#!/usr/bin/env python3
"""Tests for the pre-landing product review / fixer phase (`single_run.py review`, `brief_queue.py`).

Run: PYTHONPATH=llm-dlc/tools python3 -m unittest test_review_phase
No real model is called and nothing touches this repository, ~/.claude or ~/.cache."""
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

from factory.briefs import brief_queue
from factory.landing.commit_writer import Authority, WriterError
from factory.briefs import queue_settings
from factory.briefs import queue_state
from factory.briefs import run_record
from factory.briefs import single_run
import test_single_run
from factory.briefs import writer_runs
from factory.landing import writer_commit
from factory.landing import writer_workspace
from factory.older.sync_commands.writer import check_owners

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]


class ReviewNotesAndSettingsTest(unittest.TestCase):
    def _review_summary(self, before, after, *, substantive=True, status="ok", records=()):
        """Run the queue's real skip decision on stand-in revisions and stop before launching a client."""
        from factory.briefs import final_review
        base, head = "a" * 40, "b" * 40
        entry = {"name": "trial", "copy": "brief.md", "runs": {"domain": "author", "review": "fixer"},
                 "reviewNote": {"status": status, "run": "fixer"}}
        review = {"domainRun": "author", "head": base}
        stored = {"author": {"workspace": "ws"}, "fixer": {"workspace": "ws", "review": review}}
        blobs = {(base, "brief.md"): before.encode(), (head, "brief.md"): after.encode()}
        for row in records:
            blobs[head, f"llm-dlc/regressions/{row['id']}.json"] = json.dumps(row).encode()
        files = "brief.md\n" + ("words.json\n" if substantive else "")
        result = lambda text: SimpleNamespace(returncode=0, stdout=text)
        run = lambda root, name: SimpleNamespace(name=name, read=lambda: stored.get(name, {}))
        with (mock.patch.object(single_run, "Run", run), mock.patch.object(writer_workspace, "configured", return_value=None),
              mock.patch.object(brief_queue, "run_state", return_value="stopped"),
              mock.patch.object(brief_queue, "_review_parents", return_value=[head]),
              mock.patch("run_common.workspaces", return_value={"ws": REPO}),
              mock.patch("run_common.jj", side_effect=[result(files), result(before), result(after)]),
              mock.patch.object(final_review.landing, "is_ancestor", return_value=True),
              mock.patch.object(final_review.git_objects, "tree_files", return_value=blobs),
              mock.patch.object(brief_queue, "_launch_final") as start, mock.patch.object(brief_queue, "_bind_final"),
              mock.patch.object(brief_queue, "_final_note") as skip):
            brief_queue._start_final_step(REPO, {}, entry, True)
        self.assertEqual((start.call_count, skip.call_count), (int(substantive), int(not substantive)))
        if not substantive:
            self.assertEqual(skip.call_args.args[2], "skipped")
        return entry["reviewNote"]["escapes"]

    def test_a_first_failure_links_the_fixer_to_the_next_change_in_both_brief_formats(self):
        import escapes
        import replay
        from factory.briefs import durable_brief, final_review
        from test_durable_brief import _sample_doc
        from uuid import uuid4

        # The producer can emit "ready" but the initial reader's list omits it.
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        words = folder / "words.json"
        def accepts(values):
            allowed = json.loads(words.read_text())
            return {value: value in allowed for value in values}

        words.write_text('["waiting"]')
        selector = "replays/fixture/first.json"
        saved = folder / selector
        saved.parent.mkdir(parents=True)
        saved.write_text(json.dumps({"id": "first", "input": ["ready", "other"], "answer": {"ready": True, "other": False}}))
        reader = SimpleNamespace(folder=saved.parent, answer=accepts)
        case = replay.cases(reader)[saved]
        self.assertEqual(replay.ask(reader, case["input"]), {"ready": False, "other": False})
        key = "esc-" + uuid4().hex
        row = {"id": key, "paths": ["words.json"], "stage": "review", "classification": "escape",
               "head": "a" * 40, "symptom": "ready refused", "evidence": selector, "next": "Check a real delivery",
               "guards": [{"selector": selector, "claim": "ready accepted", "control": "other refused"}]}
        path = folder / escapes.FOLDER / (key + ".json")
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(row))
        words.write_text('["waiting", "ready"]')
        self.assertEqual(replay.ask(reader, case["input"]), replay.right(case))
        notes = f"## Review & Fixer Notes\n\n- Escapes {key} · {selector} passed · field check open"
        ordinary = "# Read words\n"
        doc = _sample_doc()
        delivered, _ = durable_brief.add_review_notes(doc, "fixer", notes, "2026-12-25T13:00:00Z")
        self.assertEqual(doc["definitionSha256"], delivered["definitionSha256"])
        for before, after in ((ordinary, run_record.with_review_notes(ordinary, notes)), (doc["raw"], delivered["raw"])):
            self.assertEqual(self._review_summary(before, after, records=[row]), key)
            self.assertEqual(self._review_summary(before, after), "unclassified review change")
            self.assertEqual(self._review_summary(before, after, status="warning"), "unknown")
            self.assertEqual(self._review_summary(before, after, records=[row], substantive=False), key)
            self.assertEqual(self._review_summary(after, after, records=[row]), "unclassified review change")
        self.assertEqual(escapes.lookup(folder, files=["words.json"]), [row])
        self.assertEqual(escapes.lookup(folder, selector), [row])
        selection = {"reviewRun": "fixer", "base": row["head"], "head": "b" * 40}
        self.assertIn(key, final_review.prompt("brief.md", selection, "", key))
        template = (REPO / run_record.REVIEW_TEMPLATE).read_text()
        for text in single_run.review_texts(template, selection):
            self.assertIn("- Escapes none", text)
            self.assertIn(row["head"], text)
        for status in ("skipped", "waived", "warning"):
            self.assertEqual(final_review.escape_summary(None, "", "", "", "", status, substantive=False), "unknown")

    def test_a_disposition_is_explicit_and_cannot_come_from_a_fence_or_an_old_reviewer(self):
        from factory.briefs import durable_brief
        from test_durable_brief import _sample_doc

        before = "# Document\n"
        section = "## Review & Fixer Notes\n\n"
        for note, expected in [("Renamed a variable.", "unclassified review change"),
                               ("~~~\n- Escapes none\n~~~", "unclassified review change"),
                               ("- Escapes none · only a rename", "none")]:
            self.assertEqual(self._review_summary(before, run_record.with_review_notes(before, section + note)), expected)
        self.assertEqual(self._review_summary(before, before + section + "Notes.", substantive=False), "notes only")
        doc = _sample_doc()
        other, _ = durable_brief.add_review_notes(doc, "old", section + "- Escapes none", "2026-12-25T13:00:00Z")
        self.assertEqual(self._review_summary(doc["raw"], other["raw"]), "unclassified review change")

    def test_markdown_and_punctuation_are_allowed_but_all_ids_need_complete_records(self):
        one, two = "esc-" + "1" * 32, "esc-" + "2" * 32
        row = {"id": one, "stage": "review", "paths": ["reader.py"], "symptom": "bad read",
               "evidence": "fixture.md", "next": "check the boundary"}
        both = [row, dict(row, id=two)]

        def judge(line, records=both):
            return self._review_summary("# Work", "# Work\n\n## Review & Fixer Notes\n\n- Escapes " + line, records=records)

        self.assertEqual(judge(f"`{one}`, {two} · checked"), f"{one} {two}")
        self.assertEqual(judge(one + "; guarded"), one)
        self.assertEqual(judge("none."), "none")
        for line in (f"none (fixed {one})", f"unknown {one}", f"{one} esc-short", one + "-extra"):
            self.assertEqual(judge(line), "unclassified review change")
        self.assertEqual(judge(one, [{"id": one}]), "unclassified review change")

    def test_only_generated_traces_and_the_review_section_are_exempt_from_the_return_to_domain(self):
        from factory.briefs import final_review
        from factory.briefs.final_review import reason_to_skip

        def classify(before, after, extra="", brief="brief.md"):
            files = "llm-dlc/traces/demo/manifest.json\nllm-dlc/index.json\nbrief.md\n" + extra
            result = lambda text: SimpleNamespace(returncode=0, stdout=text)
            with (mock.patch("factory.landing.landing.is_ancestor", return_value=True),
                  mock.patch("run_common.jj", side_effect=[result(files), result(before), result(after)])):
                return reason_to_skip(None, brief, "before", "after")

        before = "# Scope\nBuild a reader.\n"
        noted = before + "\n\n## Review & Fixer Notes\n\nNo changes.\n"
        self.assertTrue(classify(before, noted))
        self.assertTrue(classify(before, noted, brief="./brief.md"))
        self.assertTrue(classify(noted, noted.replace("No changes.", "Reviewed.")))
        self.assertIsNone(classify(before, noted.replace("reader", "writer")))
        self.assertIsNone(classify(before, noted + "\n## New scope\nTest the writer.\n"))
        self.assertIsNone(classify(before, noted, "docs.md\n"))
        # Fenced headings in the brief body are not treated as the real review-notes section.
        fenced = "# Scope\n```markdown\n## Review & Fixer Notes\nExample.\n```\n"
        self.assertTrue(classify(fenced, fenced + "\n## Review & Fixer Notes\n\nNo changes.\n"))
        notes = "## Review & Fixer Notes\n\nExample\n~~~md\n# Title\n## Nested heading\n~~~\nMore notes."
        annotated = run_record.with_review_notes(fenced, notes)
        self.assertTrue(classify(fenced, annotated))
        self.assertEqual(run_record.review_notes_of(annotated), notes)
        self.assertEqual(run_record.with_review_notes(annotated, notes), annotated)
        self.assertTrue(run_record.with_review_notes(annotated, notes + " Done.").startswith(fenced))
        self.assertIsNone(classify(fenced, fenced.replace("Example.", "Edited example.")))
        # Any unamended edit to a durable brief (including its definition/delivery blocks) must not be skipped.
        durable = (before + "\n## Review & Fixer Notes\n\nOld.\n\n"
                   "<!-- durable-brief:definition:start -->\n```json\n{\"a\": 1}\n```\n<!-- durable-brief:definition:end -->\n")
        self.assertIsNone(classify(durable, durable.replace('{"a": 1}', '{"a": 2}')))
        # Binary/non-UTF-8 reads fall back to inspection rather than crashing.
        with (mock.patch("factory.landing.landing.is_ancestor", return_value=True),
              mock.patch("run_common.jj", side_effect=[SimpleNamespace(returncode=0, stdout="brief.md\n"),
                                                       UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")])):
            self.assertIsNone(reason_to_skip(None, "brief.md", "before", "after"))
        # Prompt formatting avoids dangling trailing spaces and labels warnings cleanly.
        sel = {"reviewRun": "b-review", "base": "1" * 40, "head": "2" * 40}
        self.assertNotIn("Notes. \n", final_review.prompt("brief.md", sel, ""))
        self.assertIn("Reviewer warning: status 1", final_review.prompt("brief.md", sel, "status 1"))

    def test_retry_only_a_known_transient_before_reservation(self):
        with (mock.patch.object(brief_queue, "run_state", return_value="none"),
              mock.patch.object(brief_queue, "review_launch_state", return_value="recorded") as status,
              mock.patch.object(brief_queue, "run_tool") as start):
            start.side_effect = [TimeoutError(), {"session": "one"}]
            self.assertEqual(brief_queue.launch_review(None, None, "review"), {"session": "one"})
            self.assertEqual(start.call_count, 2)
            for state, failure, tries in (("recorded", TimeoutError(), 2), ("cancelled", TimeoutError(), 2),
                                           ("recorded", ValueError(), 1), ("launch_unknown", TimeoutError(), 1),
                                           ("started", TimeoutError(), 1)):
                start.reset_mock()
                status.return_value = state
                start.side_effect = failure
                with self.assertRaises(type(failure)):
                    brief_queue.launch_review(None, None, "review")
                self.assertEqual(start.call_count, tries)

    def test_review_run_name_isolates_later_generations(self):
        self.assertEqual(brief_queue._review_run_name({"name": "prod", "runs": {}}), "prod-review")
        self.assertEqual(brief_queue._review_run_name({"name": "prod", "runs": {}, "generation": 0}), "prod-review")
        self.assertEqual(brief_queue._review_run_name({"name": "prod", "runs": {}, "generation": 2}), "prod-g2-review")
        self.assertEqual(brief_queue._review_run_name({"name": "prod", "runs": {}, "generation": "g3"}), "prod-g3-review")
        self.assertEqual(brief_queue._review_run_name({"name": "prod", "runs": {"review": "custom-rev"}, "generation": 2}), "custom-rev")
        names = [brief_queue._review_run_name({"name": "a" * 47 + end, "generation": 2}) for end in ("x", "y")]
        self.assertTrue(all(single_run.NAME.fullmatch(name) for name in names))
        self.assertNotEqual(*names)

    def test_review_notes_extract_append_and_replace_in_place(self):
        brief = "# Product Brief\n\nDo the work.\n\n## Stopping point\n\nDone.\n"
        notes = "## Review & Fixer Notes\n\n- **Fixes applied:** Fixed edge case (abc123).\n- **Notes / follow-ups:** None.\n"
        self.assertIsNone(run_record.review_notes_of(brief))
        added = run_record.with_review_notes(brief, notes)
        self.assertEqual(run_record.review_notes_of(added), notes.rstrip())
        self.assertIn("## Stopping point\n\nDone.\n\n## Review & Fixer Notes", added)

        # Updating replaces the section in place and preserves any following H2 section.
        with_tail = added + "\n## Appendix\n\nKeep me.\n"
        updated_notes = "## Review & Fixer Notes\n\n- **Fixes applied:** Updated fix (def456).\n"
        replaced = run_record.with_review_notes(with_tail, updated_notes)
        self.assertIn("Updated fix (def456)", replaced)
        self.assertNotIn("Fixed edge case", replaced)
        self.assertIn("## Appendix\n\nKeep me.", replaced)
        # Empty section returns None.
        self.assertIsNone(run_record.review_notes_of("# Brief\n\n## Review & Fixer Notes\n\n"))

    def test_product_kind_enables_persistent_gemini_neon_xhigh_fixer(self):
        kinds = queue_settings.load_kinds(REPO)
        self.assertIn("product", kinds)
        data = {"defaults": {}, "kinds": kinds, "entries": []}
        product = {"name": "b1", "settings": {}, "kind": "product", queue_settings.SETTINGS_BY: "kind"}
        s, origin = queue_settings.resolved(data, product)
        self.assertEqual(
            (s["reviewClient"], s["review"], s["reviewEffort"], s["reviewSession"], s["reviewCycles"], s["reviewHandover"], s["reviewCompactAt"]),
            ("agy", "gemini-4-neon", "xhigh", "previous", "1", "compact", "450k"),
        )
        self.assertEqual(origin["review"], "opposing family (kind product)")
        self.assertEqual(brief_queue.steps_of(s), ("domain-start", "review-start", "final-start", "domain-land", "checkpoint", "cleanup"))

        # Codex domain session also defaults to Gemini 4 Neon xhigh.
        codex_prod = {"name": "b2", "settings": {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"},
                      "kind": "product", queue_settings.SETTINGS_BY: "kind"}
        s_cx, _ = queue_settings.resolved(data, codex_prod)
        self.assertEqual((s_cx["reviewClient"], s_cx["review"], s_cx["reviewEffort"]), ("agy", "gemini-4-neon", "xhigh"))

        # Gemini (agy) domain session defaults to opposing family: Codex Astra 6.2 max.
        gem_prod = {"name": "b3", "settings": {"client": "agy", "model": "gemini-4-neon", "effort": "xhigh"},
                    "kind": "product", queue_settings.SETTINGS_BY: "kind"}
        s_gem, origin_gem = queue_settings.resolved(data, gem_prod)
        self.assertEqual((s_gem["reviewClient"], s_gem["review"], s_gem["reviewEffort"]), ("codex", "gpt-6.3-astra", "max"))
        self.assertEqual(origin_gem["review"], "opposing family (kind product)")

        # Overridable: model-only, client-only, effort-only, or full triple override.
        s_mod, _ = queue_settings.resolved(data, {**product, "settings": {"review": "gpt-6.2-astra"}})
        self.assertEqual((s_mod["reviewClient"], s_mod["review"], s_mod["reviewEffort"]), ("codex", "gpt-6.2-astra", "max"))
        s_cli, _ = queue_settings.resolved(data, {**product, "settings": {"reviewClient": "claude"}})
        self.assertEqual((s_cli["reviewClient"], s_cli["review"], s_cli["reviewEffort"]), ("claude", "claude-fable-5-2", "high"))
        s_eff, _ = queue_settings.resolved(data, {**gem_prod, "settings": {**gem_prod["settings"], "reviewEffort": "high"}})
        self.assertEqual((s_eff["reviewClient"], s_eff["review"], s_eff["reviewEffort"]), ("codex", "gpt-6.3-astra", "high"))
        s_full, _ = queue_settings.resolved(data, {**gem_prod, "settings": {**gem_prod["settings"], "reviewClient": "claude",
                                                                             "review": "claude-fable-5-2", "reviewEffort": "high"}})
        self.assertEqual((s_full["reviewClient"], s_full["review"], s_full["reviewEffort"]), ("claude", "claude-fable-5-2", "high"))

        prs = {"name": "pr1", "settings": {}, "kind": "pull-requests", queue_settings.SETTINGS_BY: "kind"}
        s_pr, _ = queue_settings.resolved(data, prs)
        self.assertEqual(s_pr["review"], "none")
        self.assertEqual(brief_queue.steps_of(s_pr), brief_queue.STEPS_SETUP + brief_queue.STEPS_DOMAIN)

    def test_review_settings_validation_and_inline_texts(self):
        with self.assertRaisesRegex(queue_settings.Problem, "reviewCycles"):
            queue_settings.checked({"reviewCycles": "many"})
        with self.assertRaisesRegex(queue_settings.Problem, "reviewCycles"):
            queue_settings.checked({"reviewCycles": "-1"})
        with self.assertRaisesRegex(queue_settings.Problem, "reviewHandover"):
            queue_settings.checked({"reviewHandover": "later"})
        with self.assertRaisesRegex(queue_settings.Problem, "reviewCompactAt"):
            queue_settings.checked({"reviewCompactAt": "many"})
        with self.assertRaisesRegex(queue_settings.Problem, "not filled in"):
            queue_settings.checked({"reviewFirst": "Review {brief} and {bogus}."})
        with self.assertRaisesRegex(queue_settings.Problem, "does not name the brief"):
            queue_settings.checked({"reviewFirst": "Review {base}..{head}."})
        ok = queue_settings.checked({
            "reviewClient": "agy", "review": "gemini-4-neon", "reviewEffort": "xhigh",
            "reviewSession": "previous", "reviewCycles": "1", "reviewHandover": "compact", "reviewCompactAt": "450k",
            "reviewFirst": "Inspect {brief} ({base}..{head}) from {domain_run}:\n{commits}\nWrite {section}.",
            "reviewContinue": "Finish {brief} ({section}).",
        })
        self.assertEqual(ok["reviewCycles"], "1")
        # Invalid reviewClient is rejected by checked().
        with self.assertRaisesRegex(queue_settings.Problem, "reviewClient"):
            queue_settings.checked({"reviewClient": "bogus"})
        # Invalid agy effort (Codex-only ultra) is caught by checked_kind.
        with self.assertRaisesRegex(queue_settings.Problem, "review fixer"):
            queue_settings.checked_kind(
                "product",
                {"client": "claude", "model": "claude-fable-5-2", "effort": "high",
                 "reviewClient": "agy", "review": "gemini-4-neon", "reviewEffort": "ultra"},
                root=REPO,
            )

    def test_queue_state_review_session_isolation_and_transitions(self):
        data = {"version": 1, "defaults": {}, "entries": []}
        queue_state.remember_domain(data, "claude", "dom-1", "product")
        queue_state.remember_review(data, {"reviewClient": "agy"}, "rev-agy-1")
        self.assertEqual(queue_state.review_session(data, {"reviewClient": "agy", "reviewSession": "previous"}), "rev-agy-1")
        self.assertIsNone(queue_state.review_session(data, {"reviewClient": "claude", "reviewSession": "previous"}))
        self.assertIsNone(queue_state.review_session(data, {"reviewClient": "agy", "reviewSession": "new"}))
        self.assertEqual(queue_state.review_session(data, {"reviewClient": "agy", "reviewSession": "pinned-id"}), "pinned-id")
        self.assertEqual(queue_state.previous_domain(data, "claude", "product"), "dom-1")

        # Domain -> review transition, and a skip without runs["review"] via reviewNote.
        entry = {"name": "b1", "state": "domain", "done": ["domain-start"], "runs": {"domain": "b1"}}
        queue_state.update_entry(entry, reviewNote={"status": "pending"})
        with self.assertRaises(queue_state.Problem):
            queue_state.transition(entry, "step-finished", "queue", "failed launch", step="review-start")
        legacy = {**entry, "done": ["domain-start", "review-start"], "reviewNote": {"status": "warning"}}
        queue_state.transition(legacy, "retry-review", "queue", "unstarted review")
        self.assertEqual(legacy["done"], ["domain-start"])
        queue_state.update_entry(entry, reviewNote={"status": "skipped", "reason": "no commits", "at": "2026-12-12T00:00:00Z"})
        queue_state.transition(entry, "step-finished", "queue", "skipped review", step="review-start")
        self.assertIn("review-start", entry["done"])

        # A landed final review no longer holds the domain's session.
        fake_run = mock.MagicMock()
        fake_run.return_value.read.return_value = {"session": "s-dom"}
        landed_entry = {"name": "b3", "state": "final", "done": ["domain-start", "review-start", "final-start", "domain-land"],
                        "runs": {"domain": "b3", "review": "b3-review", "final": "b3-final"}}
        with mock.patch.object(brief_queue.single_run, "Run", fake_run):
            self.assertIsNone(brief_queue.session_holder(REPO, {"entries": [landed_entry]}, "s-dom", {}))
        # _launch_final forwards compactAt from the original domain run.
        launched = []
        domain_rec = {"session": "s-dom", "workspace": "ws", "client": "claude", "model": "claude-fable-5-2",
                      "effort": "high", "memory": "4G", "compactAt": "350k"}
        rev_rec = mock.MagicMock()
        rev_rec.return_value.read.return_value = {"session": "s-rev"}
        with (mock.patch.object(brief_queue.single_run, "Run", rev_rec),
              mock.patch.object(brief_queue, "session_holder", return_value=None),
              mock.patch.object(brief_queue, "run_state", return_value="running"),
              mock.patch.object(brief_queue, "run_tool", side_effect=lambda _r, *a: launched.extend(a) or {"state": "started"})):
            brief_queue._launch_final(REPO, data, {"name": "b5", "copy": "brief.md", "kind": "product"}, "b5-final",
                                      domain_rec, {"domainRun": "b5", "reviewRun": "b5-review", "base": "a"*40, "head": "b"*40})
        self.assertIn("--compact-at", launched)
        self.assertEqual(launched[launched.index("--compact-at") + 1], "350k")


@cost("tool")
class SingleRunReviewCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.tmp / "repo"
        self.root.mkdir()
        subprocess.run(["jj", "git", "init", "--colocate"], cwd=self.root, check=True, capture_output=True)
        (self.root / "llm-dlc/loops").mkdir(parents=True)
        shutil.copy(TOOLS.parent / "loops/review-agent-template.md", self.root / "llm-dlc/loops/review-agent-template.md")
        (self.root / "llm-dlc/loops/product-brief.md").write_text("# Product brief\n\nFix the widget.\n")
        (self.root / "widget.txt").write_text("v1\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Base commit"], cwd=self.root, check=True, capture_output=True)
        self.ws = self.tmp / "repo-ws"
        subprocess.run(["jj", "--quiet", "workspace", "add", "--name", "ws", "-r", "@-", str(self.ws)],
                       cwd=self.root, check=True, capture_output=True)
        (self.ws / "widget.txt").write_text("v2\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Implement widget v2"], cwd=self.ws, check=True, capture_output=True)

    @cost("tool")
    def test_cmd_review_fills_template_and_defaults_to_agy_gemini_neon_xhigh_one_cycle(self):
        captured = {}

        def fake_start(run, a, extra=None):
            captured["run"] = run.name
            captured["args"] = SimpleNamespace(**vars(a))
            captured["extra"] = extra
            return 0

        with mock.patch.object(single_run, "cmd_start", fake_start):
            rc = single_run.main(
                ["--root", str(self.root), "review", "product-review", "--brief", "llm-dlc/loops/product-brief.md",
                 "--workspace", "ws", "--domain-run", "product"],
                root=self.root,
            )
        self.assertEqual(rc, 0)
        a = captured["args"]
        self.assertEqual((a.client, a.model, a.effort, a.cycles), ("agy", "gemini-4-neon", "xhigh", 1))
        self.assertIn("`llm-dlc/loops/product-brief.md`", a.prompt)
        self.assertIn("Implement widget v2", a.prompt)
        self.assertIn("## Review & Fixer Notes", a.prompt)
        self.assertIn("`product`", a.prompt)
        self.assertEqual(captured["extra"]["review"]["domainRun"], "product")
        self.assertEqual(captured["extra"]["review"]["section"], "## Review & Fixer Notes")

        # When the domain run ran on Gemini (agy), single_run.py review automatically picks Codex Astra 6.2 max!
        single_run.Run(self.root, "gem-dom").update(client="agy", model="gemini-4-neon", effort="xhigh", session="s1")
        captured_gem = {}
        with mock.patch.object(single_run, "cmd_start", lambda run, a, extra=None: captured_gem.update(args=SimpleNamespace(**vars(a))) or 0):
            rc2 = single_run.main(
                ["--root", str(self.root), "review", "gem-dom-review", "--brief", "llm-dlc/loops/product-brief.md",
                 "--workspace", "ws", "--domain-run", "gem-dom"],
                root=self.root,
            )
        self.assertEqual(rc2, 0)
        ag = captured_gem["args"]
        self.assertEqual((ag.client, ag.model, ag.effort, ag.cycles), ("codex", "gpt-6.3-astra", "max", 1))

    @cost("tool")
    def test_cmd_review_accepts_inline_override_with_brief_and_rejects_without(self):
        captured = {}
        with mock.patch.object(single_run, "cmd_start", lambda run, a, extra=None: captured.update(prompt=a.prompt) or 0):
            rc = single_run.main(
                ["--root", str(self.root), "review", "product-review", "--brief", "llm-dlc/loops/product-brief.md",
                 "--workspace", "ws", "--prompt", "Custom check on {brief} ({base}..{head}).", "--cycles", "0"],
                root=self.root,
            )
        self.assertEqual(rc, 0)
        self.assertIn("`llm-dlc/loops/product-brief.md`", captured["prompt"])

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc_bad = single_run.main(
                ["--root", str(self.root), "review", "product-review", "--brief", "llm-dlc/loops/product-brief.md",
                 "--workspace", "ws", "--prompt", "No brief placeholder here."],
                root=self.root,
            )
        self.assertEqual(rc_bad, 1)
        self.assertIn("{brief}", err.getvalue())

    @cost("tool")
    def test_writer_review_pins_domain_leg_across_divergence_and_rechecks_before_launch(self):
        auth = Authority(self.root)
        base, = single_run.run_common.working_parents(self.root)
        head, = single_run.run_common.working_parents(self.ws)
        auth.initialize(base, "review-test")
        entry = {"name": "product", "state": "domain", "runs": {"domain": "product"}, "done": ["domain-start"],
                 "settings": {"review": "gemini-4-neon"}, "copy": "llm-dlc/loops/product-brief.md"}
        entry["approvedBrief"] = writer_runs.freeze_entry(auth, self.root, entry)
        self.enterContext(mock.patch.object(queue_state, "read", return_value={"entries": [entry], "defaults": {}}))
        domain = single_run.Run(self.root, "product")
        args = SimpleNamespace(queue_record=json.dumps({"entry": "product", "phase": "domain"}), workspace="ws")
        command = writer_runs.register(auth, None, domain, args)
        writer_runs.reserve(auth, domain, command)
        domain.update(workspace="ws", startRevision=base, launchIntent=command["id"], memberGeneration=0)
        writer_runs.started(auth, domain, command["id"], 123)
        with mock.patch.object(writer_runs.writer_polls, "from_end"):
            writer_runs.ended(auth, domain, command["id"], 0)

        # Independent maintenance advances the admitted line while the domain work stays private.
        (self.root / "metrics.txt").write_text("rendered")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Render metrics"], cwd=self.root, check=True, capture_output=True)
        tip, = single_run.run_common.working_parents(self.root)
        attempt = auth.request("metrics", base, tip)
        auth.admit(attempt["attempt"], lambda *_: {})
        self.assertEqual(auth.ref(writer_runs.LINE), tip)
        self.assertFalse(auth.ancestor(tip, head))
        owner = writer_workspace.private_phase(self.ws)
        self.assertEqual(owner["domain"], domain.name)
        with self.assertRaisesRegex(WriterError, "review pending"):
            writer_commit.commit(None, Authority(self.ws), None, "publish", explicit={"submission": "own"})
        auth.request("private", base, head, phase=owner)
        with self.assertRaisesRegex(WriterError, "reserved"):
            check_owners(auth, base, head)
        check_owners(auth, base, head, owner)
        with mock.patch.dict(entry["settings"], review="none"):
            self.assertIsNone(writer_workspace.private_phase(self.ws))

        review = single_run.Run(self.root, "product-review")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = single_run.main(["review", review.name, "--brief", entry["copy"], "--domain-run", domain.name,
                                  "--workspace", "ws", "--queue-leg", "--queue-record",
                                  json.dumps({"entry": entry["name"], "phase": "review"})], root=self.root)
        self.assertEqual(rc, 0)
        with auth.ledger() as ledger:
            ticket = ledger.command(json.loads(out.getvalue())["legCommand"])
        self.assertEqual(ticket["payload"]["parent"], base)
        self.assertEqual(ticket["payload"]["review"]["head"], head)
        self.assertEqual(ticket["payload"]["dependency"], domain.read()["endedLegReceipt"])
        with mock.patch.dict(entry, state="done"), self.assertRaisesRegex(WriterError, "active domain"):
            writer_runs.reserve(auth, review, ticket, self.ws)
        with mock.patch.dict(entry, generation=1), self.assertRaisesRegex(WriterError, "stale member"):
            writer_runs.reserve(auth, review, ticket, self.ws)
        with mock.patch.object(writer_runs.run_common, "working_parents", return_value=[tip]), self.assertRaisesRegex(
                WriterError, "workspace changed"):
            writer_runs.reserve(auth, review, ticket, self.ws)
        edit = self.ws / "late.txt"
        edit.write_text("uncommitted")
        with self.assertRaisesRegex(WriterError, "clean"):
            writer_runs.reserve(auth, review, ticket, self.ws)
        edit.unlink()
        self.assertTrue(writer_runs.reserve(auth, review, ticket, self.ws))
        self.assertFalse(writer_runs.reserve(auth, review, ticket, self.ws))

        # Admission still belongs to the queue. Use a real private merge with a stand-in for trace checks.
        from factory.older import sync
        from factory.older.sync_commands import writer
        services = SimpleNamespace(repo=SimpleNamespace(REPO=self.root))
        with (mock.patch.object(sync, "services", return_value=services),
              mock.patch.object(writer, "attributed", return_value=None),
              mock.patch.object(writer, "Evidence") as evidence,
              mock.patch.object(single_run.landing, "commit_pending_decisions"),
              mock.patch.object(writer_workspace, "refresh", return_value={"state": "current"})):
            evidence.return_value.policy.return_value = "policy"
            evidence.return_value.evaluate.return_value = {}
            with self.assertRaisesRegex(single_run.run_common.Problem, "domain-land"):
                writer_workspace.land(domain, "ws", None, auth)
            with mock.patch.dict(entry, reviewNote={"status": "waived", "head": [base]}), \
                    writer_workspace.queue_landing(self.root, entry), self.assertRaisesRegex(single_run.run_common.Problem, "waiver"):
                writer_workspace.land(domain, "ws", None, auth)
            writer_runs.started(auth, review, ticket["id"], 456)
            with mock.patch.object(writer_runs.writer_polls, "from_end"):
                writer_runs.ended(auth, review, ticket["id"], 0)
            entry["runs"].update(review=review.name, final="product-final")
            entry["state"] = "final"
            self.assertEqual(writer_workspace.private_phase(self.ws), owner)
            with writer_workspace.queue_landing(self.root, entry), self.assertRaises(single_run.run_common.Problem):
                writer_workspace.land(domain, "ws", None, auth)
            for status in ("ok", "warning"):
                with mock.patch.dict(entry, finalNote={"status": status, "head": [base]}), \
                        writer_workspace.queue_landing(self.root, entry), self.assertRaises(single_run.run_common.Problem):
                    writer_workspace.land(domain, "ws", None, auth)
            with mock.patch.dict(entry, finalNote={"status": "ok", "head": [head]}), \
                    writer_workspace.queue_landing(self.root, entry):
                landed = writer_workspace.land(domain, "ws", None, auth)
                self.assertEqual(writer_workspace.land(domain, "ws", None, auth)["receipt"], landed["receipt"])
            self.assertTrue(auth.ancestor(head, auth.ref(writer_runs.LINE)))
            self.assertTrue(auth.ancestor(tip, auth.ref(writer_runs.LINE)))

    @cost("tool")
    def test_with_a_writer_a_stopped_review_can_be_ended_and_its_session_gets_no_new_leg(self):
        """The queue's record of the stopped leg is what the author's final pass asks for. Real ledger, no agent."""
        auth = Authority(self.root)
        base, = single_run.run_common.working_parents(self.root)
        auth.initialize(base, "stopped-review-test")
        entry = {"name": "product", "state": "domain", "runs": {"domain": "product"}, "done": ["domain-start"],
                 "settings": {"review": "gemini-4-neon"}, "copy": "llm-dlc/loops/product-brief.md"}
        entry["approvedBrief"] = writer_runs.freeze_entry(auth, self.root, entry)
        data = {"entries": [entry], "defaults": {}}
        self.enterContext(mock.patch.object(queue_state, "read", return_value=data))
        self.enterContext(mock.patch.object(writer_runs.writer_polls, "from_end"))
        domain, review = single_run.Run(self.root, "product"), single_run.Run(self.root, "product-review")
        command = writer_runs.register(auth, None, domain, SimpleNamespace(queue_record=json.dumps({"entry": "product", "phase": "domain"}), workspace="ws"))
        writer_runs.reserve(auth, domain, command)
        domain.update(session="author", workspace="ws", startRevision=base, launchIntent=command["id"], memberGeneration=0)
        writer_runs.started(auth, domain, command["id"], 123)
        writer_runs.ended(auth, domain, command["id"], 0)
        again = ["review", review.name, "--brief", entry["copy"], "--domain-run", domain.name, "--workspace", "ws", "--queue-leg",
                 "--queue-record", json.dumps({"entry": entry["name"], "phase": "review"})]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(single_run.main(again, root=self.root), 0)
        with auth.ledger() as ledger:
            ticket = ledger.command(json.loads(out.getvalue())["legCommand"])
        chosen = ticket["payload"]["review"]
        self.assertTrue(writer_runs.reserve(auth, review, ticket, self.ws))
        review.update(session="stopped", workspace="ws", cycles=3, launchIntent=ticket["id"], memberGeneration=0, legs=[{}],
                      review={"head": chosen["head"], "base": chosen["base"], "domainRun": domain.name}, queue={"entry": "product", "phase": "review"})
        writer_runs.started(auth, review, ticket["id"], 456)
        for kind, cycle, more in (("cycle-start", 1, {}), ("decided", 1, {"committed": "yes"}), ("cycle-start", 2, {})):
            brief_queue.conductor.append_event(review.dir, type=kind, cycle=cycle, **more)
        (self.ws / "round-one.txt").write_text("a fix\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Round one"], cwd=self.ws, check=True, capture_output=True)
        head, = single_run.run_common.working_parents(self.ws)
        entry.update(state="review", runs={"domain": domain.name, "review": review.name}, done=["domain-start", "review-start"],
                     deadLetter={"blocker": {"kind": "policy", "policy": "provider-filter-stop", "stage": "review", "why": "made up"}})
        queue_state.flag_session(data, "stopped", entry="product", why="made up", at="then")
        with self.assertRaisesRegex(brief_queue.Problem, "does not fit the queue"):
            brief_queue.stopped_review(self.root, data, entry)  # its leg has not ended yet
        writer_runs.ended(auth, review, ticket["id"], 1)
        ended = brief_queue.stopped_review(self.root, data, entry)
        self.assertEqual((ended["finished"], ended["planned"], ended["base"], ended["head"]), (1, 3, chosen["head"], head))
        self.assertEqual(writer_runs.check_finished_review(auth, self.root, entry), chosen["head"], "which is all that the final pass asks")

        for command in (["review", review.name, "--queue-leg"], ["start", review.name, "--queue-leg"], ["start", "another", "--session", "stopped", "--prompt", "x", "--queue-leg"]):
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(single_run.main(command, root=self.root), 1, command)
            self.assertIn("never continued, retried or given to another model", said.getvalue(), command)
        fresh = ["review", "fresh", *again[2:]]
        by_hand = fresh[:fresh.index("--queue-record")] + ["--base", chosen["base"]]
        for released in (False, True):
            if released:
                del entry["deadLetter"]
                entry["history"] = [{"action": "review-ended", **ended, "by": "a person", "at": "then"}]
            for command in (fresh, by_hand):
                with contextlib.redirect_stderr(io.StringIO()) as said:
                    self.assertEqual(single_run.main(command, root=self.root), 1, command)
                self.assertIn("gets no other review", said.getvalue(), (released, command))
        with auth.ledger() as ledger:
            self.assertEqual(ledger.selected("run/" + review.name)["command"], ticket["id"], "no new leg is on record")
            self.assertIsNone(ledger.selected("run/fresh")["command"])
            self.assertIn("gets no other review", writer_runs.blocked(auth, ledger, single_run.Run(self.root, "older"), {**ticket, "aggregate": "run/" + review.name}),
                          "a ticket from before the stop is not launched")

    @cost("tool")
    def test_writer_runs_reserve_accepts_descendant_parent_only_for_review_phase(self):
        # Verify the descendant parent rule in writer_runs.reserve without resetting unlanded commits.
        expected = "a" * 40
        child = "b" * 40
        cmd = {"id": "cmd-1", "state": "recorded", "aggregate": "run/r",
               "payload": {"leg": "leg-1", "parent": expected, "phase": "review"}}
        answers, facts = [], []

        class FakeLedger:
            def __init__(self, current_cmd): self._cmd = current_cmd
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def transaction(self): return self
            def command(self, cid): return self._cmd
            def answer(self, *a): answers.append(a)
            def fact(self, *a): facts.append(a)

        class FakeAuthority:
            def __init__(self, is_anc, current_cmd):
                self._is_anc = is_anc
                self._cmd = current_cmd
            def lock(self): return contextlib.nullcontext()
            def ledger(self): return FakeLedger(self._cmd)
            def baseline(self): return {"repository": "repo"}
            def ancestor(self, a, b): return self._is_anc and a == expected and b == child

        run = single_run.Run(self.root, "r")
        with mock.patch.object(writer_runs, "blocked", return_value=None), \
                mock.patch.object(writer_runs.run_common, "working_parents", return_value=[child]), \
                mock.patch.object(writer_runs.queue_state, "read", return_value={"entries": []}):
            self.assertTrue(writer_runs.reserve(FakeAuthority(True, cmd), run, cmd, self.ws))
            self.assertEqual(len(answers), 1)
            with self.assertRaisesRegex(writer_runs.WriterError, "does not descend"):
                writer_runs.reserve(FakeAuthority(False, cmd), run, cmd, self.ws)
            # Non-review phases still require exact parent equality.
            cmd_domain = {**cmd, "payload": {**cmd["payload"], "phase": "domain"}}
            with self.assertRaisesRegex(writer_runs.WriterError, "parent changed"):
                writer_runs.reserve(FakeAuthority(True, cmd_domain), run, cmd_domain, self.ws)

    @cost("tool")
    def test_private_domain_run_continues_leg_two_with_unlanded_commits_and_reconciles_dead_legs(self):
        auth = Authority(self.root)
        base, = single_run.run_common.working_parents(self.root)
        c1, = single_run.run_common.working_parents(self.ws)
        auth.initialize(base, "multi-leg-review-test")
        entry = {"name": "product", "state": "domain", "runs": {"domain": "product"}, "done": ["domain-start"],
                 "settings": {"review": "gemini-4-neon"}, "copy": "llm-dlc/loops/product-brief.md"}
        entry["approvedBrief"] = writer_runs.freeze_entry(auth, self.root, entry)
        self.enterContext(mock.patch.object(queue_state, "read", return_value={"entries": [entry], "defaults": {}}))

        domain = single_run.Run(self.root, "product")
        qrec = json.dumps({"entry": "product", "phase": "domain", "watcherLanding": True})
        leg1_args = SimpleNamespace(queue_record=qrec, workspace="ws")
        cmd1 = writer_runs.register(auth, None, domain, leg1_args)
        writer_runs.reserve(auth, domain, cmd1)
        domain.update(
            session="dom-s1", workspace="ws", folder=str(self.ws), startRevision=base,
            launchIntent=cmd1["id"], memberGeneration=0,
            queue={"entry": "product", "phase": "domain", "watcherLanding": True},
            legs=[{"started": "2026-12-13T00:00:00Z", "base": "ch1"}],
        )
        # Simulate an OOM/SIGKILL'd domain leg: state stays "started" with a dead PID and no endedLegReceipt.
        writer_runs.started(auth, domain, cmd1["id"], 99999999)
        review = single_run.Run(self.root, "product-review")
        with auth.ledger() as ledger:
            blocked_cmd = {
                "id": "fake-rev-cmd", "aggregate": "run/product-review",
                "payload": {"entry": "product", "phase": "review", "memberGeneration": 0,
                            "parent": base, "brief": entry["approvedBrief"],
                            "review": {"domain": "product", "receipt": "r", "base": base, "head": c1, "workspace": "ws"}},
            }
            real_selected = ledger.selected
            with mock.patch.object(
                ledger,
                "selected",
                side_effect=lambda agg: {"command": "fake-rev-cmd", "generation": 0}
                if agg == "run/product-review"
                else real_selected(agg),
            ):
                reason = writer_runs.blocked(auth, ledger, review, blocked_cmd)
        self.assertIsInstance(reason, str)
        self.assertIn("completed domain leg", reason)

        # `writer_runs.stop` reconciles the confirmed-dead "started" leg to "completed" with endedLegReceipt.
        with mock.patch.object(writer_runs.writer_polls, "from_end"):
            self.assertEqual(writer_runs.stop(auth, domain), "completed")
        self.assertTrue(domain.read().get("endedLegReceipt"))

        # Advance canonical LINE while the private domain work stays unlanded at c1.
        (self.root / "metrics.txt").write_text("rendered\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Render metrics"], cwd=self.root, check=True, capture_output=True)
        tip, = single_run.run_common.working_parents(self.root)
        attempt = auth.request("metrics", base, tip)
        auth.admit(attempt["attempt"], lambda *_: {})
        self.assertEqual(auth.ref(writer_runs.LINE), tip)

        # Leg 2 of the private domain run preserves base as parent, pins privateHead=c1, and reuses empty qualification.
        leg2_args = SimpleNamespace(
            queue_record=None, workspace="ws", brief=None, prompt=None, prompt_file=None,
            continue_file=None, session=None, compact_first=False, memory=None,
            cycles=None, no_verification=True, verification=False, model=None, effort=None,
            client=None, verdict_wait=None, summary_interval=None, change_plan=None,
            compact_at=None,
        )
        setattr(leg2_args, "continue", None)
        with mock.patch.object(writer_runs, "parent_check", side_effect=AssertionError("should reuse qualification")):
            cmd2 = writer_runs.register(auth, None, domain, leg2_args)
        self.assertEqual(cmd2["payload"]["parent"], base)
        self.assertEqual(cmd2["payload"]["privateHead"], c1)
        # Exercise single_run._start directly (workspace_folder + ticket parent check + writer_runs.reserve).
        with (mock.patch.object(single_run, "ready_start_workspace", return_value=None),
              mock.patch.object(single_run, "start_client", return_value=("claude", {"model": "fixture"})),
              mock.patch.object(single_run.run_common, "detached", return_value=99999998),
              mock.patch.object(writer_runs, "process_identity", return_value={"boot": "b", "startTicks": 1}),
              contextlib.redirect_stdout(io.StringIO())):
            rc_leg2 = single_run._start(domain, leg2_args, ticket=(auth, cmd2))
        self.assertEqual(rc_leg2, 0)
        self.assertEqual(domain.read()["startRevision"], base)
        self.assertEqual(single_run.run_common.working_parents(self.ws), [c1])

        # Commit leg 2's private commit c2 on top of c1 and end leg 2.
        (self.ws / "widget.txt").write_text("v3\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Implement widget v3"], cwd=self.ws, check=True, capture_output=True)
        c2, = single_run.run_common.working_parents(self.ws)
        with mock.patch.object(writer_runs.writer_polls, "from_end"):
            writer_runs.ended(auth, domain, cmd2["id"], 0)
        ended = domain.read()["endedLegReceipt"]
        domain.update(endedLegReceipt=None)
        self.assertEqual(writer_runs.stop(auth, domain), "completed")
        self.assertEqual(domain.read()["endedLegReceipt"], ended)

        # Review pins original base..c2 (covering both leg 1 and leg 2) without redundantly re-running parent_check.
        with (mock.patch.object(writer_runs, "parent_check", side_effect=AssertionError("should reuse qualification")),
              contextlib.redirect_stdout(io.StringIO()) as out):
            rc = single_run.main(
                ["review", review.name, "--brief", entry["copy"], "--domain-run", domain.name,
                 "--workspace", "ws", "--queue-leg", "--queue-record",
                 json.dumps({"entry": entry["name"], "phase": "review"})],
                root=self.root,
            )
        self.assertEqual(rc, 0)
        rev_cmd_id = json.loads(out.getvalue())["legCommand"]
        with auth.ledger() as ledger:
            rev_cmd = ledger.command(rev_cmd_id)
        self.assertEqual(rev_cmd["payload"]["parent"], base)
        self.assertEqual(rev_cmd["payload"]["review"]["head"], c2)

        # Reserve -> launch_unknown -> reconciled cleanly via `writer_runs.stop` so review can retry or be waived.
        self.assertTrue(writer_runs.reserve(auth, review, rev_cmd, self.ws))
        # _start persisted a session but the child never acknowledged this launch.
        review.update(session="unstarted", launchIntent=rev_cmd_id, legs=[{"started": "fixture"}],
                      review={"domainRun": domain.name})
        self.assertEqual(writer_runs.drive(None, auth, rev_cmd)["state"], "launch_unknown")
        self.assertEqual(writer_runs.stop(auth, review), "cancelled")
        self.assertEqual(brief_queue.run_state(self.root, review.name), "none")
        self.assertEqual(review.read()["legs"][-1]["cancelledLaunch"], rev_cmd_id)
        with auth.ledger() as ledger:
            self.assertEqual(ledger.command(rev_cmd_id)["state"], "cancelled")
        review.update(launchIntent="next")
        with self.assertRaisesRegex(single_run.Problem, "superseded"):
            single_run.cmd_loop(review, rev_cmd_id)

    @cost("tool")
    def test_check_owners_batches_for_each_ref_and_land_rejects_multi_parent_workspace(self):
        auth = Authority(self.root)
        base, = single_run.run_common.working_parents(self.root)
        c1, = single_run.run_common.working_parents(self.ws)
        auth.initialize(base, "batch-owner-test")
        owner = {"workspace": "ws", "domain": "product", "entry": "product", "generation": 0}
        auth.request("private-c1", base, c1, phase=owner)
        (self.ws / "widget.txt").write_text("v3\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Commit 2"], cwd=self.ws, check=True, capture_output=True)
        (self.ws / "widget.txt").write_text("v4\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Commit 3"], cwd=self.ws, check=True, capture_output=True)
        c3, = single_run.run_common.working_parents(self.ws)

        real_call = auth.call
        for_each_calls = []

        def spy_call(*args):
            if args and args[0] == "for-each-ref":
                for_each_calls.append(args)
            return real_call(*args)

        with mock.patch.object(auth, "call", side_effect=spy_call):
            with self.assertRaisesRegex(WriterError, "reserved"):
                check_owners(auth, base, c3)
            self.assertEqual(len(for_each_calls), 1, "check_owners should batch for-each-ref across all commits")
            for_each_calls.clear()
            check_owners(auth, base, c3, owner)
            self.assertEqual(len(for_each_calls), 1)

        from factory.older import sync
        domain = single_run.Run(self.root, "product")
        services = SimpleNamespace(repo=SimpleNamespace(REPO=self.root))
        with (mock.patch.object(sync, "services", return_value=services),
              mock.patch.object(writer_workspace.run_common, "working_parents", return_value=[c1, c3])):
            with self.assertRaisesRegex(single_run.run_common.Problem, "has 2 parents"):
                writer_workspace.land(domain, "ws", None, auth)


@cost("tool")
def landing_has(root, commit):
    return subprocess.run(["jj", "log", "--no-graph", "-r", f"{commit} & ::@", "-T", "commit_id"], cwd=root, capture_output=True, text=True).stdout == commit


class BriefQueueReviewFlowTest(unittest.TestCase):
    """End-to-end pre-landing review flows in a real jj repository with the stand-in client."""

    setUp_runs = test_single_run.SingleRunFixture.prepare_run
    jj = test_single_run.SingleRunTest.jj
    end = test_single_run.SingleRunTest.end
    tool = test_single_run.SingleRunTest.tool
    calls = test_single_run.SingleRunTest.calls
    prompts = test_single_run.SingleRunTest.prompts
    run_dir = test_single_run.SingleRunTest.run_dir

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

    wait = test_single_run.SingleRunTest.wait

    def finish(self, run):
        self.wait(run)
        self.tool("answer", run, "stop", "--reason", "Its outcome is reached.")
        self.wait(run, kind="ended")

    def setUp(self):
        self.setUp_runs()
        loops = self.root / "llm-dlc/loops"
        loops.mkdir(parents=True)
        for name in ("setup-agent-template.md", "domain-prompt-aspirational.md",
                     "domain-prompt-aspirational-product.md", "review-agent-template.md", "brief-kinds.json"):
            shutil.copy(TOOLS.parent / "loops" / name, loops / name)
        # Configure product kind in this temp repo to use the stand-in claude client so we exercise real loops,
        # real workspaces, real landing, and real session persistence without invoking a real model.
        kinds = json.loads((loops / "brief-kinds.json").read_text())
        kinds["kinds"]["product"]["settings"].update({
            "client": "claude", "model": "claude-fable-5-2", "effort": "high",
            "reviewClient": "claude", "review": "claude-fable-5-2", "reviewEffort": "high",
            "reviewSession": "previous", "reviewCycles": "1", "reviewHandover": "compact", "reviewCompactAt": "450k",
        })
        (loops / "brief-kinds.json").write_text(json.dumps(kinds, indent=2) + "\n")
        (self.root / "llm-dlc/tools/sync.py").write_text(
            "import subprocess, sys\n"
            "args = sys.argv[1:]\n"
            "if args[:1] == ['commit']:\n"
            "    sys.exit(subprocess.run(['jj', '--quiet', 'commit', '-m', args[args.index('-m') + 1]]).returncode)\n"
            "if args == ['check', '--trace-inputs', '--json']:\n"
            "    print('{\"counts\": {\"present\": 0, \"adopted\": 0, \"missing\": 0}, \"logs\": [], \"problems\": []}')\n")
        self.jj("describe", "-m", "The templates and kinds")
        self.jj("new")
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.analysis = self.home / "code/scripts/analysis"
        self.analysis.mkdir(parents=True)
        self.checkpoints = []
        patches = [
            mock.patch.dict(os.environ, {"HOME": str(self.home), "STANDIN_MODES": "commit"}),
            mock.patch.object(brief_queue, "commit", self.commit),
            mock.patch.object(brief_queue, "checkpoint", lambda root: self.checkpoints.append(1) or {"checkpoint": "made up"}),
            mock.patch.object(brief_queue, "pruned", lambda root: {"removed": [], "kept": [], "bytes": 0}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.data("defaults", "memory=none", "workspace=ws")

    def _ws(self, name="ws") -> Path:
        return test_single_run.single_run.run_common.workspaces(self.root)[name]

    @cost("tool")
    def test_product_briefs_run_persistent_review_fixer_land_once_and_mirror_notes(self):
        ext1 = self.analysis / "prod-one.md"
        ext2 = self.analysis / "prod-two.md"
        ext1.write_text("# Product One\n\nBuild feature one.\n")
        ext2.write_text("# Product Two\n\nBuild feature two.\n")
        self.data("add", ext1, "kind=product")
        self.data("add", ext2, "kind=product")

        # 1. Start prod-one domain run, commit unlanded work in ws, and finish it.
        out = self.data("next")
        self.assertEqual((out["brief"], out["started"]), ("prod-one", "prod-one"))
        self.finish("prod-one")
        ws = self._ws()
        (ws / "feature1.txt").write_text("initial\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Add feature 1"], cwd=ws, check=True, capture_output=True)

        # 2. `next --finished` starts the pre-landing review phase in the SAME unlanded workspace (does NOT land yet).
        out = self.data("next", "--finished")
        self.assertEqual((out["brief"], out["started"], out["phase"]), ("prod-one", "prod-one-review", "review"))
        self.assertEqual(len(self.checkpoints), 0, "not landed or checkpointed before review finishes")
        self.assertTrue((ws / "feature1.txt").is_file(), "review works on top of the unlanded domain commits")
        rev1_record = json.loads((self.run_dir("prod-one-review") / "watch.json").read_text())
        self.assertEqual(rev1_record["cycles"], 1)
        rev1_session = rev1_record["session"]
        domain = single_run.Run(self.root, "prod-one").read()
        dom1_session = domain["session"]
        self.assertNotEqual(rev1_session, dom1_session, "review session is kept separate from domain session")

        # With reviewCycles=1, the fixer runs its single cycle and exits on its own without waiting for a verdict.
        self.wait("prod-one-review", kind="ended")
        review_prompt = [p for p in self.prompts() if "FIXER / REVIEW AGENT" in p][0]
        self.assertIn("Add feature 1", review_prompt)
        self.assertIn("## Review & Fixer Notes", review_prompt)
        self.assertEqual(self.data("next")["stopped"], "prod-one-review")

        # Fixer applies a confident fix and updates the repo brief with `## Review & Fixer Notes`.
        (ws / "feature1.txt").write_text("initial + fixer fix\n")
        repo_brief = ws / "llm-dlc/loops/prod-one.md"
        repo_brief.write_text(repo_brief.read_text() + "\n## Review & Fixer Notes\n\n- **Fixes applied:** Hardened feature1.\n- **Notes / follow-ups:** None.\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Fixer hardening and notes"], cwd=ws, check=True, capture_output=True)

        # 3. The original domain conversation returns for one turn on the exact reviewer delta.
        review_head, = single_run.run_common.working_parents(ws)
        out = self.data("next", "--finished", "prod-one-review")
        self.assertEqual((out["started"], out["phase"]), ("prod-one-final", "final"))
        self.assertFalse(self.checkpoints)
        self.assertFalse((self.root / "feature1.txt").exists())
        self.wait("prod-one-final", kind="ended")
        final = single_run.Run(self.root, "prod-one-final").read()
        for key in ("client", "model", "effort", "session", "workspace"):
            self.assertEqual(final[key], domain[key], key)
        self.assertEqual(final["cycles"], 1)
        pin = final["queue"]["finalReview"]
        self.assertEqual((pin["base"], pin["head"]), (rev1_record["review"]["head"], review_head))
        work = [call for call in self.calls() if call.get("work")][-1]
        args = work["args"]
        self.assertEqual(args[args.index("--resume") + 1], dom1_session)
        self.assertEqual(Path(work["cwd"]), ws)
        for token in (pin["base"], pin["head"], "llm-dlc/loops/prod-one.md", "## Review & Fixer Notes"):
            self.assertIn(token, args[args.index("-p") + 1])
        self.assertEqual(single_run.run_common.working_parents(ws), [final["loop"]["finalHead"]])
        self.assertNotEqual(final["loop"]["finalHead"], review_head)
        self.assertEqual(self.data("next")["stopped"], "prod-one-final")

        # 4. One landing brings all three commits, mirrors notes, checkpoints and starts prod-two.
        out = self.data("next", "--finished", "prod-one-final")
        self.assertEqual(out["done"], ["prod-one"])
        self.assertEqual(out["steps"], ["prod-one: domain-land", "prod-one: checkpoint", "prod-one: cleanup"])
        self.assertEqual((out["brief"], out["started"]), ("prod-two", "prod-two"))
        self.assertEqual((self.root / "feature1.txt").read_text(), "initial + fixer fix\n")
        self.assertTrue((self.root / "work.txt").read_text().startswith("turn 3 at "))
        self.assertEqual(len(self.checkpoints), 1)
        self.assertIn("## Review & Fixer Notes", (self.root / "llm-dlc/loops/prod-one.md").read_text())
        self.assertIn("Hardened feature1.", ext1.read_text(), "review notes mirrored back to external source brief")
        self.assertTrue(any("mirrored" in line for line in out.get("forTheUser") or []))
        landing = single_run.Run(self.root, "prod-one").read()["landed"]
        self.assertTrue(landing)
        for run in ("prod-one-review", "prod-one-final"):
            self.assertEqual(single_run.Run(self.root, run).read()["landed"], landing)

        # 5. The next review continues its own persistent session.
        self.finish("prod-two")
        ws = self._ws()
        (ws / "feature2.txt").write_text("two\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Add feature 2"], cwd=ws, check=True, capture_output=True)
        # Drop the queue acknowledgement after the second controller has actually started.
        with mock.patch.object(brief_queue, "_accept_review", side_effect=RuntimeError("queue interrupted")):
            with self.assertRaisesRegex(RuntimeError, "queue interrupted"):
                self.data("next", "--finished")
        self.wait("prod-two-review", kind="ended")
        with (mock.patch.object(brief_queue, "launch_review", side_effect=AssertionError("second launch")),
              mock.patch.object(brief_queue, "review_handover", side_effect=AssertionError("measured again"))):
            out2 = self.data("next", "--finished")
        self.assertTrue(out2["recovered"])
        self.assertEqual((out2["brief"], out2["started"]), ("prod-two", "prod-two-review"))
        rev2_record = json.loads((self.run_dir("prod-two-review") / "watch.json").read_text())
        self.assertEqual(rev2_record["session"], rev1_session, "second product brief reuses persistent review session")
        self.assertEqual(out2["handover"], rev2_record["queue"]["launchHandover"])
        starts = [r for r in queue_state.journal_rows(self.root)
                  if r["action"] == "start" and r.get("run") == "prod-two-review"]
        self.assertEqual(len(starts), 1)
        self.assertEqual((starts[0]["session"], starts[0]["handover"]), (rev1_session, out2["handover"]))
        self.assertEqual(starts[0]["ranWith"]["phase"], "review")

    @cost("tool")
    def test_no_review_flag_skips_the_review_phase(self):
        b_skip = self.analysis / "skip-me.md"
        b_skip.write_text("# Skip Review\n\nDirect land.\n")
        self.data("add", b_skip, "kind=product", "--no-review")
        self.data("next")
        self.finish("skip-me")
        ws = self._ws()
        (ws / "direct.txt").write_text("ok\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Direct work"], cwd=ws, check=True, capture_output=True)
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["skip-me"])
        self.assertEqual(out["steps"], ["skip-me: domain-land", "skip-me: checkpoint", "skip-me: cleanup"])
        self.assertFalse(self.run_dir("skip-me-review").exists())
        self.assertFalse(self.run_dir("skip-me-final").exists())

    @cost("tool")
    def test_review_start_failure_waits_for_a_reasoned_waiver(self):
        b = self.analysis / "fail-start.md"
        b.write_text("# Launch Failure Test\n\nWait for the watcher.\n")
        self.data("add", b, "kind=product")
        self.data("next")
        self.finish("fail-start")
        ws = self._ws()
        (ws / "good.txt").write_text("solid work\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Solid work"], cwd=ws, check=True, capture_output=True)

        real_run_tool = brief_queue.run_tool

        def fail_only_review(root, *args):
            if args and args[0] == "review":
                raise brief_queue.Problem("agy unavailable on this host")
            return real_run_tool(root, *args)

        with mock.patch.object(brief_queue, "run_tool", fail_only_review):
            out = self.data("next", "--finished")
        self.assertEqual(out["reviewPending"], "fail-start")
        self.assertNotIn("fail-start: review-start", out["steps"])
        self.assertFalse((self.root / "good.txt").exists())
        self.assertNotEqual(self.queue("waive-review", "fail-start", "--reason", " ", ok=False)[0], 0)
        self.data("waive-review", "fail-start", "--reason", "review client is offline")
        (ws / "good.txt").write_text("updated work\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Work after waiver"], cwd=ws, check=True, capture_output=True)
        self.assertIn("reviewPending", self.data("next", "--finished", "fail-start"))
        self.data("waive-review", "fail-start", "--reason", "still offline")
        out = self.data("next", "--finished", "fail-start")
        self.assertEqual(out["done"], ["fail-start"])
        self.assertEqual((self.root / "good.txt").read_text(), "updated work\n")
        self.assertFalse(self.run_dir("fail-start-final").exists())
        self.assertTrue(any("review waived" in line and "offline" in line for line in out.get("forTheUser") or []))

    @cost("tool")
    def test_review_crash_with_uncommitted_files_and_nonzero_status_still_lands_cleanly(self):
        b = self.analysis / "dirty-fixer.md"
        b.write_text("# Dirty Fixer Test\n\nMust recover and land.\n")
        self.data("add", b, "kind=product")
        self.data("next")
        self.finish("dirty-fixer")
        ws = self._ws()
        (ws / "clean.txt").write_text("from domain\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Domain commit"], cwd=ws, check=True, capture_output=True)

        out = self.data("next", "--finished")
        self.assertEqual(out["started"], "dirty-fixer-review")
        self.wait("dirty-fixer-review", kind="ended")
        # Simulate a fixer crash: non-zero exit status + uncommitted edit left in ws.
        single_run.Run(self.root, "dirty-fixer-review").update(
            loop={"pid": 0, "ended": "2026-12-12T00:00:00Z", "status": 1},
        )
        (ws / "clean.txt").write_text("half-written fixer edit\n")

        out = self.data("next", "--finished")
        self.assertEqual(out["started"], "dirty-fixer-final")
        self.assertEqual((ws / "clean.txt").read_text(), "from domain\n")
        saved_diff = self.run_dir("dirty-fixer-review") / "uncommitted-from-review.diff"
        self.assertTrue(saved_diff.is_file(), "partial uncommitted diff preserved in review run dir")
        self.assertIn("half-written fixer edit", saved_diff.read_text())
        self.wait("dirty-fixer-final", kind="ended")
        partial = ws / "left.txt"
        partial.write_text("unfinished domain follow-up\n")
        out = self.data("next", "--finished")
        self.assertEqual(out.get("finalPending"), "dirty-fixer-final", out)
        self.assertEqual(partial.read_text(), "unfinished domain follow-up\n")
        self.assertIn("half-written fixer edit", saved_diff.read_text())
        self.assertFalse(self.checkpoints)
        partial.unlink()
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["dirty-fixer"])
        self.assertEqual((self.root / "clean.txt").read_text(), "from domain\n")
        self.assertTrue(any("pre-landing review warning" in line and "uncommitted" in line for line in out.get("forTheUser") or []))

    @cost("tool")
    def test_a_review_that_a_filter_stopped_in_round_two_is_ended_by_a_person_and_lands(self):
        b = self.analysis / "stopped-review.md"
        b.write_text("# Stopped Review\n\nIts review is stopped and ended.\n")
        self.data("add", b, "kind=product", "cycles=1", "reviewCycles=3")
        self.data("next")
        self.wait("stopped-review", kind="ended")
        ws, name = self._ws(), "stopped-review-review"
        # Round 1 commits. The provider stops round 2, which leaves an edit.
        with mock.patch.dict(os.environ, STANDIN_MODES="commit,commit,wait", STANDIN_GO=str(self.tmp / "never")):
            self.assertEqual(self.data("next", "--finished")["started"], name)
            self.assertEqual(self.wait(name)["kind"], "question")
            self.tool("answer", name, "continue", "--reason", "another round")
            test_single_run.SingleRunTest.under_way(self, name, cycle=2)
            self.tool("stop", name, "--now")
        self.wait(name, kind="ended")
        run = single_run.Run(self.root, name)
        run.update(loop={**run.read()["loop"], "status": 1})
        round_one = single_run.run_common.working_parents(ws)
        (ws / "work.txt").write_text("half of round two\n")
        session, turns = run.read()["session"], len(self.calls())
        self.data("hold", "stopped-review", "--policy", "provider-filter-stop", "--reason", "a filter stopped round 2 of 3")
        end = ("release", "stopped-review", "--end-review", "--reason", "an exception for this brief")
        self.assertIn("a person's call", self.queue(*end, ok=False)[2])
        with (mock.patch.object(single_run, "person_at_terminal", lambda: True),
              mock.patch.object(brief_queue.person, "actor", lambda: {"kind": "person", "known": "terminal"})):
            ended = self.data(*end)["reviewEnded"]
        self.assertEqual((ended["finished"], ended["planned"], [ended["head"]]), (1, 3, round_one))

        # Neither by hand nor through the queue does the stopped session go on.
        self.assertIn("never continued", self.tool("start", name, ok=False)[2])
        self.assertIn("never continued", self.data("next")["next"])
        copy = brief_queue.read(self.root)["entries"][0]["copy"]
        for domain in ("stopped-review", "made-up"):  # nor does anybody else review the work
            self.assertIn("gets no other review", self.tool("review", "fresh", "--brief", copy, "--domain-run", domain, "--workspace", "ws", "--base", ended["base"],
                                                            "--client", "claude", "--model", "claude-fable-5-2", "--effort", "high", ok=False)[2], domain)
        self.assertEqual(len(self.calls()), turns)

        out = self.data("next", "--finished", name)
        self.assertEqual(out["started"], "stopped-review-final")
        self.wait("stopped-review-final", kind="ended")
        final = single_run.Run(self.root, "stopped-review-final").read()
        self.assertEqual(final["session"], single_run.Run(self.root, "stopped-review").read()["session"], "the author, not the stopped reviewer")
        self.assertIn("half of round two", (run.dir / "uncommitted-from-review.diff").read_text())
        self.assertTrue(any("rounds 2 to 3 never finished" in prompt for prompt in self.prompts()), "its author reads that rounds are missing")
        out = self.data("next", "--finished", "stopped-review-final")
        self.assertEqual(out["done"], ["stopped-review"])
        self.assertTrue(any("ended the review there" in line for line in out["forTheUser"]), out["forTheUser"])
        self.assertTrue(landing_has(self.root, round_one[0]))
        entry = brief_queue.read(self.root)["entries"][0]
        self.assertEqual([row["action"] for row in entry["history"] if row["action"] in ("dead-lettered", "unblocked", "review-ended")], ["dead-lettered", "unblocked", "review-ended"])
        self.assertIn(session, brief_queue.read(self.root)["flaggedSessions"])

    @cost("tool")
    def test_hold_respects_running_domain_and_pauses_at_review_start_then_resumes(self):
        b = self.analysis / "held-work.md"
        b.write_text("# Held Work\n\nCheck hold behavior.\n")
        self.data("add", b, "kind=product")
        self.data("next")
        self.data("hold", "--reason", "operator pause")
        # While domain is running, `next` still reports underWay (not prematurely heldAt review-start).
        self.assertEqual(self.data("next")["underWay"], "held-work")
        self.finish("held-work")
        ws = self._ws()
        (ws / "held.txt").write_text("done\n")
        subprocess.run(["jj", "--quiet", "commit", "-m", "Held work"], cwd=ws, check=True, capture_output=True)
        # Domain finished while held -> holds cleanly at review-start without starting fixer.
        out = self.data("next", "--finished")
        self.assertEqual(out.get("heldAt"), "review-start")
        self.assertFalse(self.run_dir("held-work-review").exists())
        # The watcher may pause again before the final turn, which may need no further edits.
        with mock.patch.dict(os.environ, STANDIN_MODES="idle"):
            self.data("resume")
            out2 = self.data("next", "--finished")
            self.assertEqual((out2["brief"], out2["started"]), ("held-work", "held-work-review"))
            self.wait("held-work-review", kind="ended")
            # A substantive change to the brief itself still counts, even when bundled with notes.
            copy = ws / "llm-dlc/loops/held-work.md"
            copy.write_text(run_record.with_review_notes(copy.read_text() + "\nKeep the regression test.\n",
                                                         "## Review & Fixer Notes\n\nFixed an omission."))
            self.jj("commit", "-m", "Correct brief and record review", cwd=ws)
            after_review = single_run.run_common.working_parents(ws)
            self.data("hold", "--reason", "pause before final")
            self.assertEqual(self.data("next", "--finished").get("heldAt"), "final-start")
            self.assertFalse(self.run_dir("held-work-final").exists())
            self.assertFalse(self.checkpoints)
            self.data("resume")
            self.assertEqual(self.data("next", "--finished")["started"], "held-work-final")
            self.wait("held-work-final", kind="ended")
        self.assertEqual(single_run.run_common.working_parents(ws), after_review)
        self.assertEqual(self.data("next", "--finished")["done"], ["held-work"])
        self.assertEqual(len(self.checkpoints), 1)
        self.assertIn("Keep the regression test.", (self.root / "llm-dlc/loops/held-work.md").read_text())

    @cost("tool")
    def test_a_hold_planned_after_one_brief_lets_the_one_beside_it_through_review_and_landing(self):
        for name, workspace, *options in (("named", "ws", "--no-review"), ("beside", "ws-2"), ("later", "ws")):
            brief = self.analysis / f"{name}.md"
            brief.write_text(f"# The thing {name}\n")
            self.data("add", brief, "kind=product", "cycles=1", f"workspace={workspace}", *options)
        with mock.patch.dict(os.environ, STANDIN_MODES="idle"):   # each agent leaves what is written here, and a review finds nothing
            out = self.data("next")
            self.assertEqual((out["started"], [row["started"] for row in out["others"]]), ("named", ["beside"]))
            self.assertEqual(self.data("hold", "--after", "named")["plannedHold"]["goesOn"], ["beside"])
            for name, workspace in (("named", "ws"), ("beside", "ws-2")):
                self.wait(name, kind="ended")
                (self._ws(workspace) / f"{name}.txt").write_text(name)
                self.jj("commit", "-m", f"The work of {name}", cwd=self._ws(workspace))
            out = self.data("next", "--finished", "named")
            self.assertEqual((out["done"], out["heldAfter"]), (["named"], "named"))
            out = self.data("next", "--finished", "beside")
            self.assertEqual((out["brief"], out["started"], out["others"][0]["heldAt"]), ("beside", "beside-review", "domain-start"))
            self.wait("beside-review", kind="ended")
            out = self.data("next", "--finished", "beside-review")
            self.assertEqual((out["done"], out["brief"], out["heldAt"]), (["beside"], "later", "domain-start"))
        self.assertEqual([(self.root / f"{name}.txt").read_text() for name in ("named", "beside")], ["named", "beside"])
        self.assertEqual(len(self.checkpoints), 2)
        self.assertFalse(self.run_dir("later").exists())

    def _review(self, name, mode):
        brief = self.analysis / f"{name}.md"
        brief.write_text("# A product change\n\nExercise the handover.\n")
        self.data("add", brief, "kind=product", "cycles=1")
        self.data("next")
        self.wait(name, kind="ended")
        with mock.patch.dict(os.environ, STANDIN_MODES=mode):
            self.assertEqual(self.data("next", "--finished")["started"], f"{name}-review")
            self.wait(f"{name}-review", kind="ended")
        return self._ws()

    @cost("tool")
    def test_a_reviewer_with_no_commit_leaves_no_final_pass_even_on_crash(self):
        ws = self._review("no-commit", "idle")
        run = single_run.Run(self.root, "no-commit-review")
        run.update(loop={**run.read()["loop"], "status": 1})
        (ws / "left.txt").write_text("partial review\n")
        self.data("hold", "--reason", "no new starts")
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["no-commit"])
        self.assertFalse(self.run_dir("no-commit-final").exists())
        self.assertFalse((self.root / "left.txt").exists())
        self.assertIn("partial review", (run.dir / "uncommitted-from-review.diff").read_text())

    @cost("tool")
    def test_a_notes_only_review_mirrors_the_notes_without_a_final_turn(self):
        ws = self._review("notes-only", "idle")
        brief = ws / "llm-dlc/loops/notes-only.md"
        brief.write_text(run_record.with_review_notes(brief.read_text(), "## Review & Fixer Notes\n\nLooks good."))
        self.jj("commit", "-m", "Record review notes", cwd=ws)
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["notes-only"])
        self.assertFalse(self.run_dir("notes-only-final").exists())
        self.assertIn("Looks good.", (self.analysis / "notes-only.md").read_text())

    @cost("tool")
    def test_lost_domain_session_warns_and_lands_without_a_replacement(self):
        ws = self._review("lost-session", "commit")
        session = single_run.Run(self.root, "lost-session").read()["session"]
        single_run.run_common.transcript(ws, session).unlink()
        count = len(self.calls())
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["lost-session"])
        self.assertEqual(len(self.calls()), count)
        self.assertTrue((self.root / "work.txt").read_text().startswith("turn 2 at "))
        self.assertTrue(any("final" in line.lower() and "session" in line.lower() for line in out["forTheUser"]), out)

    @cost("tool")
    def test_failed_final_turn_lands_clean_commits_and_warns(self):
        self._review("final-error", "commit")
        self.assertEqual(self.data("next", "--finished")["started"], "final-error-final")
        self.wait("final-error-final", kind="ended")
        final = single_run.Run(self.root, "final-error-final")
        final.update(loop={**final.read()["loop"], "status": 1})
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["final-error"])
        self.assertTrue((self.root / "work.txt").read_text().startswith("turn 3 at "))
        self.assertTrue(any("final" in line.lower() and "warning" in line.lower() for line in out["forTheUser"]), out)

    @cost("tool")
    def test_partial_final_changes_are_saved_apart_from_the_landed_commits(self):
        self._review("unfinished-final", "commit")
        with mock.patch.dict(os.environ, STANDIN_MODES="leave"):
            self.assertEqual(self.data("next", "--finished")["started"], "unfinished-final-final")
            self.wait("unfinished-final-final", kind="ended")
        final = single_run.Run(self.root, "unfinished-final-final")
        snapshot = final.read()["loop"]["finalDirty"]
        self.assertRegex(snapshot, r"^[0-9a-f]{40}$")
        # Both non-zero status and partial dirty edits are reported together, and retrying _finish_final
        # after a failed landing preserves the saved diff/snapshot reason without duplicating journal rows.
        final.update(loop={**final.read()["loop"], "status": 1})
        with brief_queue.locked(self.root) as qdata:
            entry = next(e for e in qdata["entries"] if e["name"] == "unfinished-final")
            self.assertIsNone(brief_queue._finish_final(self.root, entry, final.name))
            first_note = dict(entry["finalNote"])
            self.assertIn("stopped early or failed", first_note["reason"])
            self.assertIn(snapshot, first_note["reason"])
            warn_count = sum(1 for row in queue_state.journal_rows(self.root) if row.get("action") == "final-warning")
            self.assertIsNone(brief_queue._finish_final(self.root, entry, final.name))
            self.assertEqual(entry["finalNote"], first_note)
            self.assertEqual(sum(1 for row in queue_state.journal_rows(self.root) if row.get("action") == "final-warning"), warn_count)
        # An empty exception reason never emits an empty `why` to the journal.
        from factory.briefs import queue_history
        dummy = {"name": "empty-why"}
        with mock.patch.object(brief_queue, "log") as logged:
            note = brief_queue._final_note(self.root, dummy, "pending", final.name, "")
        self.assertTrue(note["reason"].strip())
        queue_history.observation({"time": "2026-12-15T00:00:00Z", "action": "final-pending", "name": "empty-why",
                                   "run": final.name, "why": logged.call_args.kwargs["why"]})
        out = self.data("next", "--finished")
        self.assertEqual(out["done"], ["unfinished-final"])
        self.assertFalse((self.root / "left.txt").exists())
        self.assertTrue((self.root / "work.txt").read_text().startswith("turn 2 at "))
        self.assertIn("not committed", (final.dir / "uncommitted-from-final.diff").read_text())
        self.assertEqual(self.jj("file", "show", "-r", snapshot, "left.txt"), "not committed\n")
        self.assertTrue(any("uncommitted" in line and "stopped early" in line for line in out["forTheUser"]), out)

    @cost("tool")
    def test_dirty_zero_commit_workspace_midrun_review_none_and_waiver_while_held(self):
        b = self.analysis / "edge-review.md"
        b.write_text("# Edge Review Test\n\nCheck dirty guard, mid-run review=none, and waived landing under hold.\n")
        self.data("add", b, "kind=product")
        self.data("next")
        self.finish("edge-review")
        ws = self._ws()

        # 1. Domain edited a file without committing (0 commits ahead of line): must NOT skip review!
        (ws / "uncommitted.txt").write_text("unsaved work\n")
        out = self.data("next", "--finished")
        self.assertEqual(out.get("reviewPending"), "edge-review")
        self.assertIn("uncommitted.txt", out.get("reason", ""))
        self.assertNotIn("edge-review: review-start", out.get("steps", []))

        # Waiving while uncommitted edits remain must be refused.
        rc, _, err = self.queue("waive-review", "edge-review", "--reason", "try dirty waiver", ok=False)
        self.assertNotEqual(rc, 0)
        self.assertIn("uncommitted edits", err)

        # Direct `set ENTRY review=none` is refused while watcherLanding domain run is active.
        rc_set, _, err_set = self.queue("set", "edge-review", "review=none", ok=False)
        self.assertNotEqual(rc_set, 0)
        self.assertIn("waive-review", err_set)

        # Commit the edit cleanly.
        subprocess.run(["jj", "--quiet", "commit", "-m", "Commit domain edit"], cwd=ws, check=True, capture_output=True)

        # 2. Indirect kind default `review=none` mid-run keeps review-start required instead of wedging domain-land.
        # This is the operator changing defaults in the temporary queue. A
        # feature loop running the tests must not supply the fixture's role.
        with mock.patch.object(brief_queue.run_common, "enclosing_loop", return_value=None):
            self.data("defaults", "--kind", "product", "review=none")
        out2 = self.data("next", "--finished")
        self.assertEqual(out2.get("reviewPending"), "edge-review")
        self.assertIn("disabled after domain-start", out2.get("reason", ""))

        # 3. Waive review, hold the queue, and confirm waived landing still proceeds cleanly while held.
        self.data("waive-review", "edge-review", "--reason", "operator waived after disabling kind default")
        self.data("hold", "--reason", "pause new starts")
        out3 = self.data("next", "--finished", "edge-review")
        self.assertEqual(out3["done"], ["edge-review"])
        self.assertFalse(self.run_dir("edge-review-final").exists())
        self.assertEqual((self.root / "uncommitted.txt").read_text(), "unsaved work\n")


if __name__ == "__main__":
    unittest.main()
