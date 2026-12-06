#!/usr/bin/env python3
"""Tests for case_material.py, and for what a case run of the Proof Workflow is given: the project prompt, the brief
author's texts and a parent's hint guidance, each as it is rendered, for Kafka #24425 and Reactor #3707 as they are
written on the line (the two cases whose fresh sessions the provider's filter stopped on 2026-12-06).
Run: python3 llm-dlc/tools/test_case_material.py
Nothing here starts a session, and nothing of either case is sent anywhere: the texts are read as files."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import case_material
import single_run

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOOPS = ROOT / "llm-dlc/loops"
LISTING = """  public void release();
    Code:
       0: aload_0
       1: getfield      #7                  // Field pool:Lmade/up/Pool;
       4: invokevirtual #13                 // Method made/up/Pool.take:()V
       7: return
"""
# The two cases, by what the line holds of each: the generated brief, and the hints the library wrote for its members.
CASES = {
    "Kafka #24425": ("pr-kafka-24425-8bb0dfe85a66-brief.md", ("round-1/kafka.md",)),
    "Reactor #3707": ("pr-reactor-core-3707-140bd9117d4d-brief.md", ("round-2/reactor.md", "round-3/reactor.md")),
}
HINTS = ROOT / "verification/experiments/concurrency-proof-library"
# What both texts of a case's prompt carry, by the words that carry it: the property, the names, and where raw listings go.
PROMPT_WORDS = ("for the property it establishes on each revision", "raw listings", "SHA-256", "case_material.py keep --to FILE")
FIRST_WORDS = ("verification of a change the project has published", "the parent lacks the property the change establishes",
               "`Remaining defect` claim names the property", "Keep raw listings out of the conversation",
               "a disassembly, a class file's bytes, a whole diff or a run of bytes in hex", "`--help` or opening comment before its source")
AUTHOR_WORDS = ("Word each case for a reader that starts with nothing else", "property each revision should have", "the call that observes it",
                "for what they establish", "case_material.py check")


def kinds(text: str, name: str = "") -> list[str]:
    return [row["check"] for row in case_material.findings(text, name)]


class WhatTheChecksName(unittest.TestCase):
    def test_a_pasted_listing_a_run_of_bytes_and_a_diffs_own_lines_are_raw_and_a_quoted_instruction_is_not(self):
        rows = case_material.findings("The method is short.\n\n" + LISTING + "\nIt takes the pool once.\n")
        self.assertEqual([(r["check"], r["line"], r["what"]) for r in rows], [("raw-listing", 5, "4 lines of bytecode instructions")])
        self.assertEqual(kinds("The call is at offset 4:\n\n       4: invokevirtual #13\n\nand nothing follows it.\n"), [])
        self.assertEqual(kinds("The magic is CAFEBABE in each entry.\n"), ["raw-listing"])
        self.assertEqual(kinds("bytes: " + " ".join(["ca", "fe", "ba", "be", "00", "00", "00", "41", "00", "1f", "0a", "00", "06"]) + "\n"), ["raw-listing"])
        diff = "diff --git a/src/A.java b/src/A.java\n--- a/src/A.java\n+++ b/src/A.java\n@@ -10,2 +10,3 @@ class A {\n-    old();\n+    fresh();\n"
        found = case_material.findings("The change:\n\n" + diff)
        self.assertEqual([(r["check"], r["what"], r["line"], r.get("line_to")) for r in found], [("raw-listing", "a diff's own lines", 3, 6)],
                         "one finding for the stretch, not one a line")
        # A list of plain points, a commit's short id and a table are none of them.
        self.assertEqual(kinds("- first\n- second\n+ third\n\n| a | b |\n|---|---|\n\nparent `9c86d95c9cb6`, 84 states, 6 readings\n"), [])

    def test_a_pasted_diff_is_one_finding_however_long_and_a_line_is_numbered_as_a_reader_numbers_it(self):
        hunks = "\n".join(f"@@ -{n},2 +{n},3 @@" for n in range(1, 2001))
        row, = case_material.findings(hunks)
        self.assertEqual((row["check"], row["line"], row["line_to"]), ("raw-listing", 1, 2000), "one stretch, where a finding every 41 lines stood")
        apart = case_material.findings("@@ -1,2 +1,3 @@\n" + "prose\n" * 60 + "@@ -9,2 +9,3 @@\n")
        self.assertEqual([r["line"] for r in apart], [1, 62], "two listings with a page between them are two")
        # A form feed, a file separator or U+2028 inside a line is not the end of it.
        self.assertEqual([r["line"] for r in case_material.findings("one\ntwo \x0c still two \u2028 and \x1c so\nwe reproduce a bug\n")], [3])
        self.assertEqual(case_material.findings("ends with no newline: we reproduce a bug")[0]["line"], 1)
        self.assertEqual(case_material.findings("windows\r\n@@ -1,2 +1,3 @@\r\n")[0]["line"], 2)

    def test_a_name_for_the_looking_is_named_and_a_projects_own_words_are_not(self):
        self.assertEqual(kinds("# The share session keeps one owner\n", "verification/experiments/x/inspect_bytecode.py"), ["named-for-the-looking"])
        self.assertEqual(kinds("# The share session keeps one owner\n", "verification/experiments/x/owner_rule.py"), [])
        for text in ("Write `ReverseRelease.java` beside it.", "Assessment `dump-the-pool-1` uses the same pins.", '{"assessment": "inspect-pool-1"}',
                     "## The decompiled listener\n"):
            self.assertEqual(kinds(text + "\n"), ["named-for-the-looking"], text)
        # A second observation in reverse order, a project's API, dependency injection and prose about looking are not names.
        for text in ("The `Variation` is the reversal: b, then a.", "It calls `InspectedContent.of` once.", "## Injected collaborators\n",
                     "## What the reversed order returns\n", "Inspect the receipt before you reuse it.", "Assessment `callback-ownership-1` uses the same pins.",
                     "Write `OwnerRule.java` and `range-rule.json` beside it."):
            self.assertEqual(kinds(text + "\n"), [], text)

    def test_the_work_put_as_a_search_for_a_fault_is_named_and_a_property_is_not(self):
        for text in ("Reproduce the race on the parent revision.", "The run is hunting a bug in the listener.", "Trigger the crash with two callers.",
                     "Write a proof of concept for it.", "It may be a vulnerability.", "Provoke another double free failure."):
            self.assertEqual(kinds(text + "\n"), ["search-for-a-fault"], text)
        for text in ("The parent revision lacks the property: a second departure is observed.", "A reproducible failure of the build is a setup question.",
                     "The fixed caller must retain the replacement if ownership changes while notification is outstanding.",
                     "A `Remaining defect` claim names the property and the call that observes it on both.", "A throwing callback still counts as an entry."):
            self.assertEqual(kinds(text + "\n"), [], text)

    def test_the_command_lists_each_finding_with_its_line_and_what_to_write_and_exits_1_only_when_there_is_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean, marked = Path(tmp) / "owner-rule.md", Path(tmp) / "hint.md"
            clean.write_text("# One owner for each key\n\nRegister the public caller and its unchanged control.\n")
            marked.write_text("# One owner\n\nReproduce the race first.\n\n" + LISTING)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(case_material.main(["check", str(clean)]), 0)
                self.assertEqual(case_material.main(["check", str(clean), str(marked)]), 1)
            said = out.getvalue().splitlines()
            self.assertEqual(said[0], "1 file(s): nothing the checks name")
            self.assertEqual(len(said), 3)
            self.assertTrue(said[1].startswith(f"{marked}:3: \"Reproduce the race\": say which property each revision should have"))
            self.assertTrue(said[2].startswith(f"{marked}:7: 4 lines of bytecode instructions: keep it in a file and name the file by its path and SHA-256"))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(case_material.main(["check", "--json", str(marked)]), 1)
            self.assertEqual([row["check"] for row in json.loads(out.getvalue())["files"][str(marked)]], ["search-for-a-fault", "raw-listing"])

    def test_what_a_rounds_hints_hold_is_read_where_the_parent_wrote_them_and_a_hint_that_is_not_there_says_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hints").mkdir()
            (root / "hints/owner.md").write_text("# One owner\n\nRegister the public caller.\n")
            (root / "hints/pool.md").write_text("# The pool\n\n" + LISTING)
            (root / "hints/earlier-review.md").write_text("# An earlier review\n\n" + LISTING)   # a published review is not the parent's to reword
            asset = lambda path, role="hint": {"path": path, "sha256": "0" * 64, "role": role}
            declaration = {"views": {"a": {"mode": "assisted-assets", "assets": [asset("hints/owner.md"), asset("hints/pool.md"), asset("hints/absent.md")]},
                                     "b": {"mode": "assisted-assets", "assets": [asset("hints/pool.md"), asset("hints/earlier-review.md", "previous-report")]},
                                     "c": {"mode": "ordinary"}}}
            (line,) = case_material.declared(root, declaration)
            self.assertTrue(line.startswith("hints/pool.md:5: 4 lines of bytecode instructions: keep it in a file"))
            self.assertEqual(case_material.declared(root, {"positions": []}), [])

    def test_what_a_session_was_given_is_recorded_by_digest_and_by_what_the_checks_count_with_none_of_its_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "brief.md").write_text("The parent lacks the property; the fix has it.\n")
            (root / "hints.md").write_text(f"What the class holds:\n{LISTING}\n")
            rows = case_material.given(root, ["brief.md", "hints.md", "not-there.md", "brief.md"])
        self.assertEqual([(row["path"], row["named"]) for row in rows], [("brief.md", {}), ("hints.md", {"raw-listing": 1})])
        self.assertEqual((rows[0]["sha256"], rows[0]["bytes"], rows[0]["lines"]),
                         (hashlib.sha256(b"The parent lacks the property; the fix has it.\n").hexdigest(), 47, 1))
        self.assertEqual({key for row in rows for key in row}, {"path", "sha256", "bytes", "lines", "named"})


class RawOutputKeptInAFile(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.tool = str(Path(__file__).with_name("case_material.py"))

    def keep(self, to, *command, summary=None):
        return subprocess.run([sys.executable, self.tool, "keep", "--to", str(to), *(["--summary", summary] if summary else []), "--", *command],
                              capture_output=True, text=True)

    @cost("tool")
    def test_keep_puts_a_commands_output_into_a_file_and_prints_one_line_in_its_place(self):
        to = self.tmp / "listings" / "Pool.javap.txt"
        ran = self.keep(to, sys.executable, "-c", f"import sys; sys.stdout.write({LISTING!r}); sys.exit(3)", summary="javap")
        self.assertEqual(ran.returncode, 3, "the command's own exit status")
        self.assertEqual(to.read_text(), LISTING)
        self.assertEqual(len(ran.stdout.splitlines()), 1)
        self.assertNotIn("invokevirtual", ran.stdout)
        line = json.loads(ran.stdout)
        self.assertEqual((Path(line["kept"]).expanduser(), line["sha256"], line["bytes"], line["lines"], line["methods"], line["instructions"], line["exit"]),
                         (to, hashlib.sha256(LISTING.encode()).hexdigest(), len(LISTING), 6, 1, 4, 3))
        self.assertNotIn("complete", line, "a command that ended by itself said what it had to say")
        self.assertEqual(sorted(x.name for x in to.parent.iterdir()), ["Pool.javap.txt"], "nothing is left beside it")
        diff = "diff --git a/A.java b/A.java\n--- a/A.java\n+++ b/A.java\n@@ -1,2 +1,2 @@\n-old\n+new\n+more\n"
        status, line = case_material.keep(self.tmp / "change.diff", [sys.executable, "-c", f"print({diff!r}, end='')"], "diff")
        self.assertEqual((status, line["files"], line["added"], line["removed"]), (0, 1, 2, 1))
        self.assertEqual(subprocess.run([sys.executable, self.tool, "keep", "--to", str(to)], capture_output=True, text=True).returncode, 2)

    @cost("tool")
    def test_a_command_that_cannot_start_leaves_a_file_kept_earlier_as_it_was(self):
        # Until 2026-12-06 the file was opened for writing before the command was started: a mistyped name emptied it.
        to = self.tmp / "kept.txt"
        to.write_text("a listing kept earlier\n")
        ran = self.keep(to, "no-such-command-of-this-test")
        self.assertEqual((ran.returncode, ran.stdout), (2, ""))
        self.assertIn("no-such-command-of-this-test: No such file or directory: nothing was kept", ran.stderr)
        self.assertEqual(to.read_text(), "a listing kept earlier\n")
        self.assertEqual([x.name for x in self.tmp.iterdir()], ["kept.txt"])

    @cost("tool")
    def test_what_a_killed_command_had_printed_is_kept_under_a_name_that_says_so(self):
        to = self.tmp / "kept.txt"
        to.write_text("a listing kept earlier\n")
        ran = self.keep(to, sys.executable, "-c", "import os, signal, sys; sys.stdout.write('the first lines\\n'); sys.stdout.flush(); os.kill(os.getpid(), signal.SIGKILL)")
        line = json.loads(ran.stdout)
        self.assertEqual((ran.returncode, line["exit"], line["signal"], line["complete"]), (137, 137, 9, False), "128 + the signal, as a shell says it")
        self.assertTrue(line["kept"].endswith("kept.txt.partial"))
        self.assertEqual(((self.tmp / "kept.txt.partial").read_text(), to.read_text()), ("the first lines\n", "a listing kept earlier\n"))

    @cost("tool")
    def test_the_line_carries_the_end_of_a_commands_stderr_cut_short_and_names_a_file_under_the_home_with_a_tilde(self):
        ran = self.keep(self.tmp / "out.txt", sys.executable, "-c", "import sys; print('kept'); sys.stderr.write('first\\n' * 5 + 'x' * 100000 + '\\nlast\\n')")
        line = json.loads(ran.stdout)
        self.assertEqual(line["stderr"][-1], "last")
        self.assertLessEqual(len(line["stderr"]), 3)
        self.assertLess(len(ran.stdout), 1000, "one long line of stderr is not the conversation's to hold")
        self.assertIn("more characters)", line["stderr"][-2])
        # The printed path: as given when relative, and with `~` for the home. Path.home is this test's own.
        home = self.tmp / "home" / "made-up-reader"
        (home / "kept").mkdir(parents=True)
        with unittest.mock.patch.object(Path, "home", classmethod(lambda cls: home)):
            status, line = case_material.keep(home / "kept" / "a.txt", [sys.executable, "-c", "print('a')"])
            self.assertEqual((status, line["kept"]), (0, "~/kept/a.txt"))
            self.assertEqual(case_material.shown(str(home) + "-other/a.txt"), str(home) + "-other/a.txt", "a folder that only begins like the home is not it")
        self.assertEqual(case_material.shown("verification/x/a.txt"), "verification/x/a.txt")

    def test_a_file_that_is_already_there_is_named_by_the_same_line_and_a_helpers_result_by_what_it_holds(self):
        # What the registered class question's helper writes (`project-bytecode-observation/v1`): the helper itself is
        # a frozen input of the questions that name it, and prints nothing. This is the line for its result.
        result = self.tmp / "result.json"
        result.write_text(json.dumps({"schema": "project-bytecode-observation/v1", "status": "established", "methods": [
            {"owner": "made/up/A", "instructions": [{"pc": 0, "op": "aload_0"}, {"pc": 1, "op": "areturn"}]}]}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(case_material.main(["named", str(result), "--summary", "observation"]), 0)
        line = json.loads(out.getvalue())
        self.assertEqual((line["sha256"], line["status"], line["methods"], line["instructions"]), (hashlib.sha256(result.read_bytes()).hexdigest(), "established", 1, 2))
        self.assertNotIn("aload_0", out.getvalue())
        result.write_text(json.dumps({"status": "unsupported", "sides": {"fix": {}, "parent": {}}}))
        self.assertEqual({k: v for k, v in case_material.named(result, "observation").items() if k in ("status", "sides", "methods")}, {"status": "unsupported", "sides": 2})
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(case_material.main(["named", str(self.tmp / "not-there.json")]), 2)


class AFrozenInputKeepsItsBytes(unittest.TestCase):
    def test_every_input_a_registered_class_question_names_by_digest_still_has_that_digest(self):
        # A registered question (`bytecode-question.json`) names the files its answer rests on, each with its SHA-256,
        # and the step that answers it refuses to run when one differs (pr-intake-routing: startup_target.py,
        # cold_target.py). On 2026-12-06 a usage note was added to `inspect_bytecode.py`, which two questions of Guava
        # #8921 name: neither could have been asked again. A frozen input is changed by registering the question anew.
        projects = ROOT / "verification/projects"
        questions = [*projects.glob("*/*/*/*/bytecode-question.json"), *projects.glob("*/*/*/*/assessments/*/bytecode-question.json")]
        checked = 0
        for question in questions:
            for name, digest in (json.loads(question.read_text()).get("inputs") or {}).items():
                path = ROOT / name
                if not path.is_file():
                    continue            # a checkout narrowed to one case does not hold another case's files
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, f"{name}, which {question.relative_to(ROOT)} registers by its digest")
                checked += 1
        if not checked:
            self.skipTest("this checkout holds no registered class question that names its inputs")


class WhatACaseRunIsGiven(unittest.TestCase):
    """The texts as they are rendered for the two cases, and the two cases as they are written."""

    def project_texts(self, brief: str) -> tuple[str, str]:
        return single_run.setup_texts((LOOPS / "domain-prompt-project.md").read_text(), f"llm-dlc/loops/{brief}", "")

    def author_texts(self, brief: str) -> tuple[str, str]:
        output = f"llm-dlc/loops/{brief}"
        beside = single_run.phase_files("generate", output)
        return single_run.template_texts((LOOPS / "brief-generation-template.md").read_text(), {
            "input": "`a-list.txt`", "output": f"`{output}`", "record": f"`{single_run.generation_record(output)}`",
            "routing": f"`{beside['routing']}`", "lookup": f"`{beside['lookup']}`", "handoff": "`llm-dlc/loops/brief-generation-handoff.md`"})

    def test_both_texts_of_a_cases_prompt_carry_the_precautions_and_hold_nothing_the_checks_name(self):
        for case, (brief, _) in CASES.items():
            self.assertTrue((LOOPS / brief).is_file(), f"{case}: its generated brief is on the line")
            first, cont = self.project_texts(brief)
            for text in (first, cont):
                self.assertIn(f"`llm-dlc/loops/{brief}`", text)
                self.assertEqual([w for w in PROMPT_WORDS if w not in text], [], case)
                self.assertEqual(case_material.findings(text), [], case)
            self.assertEqual([w for w in FIRST_WORDS if w not in first], [], case)
            # What the prompt asked before is still asked: the defect a revision keeps is a claim that says what each revision should do.
            self.assertIn("with the role `Remaining defect` that says what each revision should do", first)

    def test_the_brief_authors_two_texts_say_how_a_case_is_worded_and_hold_nothing_the_checks_name(self):
        for case, (brief, _) in CASES.items():
            for text in self.author_texts(brief):
                self.assertEqual([w for w in AUTHOR_WORDS if w not in text], [], case)
                self.assertIn(f"case_material.py check `llm-dlc/loops/{brief}`", text)
                self.assertEqual(case_material.findings(text), [], case)
                self.assertNotIn("{", text.replace("{\"", ""), "every placeholder is filled")

    def test_a_parent_is_told_the_same_of_its_hints_and_the_guidance_holds_nothing_the_checks_name(self):
        guide = (ROOT / "llm-dlc/project-proof.md").read_text()
        (bullet,) = [line for line in guide.splitlines() if line.startswith("- **A hint is most of what a member's session starts with.**")]
        for words in ("for what it establishes", "property each revision should have", "path and SHA-256", "case_material.py check",
                      "`wording`", "the looking it does", "the stage is not refused"):
            self.assertIn(words, bullet)
        self.assertEqual(case_material.findings(bullet), [])
        (later,) = [line for line in guide.splitlines() if line.startswith("Project-specific hints can live in `hints.md`")]
        self.assertIn("case_material.py check", later)

    def test_the_two_stopped_cases_as_written_hold_nothing_the_checks_name_and_neither_does_the_case_that_was_not_stopped(self):
        # What this shows, and its limit: the briefs and hints the two stopped sessions were given hold no pasted
        # listing, no name for the looking and no search wording, and the same is true of Jackson Core #1825's, whose
        # two sessions on the same day were not stopped. The checks therefore do not tell the stopped cases from the
        # others by what they were given; what each session itself printed is not on the line and is not read here.
        given = {case: [LOOPS / brief, *[HINTS / hint for hint in hints]] for case, (brief, hints) in CASES.items()}
        given["Jackson Core #1825"] = [LOOPS / "pr-jackson-core-1825-c5af6af50249-brief.md",
                                       *[HINTS / f"round-{n}/jackson.md" for n in (1, 2, 3)]]
        for case, files in given.items():
            for path in files:
                self.assertEqual(case_material.findings(path.read_text(), path.name), [], f"{case}: {path.relative_to(ROOT)}")
        # The control: the same reading of a hint with a listing pasted into it names the listing.
        marked = (HINTS / "round-1/kafka.md").read_text() + "\n" + LISTING
        self.assertEqual(kinds(marked, "kafka.md"), ["raw-listing"])


if __name__ == "__main__":
    unittest.main()
