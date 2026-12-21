#!/usr/bin/env python3
"""Tests for earlier_work.py: what the repository holds on the repositories of a list of pull requests, and which of
the list's cases could share a fixture. Run: python3 llm-dlc/tools/test_earlier_work.py

Everything is made up but for one test, named for it, which reads this checkout's own records: a checkout in
miniature in a temporary directory, with one of each store the lookup reads, and for the file-level proposals a
git repository made on the spot as the machine's mirror. No test fetches anything."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import earlier_work
import single_run

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

A, B, C = "a" * 40, "b" * 40, "c" * 40
LIST = "https://github.com/Made/Up/pull/7\nhttps://github.com/Made/Up/pull/8\nhttps://github.com/other/thing/pull/1\n"


class Checkout(unittest.TestCase):
    """A made-up checkout with one of each store: the repository Made/Up has an example, two project records (one
    with hints and a plan), a setup with a ready case, a withheld case and two judgment calls, a results page, a
    build profile and a registry entry; other/thing has nothing."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "root"
        self.put("examples/403-made-index/example.json", {
            "id": "403", "title": "A made-up index answers a range", "tags": ["numeric-code", "exceptions"],
            "subject": {"system": "Made Up", "symbol": "org.made.RangeQuery#count(I)I"},
            "source": {"kind": "pull-request", "repository": "https://github.com/Made/Up", "url": "https://github.com/Made/Up/pull/3"}})
        self.put("examples/403-made-index/comparison.json", {"revisions": {"parent": A, "fix": B}})
        self.put("examples/007-constructed/example.json", {"id": "007", "title": "No source at all", "source": None})
        self.put("examples/404-elsewhere/example.json", {
            "id": "404", "title": "Another project's", "subject": {"symbol": "Elsewhere.run"},
            "source": {"kind": "commit", "repository": "https://github.com/else/where", "url": "https://github.com/else/where/commit/" + C}})
        control = f"verification/projects/made/up/5/{A}-{B}"
        self.put(control + "/comparison.json", {"url": "https://github.com/made/up/pull/5", "title": "The control", "before": A, "after": B,
                                                 "setup": {"request": "verification/setups/made-batch/request.json", "case": "up-5",
                                                           "record": "verification/setups/made-batch/setup-record.json"}})
        self.put(control + "/plan.json", {"entry": "org.made.Reader#read()I", "route": {"asset": "examples/403-made-index"}})
        self.put(control + "/review.md", "# Review\n")
        self.put(control + "/hints.md", "# Hints\n")
        self.put(control + "/runs/20261130-made-run/execution.json", {})
        self.put(f"verification/projects/made/up/7/{B}-{C}/comparison.json", {"url": "https://github.com/made/up/pull/7", "before": B, "after": C})
        self.put("verification/setups/made-batch/request.json", {
            "batch": "made-batch", "title": "A made-up setup",
            "sources": [{"name": "up", "url": "https://github.com/Made/Up.git", "mirror": "~/.cache/in-the-loop/git-mirrors/up.git"}],
            "cases": [{"case": "up-5", "source": "up", "pullRequest": "https://github.com/Made/Up/pull/5", "revisions": {"parent": A, "fix": B}},
                      {"case": "up-8", "source": "up", "pullRequest": "https://github.com/Made/Up/pull/8", "revisions": {"parent": B, "fix": C}},
                      {"case": "thing-9", "source": "thing", "pullRequest": "https://github.com/far/away/pull/9"}]})
        self.put("verification/setups/made-batch/setup-record.json", {
            "ready": [{"case": "up-5", "task": "landed-tests", "level": "tests-run", "receipt": "verification/readiness/receipts/made.json"}],
            "withheld": [{"case": "up-8", "task": "landed-tests", "stage": "fetch", "outcome": "absent",
                          "why": f"org.made:parent:1-SNAPSHOT: file://{Path.home()}/.cache/mirror/parent.pom: no such file"}],
            "judgments": [{"n": 1, "what": "Up #8 is set up from released inputs", "why": "its SNAPSHOT parent is gone"},
                          {"n": 2, "what": "Every Up build skips the change-log check", "why": "it reads a schema from the network"},
                          {"n": 3, "what": "Another project's cases run on JDK 21", "why": "its toolchain"}]})
        self.put("llm-dlc/loops/made-brief-results.md", "| [Made/Up#5](https://github.com/Made/Up/pull/5) | held |\nmade/up#7 stays open.\n")
        self.put("llm-dlc/loops/other-brief-results.md", "Nothing of it here: far/away#9.\n")
        self.put("jobs/profiles/made/up.json", {"schema": "made-up"})
        self.put("verification/discovery/up-ranking.json", {})
        self.put(earlier_work.REGISTRY, {"schema": earlier_work.REGISTRY_SCHEMA, "entries": [
            {"repository": "Made/Up", "what": "Entry discovery on Up", "paths": ["verification/discovery/up-ranking.json", "verification/discovery/gone.json"],
             "page": "llm-dlc/loops/made-brief-results.md", "addedBy": "a made-up run", "at": "2026-12-03"}]})

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, path: str, content) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(content if isinstance(content, str) else json.dumps(content))

    def lookup(self, text: str = LIST, **more) -> dict:
        return earlier_work.lookup(self.root, text, **more)


class TheStores(Checkout):
    def test_each_store_is_read_for_the_repository_whatever_the_case_of_its_name(self):
        document = self.lookup()
        self.assertEqual((document["schema"], document["pullRequests"], [r["repository"] for r in document["repositories"]]),
                         ("itl-earlier-work/v1", 3, ["made/up", "other/thing"]))
        up = document["repositories"][0]
        self.assertEqual([c["case"] for c in up["cases"]], ["Made/Up#7", "Made/Up#8"])
        example, = up["examples"]  # the constructed example and another project's are not its
        self.assertEqual((example["example"], example["folder"], example["symbol"], example["url"], example["revisions"], example["tags"]),
                         ("403", "examples/403-made-index", "org.made.RangeQuery#count(I)I", "https://github.com/Made/Up/pull/3",
                          {"parent": A, "fix": B}, ["exceptions", "numeric-code"]))
        control, own = up["projects"]
        self.assertEqual((control["number"], control["folder"], control["before"], control["after"], control["inInput"]),
                         (5, f"verification/projects/made/up/5/{A}-{B}", A, B, False))
        self.assertEqual((control["review"], control["hints"]), (control["folder"] + "/review.md", control["folder"] + "/hints.md"))
        self.assertEqual((control["setup"]["request"], control["setup"]["case"], control["runs"], control["entry"], control["asset"]),
                         ("verification/setups/made-batch/request.json", "up-5", ["20261130-made-run"], "org.made.Reader#read()I",
                          "examples/403-made-index"))
        self.assertEqual((own["number"], own["inInput"], own["review"], own["runs"]), (7, True, None, []))
        self.assertEqual(up["hints"], [control["folder"] + "/hints.md"])
        self.assertEqual(up["profile"], "jobs/profiles/made/up.json")
        self.assertEqual(up["results"], [{"page": "llm-dlc/loops/made-brief-results.md", "pullRequests": [5, 7], "inInput": [7]}])
        self.assertTrue(up["found"])
        self.assertEqual(document["askTheRunToRecord"], earlier_work.ASK)
        for words in ("what earlier evidence or fixture the run reused", "from which path", "at which revision", "reused none"):
            self.assertIn(words, earlier_work.ASK)

    def test_a_setup_says_which_case_came_ready_which_was_withheld_and_which_judgment_calls_name_it(self):
        setup, = self.lookup()["repositories"][0]["setups"]
        self.assertEqual((setup["batch"], setup["request"], setup["record"]),
                         ("made-batch", "verification/setups/made-batch/request.json", "verification/setups/made-batch/setup-record.json"))
        ready, withheld = setup["cases"]  # the third case of the request is another repository's
        self.assertEqual((ready["case"], ready["inInput"], ready["ready"], ready["withheld"]),
                         ("up-5", False, [{"task": "landed-tests", "level": "tests-run", "receipt": "verification/readiness/receipts/made.json"}], []))
        self.assertEqual((withheld["case"], withheld["inInput"], withheld["ready"], withheld["judgments"]), ("up-8", True, [], [1]))
        self.assertEqual((withheld["withheld"][0]["stage"], withheld["withheld"][0]["why"]),
                         ("fetch", "org.made:parent:1-SNAPSHOT: file://~/.cache/mirror/parent.pom: no such file"),
                         "the reason is the record's, without this machine's home folder: the lookup is committed beside a brief")
        # A judgment that names the case by `#N`, and one that names only the repository; the third names neither.
        self.assertEqual([(j["n"], j["cases"]) for j in setup["judgments"]], [(1, ["up-8"]), (2, [])])

    def test_a_repository_with_nothing_on_record_says_so(self):
        document = self.lookup()
        thing = document["repositories"][1]
        self.assertEqual((thing["found"], thing["examples"], thing["projects"], thing["setups"], thing["results"], thing["other"], thing["profile"]),
                         (False, [], [], [], [], [], None))
        self.assertEqual(thing["sharedFixtures"], [], "one case shares with none")
        self.assertIn("Nothing on record", earlier_work.page(document))

    def test_evidence_that_names_no_repository_comes_from_the_registry_and_a_path_that_is_gone_is_said(self):
        document = self.lookup()
        entry, = document["repositories"][0]["other"]
        self.assertEqual((entry["what"], entry["page"], entry["missing"]),
                         ("Entry discovery on Up", "llm-dlc/loops/made-brief-results.md", ["verification/discovery/gone.json"]))
        self.assertEqual(document["registry"]["problems"],
                         [f"{earlier_work.REGISTRY}: entry 1 (made/up) names verification/discovery/gone.json, which is not in this checkout"])
        self.assertIn("NOT IN THIS CHECKOUT: verification/discovery/gone.json", earlier_work.page(document))
        self.put(earlier_work.REGISTRY, {"schema": "something else", "entries": []})
        self.assertIn("is not an itl-earlier-evidence/v1 document", self.lookup()["registry"]["problems"][0])

    def test_without_revisions_or_a_mirror_the_proposal_is_the_weak_one_and_says_which_was_missing_where(self):
        up = self.lookup()["repositories"][0]
        proposal, = up["sharedFixtures"]
        self.assertEqual((proposal["id"], proposal["strength"], proposal["cases"]), ("EW-1", "same-repository", ["Made/Up#7", "Made/Up#8"]))
        # Both have their revisions on record (a comparison, a setup request), and no mirror was given to read them in.
        self.assertEqual([(c["pinsFrom"], c["changed"]) for c in up["cases"]],
                         [(f"verification/projects/made/up/7/{B}-{C}/comparison.json", None), ("verification/setups/made-batch/request.json", None)])
        self.assertEqual(proposal["why"], ["Made/Up#7: this machine has no mirror of made/up", "Made/Up#8: this machine has no mirror of made/up"])
        self.assertIn("No file-level comparison was made", proposal["suggestion"])
        # A pull request nothing records, and no --pins: that is the reason given.
        other = self.lookup("https://github.com/Made/Up/pull/7 https://github.com/Made/Up/pull/99")["repositories"][0]
        self.assertEqual(other["sharedFixtures"][0]["why"][1], "Made/Up#99: no revisions were given for it (--pins) and none is on record")
        # Two different pairs on record are no answer either.
        self.put(f"verification/projects/made/up/7/{A}-{C}/comparison.json", {"url": "https://github.com/made/up/pull/7", "before": A, "after": C})
        self.assertIn("2 different pairs of revisions are on record", self.lookup()["repositories"][0]["cases"][0]["notCompared"])

    def test_an_example_of_a_listed_pull_request_is_marked(self):
        up = self.lookup("https://github.com/made/up/pull/3")["repositories"][0]
        self.assertEqual(up["examples"][0]["bearsOn"], [{"case": "made/up#3", "why": "it is this pull request"}])
        self.assertEqual(self.lookup()["repositories"][0]["examples"][0]["bearsOn"], [])

    def test_the_same_checkout_gives_the_same_document_and_the_page_names_every_store(self):
        first, second = self.lookup(), self.lookup()
        self.assertEqual(json.dumps(first), json.dumps(second))
        text = earlier_work.page(first)
        for words in ("## made/up: #7, #8", "examples/403-made-index", f"#5 verification/projects/made/up/5/{A}-{B}: review.md, hints.md",
                      "asset examples/403-made-index", "Setup made-batch", "up-8: landed-tests withheld at fetch", "judgment 2: Every Up build",
                      "Build profile: jobs/profiles/made/up.json", "Results page llm-dlc/loops/made-brief-results.md: #5, #7",
                      "Other evidence: Entry discovery on Up", "EW-1 same-repository", earlier_work.ASK):
            self.assertIn(words, text)
        self.assertNotIn(str(Path.home()), json.dumps(first))


class WhatTwoCasesShare(unittest.TestCase):
    """The proposals, from changed files given as data: no checkout and no mirror."""

    @staticmethod
    def case(number: int, *files: str) -> dict:
        return {"case": f"made/up#{number}", "number": number, "changed": earlier_work.sorted_changes(list(files)), "notCompared": None}

    def test_only_source_files_are_compared_and_tests_apart(self):
        changed = earlier_work.sorted_changes(["src/changes/changes.xml", "pom.xml", "src/main/java/p/Map.java", "src/test/java/p/MapTests.java",
                                               "lucene/core/src/test/org/x/TestRange.java", "src/main/java/p/Testable.java", "docs/Map.md",
                                               "src/main/java/p/JIT.java", "module/p/RoundTripIT.java"])
        self.assertEqual(changed, {"production": ["src/main/java/p/Map.java", "src/main/java/p/Testable.java", "src/main/java/p/JIT.java"],
                                   "tests": ["src/test/java/p/MapTests.java", "lucene/core/src/test/org/x/TestRange.java", "module/p/RoundTripIT.java"],
                                   "other": 3})

    def test_one_file_one_test_class_and_one_package_are_three_strengths_and_the_weakest_is_dropped_where_it_adds_no_case(self):
        listed = [self.case(1, "src/main/java/p/Map.java", "src/test/java/p/MapTests.java", "CHANGES.txt"),
                  self.case(2, "src/main/java/p/Map.java", "CHANGES.txt"),
                  self.case(3, "src/main/java/p/Set.java", "src/test/java/p/MapTests.java", "CHANGES.txt"),
                  self.case(4, "src/main/java/q/Other.java", "CHANGES.txt"),
                  self.case(5, "src/main/java/r/Left.java"), self.case(6, "src/main/java/r/Right.java")]
        proposals = earlier_work.among_the_list(listed)
        self.assertEqual([(p["strength"], [c.split("#")[1] for c in p["cases"]], p["shared"]) for p in proposals], [
            ("same-file", ["1", "2"], {"productionFiles": ["src/main/java/p/Map.java"]}),
            ("same-test-class", ["1", "3"], {"testFiles": ["src/test/java/p/MapTests.java"]}),
            ("same-package", ["1", "2", "3"], {"packages": ["src/main/java/p"]}),  # it adds a case to each stronger one
            ("same-package", ["5", "6"], {"packages": ["src/main/java/r"]})])
        self.assertTrue(all("what it adds" in p["suggestion"] or "what that case adds" in p["suggestion"] for p in proposals[:2]))
        self.assertTrue(proposals[2]["suggestion"].startswith("Weaker:"), "a shared package is said to be the weak kind")
        # The change log every case touches proposes nothing, and a package whose cases a file already joins is left out.
        pair = earlier_work.among_the_list(listed[:2])
        self.assertEqual([(p["strength"], p["shared"]) for p in pair], [("same-file", {"productionFiles": ["src/main/java/p/Map.java"]})])
        self.assertEqual(earlier_work.among_the_list([listed[0], listed[3]]), [])

    def test_a_case_that_could_not_be_compared_makes_the_weak_proposal_beside_the_others(self):
        listed = [self.case(1, "src/main/java/p/Map.java"), self.case(2, "src/main/java/p/Map.java"),
                  {"case": "made/up#3", "number": 3, "changed": None, "notCompared": "the mirror up.git lacks cccccccccccc (after)"}]
        strong, weak = earlier_work.among_the_list(listed)
        self.assertEqual((strong["strength"], strong["cases"]), ("same-file", ["made/up#1", "made/up#2"]))
        self.assertEqual((weak["strength"], weak["cases"], weak["why"]),
                         ("same-repository", ["made/up#1", "made/up#2", "made/up#3"], ["made/up#3: the mirror up.git lacks cccccccccccc (after)"]))

    def test_a_symbol_names_the_source_file_of_its_class_and_nothing_else(self):
        self.assertEqual(earlier_work.symbol_classes("org.apache.commons.io.input.BOMInputStream#reset()V"),
                         [("org/apache/commons/io/input/", "BOMInputStream")])
        self.assertEqual(earlier_work.symbol_classes("SpelExpressionParser.parseExpression and Expression.getValue"),
                         [("", "SpelExpressionParser"), ("", "Expression")])
        # A descriptor's types are not the record's subject, and a word in capitals is no class.
        self.assertEqual(earlier_work.symbol_classes("org.x.Reader#read(Ljava/lang/Object;Lorg/x/Decoder;)Ljava/lang/Object;"), [("org/x/", "Reader")])
        self.assertEqual(earlier_work.symbol_classes("OTLP exporters → HTTP collector"), [])
        self.assertEqual(earlier_work.symbol_classes(None), [])
        names = earlier_work.names_file
        self.assertTrue(names("org.apache.commons.io.input.BOMInputStream#reset()V", "src/main/java/org/apache/commons/io/input/BOMInputStream.java"))
        self.assertFalse(names("org.apache.commons.io.input.BOMInputStream#reset()V", "src/main/java/org/other/BOMInputStream.java"))
        self.assertTrue(names("IndexSortSortedNumericDocValuesRangeQuery", "lucene/core/src/java/org/apache/lucene/search/IndexSortSortedNumericDocValuesRangeQuery.java"))
        self.assertFalse(names("CompositeMap.get", "spring-core/src/main/java/org/springframework/util/CompositeMapTests.java"))
        self.assertFalse(names("Map.get", "docs/Map.md"))

    def test_an_earlier_record_is_proposed_where_its_symbol_or_its_own_change_is_the_case_s_file(self):
        path = "src/main/java/org/made/Reader.java"
        listed = [self.case(8, path, "src/main/java/org/made/Other.java"), self.case(9, "src/main/java/org/made/Writer.java")]
        examples = [{"example": "403", "folder": "examples/403-made-index", "symbol": "org.made.Reader#read()I", "revisions": {"parent": A, "fix": B}},
                    {"example": "404", "folder": "examples/404-other", "symbol": "Nothing.here", "revisions": None}]
        records = [{"number": 5, "pullRequest": "made/up#5", "folder": "verification/projects/made/up/5/x", "before": A, "after": B, "entry": None},
                   {"number": 6, "pullRequest": "made/up#6", "folder": "verification/projects/made/up/6/x", "before": B, "after": C, "entry": "Reader.read"},
                   {"number": 9, "pullRequest": "made/up#9", "folder": "verification/projects/made/up/9/x", "before": A, "after": C, "entry": "Writer.write"}]
        changed_by = lambda record: [path] if record["number"] == 5 else None  # what a mirror would say of #5; it lacks the others
        proposal, = earlier_work.from_earlier(listed, examples, records, changed_by)
        self.assertEqual((proposal["strength"], proposal["earlierRecord"], proposal["cases"], proposal["shared"]),
                         ("same-file", True, ["made/up#8"], {"productionFiles": [path]}))
        self.assertEqual([(e["kind"], e["path"], e["basis"]) for e in proposal["earlier"]], [
            ("example", "examples/403-made-index", "its symbol names the class (org.made.Reader#read()I)"),
            ("project", "verification/projects/made/up/5/x", "its own revisions change this file, read from the mirror"),
            ("project", "verification/projects/made/up/6/x", "its plan's entry names the class (Reader.read)")])
        self.assertEqual(proposal["earlier"][1]["revisions"], {"parent": A, "fix": B}, "the revision a reuse is recorded at")
        self.assertIn("from which path and at which revision", proposal["suggestion"])
        # #9's own record is no earlier record of #9: a pull request of the list is not proposed to itself.


class WhatABriefNames(Checkout):
    def test_the_proposals_by_id_the_evidence_by_path_and_the_sentence_are_counted(self):
        document = self.lookup()
        self.assertEqual(earlier_work.evidence_paths(document), [
            "examples/403-made-index", f"verification/projects/made/up/5/{A}-{B}", f"verification/projects/made/up/7/{B}-{C}",
            "verification/setups/made-batch/request.json", "llm-dlc/loops/made-brief-results.md", "verification/discovery/up-ranking.json",
            "verification/discovery/gone.json", "jobs/profiles/made/up.json"])
        alone = earlier_work.named(document, "# A brief\n\nEach case alone, and EW-10 is another's id.\n")
        self.assertEqual((alone["proposals"], alone["proposalsNamed"], alone["proposalsNotNamed"], alone["evidencePaths"],
                          alone["evidencePathsNamed"], alone["asksTheRunToRecord"]), (1, 0, ["EW-1"], 8, 0, False))
        brief = (f"# A brief\n\nBoth cases use one fixture (EW-1): see [the control](../../verification/projects/made/up/5/{A}-{B}/review.md) "
                 f"and `examples/403-made-index`.\n\n{earlier_work.ASK.replace(' from which', chr(10) + 'from which')}\n")
        count = earlier_work.named(document, brief)
        self.assertEqual((count["proposalsNamed"], count["proposalsNotNamed"], count["evidencePathsNamed"], count["asksTheRunToRecord"]), (1, [], 2, True))
        self.assertIn("it names 1 of the lookup's 1 shared-fixture proposals", earlier_work.named_note(count))
        self.assertIn("it asks the run to record what it reused", earlier_work.named_note(count))
        self.assertIn("does not ask the run to record", earlier_work.named_note(alone))


class TheGenerationTexts(unittest.TestCase):
    """The two texts a brief author is given, as `generate` renders them: both call the lookup and say what the brief
    takes from it, since a later cycle starts after a compaction with the continue message alone."""

    def test_both_texts_run_the_lookup_and_ask_for_the_three_things_it_is_for(self):
        template = (TOOLS.parent / "loops/brief-generation-template.md").read_text()
        beside = single_run.phase_files("generate", "out.md")  # as `generate` names them: the landing's own declaration
        fills = {"input": "`in.md`", "output": "`out.md`", "record": "`rec.md`", "handoff": f"`{single_run.GENERATE_HANDOFF}`",
                 "routing": f"`{beside['routing']}`", "lookup": f"`{beside['lookup']}`"}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "in.md").write_text(LIST)
            (root / "pins.json").write_text("[]")
            for text in single_run.template_texts(template, fills, single_run.GENERATE_TEMPLATE):
                # Parse the command through the actual reader. Neither turn can
                # depend on a lookup left by the other or a machine's mirrors.
                recipe, = re.findall(r"`python3 llm-dlc/tools/earlier_work.py ([^`]+)`", text)
                lookup = root / beside["lookup"]
                values = {"LIST": root / "in.md", "PINS": root / "pins.json", "LOOKUP": lookup}
                words = shlex.split(recipe)
                self.assertCountEqual(words, [*values, "--pins", "--output"])
                args = [str(values.get(word, word)) for word in words]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(earlier_work.main([*args, "--root", folder, "--mirrors", folder]), 0)
                document = json.loads(lookup.read_bytes())
                lookup.unlink()
                self.assertEqual(document["pullRequests"], 3)
                self.assertIn("askTheRunToRecord", document)
                self.assertTrue(all("sharedFixtures" in repo for repo in document["repositories"]))
                flat = " ".join(text.split())
                for obligation in (fills["input"], fills["lookup"], "bears on the case", "none does", "`sharedFixtures`",
                                   "EW-1", "adds", "say why", "`askTheRunToRecord`", "word for word"):
                    self.assertIn(obligation, flat)
        self.assertTrue((TOOLS / "earlier_work.py").is_file())


def git(where: Path, *args: str) -> str:
    done = subprocess.run(["git", "-c", "user.name=Made Up", "-c", "user.email=made-up@example.com", "-c", "commit.gpgsign=false",
                           "-C", str(where), *args], capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


@cost("tool")
class FromTheMirror(Checkout):
    """The file-level proposals, with a git repository made here as the machine's mirror of Made/Up: five commits,
    each a pull request's landing."""

    def setUp(self):
        super().setUp()
        self.mirrors = Path(self.tmp.name).resolve() / "mirrors"
        work = self.mirrors / "up.git"  # a folder of that name whose origin says whose it is
        work.mkdir(parents=True)
        git(work, "init", "--quiet")
        git(work, "config", "remote.origin.url", "https://github.com/Made/Up.git")
        self.revisions = [self.land(work, {"README.md": "base\n"})]
        for files in ({"src/main/java/org/made/Reader.java": "1", "src/test/java/org/made/ReaderTests.java": "1", "CHANGES.txt": "1"},
                      {"src/main/java/org/made/Reader.java": "2", "CHANGES.txt": "2"},
                      {"src/main/java/org/made/Writer.java": "3", "src/test/java/org/made/ReaderTests.java": "3", "CHANGES.txt": "3"},
                      {"src/main/java/org/far/Other.java": "4", "CHANGES.txt": "4"}):
            self.revisions.append(self.land(work, files))
        other = self.mirrors / "thing.git"  # a repository of the same name, of another owner: never read for other/thing
        other.mkdir()
        git(other, "init", "--quiet")
        git(other, "config", "remote.origin.url", "https://github.com/someone-else/thing.git")

    def land(self, work: Path, files: dict[str, str]) -> str:
        for path, text in files.items():
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            (work / path).write_text(text)
        git(work, "add", "-A")
        git(work, "commit", "--quiet", "-m", "a landing")
        return git(work, "rev-parse", "HEAD")

    def pins(self, *numbers: int, **other) -> dict:
        r = self.revisions
        return {**{("made/up", n): {"before": r[n - 11], "after": r[n - 10], "from": "given"} for n in numbers},
                **{("made/up", int(n[1:])): pin for n, pin in other.items()}}

    def listed(self, *numbers: int) -> str:
        return "\n".join(f"https://github.com/Made/Up/pull/{n}" for n in numbers)

    @cost("tool")
    def test_cases_that_change_one_file_or_one_test_class_are_proposed_one_fixture_from_what_the_mirror_says(self):
        up = earlier_work.lookup(self.root, self.listed(11, 12, 13, 14), self.pins(11, 12, 13, 14), self.mirrors)["repositories"][0]
        self.assertEqual([(c["mirror"], c["pinsFrom"], c["notCompared"]) for c in up["cases"]], [("up.git", "given", None)] * 4)
        self.assertEqual(up["cases"][0]["changed"], {"production": ["src/main/java/org/made/Reader.java"],
                                                     "tests": ["src/test/java/org/made/ReaderTests.java"], "other": 1})
        among = [p for p in up["sharedFixtures"] if not p.get("earlierRecord")]
        self.assertEqual([(p["id"], p["strength"], [c.split("#")[1] for c in p["cases"]], p["shared"]) for p in among], [
            ("EW-1", "same-file", ["11", "12"], {"productionFiles": ["src/main/java/org/made/Reader.java"]}),
            ("EW-2", "same-test-class", ["11", "13"], {"testFiles": ["src/test/java/org/made/ReaderTests.java"]}),
            ("EW-3", "same-package", ["11", "12", "13"], {"packages": ["src/main/java/org/made"]})])
        # The fourth changes another package and the change log all four touch: it is in no proposal.
        self.assertNotIn("Made/Up#14", [c for p in up["sharedFixtures"] for c in p["cases"]])

    @cost("tool")
    def test_an_earlier_record_whose_symbol_or_whose_own_revisions_are_the_case_s_file_is_proposed_and_the_example_marked(self):
        r = self.revisions
        # The control (#5) is given the revisions of the first landing, and its plan names the class as well.
        control = f"verification/projects/made/up/5/{A}-{B}"
        moved = f"verification/projects/made/up/5/{r[0]}-{r[1]}"
        (self.root / control).rename(self.root / moved)
        self.put(moved + "/comparison.json", {"url": "https://github.com/made/up/pull/5", "before": r[0], "after": r[1]})
        self.put("examples/403-made-index/example.json", {
            "id": "403", "title": "A made-up index", "subject": {"symbol": "org.made.Reader#read()I"},
            "source": {"kind": "pull-request", "repository": "https://github.com/Made/Up", "url": "https://github.com/Made/Up/pull/3"}})
        up = earlier_work.lookup(self.root, self.listed(12, 14), self.pins(12, 14), self.mirrors)["repositories"][0]
        proposal, = up["sharedFixtures"]
        self.assertEqual((proposal["id"], proposal["strength"], proposal["earlierRecord"], proposal["cases"], proposal["shared"]),
                         ("EW-1", "same-file", True, ["Made/Up#12"], {"productionFiles": ["src/main/java/org/made/Reader.java"]}))
        self.assertEqual([(e["kind"], e["path"]) for e in proposal["earlier"]], [("example", "examples/403-made-index"), ("project", moved)])
        self.assertEqual(up["examples"][0]["bearsOn"], [{"case": "Made/Up#12", "why": "the case changes its symbol's source file, "
                                                                                    "src/main/java/org/made/Reader.java"}])
        self.assertIn("* examples/403-made-index", earlier_work.page({"pullRequests": 2, "repositories": [up], "registry": {"problems": []},
                                                                    "askTheRunToRecord": earlier_work.ASK}))
        count = earlier_work.named({"repositories": [up]}, "The case starts from `examples/403-made-index`.")
        self.assertEqual((count["bearingOnACase"], count["bearingOnACaseNamed"]), (2, 1))

    @cost("tool")
    def test_a_revision_the_mirror_lacks_is_named_and_a_mirror_of_another_owner_is_not_read(self):
        missing = {"before": self.revisions[4], "after": C, "from": "given"}
        text = self.listed(11, 12, 15) + "\nhttps://github.com/other/thing/pull/1\nhttps://github.com/other/thing/pull/2\n"
        pins = {**self.pins(11, 12, n15=missing), ("other/thing", 1): {"before": A, "after": B, "from": "given"},
                ("other/thing", 2): {"before": B, "after": C, "from": "given"}}
        up, thing = earlier_work.lookup(self.root, text, pins, self.mirrors)["repositories"]
        self.assertEqual(up["cases"][2]["notCompared"], f"the mirror up.git lacks {C[:12]} (after)")
        # The two that were read share a file, all three are of one repository, and the control's plan names that file's class.
        self.assertEqual([(p["strength"], len(p["cases"]), bool(p.get("earlierRecord"))) for p in up["sharedFixtures"]],
                         [("same-file", 2, False), ("same-repository", 3, False), ("same-file", 2, True)])
        self.assertEqual(up["sharedFixtures"][1]["why"], [f"Made/Up#15: the mirror up.git lacks {C[:12]} (after)"])
        self.assertEqual([e["basis"] for e in up["sharedFixtures"][2]["earlier"]], ["its plan's entry names the class (org.made.Reader#read()I)"])
        self.assertEqual([c["notCompared"] for c in thing["cases"]], ["this machine has no mirror of other/thing"] * 2)
        self.assertEqual([p["strength"] for p in thing["sharedFixtures"]], ["same-repository"])

    @cost("tool")
    def test_the_command_writes_the_document_prints_the_page_and_refuses_a_list_that_names_no_pull_request(self):
        base = Path(self.tmp.name).resolve()
        (base / "list.md").write_text("- [first](https://github.com/Made/Up/pull/11)\n- https://github.com/Made/Up/pull/12\n")
        r = self.revisions
        (base / "pins.json").write_text(json.dumps([{"url": "https://github.com/made/up/pull/11", "before": r[1 - 1], "after": r[1]},
                                                    {"url": "https://github.com/made/up/pull/12", "before": r[1], "after": r[2]},
                                                    {"url": "https://github.com/made/up/pull/13", "blocker": "no landing was found"}]))
        common = ["--root", str(self.root), "--mirrors", str(self.mirrors)]

        def run(*args: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = earlier_work.main([*args, *common])
            return status, out.getvalue(), err.getvalue()
        status, printed, _ = run(str(base / "list.md"), "--pins", str(base / "pins.json"), "--output", str(base / "out.earlier-work.json"))
        self.assertEqual((status, printed.strip()), (0, f"{base / 'out.earlier-work.json'}: 1 repositories of 2 pull requests, "
                                                        f"2 shared-fixture proposals, 8 evidence paths"))
        written = (base / "out.earlier-work.json").read_text()
        document = json.loads(written)
        self.assertEqual([(p["id"], p["strength"], bool(p.get("earlierRecord"))) for p in document["repositories"][0]["sharedFixtures"]],
                         [("EW-1", "same-file", False), ("EW-2", "same-file", True)])
        status, printed, _ = run(str(base / "list.md"), "--pins", str(base / "pins.json"), "--json")
        self.assertEqual((status, printed), (0, written), "the same checkout and mirrors give the same bytes")
        status, printed, _ = run("https://github.com/Made/Up/pull/11")  # one link, and its page
        self.assertEqual(status, 0)
        self.assertIn("## made/up: #11", printed)
        self.assertIn("not compared, Made/Up#11: no revisions were given for it (--pins) and none is on record", printed)
        (base / "empty.md").write_text("No link here.\n")
        status, _, err = run(str(base / "empty.md"))
        self.assertEqual(status, 2)
        self.assertIn("names no pull request", err)
        # The folder of mirrors is the machine's unless the environment names another.
        self.assertTrue(earlier_work.MIRRORS.endswith("in-the-loop/git-mirrors"))
        common = ["--root", str(self.root)]
        with mock.patch.dict(os.environ, {earlier_work.MIRRORS_ENV: str(self.mirrors)}):
            status, printed, _ = run(str(base / "list.md"), "--pins", str(base / "pins.json"), "--json")
        self.assertEqual((status, printed), (0, written))


@cost("tool")
class ThisCheckout(unittest.TestCase):
    """The one test that reads this repository's own records and, read-only, the machine's own mirrors when they are
    there: the misses of VF-097 item 6, on the list they were found in."""

    def test_on_this_checkout_s_own_records_the_commons_io_and_spring_pairs_the_lucene_example_and_the_log4j_results_are_found(self):
        root = earlier_work.ROOT
        text = "\n".join(f"https://github.com/{case}" for case in (
            "apache/commons-io/pull/874", "spring-projects/spring-framework/pull/37394", "apache/commons-io/pull/905",
            "spring-projects/spring-framework/pull/37401", "apache/lucene/pull/16582", "apache/logging-log4j2/pull/4474"))
        document = earlier_work.lookup(root, text, None, Path(earlier_work.MIRRORS).expanduser())
        io_, spring, lucene, log4j = document["repositories"]
        self.assertEqual([r["repository"] for r in document["repositories"]],
                         ["apache/commons-io", "spring-projects/spring-framework", "apache/lucene", "apache/logging-log4j2"])
        # Commons IO: the Proof Workflow's control (#879), the three catalog examples, and the project-depth setup's cases.
        control = [r for r in io_["projects"] if r["number"] == 879]
        self.assertEqual(len(control), 1)
        self.assertTrue(control[0]["folder"].startswith("verification/projects/apache/commons-io/879/"))
        self.assertEqual((control[0]["inInput"], control[0]["setup"]["request"]), (False, "verification/setups/pr-proof-workflow/request.json"))
        self.assertLessEqual({"338", "548", "549"}, {e["example"] for e in io_["examples"]})
        depth = [s for s in io_["setups"] if s["batch"] == "java-pr-project-depth"]
        self.assertEqual(len(depth), 1)
        self.assertLessEqual({"commons-io-874", "commons-io-905"}, {c["case"] for c in depth[0]["cases"] if c["inInput"] and c["ready"]})
        self.assertIn("llm-dlc/loops/java-pr-project-depth-brief-results.md", [p["page"] for p in io_["results"]])
        # A shared-fixture proposal for each pair, whatever this machine's mirrors hold.
        pairs = {"io": (io_, ["apache/commons-io#874", "apache/commons-io#905"]),
                 "spring": (spring, ["spring-projects/spring-framework#37394", "spring-projects/spring-framework#37401"])}
        found = {}
        for name, (repo, pair) in pairs.items():
            among = [p for p in repo["sharedFixtures"] if not p.get("earlierRecord") and p["cases"] == pair]
            self.assertTrue(among, f"{name}: {repo['sharedFixtures']}")
            found[name] = among[0]
            self.assertTrue(all(c["pinsFrom"] and c["pinsFrom"].startswith("verification/") for c in repo["cases"]), "the revisions on record")
        # What it says of them depends on the mirrors, which are the machine's and not the checkout's.
        if all(c["changed"] for c in spring["cases"]):
            self.assertEqual(found["spring"]["strength"], "same-test-class")  # CompositeSet and CompositeMap: two files, one landed test class
            self.assertEqual(found["spring"]["shared"]["testFiles"], ["spring-core/src/test/java/org/springframework/util/CompositeMapTests.java"])
        else:
            self.assertEqual(found["spring"]["strength"], "same-repository")
        if all(c["changed"] for c in io_["cases"]):
            self.assertEqual((found["io"]["strength"], found["io"]["shared"]), ("same-package", {"packages": ["src/main/java/org/apache/commons/io/input"]}))
            # And #905 changes the class the control and example 338 are about.
            earlier = [e["path"] for p in io_["sharedFixtures"] if p.get("earlierRecord") and p["cases"] == ["apache/commons-io#905"] for e in p["earlier"]]
            self.assertEqual(earlier, ["examples/338-commons-io-bom-reset", control[0]["folder"]])
        else:
            self.assertEqual(found["io"]["strength"], "same-repository")
        # Lucene: example 403, whose class #16582 changes; Log4j 2: the discovery results, which name no repository.
        example = [e for e in lucene["examples"] if e["example"] == "403"]
        self.assertEqual([e["folder"] for e in example], ["examples/403-lucene-sorted-range"])
        if lucene["cases"][0]["changed"]:
            self.assertEqual([b["case"] for b in example[0]["bearsOn"]], ["apache/lucene#16582"])
        entry, = log4j["other"]
        self.assertEqual((entry["page"], entry["missing"]), ("llm-dlc/loops/in-the-loop-classpath-and-entry-discovery-brief-results.md", []))
        self.assertIn("verification/classpath-entry-discovery/log4j-replays.json", entry["paths"])
        self.assertEqual(document["registry"]["problems"], [])


if __name__ == "__main__":
    unittest.main()
