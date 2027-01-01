import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import again
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402



def receipt(status="established", at="2026-11-20", obligation="established", vacuous=False):
    return {"claim": {"target": {"claimKey": "q", "revisions": {"parent": "a"}}},
            "attempt": {"engine": "native", "id": at, "startedAt": at, "tools": {"jvmcontract": "made up"}},
            "conclusion": {"status": status, "vacuous": vacuous, "expectation": "yes",
                           "obligations": [{"kind": "property", "name": "p", "statement": "x", "status": obligation}]}}


REVISION = "0123456789abcdef0123456789abcdef01234567"


def oldest(verdict="verified", proof="jvmcontract's own checker (CaDiCaL): 1 properties proved"):
    """A record of the first days: flat, with neither a claim nor an attempt."""
    return {"verdict": verdict, "before": {"code": "a"}, "after": {"code": "b"}, "domain": "x: int[] of length ≤ 8 × y: int[] of length ≤ 8", "proof": proof}


def joint(verdict="verified", unresolved=1):
    return {"parts": [{"kind": "kernel", "subject": "k", "symbol": "k", "verdict": verdict, "reused": True}], "obligations": {"unresolved": unresolved}, "decisions": {}}


def second(status="established", attempt="new", claim="c", commit="new", vacuous=False, obligation="established", **evidence):
    return {"format": 2, "claim": {"id": claim}, "bundle": {"artifacts": [{"path": "verifier-output.txt"}]},
            "attempt": {"id": attempt, "engine": evidence.pop("engine", "native"), "execution": {}, "pipeline": {"sourceCommit": commit}},
            "conclusion": {"status": status, "label": "", "vacuous": vacuous, "expectation": "yes", "obligationKeys": {"property": "properties"},
                           "obligations": [{"kind": "property", "name": "p", "statement": "x", "status": obligation,
                                            "evidence": {"harness": "p", "assert": "x", "verdict": {"established": "verified"}.get(obligation, "violation")}}]},
            "evidence": {**oldest(), "coverage": {"vacuous": vacuous}, "domain": "x: int[] of length ≤ 8, not null × y: int[] of length ≤ 8, not null; no two the same array",
                         "joint": joint(),
                         "helpers": [{"callee": "h", "shared": True, "note": ""}], **evidence}}


class OlderLayout(unittest.TestCase):
    def test_an_answer_is_the_same_only_with_its_question_and_all_its_parts(self):
        stored = second(attempt="old", commit="old")
        self.assertTrue(again.compare_layout(stored, second())["same"])
        for now in (None, second("refuted"), second(claim="d"), second(vacuous=True), second(obligation="refuted"), second(engine="jbmc"),
                    second(after={"code": "c"}), second(domain="x: int[] of length ≤ 4"), second(joint=joint("violation")), second(joint=joint(unresolved=2)),
                    second(helpers=[{"callee": "h", "shared": False}])):
            self.assertFalse(again.compare_layout(stored, now)["same"])
        for key, value in (("vacuous", True), ("obligations", [{**stored["conclusion"]["obligations"][0], "status": "refuted"}])):
            said = {**stored, "conclusion": {**stored["conclusion"], key: value}}  # the stored conclusion counts, whatever its evidence says
            self.assertFalse(again.compare_layout(said, second())["same"])

        # The oldest records have no claim ID and less to say of the domain, in which the same always held.
        plain = second(joint=None, helpers=None)
        plain["conclusion"].update(obligations=[], obligationKeys={})
        self.assertTrue(again.compare_layout(oldest(), plain)["same"])
        self.assertFalse(again.compare_layout(oldest("violation"), plain)["same"])
        self.assertFalse(again.compare_layout({**oldest(), "after": {"code": "c"}}, plain)["same"])

    # guards: esc-e5226e6019984f4fa5a5ba5333837ca2
    def test_a_run_keeps_the_new_record_and_leaves_the_example_as_it_was(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(name, record):
                (root / "examples" / name).mkdir(parents=True)
                (root / "examples" / name / "result.json").write_text(json.dumps(record))
            put("121-another-checker", oldest(proof="JBMC 6.11.0: 2 properties proved"))
            put("122-first-days", oldest())
            put("123-sample", second(attempt="old", commit="old"))
            put("124-no-answer", second("unresolved", commit="old"))
            put("125-asked-since", second())
            page, index = root / "examples/123-sample/result.json", root / "examples/index.json"
            index.write_text("old")
            before = page.read_text()

            def build(*args, **kwargs):
                if answers:
                    page.write_text(json.dumps(answers.pop()))
                    (page.parent / "verifier-output.txt").write_text("said")
                index.write_text("new")
                for f in (page.parent / "notes.md", root / "examples/tags.json"):
                    f.write_text("somebody else's")
                return subprocess.CompletedProcess([], 0 if answered else 1, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                  patch.object(again, "declared", lambda batch, row: {}),  # the made-up folder has no inputs.json: they have a test of their own
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(list(again.old_layout()), ["122-first-days", "123-sample"])
                batch, pinned, portion = again.layout("now"), again.layout("now", REVISION), again.layout("now", REVISION, ["123"])
                for answers, expected in (([second()], 0), ([second("refuted")], 1), ([], 1)):
                    answered = bool(answers)
                    self.assertEqual(again.main(["run", "123"]), expected)
                    said = json.loads((root / "results/123.json").read_text())["tasks"][again.LAYOUT]
                    self.assertEqual(said["after"] is not None, answered)
                    kept = {f.name for f in (root / "results" / again.LAYOUT / "123-sample").iterdir()}
                    self.assertEqual(kept, {"result.json", "verifier-output.txt"} if answered else set())
                    self.assertEqual((page.read_text(), index.read_text()), (before, "old"))
                    self.assertEqual({f.name for f in page.parent.iterdir()}, {"result.json", "notes.md"})
                    self.assertEqual((root / "examples/tags.json").read_text(), "somebody else's")
        self.assertEqual([r["row"] for r in batch["rows"]], ["122", "123"])
        self.assertEqual(batch["template"]["links"]["afterBriefs"], again.LAYOUT_AFTER)
        self.assertNotIn("afterBriefs", pinned["template"]["links"])  # a job can't have both
        self.assertEqual(pinned["template"]["source"], {"revision": REVISION})
        self.assertEqual([r["row"] for r in pinned["rows"]], ["122", "123"])
        # This batch was never queued: a row of a later portion is not written at all.
        self.assertEqual([(r["row"], r["override"]["source"]) for r in portion["rows"]], [("123", {"revision": REVISION})])
        self.assertEqual(portion["rows"][0]["override"]["links"], {"findings": ["VF-055"], "examples": ["123"]})  # no condition, and the row's own name


    def test_an_older_layout_run_keeps_the_statistics_the_checker_printed_and_fails_without_them(self):
        printed = {"target": "A#b", "verdict": "verified", "proof": "1 properties proved",
                   "search": {"engine": "native", "native": {"paths": 3, "cycles": [146097]}}, "stated": {"search": "no check"}}
        printed["pair"] = {"target": "Pair#agree", "search": printed["search"]}  # the same search again, no second check

        def run(logs, search={"engine": "native", "native": {"paths": 3}}, work=True, change=lambda record: None):
            """One run of 123. build.py's record has the counts without the lists, the attempt's logs have what was printed."""
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                page = root / "examples/123-sample/result.json"
                page.parent.mkdir(parents=True)
                page.write_text(json.dumps(second(attempt="old", commit="old")))

                def build(*args, **kwargs):
                    new = second(**({"search": search} if search else {}))
                    change(new)
                    page.write_text(json.dumps(new))
                    (page.parent / "verifier-output.txt").write_text("said")
                    folder = root / "work/.build-py/examples-x/attempts/123/attempt-y/logs"
                    folder.mkdir(parents=True)
                    for name, text in logs.items():
                        (folder / name).write_text(text)
                    return subprocess.CompletedProcess([], 0, stdout="")

                environment = {"VERIFY_WORKDIR": str(root / "work")} if work else {}
                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", build),
                      patch.dict(again.os.environ, environment), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                    again.os.environ.pop("VERIFY_WORKDIR", None) if not work else None
                    exits = again.main(["run", "123"])
                report = json.loads((root / "results/123.json").read_text())
                return exits, report["withoutStatistics"], report["tasks"][again.LAYOUT]

        logs = {"01-compile.stdout": "no JSON here", "02-jvmcontract-equivalence.stdout": json.dumps(printed), "03-jvmcontract-prove.stdout": json.dumps([printed])}
        exits, blind, row = run(logs)
        kept = {k: printed[k] for k in ("target", "verdict", "proof", "search")}
        self.assertEqual((exits, blind, row["same"], row["statistics"]), (0, [], True, [kept, kept]))  # the list of cycles is there
        # The record says a checker searched, and nothing shows what it printed: outside a job, or a job without the log.
        def property_only(record):  # as for 149: the record's own search is empty, its property has one
            record["conclusion"]["obligations"][0]["evidence"]["search"] = {"engine": "native", "native": {"paths": 3}}
        for missing in (run({}), run(logs, work=False), run({"02-jvmcontract-equivalence.stdout": json.dumps({**printed, "search": {"engine": "native"}})}),
                        run({}, search=None, change=property_only)):
            self.assertEqual((missing[0], missing[1], missing[2]["same"], missing[2]["statistics"]), (1, [again.LAYOUT], True, None))
        # An effect or joint run: its commands print no statistics and its record has no search. Nothing is missing.
        exits, blind, row = run({"02-jvmcontract-effects-json.stdout": json.dumps([{"entry": "e", "checked": {"outcome": {"verdict": "verified"}, "proof": "p"}}])}, search=None)
        self.assertEqual((exits, blind, "statistics" in row), (0, [], False))


class Compare(unittest.TestCase):
    def test_a_verdict_is_the_same_only_with_its_obligations_and_a_task_without_one_is_not(self):
        self.assertTrue(again.compare(receipt(), receipt(at="2026-12-24"))["same"])
        for now in (receipt("refuted"), receipt(obligation="open"), receipt(vacuous=True), None):
            self.assertFalse(again.compare(receipt(), now)["same"])

        legacy = receipt()
        legacy["claim"]["statement"] = {"claim": {"key": legacy["claim"]["target"].pop("claimKey")}}
        self.assertTrue(again.compare(legacy, receipt())["same"])
        changed, other, engine, duplicate, statement = (receipt() for _ in range(5))
        changed["claim"]["target"]["claimKey"] = "another"
        other["claim"]["target"]["revisions"]["parent"] = "b"
        engine["attempt"]["engine"] = "another"
        duplicate["conclusion"]["obligations"].insert(0, receipt(obligation="refuted")["conclusion"]["obligations"][0])
        statement["conclusion"]["obligations"][0]["statement"] = "y"
        for now in (changed, other, engine, duplicate, statement):
            self.assertFalse(again.compare(legacy, now)["same"])

    def test_a_failed_build_cannot_pass_with_a_matching_receipt(self):
        def emit(date):
            folder = root / "examples/123-sample/receipts/example" / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(at=date)))
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"observations": [{"search": {"native": {"paths": 1}}}]}}))

        def build(*args, **kwargs):
            emit("2026-12-23")
            return subprocess.CompletedProcess([], 1, stdout="")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            emit("2026-11-01")
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()),
                  contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(again.run("123", ["example"], None), 1)
            report = json.loads((root / "results/123.json").read_text())
            self.assertTrue(report["tasks"]["example"]["same"])
            self.assertEqual((report["buildExit"], report["changed"], report["withoutStatistics"]), (1, [], []))  # the build alone fails it

    def test_every_decided_task_leaves_the_checkers_statistics_and_one_without_them_fails(self):
        search = {"engine": "native", "native": {"paths": 1, "cycles": [146097]}}

        def emit(date, status="established", said=None):
            folder = root / "examples/123-sample/receipts/example" / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(status, at=date)))
            if said is not None:
                (folder / "records/verifier.json").write_text(json.dumps(said))

        def record(search):
            return {"record": {"identities": {"jvmcontract": "digest", "commit": "c", "libTree": "t", "jdkHome": "/somewhere"},
                               "observations": [{"target": "A#b", "verdict": "verified", "proof": "1 properties proved", "search": search, "work": "w"}]}}

        partly = record(search)
        # A pair of versions repeats its search under `pair`. That is no second check, and can't stand in for a silent one.
        partly["record"]["observations"][0]["pair"] = {"target": "Pair#agree", "search": search}
        partly["record"]["observations"].append({"target": "A#c", "verdict": "verified", "search": None})
        paired = record(search)
        paired["record"]["observations"][0]["pair"] = {"target": "Pair#agree", "search": search}
        runs = (("same verdict, with statistics", "established", record(search), 0, [], []),
                ("same verdict, a pair of versions", "established", paired, 0, [], []),
                ("same verdict, no record of the checker", "established", None, 1, [], ["example"]),
                ("same verdict, a record without the search", "established", record(None), 1, [], ["example"]),
                ("same verdict, a search without the engine's own counts", "established", record({"engine": "native", "seconds": 0.1}), 1, [], ["example"]),
                ("same verdict, one check of two says nothing of its search", "established", partly, 1, [], ["example"]),
                ("another verdict", "refuted", record(search), 1, ["example"], []))
        for name, status, said, exits, changed, blind in runs:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                emit("2026-11-01", said=record({"engine": "native", "native": {"paths": 9}}))
                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                      patch.object(again.subprocess, "run", lambda *a, **k: emit("2026-12-26", status, said) or subprocess.CompletedProcess([], 0, stdout="")),
                      contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.run("123", ["example"], None), exits)
                report = json.loads((root / "results/123.json").read_text())
                row = report["tasks"]["example"]
                self.assertEqual((report["changed"], report["withoutStatistics"]), (changed, blind))
                self.assertEqual(row["same"], not changed)  # the statistics are no part of the comparison
                self.assertEqual("without statistics" in printed.getvalue(), bool(blind))
                if exits == 0 or changed:
                    # The new attempt's, never the stored one's, and only what names the proof and its checker.
                    self.assertEqual(row["statistics"], [{"target": "A#b", "verdict": "verified", "proof": "1 properties proved", "search": search,
                                                          "checker": {"jvmcontract": "digest", "commit": "c", "libTree": "t"}}])
                else:
                    self.assertIsNone(row["statistics"])
                self.assertEqual((root / "results/changed").exists(), bool(changed))  # whole receipts only for a changed task

    def test_a_task_is_asked_with_the_solver_its_stored_answer_came_from(self):
        held = {"fetchedFrom": "local-mirror:project.git", "mirror": {"name": "project.git", "folder": "/m/project.git", "origin": "https://github.com/example/project.git",
                                                                      "of": "https://github.com/example/project"}}

        def emit(task, date, solver, status="established"):
            folder = root / "examples/123-sample/receipts" / task / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(status, at=date)))
            environment = {"LANG": "C.UTF-8", **({again.SOLVER: solver} if solver else {})}
            # In December the commit of task a's revision `fix` comes from a local mirror, and its record of the checker says so.
            scope = {"revisions": {"parent": {"commit": "p"}, "fix": {"commit": "f", **({"checkout": held} if (task, date[:7]) == ("a", "2026-12") else {})}}}
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"identities": {"environment": environment, "scope": scope},
                                                                                  "observations": [{"search": {"native": {"paths": 1}}}]}}))

        def run(answer=lambda task, solver: solver, exits=(0, 0)):
            """One run of three tasks. `answer` is the setting the new attempt of a task records, given the one it was asked with."""
            calls.clear()
            def build(argv, env, **kwargs):
                tasks = argv[argv.index("--tasks") + 1].split(",")
                calls.append((tasks, env.get(again.SOLVER), env.get(again.BITWUZLA)))
                dates.append(f"2026-12-{10 + len(dates)}")
                for task in tasks:
                    emit(task, dates[-1], answer(task, env.get(again.SOLVER)))
                return subprocess.CompletedProcess([], exits[len(calls) - 1], stdout=f"build {len(calls)}\n")
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", build),
                  patch.dict(again.os.environ, {again.SOLVER: "cadical-finite", again.BITWUZLA: "/made/up"}),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as warned):
                code = again.run("123", ["a", "b", "c"], "60")
            return code, json.loads((root / "results/123.json").read_text()), warned.getvalue()

        calls, dates = [], []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            emit("a", "2026-11-01", "bitwuzla-finite")
            emit("b", "2026-11-01", None)
            emit("c", "2026-11-01", "bitwuzla-finite")
            emit("c", "2026-10-01", "bitwuzla-words")  # an earlier attempt's setting is not the stored answer's
            code, report, warned = run()
            # A build for each setting. The setting this process has is not passed on to the task that was decided without one.
            self.assertEqual(calls, [(["a", "c"], "bitwuzla-finite", "/made/up"), (["b"], None, None)])  # the library only where it is loaded
            self.assertEqual((code, report["changed"], report["buildExit"]), (0, [], 0))
            self.assertEqual([report["tasks"][t]["solver"] for t in "abc"],
                             [{"before": "bitwuzla-finite", "after": "bitwuzla-finite"}, {"before": None, "after": None}, {"before": "bitwuzla-finite", "after": "bitwuzla-finite"}])
            self.assertIn("no Bitwuzla at /made/up", warned)
            # A commit that a local mirror gave is named in the report, beside the comparison and not in it.
            self.assertEqual((report["tasks"]["a"]["mirrors"], report["tasks"]["a"]["same"], "mirrors" in report["tasks"]["b"]), ({"fix": held}, True, False))
            # The same verdict from another solver is not the stored answer again, in either direction. Its receipt is kept whole.
            code, report, _ = run(lambda task, solver: None if task == "a" else "bitwuzla-finite")
            self.assertEqual((code, report["changed"]), (1, ["a", "b"]))
            self.assertEqual((report["tasks"]["a"]["solver"], report["tasks"]["a"]["before"]["status"], report["tasks"]["a"]["after"]["status"]),
                             ({"before": "bitwuzla-finite", "after": None}, "established", "established"))
            self.assertTrue((root / "results/changed/123-sample/a").is_dir())
            # The second build's failure fails the run, whatever the first one did.
            for folder in (root / "examples/123-sample/receipts").glob("*/2026-12-*"):
                again.shutil.rmtree(folder)
            code, report, _ = run(exits=(0, 3))
            self.assertEqual((code, report["changed"], report["buildExit"]), (1, [], 3))

    def test_a_task_without_a_new_verdict_is_missing_and_not_also_without_statistics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "examples/123-sample/receipts/example/2026-11-01"
            folder.mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt()))
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                  patch.object(again.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess([], 0, stdout="")),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(again.run("123", ["example"], None), 1)
            report = json.loads((root / "results/123.json").read_text())
        self.assertEqual((report["changed"], report["withoutStatistics"], report["tasks"]["example"]["statistics"]), (["example"], [], None))

    def test_a_revision_takes_the_place_of_the_condition_for_the_rows_of_a_portion_only(self):
        document = {"batch": "b", "template": {"links": {"findings": ["VF-055"], "afterBriefs": ["p"]}},
                    "rows": [{"row": "105", "vars": {}, "override": {"resources": {"memory": "3G"}}}, {"row": "197", "vars": {}}]}
        self.assertIs(again.pinned(document, None, None), document)
        self.enterContext(patch.object(again, "declared", lambda batch, row: {}))  # the inputs have a test of their own
        whole = again.pinned(document, REVISION, None)
        self.assertEqual((whole["template"]["links"], whole["template"]["source"], whole["rows"]),
                         ({"findings": ["VF-055"]}, {"revision": REVISION}, document["rows"]))
        part = again.pinned(document, REVISION, ["197"])
        self.assertEqual(part["template"], document["template"])  # a row of a later portion waits as it was queued
        self.assertEqual(part["rows"], [document["rows"][0], {"row": "197", "vars": {}, "override": {"links": {"findings": ["VF-055"]}, "source": {"revision": REVISION}}}])
        kept = again.pinned(document, REVISION, ["105"])["rows"][0]["override"]
        self.assertEqual((kept["resources"], kept["source"]), ({"memory": "3G"}, {"revision": REVISION}))
        self.assertEqual([r["row"] for r in again.pinned(document, REVISION, ["197"], queued=False)["rows"]], ["197"])
        for wrong in (("develop", None), ("abcd", None), (REVISION, ["198"])):  # a name can move, and a short ID is another work to the queue
            with self.assertRaises(SystemExit):
                again.pinned(document, *wrong)

    def test_a_row_keeps_the_limit_of_its_stored_answers_unless_it_has_one_of_its_own(self):
        self.assertEqual(again.LIMITS, {"326": 120})  # one row, by the user's word: another one is another decision
        self.assertEqual(again.limited("326", [30, 30], 6, 22.0), (120, 17))  # room for all six tasks to use it up
        self.assertEqual(again.limited("316", [60, 30], 6, 22.0), (60, 6))
        self.assertEqual(again.limited("197", [], 3, 400.0), (None, 18))

    # guards: esc-9bf6183f0053486bad3b53e1a9b6d3e4
    def test_a_released_row_declares_what_it_reads_and_a_row_that_must_fetch_stays_as_it_was_written(self):
        document = {"batch": "b", "template": {"links": {"afterBriefs": ["p"]}, "requires": ["java"]},
                    "rows": [{"row": "197", "vars": {}}, {"row": "313", "vars": {}}, {"row": "314", "vars": {}}]}
        made_up = {"operation": {"reads": ["~/made-up"]}, "variables": {"JAVA_HOME": "~/jdk"}, "fetch": {"b": {"313": "fetches its sources"}, "c": {"197": "another batch"}}}
        says = {"needs": [{"readiness": "k" * 64}], "environment": {"network": "none", "variables": {"JAVA_HOME": str(Path.home() / "jdk")}}}
        with patch.object(again, "inputs", lambda: made_up), patch.object(again, "inputs_key", lambda operation: "k" * 64):
            self.assertEqual((again.declared("b", "197"), again.declared("b", "313")), (says, {}))
            with patch.object(again, "LISTED", ["--listed"]):  # `ready ... --listed` tries a listed row on the inputs all the same
                self.assertEqual(again.declared("b", "313"), says)
            part = {r["row"]: r for r in again.pinned(document, REVISION, ["197", "313"])["rows"]}
            self.assertEqual(part["197"]["override"], {"links": {}, "source": {"revision": REVISION}, **says})
            # A job that needs a readiness has no network, and this row's preparation fetches: its job says what it said before.
            self.assertEqual(part["313"]["override"], {"links": {}, "source": {"revision": REVISION}})
            self.assertEqual(part["314"], {"row": "314", "vars": {}})  # not released: nothing changes its work
            whole = {r["row"]: r for r in again.pinned(document, REVISION, None)["rows"]}
            self.assertEqual((whole["197"]["override"], whole["313"], whole["314"]["override"]), (says, {"row": "313", "vars": {}}, says))
            # The job the queue writes for the row: the template's words, then the row's own.
            job = again.job_of(again.pinned({**document, "template": {**document["template"], "steps": [{"run": "x {row} {{y}} {batch}"}]}}, REVISION, ["197"]), "197")
            self.assertEqual((job["steps"], job["needs"], job["requires"]), ([{"run": "x 197 {y} b"}], says["needs"], ["java"]))
        # A row whose preparation takes a pinned commit from a local mirror names the mirrors as a second readiness and the
        # variable that points the example tools there. No other row's job changes by a byte: its work was released before.
        held = {**made_up, "fetch": {}, "mirrors": {"operation": {"reads": ["~/mirrors"]}, "variables": {"TARGETS_GIT_MIRRORS": "~/mirrors"},
                                                    "rows": {"b": {"313": "https://github.com/example/project"}, "c": {"197": "another batch"}}}}
        with patch.object(again, "inputs", lambda: held), patch.object(again, "inputs_key", lambda operation: ("m" if operation["reads"] == ["~/mirrors"] else "k") * 64):
            self.assertEqual(again.declared("b", "197"), says)
            self.assertEqual(again.declared("b", "313"), {"needs": [{"readiness": "k" * 64}, {"readiness": "m" * 64}], "environment": {"network": "none", "variables": {
                "JAVA_HOME": str(Path.home() / "jdk"), "TARGETS_GIT_MIRRORS": str(Path.home() / "mirrors")}}})
            # Rows released at an earlier revision keep it, so their jobs are the same work and are not written again.
            later = "b" * 40
            mixed = {r["row"]: r for r in again.pinned(document, REVISION, {"197": REVISION, "313": later})["rows"]}
            self.assertEqual(mixed["197"], part["197"])
            self.assertEqual((mixed["313"]["override"]["source"], len(mixed["313"]["override"]["needs"]), mixed["314"]), ({"revision": later}, 2, {"row": "314", "vars": {}}))
            with self.assertRaises(SystemExit):
                again.pinned(document, REVISION, {"197": REVISION, "313": "develop"})
            # On the command line: REVISION ROWS more than once, and no row with two revisions.
            asked = []
            with patch.object(again, "manifest", lambda *arguments: asked.append(arguments) or {}), patch("builtins.print"):
                self.assertEqual(again.main(["manifest", "then", REVISION, "197,312", later, "313"]), 0)
                with self.assertRaises(SystemExit):
                    again.main(["manifest", "then", REVISION, "197,312", later, "312"])
            self.assertEqual(asked, [("then", REVISION, {"197": REVISION, "312": REVISION, "313": later})])

    def test_the_request_the_queue_reads_is_the_operation_the_jobs_name_and_every_listed_row_is_one(self):
        said = again.inputs()
        for part in (said, said["mirrors"]):
            request = again.ROOT / "verification/readiness" / f"{again.inputs_key(part['operation'])}.json"
            self.assertEqual(json.loads(request.read_text()), part["operation"])
        # The first operation is the one that the jobs released before the mirrors name: its key must never move.
        self.assertEqual(again.inputs_key(said["operation"]), "924fe52937903b94110b18174b0e8ea2b04af9bdacecccc8584bf316fc959a57")
        files = {"older-example-proofs": "batch.json", again.BESIDE: "beside.json", "older-layout-answers": "older-layout.json",
                 again.OUTSIDE: "outside.json", again.STATEMENTS: "statements.json"}
        self.assertLessEqual(set(said["fetch"]), set(files))
        for batch, rows in said["fetch"].items():
            written = json.loads((again.HERE / files[batch]).read_text())
            self.assertEqual(written["batch"], batch)
            self.assertLessEqual(set(rows), {r["row"] for r in written["rows"]}, batch)
            self.assertTrue(all(why.strip() for why in rows.values()))
        # A row that takes its commits from a mirror is a row of its batch, is not also listed as one that can't run, and
        # names the project its example's target.json names: the mirror must be that project's.
        for batch, rows in said["mirrors"]["rows"].items():
            written = {r["row"]: r for r in json.loads((again.HERE / files[batch]).read_text())["rows"]}
            self.assertLessEqual(set(rows), set(written), batch)
            self.assertFalse(set(rows) & set(said["fetch"].get(batch) or {}), batch)
            for row, project in rows.items():
                target = json.loads((again.ROOT / "examples" / written[row]["vars"]["example"] / "target.json").read_text())
                self.assertEqual(project, target["history"]["repository"], row)

    def test_a_job_of_its_own_is_asked_again_without_its_condition_in_place_of_the_queued_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "verification/jobs/2026/12/23").mkdir(parents=True)
            queued = {"$schema": "s", "schema": "verification-job/v1", "id": "j147", "title": "t", "submitted": {"at": "then"}, "priority": -1,
                      "links": {"examples": ["147"], "afterBriefs": ["p"]}, "steps": [{"name": "n", "run": "r"}], "format": 13}
            (root / "verification/jobs/2026/12/23/j147.json").write_text(json.dumps(queued))
            (root / "verification/jobs/2026/12/23/row.json").write_text(json.dumps({**queued, "id": "row", "batch": {"id": "b", "row": "1"}}))
            (root / "verification/jobs/2026/12/23/free.json").write_text(json.dumps({**queued, "id": "free", "links": {}}))
            says = {"needs": [{"readiness": "k" * 64}], "environment": {"network": "none", "variables": {"JAVA_HOME": "/jdk"}}}
            with patch.object(again, "ROOT", root), patch.object(again, "declared", lambda batch, name: {}):
                self.assertEqual(again.single("j147"), {"schema": "verification-job/v1", "title": "t", "priority": -1, "links": {"examples": ["147"]},
                                                        "steps": [{"name": "n", "run": "r"}], "supersedes": "j147"})
            # Only the second format can name a readiness, so a job of the first is written in its words, with nothing lost.
            first = {**queued, "kind": "example", "capabilities": ["B11"], "env": {"X": "1"}, "outputs": ["out/a.json"]}
            (root / "verification/jobs/2026/12/23/j147.json").write_text(json.dumps(first))
            with patch.object(again, "ROOT", root), patch.object(again, "declared", lambda batch, name: says if (batch, name) == ("single", "j147") else {}):
                self.assertEqual(again.single("j147"), {"schema": "itl-job/v2", "purpose": "verify", "workload": "verification", "title": "t", "priority": -1,
                                                        "links": {"examples": ["147"]}, "labels": {"capability": ["B11"]}, "steps": [{"name": "n", "run": "r"}],
                                                        "outputs": [{"path": "out/a.json", "required": False}], "supersedes": "j147", "needs": says["needs"],
                                                        "environment": {"network": "none", "variables": {"X": "1", "JAVA_HOME": "/jdk"}}})
            with patch.object(again, "ROOT", root):
                for other in ("row", "free", "no-such-job"):
                    with self.assertRaises(SystemExit):
                        again.single(other)

    def test_the_queue_is_counted_by_what_each_rows_job_waits_for(self):
        def batch(name, rows):
            return lambda created: {"batch": name, "rows": [{"row": r} for r in rows]}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(path, document):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(json.dumps(document))
            put("verification/batches/a.json", {"rows": {"1": {"current": "j1"}, "2": {"current": "j2"}, "3": {"current": "j3"}, "4": {"current": "gone"}}})
            put("verification/jobs/2026/12/26/j1.json", {"source": {"revision": REVISION}, "links": {}})
            put("verification/jobs/2026/12/23/j2.json", {"links": {"afterBriefs": ["p"]}})
            put("verification/jobs/2026/12/26/j3.json", {"source": {"revision": "f" * 40}, "links": {}})
            with (patch.object(again, "ROOT", root), patch.object(again, "manifest", batch("a", "12345")), patch.object(again, "beside", batch("b", "1")),
                  patch.object(again, "layout", batch("c", [])), patch.object(again, "outside", batch("d", "12")), patch.object(again, "statements", batch("e", "1"))):
                self.assertEqual(again.queued(REVISION), [f"a: 5 rows, 4 in the queue; 1 on {REVISION[:12]}; 1 wait for briefs; neither, or not in the queue: 3, 4, 5",
                                                          "b: not in the queue, 1 rows to come", "c: not in the queue, 0 rows to come", "d: not in the queue, 2 rows to come",
                                                          "e: not in the queue, 1 rows to come"])
                self.assertIn("0 on no revision; 1 wait for briefs; neither, or not in the queue: 1, 3, 4, 5", again.queued()[0])
                # A later submission that names only its own rows takes the earlier ones out of the batch. Their jobs stay.
                put("verification/batches/a.json", {"rows": {"1": {"current": "j1"}, "2": {"current": "j2"}}, "withdrawn": ["1"]})
                self.assertEqual(again.queued(REVISION)[0], f"a: 5 rows, 1 in the queue; 0 on {REVISION[:12]}; 1 wait for briefs; "
                                                            "neither, or not in the queue: 3, 4, 5; WITHDRAWN by a submission that left them out: 1")

    def test_a_job_runs_again_only_for_the_answers_that_still_rest_on_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(path, document):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(json.dumps(document))
            work = "verification/.work-123/recorded"
            sample = {"tasks": [{"id": "a", "besideRoute": {"job": "j1"}}, {"id": "b", "besideRoute": {"job": "new"}}, {"id": "c"}]}
            put("examples/123-sample/target.json", {**sample, "preparation": {"artifacts": [{"revision": "fix", "url": "https://x/a-1.jar", "sha256": "0" * 64}]}})
            put("verification/jobs/j1.json", {"requires": ["java"], "resources": {"memory": "4G", "notes": "n"}, "outputs": [f"{work}/a/o.json", f"{work}/b/o.json"],
                                              "steps": [{"name": x, "run": f"python3 p/prove.py {x} --work {work}"} for x in "ab"]})
            put("verification/results/j1/result.json", {"sourceCommit": "old"})
            put("verification/results/new/result.json", {"sourceCommit": "new"})
            says = {"needs": [{"readiness": "k" * 64}], "environment": {"network": "none", "variables": {}}}
            with patch.object(again, "ROOT", root), patch.object(again, "fixed", lambda commit: commit == "new"):
                row, = again.beside("2026-12-23T00:00:00+00:00")["rows"]
                # A released row has no network. Its scripts would download their JARs, so a first step lays them from the cache.
                with patch.object(again, "declared", lambda batch, name: says):
                    released, = again.beside("2026-12-23T00:00:00+00:00", REVISION, ["123-1"])["rows"]
                with patch.object(again, "declared", lambda batch, name: {}):  # a row that can't run on the inputs keeps its steps
                    listed, = again.beside("2026-12-23T00:00:00+00:00", REVISION, ["123-1"])["rows"]
                # An example that pins no JARs has scripts without --jars (307 compiles a slice): its steps stay, with the inputs.
                put("examples/123-sample/target.json", {**sample, "preparation": {"route": "source-slice"}})
                with patch.object(again, "declared", lambda batch, name: says):
                    slice_, = again.beside("2026-12-23T00:00:00+00:00", REVISION, ["123-1"])["rows"]
                # With the mirrors as a second readiness, the job also keeps the preparation records of its tasks' revisions.
                two = {**says, "needs": [*says["needs"], {"readiness": "m" * 64}]}
                with patch.object(again, "declared", lambda batch, name: two), \
                        patch.object(again, "prepared", lambda example, steps: [f"{example}/{len(steps)}/prepared.json"]):
                    kept, = again.beside("2026-12-23T00:00:00+00:00", REVISION, ["123-1"])["rows"]
                self.assertEqual(kept["override"]["outputs"], [*row["override"].get("outputs", []), f"123-sample/{len(slice_['override']['steps'])}/prepared.json"])
                self.assertEqual(kept["override"]["steps"], slice_["override"]["steps"])
                # Which records those are: the two revisions of each named task's pair, where the script prepares them.
                put("examples/123-sample/target.json", {"tasks": [{"id": "a", "pair": "fix"}, {"id": "b"}],
                                                        "history": {"pairs": [{"name": "fix", "before": "parent", "after": "fixed"}]}})
                self.assertEqual(again.prepared("123-sample", [{"run": "python3 examples/123-sample/proofs/prove.py a --timeout 9 --work w/x"},
                                                               {"run": "python3 examples/123-sample/proofs/prove.py b --work w/x"}, {"run": "true"}]),
                                 ["w/x/a/prepare/parent/prepared.json", "w/x/a/prepare/fixed/prepared.json"])
        fresh = f"verification/.work-123/{again.BESIDE}"
        self.assertEqual(row["override"], {"steps": [{"name": "a", "run": f"python3 p/prove.py a --work {fresh}"}], "outputs": [f"{fresh}/a/o.json"],
                                           "requires": ["java"], "resources": {"memory": "4G"}})
        self.assertEqual(released["override"]["steps"],
                         [{"name": "the pinned JARs, from the cache", "run": f"python3 verification/experiments/older-proofs-again/again.py jars 123 {fresh}/jars", "cwd": "."},
                          {"name": "a", "run": f"python3 p/prove.py a --work {fresh} --jars {fresh}/jars"}])
        self.assertEqual((released["override"]["needs"], released["override"]["source"]), (says["needs"], {"revision": REVISION}))
        self.assertEqual((listed["override"]["steps"], "needs" in listed["override"]), (row["override"]["steps"], False))
        self.assertEqual((slice_["override"]["steps"], slice_["override"]["needs"]), (row["override"]["steps"], says["needs"]))

    # guards: esc-9bf6183f0053486bad3b53e1a9b6d3e4
    def test_the_pinned_jars_come_from_the_cache_by_name_and_a_missing_one_fails_the_step(self):
        import hashlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            here = hashlib.sha256(b"a jar").hexdigest()
            (root / "cache/sha256" / here[:2]).mkdir(parents=True)
            (root / "cache/sha256" / here[:2] / here).write_bytes(b"a jar")
            (root / "examples/123-sample").mkdir(parents=True)
            pins = [{"revision": "fix", "url": "https://repo.maven.apache.org/maven2/g/a/1/a-1.jar", "sha256": here}]
            (root / "examples/123-sample/target.json").write_text(json.dumps({"preparation": {"artifacts": pins}}))
            sys.path.insert(0, str(again.HERE.parents[2] / "examples/tools"))
            from targets import runtime_maven
            with (patch.object(again, "ROOT", root), patch.object(runtime_maven, "CACHE", root / "cache"), contextlib.redirect_stdout(io.StringIO()) as said,
                  contextlib.redirect_stderr(io.StringIO()) as errors):
                self.assertEqual(again.jars("123", root / "out"), 0)
                self.assertEqual(((root / "out/a-1.jar").read_bytes(), "rechecked" in said.getvalue()), (b"a jar", True))
                gone = [*pins, {"revision": "fix", "url": "https://repo.maven.apache.org/maven2/g/b/1/b-1.jar", "sha256": "0" * 64}]
                (root / "examples/123-sample/target.json").write_text(json.dumps({"preparation": {"artifacts": gone}}))
                self.assertEqual(again.jars("123", root / "out"), 1)  # nothing is fetched in its place
                self.assertIn("not in the cache", errors.getvalue())
                self.assertIn("b-1.jar", errors.getvalue())
                self.assertFalse((root / "out/b-1.jar").exists())

    def test_an_answer_kept_outside_the_receipts_is_asked_through_the_same_build_and_compared_with_its_own_file(self):
        def emit(folder, status="established", date="2026-11-22", commit="old"):
            (folder / "records").mkdir(parents=True)
            said = receipt(status, at=date)
            said["attempt"]["pipeline"] = {"sourceCommit": commit}
            (folder / "result.json").write_text(json.dumps(said))
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"observations": [{"search": {"native": {"paths": 1}}}]}}))
            return str((folder / "result.json").relative_to(root))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            receipts = root / "examples/123-sample/receipts"
            table = {"123-sample": {"limit": 180, "tasks": {
                "a": emit(root / "verification/results/j1/outputs/examples/123-sample/records/stage/a/2026-11-22"),  # only a job's results keep it
                "b": emit(root / "examples/123-sample/records/stage/b/2026-11-22", "refuted"),
                "c": emit(root / "examples/123-sample/records/stage/c/2026-11-22")}}}
            emit(receipts / "a/2026-11-21", None)  # the example's own receipt of a is undecided, from an earlier attempt
            emit(receipts / "c/2026-11-23")  # c has a decided receipt of an older checker too: the batch of receipts asks it
            (root / "stored.json").write_text(json.dumps(table))
            (root / "examples/123-sample/target.json").write_text("{}")
            calls = []

            def build(argv, **kwargs):
                calls.append(argv[2:])
                emit(receipts / "a/2026-12-26", "established", "2026-12-26")
                emit(receipts / "b/2026-12-26", "established", "2026-12-26")
                return subprocess.CompletedProcess([], 0, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                  patch.object(again, "declared", lambda batch, row: {}),  # the made-up folder has no inputs.json: they have a test of their own
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(list(again.stored()["123-sample"]["tasks"]), ["a", "b"])
                row, = again.outside("now", REVISION, ["123"])["rows"]
                self.assertEqual(again.main(["stored", "123", "180"]), 1)
                with self.assertRaises(SystemExit):
                    again.main(["stored", "124"])
                # A stored file that is no decided answer of an older checker stops everything that reads the table.
                (root / "stored.json").write_text(json.dumps({"123-sample": {"tasks": {"d": emit(root / "elsewhere/d/x", "unresolved")}}}))
                with self.assertRaises(SystemExit):
                    again.stored()
            self.assertEqual(calls, [["123", "--tasks", "a,b", "--checker-seconds", "180"]])
            report = json.loads((root / "results/stored/123.json").read_text())
            self.assertFalse((root / "results/123.json").exists())  # the batch of receipts writes that one
            self.assertEqual((report["changed"], report["tasks"]["a"]["same"], report["tasks"]["a"]["before"]["attempt"]), (["b"], True, "2026-11-22"))
            self.assertEqual((report["tasks"]["b"]["before"]["status"], report["tasks"]["b"]["after"]["status"]), ("refuted", "established"))
            self.assertTrue((root / "results/stored/changed/123-sample/b/2026-12-26").is_dir())
        self.assertEqual((row["row"], row["vars"]), ("123", {"example": "123-sample", "kind": "stored", "count": "2", "limit": " 180"}))
        self.assertEqual(row["override"]["outputs"][0], "./results/stored/123.json")  # the script's folder is the root here
        self.assertEqual(row["override"]["source"], {"revision": REVISION})

    def test_a_task_of_the_selector_tool_is_the_same_only_with_its_question_and_every_case(self):
        def result(status="established", cases=None, admitted=(0, 1, 2), commit="old", **changed):
            cases = {n: "established" for n in admitted} if cases is None else cases
            return {"schema": "native-selector-proof/v1", "identity": {"sourceClaim": "q", "inputsKey": "k", "revisions": ["parent"], "expected": status},
                    "task": "a", "revision": "parent", "entry": "A#b(I)I", "guard": "code >= 0 && code < 3", "parameter": "code", "assertion": "result == 1",
                    "bounds": {"unwind": 8, "maxArrayLength": 8}, "envelope": [0, 2], "admitted": list(admitted), "checker": {"commit": commit},
                    "checked": [{"selector": n, "status": s, "raw": f"calls/k/cases/p{n}/native.json"} for n, s in cases.items()], "status": status,
                    "wallSeconds": 1.5, **changed}

        stored = result()
        self.assertTrue(again.compare_selectors(stored, result(wallSeconds=9, checker={"commit": "new"}))["same"])
        for now in (None, result("refuted", {0: "refuted"}), result(guard="code >= 0 && code < 2"), result(admitted=(0, 1)), result(bounds={"unwind": 9, "maxArrayLength": 8}),
                    result(cases={0: "established", 1: "established"}),  # proved, without every admitted value
                    result(identity={**stored["identity"], "sourceClaim": "another"})):
            self.assertFalse(again.compare_selectors(stored, now)["same"])
        # A refuted task stops at its first counterexample. Another value than the stored one is the same answer,
        # the stored value proved now is not.
        refuted = result("refuted", {1: "refuted"})
        self.assertTrue(again.compare_selectors(refuted, result("refuted", {0: "refuted"}))["same"])
        other = again.compare_selectors(refuted, result("refuted", {1: "established", 2: "refuted"}))
        self.assertEqual((other["same"], other["cases"]), (False, [1]))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            records = root / "examples/123-sample/records"

            def put(run, task, said, under="native-selectors", search={"native": {"paths": 1}}):
                folder = records / under / said["revision"] / run
                (folder / "tasks" / task).mkdir(parents=True)
                (folder / "tasks" / task / "result.json").write_text(json.dumps({**said, "task": task}))
                for case in said["checked"]:
                    (folder / case["raw"]).parent.mkdir(parents=True, exist_ok=True)
                    (folder / case["raw"]).write_text(json.dumps([{"target": "Calls#p", "verdict": "verified", "proof": "p", "search": search}]))

            put("20261120T000000Z-aaaaaaaa", "a", result("refuted", {0: "refuted"}))
            put("20261121T000000Z-bbbbbbbb", "a", stored)  # the newest decided one counts
            put("20261122T000000Z-cccccccc", "a", result("open", {}))
            put("20261121T000000Z-bbbbbbbb", "b", {**result(), "revision": "fix"})
            put("20261121T000000Z-bbbbbbbb", "later", result(commit="new"))  # a checker with both fixes decided it since
            put("20261121T000000Z-bbbbbbbb", "asked", result())
            # A campaign's stage keeps its run a folder deeper. This one was asked with a higher limit of cases than the tool's own.
            put("20261121T000000Z-dddddddd", "deeper", {**result(), "revision": "landed", "maxCases": 5000}, under="final/selectors")
            (root / "examples/123-sample/receipts/asked/2026-11-01").mkdir(parents=True)  # the batch of receipts asks this one
            (root / "examples/123-sample/receipts/asked/2026-11-01/result.json").write_text(json.dumps(receipt()))
            (root / "examples/123-sample/target.json").write_text("upstream-build")
            (root / "stored.json").write_text("{}")
            before = sorted(str(p.relative_to(root)) for p in records.rglob("*"))
            calls = []

            def build(argv, **kwargs):
                tasks = argv[argv.index("--native-selectors") + 1].split(",")
                calls.append(argv[2:])
                for task in tasks:
                    said = {**answers[task], "revision": {"b": "fix", "deeper": "landed"}.get(task, "parent")}
                    put("20261226T000000Z-eeeeeeee", task, said, search=searches.get(task, {"native": {"paths": 1}}))
                return subprocess.CompletedProcess([], 0, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                  patch.object(again, "declared", lambda batch, row: {}),  # the made-up folder has no inputs.json: they have a test of their own
                  patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual({t: p.parents[2].name[:8] for t, p in again.old_selectors()["123-sample"].items()},
                                 {"a": "20261121", "b": "20261121", "deeper": "20261121"})
                row, = again.outside("now")["rows"]
                answers, searches = {"a": result(), "b": result(), "deeper": result()}, {}
                self.assertEqual(again.main(["selectors", "123"]), 0)
                first = json.loads((root / "results/selectors/123.json").read_text())
                # The example is as it was, without the folder that the tool made for a revision it had no run of.
                self.assertEqual(sorted(str(p.relative_to(root)) for p in records.rglob("*")), before)
                self.assertFalse((records / "native-selectors/landed").exists())
                # A second run compares with the stored results again, not with the first run's.
                answers, searches = {"a": result(cases={0: "established", 1: "open", 2: "established"}, status="open"), "b": result(), "deeper": result()}, {"b": {"engine": "native"}}
                self.assertEqual(again.main(["selectors", "123", "30"]), 1)
                second_ = json.loads((root / "results/selectors/123.json").read_text())
                with self.assertRaises(SystemExit):
                    again.main(["selectors", "124"])
            # A call a revision and a limit of cases: the tool refuses a guard that admits more values than its limit.
            self.assertEqual(calls[:3], [["123", "--native-selectors", "a"], ["123", "--native-selectors", "b"], ["123", "--native-selectors", "deeper", "--max-cases", "5000"]])
            self.assertEqual(calls[3], ["123", "--native-selectors", "a", "--checker-seconds", "30"])
            self.assertEqual((first["changed"], first["withoutStatistics"]), ([], []))
            kept = "results/selectors/123-sample/parent/20261226T000000Z-eeeeeeee"
            self.assertEqual(first["tasks"]["a"]["statistics"], {"cases": 3, "kept": kept})
            self.assertTrue((root / kept / "calls/k/cases/p0/native.json").is_file())  # every case as the checker printed it
            self.assertEqual((second_["changed"], second_["withoutStatistics"], second_["tasks"]["a"]["cases"]), (["a"], ["b"], [1]))
            self.assertIsNone(second_["tasks"]["b"]["statistics"])
        self.assertEqual((row["vars"], row["override"]["requires"][-1]), ({"example": "123-sample", "kind": "selectors", "count": "3", "limit": ""}, "maven"))
        self.assertEqual(row["override"]["outputs"], ["./results/selectors/123.json", "./results/selectors/123-sample"])

    def test_an_experiment_script_runs_again_and_every_stored_output_of_the_checker_is_held_against_the_new_one(self):
        def check(verdict="verified", target="A#b", assume="code >= 0", search={"native": {"paths": 1}}):
            return json.dumps([{"target": target, "domain": "code: int", "assume": assume, "assert": "result == 1", "verdict": verdict, "search": search}])

        def write(folder, files):
            for name, text in files.items():
                if ":" in name:
                    pack, member = name.split(":")
                    (folder / pack).parent.mkdir(parents=True, exist_ok=True)
                    with tarfile.open(folder / pack, "w:gz") as archive:
                        info = tarfile.TarInfo(member)
                        info.size = len(text.encode())
                        archive.addfile(info, io.BytesIO(text.encode()))
                else:
                    (folder / name).parent.mkdir(parents=True, exist_ok=True)
                    (folder / name).write_text(text)

        def tree(folder):
            return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            example = root / "examples/123-sample"
            given = {"parent/a.stdout": check(), "parent/open.stdout": check("unverifiable"), "parent/baseline-a.stdout": check("unverifiable"),
                     "parent/measurement.json": json.dumps({"verdict": "verified"}), "parent/a.stderr": "not JSON"}
            write(example / "records/given", given)
            packed = {"cases.tar.gz:cases/0/native.json": check(target="Calls#p0()"), "jvm.stdout": "1 | 1"}
            write(example / "records/written", packed)
            before = tree(example)
            (example / "target.json").write_text("upstream-build")
            (root / "experiments.json").write_text(json.dumps({"123-sample": {"resources": {"cpus": 2.0, "memory": "2G", "duration": "5m"}, "experiments": {
                "given": {"run": ["python3", "-B", "script.py", "--output", "{output}"], "stored": "examples/123-sample/records/given", "without": ["*/baseline-*"]},
                "written": {"run": ["python3", "-B", "other.py"], "stored": "examples/123-sample/records/written"}}}}))
            calls, answers, seen = [], {}, {}

            def script(argv, env, **kwargs):
                calls.append(argv[1:])
                if "--output" in argv:
                    write(Path(argv[argv.index("--output") + 1]), answers.get("given", given))
                    return subprocess.CompletedProcess([], answers.get("exit", 0), stdout="")
                seen["stored while it runs"] = (example / "records/written").exists()  # aside, so that nothing stale can pass for new
                write(example / "records/written", answers.get("written", packed))
                return subprocess.CompletedProcess([], 0, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", script),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                row, = again.statements("now")["rows"]
                self.assertEqual(again.main(["experiments", "123"]), 0)
                first = json.loads((root / "results/experiments/123.json").read_text())
                self.assertEqual({k: v for k, v in tree(example).items() if k != "target.json"}, before)  # the stored outputs are back, byte for byte
                self.assertEqual(tree(root / "results/experiments/123-sample/written"), tree(example / "records/written"))
                changes = {"a verdict": ({"given": {**given, "parent/a.stdout": check("violation")}}, ["given/parent/a.stdout"], []),
                           "another question": ({"given": {**given, "parent/a.stdout": check(assume="code >= 1")}}, ["given/parent/a.stdout"], []),
                           "an open one decided": ({"given": {**given, "parent/open.stdout": check()}}, ["given/parent/open.stdout"], []),
                           "a missing output": ({"given": {k: v for k, v in given.items() if k != "parent/a.stdout"}}, ["given/parent/a.stdout"], []),
                           "a missing case": ({"written": {"jvm.stdout": "1 | 1"}}, ["written/cases.tar.gz:cases/0/native.json"], []),
                           "no statistics": ({"written": {**packed, "cases.tar.gz:cases/0/native.json": check(target="Calls#p0()", search={"engine": "native"})}}, [], ["written/cases.tar.gz:cases/0/native.json"]),
                           "a failed script": ({"exit": 3}, [], [])}
                for name, (said, changed, blind) in changes.items():
                    answers.clear()
                    answers.update(said)
                    self.assertEqual(again.main(["experiments", "123"]), 1, name)
                    report = json.loads((root / "results/experiments/123.json").read_text())
                    self.assertEqual((report["changed"], report["withoutStatistics"], report["buildExit"]), (changed, blind, said.get("exit", 0)), name)
                # A run that was killed left the stored outputs aside: the next one puts them back first.
                answers.clear()
                (root / "results/experiments/123-sample/written.stored").parent.mkdir(parents=True, exist_ok=True)
                (example / "records/written").rename(root / "results/experiments/123-sample/written.stored")
                self.assertEqual(again.main(["experiments", "123"]), 0)
                self.assertEqual({k: v for k, v in tree(example).items() if k != "target.json"}, before)
                # The same when the killed script had already written part of its new outputs there.
                (example / "records/written").rename(root / "results/experiments/123-sample/written.stored")
                write(example / "records/written", {"jvm.stdout": "half a run"})
                self.assertEqual(again.main(["experiments", "123"]), 0)
                self.assertEqual({k: v for k, v in tree(example).items() if k != "target.json"}, before)
                with self.assertRaises(SystemExit):
                    again.main(["experiments", "124"])
            self.assertEqual(calls[:2], [["-B", "script.py", "--output", str(root / "results/experiments/123-sample/given")], ["-B", "other.py"]])
            self.assertEqual(seen, {"stored while it runs": False})
            self.assertEqual((first["changed"], first["withoutStatistics"], sorted(first["tasks"])),
                             ([], [], ["given/parent/a.stdout", "given/parent/open.stdout", "written/cases.tar.gz:cases/0/native.json"]))  # not the baseline
            self.assertEqual(first["tasks"]["given/parent/a.stdout"]["statistics"], {"kept": "results/experiments/123-sample/given"})
            self.assertNotIn("statistics", first["tasks"]["given/parent/open.stdout"])  # an undecided one owes none
        self.assertEqual((row["row"], row["vars"], row["override"]["requires"][-1]), ("123", {"example": "123-sample", "count": "3", "scripts": "2"}, "maven"))
        self.assertEqual(row["override"]["outputs"], ["./results/experiments/123.json", "./results/experiments/123-sample"])
        self.assertEqual(row["override"]["resources"], {"cpus": 2.0, "memory": "2G", "duration": "5m"})

    def experiment_tree(self, root, stored):
        """A made-up example whose two experiments write where their stored outputs are, the second after the first."""
        example = root / "examples/123-sample"
        for name, files in stored.items():
            for file, text in files.items():
                (example / "records" / name / file).parent.mkdir(parents=True, exist_ok=True)
                (example / "records" / name / file).write_text(text)
        (root / "experiments.json").write_text(json.dumps({"123-sample": {"resources": {}, "experiments": {
            name: {"run": ["python3", "-B", f"{name}.py"], "stored": f"examples/123-sample/records/{name}"} for name in stored}}}))
        return example

    @staticmethod
    def proof(*assumptions, verdict="verified"):
        return json.dumps([{"target": "A#b", "domain": "", "assume": None, "assert": "result == 1", "verdict": verdict, "search": {"native": {"paths": 1}},
                            "stated": {"assumptions": [{"kind": "library", "basis": "engine", "text": text, "id": f"made-up-{i}"} for i, text in enumerate(assumptions)]}}])

    # guards: esc-e2cf521361904f8189960d6c0ee8f175
    def test_a_later_script_reads_what_the_one_before_it_has_just_written_and_the_stored_files_come_back_whatever_ends_the_run(self):
        def tree(folder):
            return {str(p.relative_to(folder)): p.read_text() for p in sorted(folder.rglob("*")) if p.is_file()}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            example = self.experiment_tree(root, {"lines": {"measurement.json": "of November", "a.stdout": self.proof()},
                                                  "witness": {"names.stdout": self.proof(), "decision.stdout": self.proof()}})
            before, read, how = tree(example), [], {}

            def script(argv, env, **kwargs):
                if argv[-1] == "lines.py":
                    how["handler"] = signal.getsignal(signal.SIGTERM)
                    (example / "records/lines").mkdir()
                    (example / "records/lines/measurement.json").write_text("of today")
                    (example / "records/lines/a.stdout").write_text(self.proof())
                    if how.get("end") == "stopped from outside":  # what a SIGTERM does while the run is open
                        how["handler"](signal.SIGTERM, None)
                    return subprocess.CompletedProcess([], 0, stdout="")
                read.append((example / "records/lines/measurement.json").read_text())  # as fluent_witness.py reads the lines' measurement
                (example / "records/witness").mkdir()
                (example / "records/witness/names.stdout").write_text(self.proof())
                if read[-1] != "of today":  # the script's own guard: a proof is held to what the run before it wrote
                    return subprocess.CompletedProcess([], 1, stdout="")
                if how.get("end") == "the script raises":
                    raise OSError("made up")
                (example / "records/witness/decision.stdout").write_text(self.proof())
                return subprocess.CompletedProcess([], 0, stdout="")

            move = shutil.move

            def moved(source, target):
                move(source, target)
                if how.get("end") == "stopped right after the stored files went aside" and str(target).endswith("witness.stored"):
                    raise SystemExit(128 + signal.SIGTERM)

            earlier = signal.getsignal(signal.SIGTERM)
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", script),
                  patch.object(again.shutil, "move", moved), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(again.main(["experiments", "123"]), 0)
                report = json.loads((root / "results/experiments/123.json").read_text())
                self.assertEqual((read, report["changed"], sorted(report["tasks"])),
                                 (["of today"], [], ["lines/a.stdout", "witness/decision.stdout", "witness/names.stdout"]))
                self.assertEqual(tree(example), before)  # November's files are back
                self.assertEqual(tree(root / "results/experiments/123-sample/lines")["measurement.json"], "of today")  # and today's are kept
                self.assertFalse(list((root / "results/experiments/123-sample").glob("*.stored")))
                for how["end"], error in (("the script raises", OSError), ("stopped from outside", SystemExit),
                                          ("stopped right after the stored files went aside", SystemExit)):
                    with self.assertRaises(error) as raised:
                        again.main(["experiments", "123"])
                    if error is SystemExit:
                        self.assertEqual(raised.exception.code, 128 + signal.SIGTERM)
                    self.assertEqual(tree(example), before, how["end"])  # both experiments have theirs back
                    self.assertFalse(list((root / "results/experiments/123-sample").glob("*.stored")), how["end"])
                    self.assertIs(signal.getsignal(signal.SIGTERM), earlier)  # and the program takes a stop as before
            self.assertTrue(callable(how["handler"]) and how["handler"] is not earlier)

    # guards: esc-e2cf521361904f8189960d6c0ee8f175
    def test_a_proof_under_another_assumption_is_a_difference_of_its_own_and_a_known_rewording_is_named_and_is_none(self):
        (now, known), = again.REWORDED.items()
        then = known["then"]
        cases = {"the stored ones": ((then, "other"), 0, [], []),
                 "the known rewording": ((now, "other"), 0, [], ["witness/names.stdout"]),
                 "one more": ((then, "other", "a third"), 1, ["witness/names.stdout"], []),
                 "one fewer": ((then,), 1, ["witness/names.stdout"], []),
                 "other words that nobody has looked at": (("within every deployment " + then, "other"), 1, ["witness/names.stdout"], []),
                 # Both are named: the difference lists only what no known rewording explains, so a reader needs the other list beside it.
                 "the known rewording and another": ((now, "another"), 1, ["witness/names.stdout"], ["witness/names.stdout"]),
                 "another order": (("other", then), 0, [], []),  # the assumptions of a proof hold together
                 "the known rewording in another order": (("other", now), 0, [], ["witness/names.stdout"]),
                 "one stated twice": ((then, "other", "other"), 1, ["witness/names.stdout"], [])}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            example = self.experiment_tree(root, {"witness": {"names.stdout": self.proof(then, "other"), "old.stdout": json.dumps(
                [{"target": "A#old", "domain": "", "assume": None, "assert": "result == 1", "verdict": "verified", "search": {"native": {"paths": 1}}}])}})
            said, printed = {}, io.StringIO()

            def script(argv, env, **kwargs):
                (example / "records/witness").mkdir()
                (example / "records/witness/names.stdout").write_text(self.proof(*said["assumptions"]))
                (example / "records/witness/old.stdout").write_text(self.proof("anything", verdict="verified").replace("A#b", "A#old"))
                return subprocess.CompletedProcess([], 0, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", script),
                  contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO())):
                for name, (assumptions, code, other, reworded) in cases.items():
                    said["assumptions"] = assumptions
                    self.assertEqual(again.main(["experiments", "123"]), code, name)
                    report = json.loads((root / "results/experiments/123.json").read_text())
                    # The verdict line is as it was in every case: what a proof assumes has lists of its own.
                    self.assertEqual((report["changed"], report["otherAssumptions"], report["rewordedAssumptions"]), ([], other, reworded), name)
                    row = report["tasks"]["witness/names.stdout"]
                    self.assertEqual((row["same"], row["assumptions"]["same"]), (True, not other and not reworded), name)
            # An output of a checker that stated no assumptions has nothing to be held against.
            # Nothing stored to hold it against: kept, named, and not called the same.
            self.assertEqual(report["nothingStoredAssumptions"], ["witness/old.stdout"])
            self.assertEqual(report["tasks"]["witness/old.stdout"]["assumptions"], {"same": False, "reworded": [], "differ": [], "nothingStored": [0],
                                                                                    "stated": [[{"kind": "library", "basis": "engine", "text": "anything"}]]})
            self.assertEqual(row["assumptions"]["differ"], [{"check": 0, "then": [], "now": [{"kind": "library", "basis": "engine", "text": "other"}]}])
            self.assertEqual(again.compare_outputs(json.loads(self.proof(then, "other")), json.loads(self.proof(now, "another")))["assumptions"]["differ"],
                             [{"check": 0, "then": [{"kind": "library", "basis": "engine", "text": "other"}], "now": [{"kind": "library", "basis": "engine", "text": "another"}]}])
            # No difference is ever shown without what differs, and an output held against itself has none: also one
            # that was stored with today's wording, which a later recheck will meet.
            for stored, new in (((then, "other"), ("other",)), ((then,), (then, then)), ((then, then), (then,)), ((then, "other"), (now, "x")), ((now, "other"), (then, "other"))):
                differ, = again.compare_outputs(json.loads(self.proof(*stored)), json.loads(self.proof(*new)))["assumptions"]["differ"]
                self.assertTrue(differ["then"] or differ["now"], (stored, new))
            for stated in ((now, "other"), (then, "other"), (now, then), ()):
                self.assertEqual(again.compare_outputs(json.loads(self.proof(*stated)), json.loads(self.proof(*stated)))["assumptions"],
                                 {"same": True, "reworded": [], "differ": [], "stated": [[{"kind": "library", "basis": "engine", "text": text} for text in stated]]}, stated)
        lines = printed.getvalue()
        self.assertIn("123-sample: proved under other assumptions than the stored ones: witness/names.stdout", lines)
        self.assertIn(f"123-sample: 1 of 2 outputs state an assumption in the words it has since {known['since']}, which is no difference: witness/names.stdout", lines)
        # A new output that states none where the stored one did is a difference too.
        gone = again.compare_outputs(json.loads(self.proof(then)), [{k: v for k, v in json.loads(self.proof(then))[0].items() if k != "stated"}])
        self.assertEqual((gone["same"], gone["assumptions"]["differ"][0]["now"]), (True, "none stated"))

    def test_a_report_keeps_what_each_new_proof_assumes_in_full_and_another_assumption_fails_an_example_row(self):
        (class_path, known), = again.REWORDED.items()
        root_then = "the class initializer of a.B was not run by the checker: its static state is the one a JVM left after initializing the class first thing on the check's class path"
        root_now = root_then.replace(again.ROOTS["then"], again.ROOTS["now"])
        further = "a.C was startup root 2 in the same JVM as the first"

        def record(*texts):
            stated = None if texts == (None,) else {"assumptions": [{"kind": "library", "basis": "engine", "text": text, "id": f"made-up-{i}"} for i, text in enumerate(texts)]}
            check = {"target": "A#b", "verdict": "verified", "proof": "1 properties proved", "search": {"engine": "native", "native": {"paths": 1}}, "work": "w"}
            return {"records": [{"kind": "jvm-control", "observations": [{"target": "Control#run", "stated": {"assumptions": [{"kind": "library", "basis": "engine", "text": "of a control"}]}}]},
                                {"kind": "verifier", "observations": [check if stated is None else {**check, "stated": stated}]}]}

        def emit(date, said, name="verifier.json"):
            folder = root / "examples/123-sample/receipts/example" / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(at=date)))
            # The oldest receipts keep the checker's record only inside the record of the whole execution, and the
            # checker's own file can hold one record or several.
            (folder / "records" / name.removeprefix("several ")).write_text(json.dumps(
                said if name == "execution.json" else {"records": [said["records"][1]]} if name.startswith("several ") else {"record": said["records"][1]}))

        def full(*texts):
            return [[{"kind": "library", "basis": "engine", "text": text} for text in texts]]

        cases = (("the stored list", (known["then"], "other"), (known["then"], "other"), 0, [], [], None),
                 ("the stored list in another order", (known["then"], "other"), ("other", known["then"]), 0, [], [], None),
                 ("the class-path sentence in today's words", (known["then"], "other"), (class_path, "other"), 0, [], ["example"], known["since"]),
                 ("one root, in today's words", (root_then, "other"), (root_now, "other"), 0, [], ["example"], again.ROOTS["since"]),
                 ("a second root beside it", (root_then, "other"), (root_now, "other", further), 1, ["example"], [], None),
                 ("a second root that the stored proof had too", (root_then, further), (root_now, further), 1, ["example"], [], None),
                 ("another assumption", (known["then"], "other"), (known["then"], "another"), 1, ["example"], [], None),
                 ("one fewer", (known["then"], "other"), (known["then"],), 1, ["example"], [], None),
                 ("none stated now", (known["then"],), (None,), 1, ["example"], [], None),
                 ("none stored", (None,), (known["then"],), 0, [], [], None))
        for name, stored, new, exits, other, reworded, since in cases:
            for older in ("verifier.json", "execution.json", "several verifier.json"):
                with self.subTest(name, stored_in=older), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    emit("2026-11-01", record(*stored), older)
                    newer = "several verifier.json" if older.startswith("several") else "verifier.json"
                    with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                          patch.object(again.subprocess, "run", lambda *a, **k: emit("2026-12-27", record(*new), newer) or subprocess.CompletedProcess([], 0, stdout="")),
                          contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO())):
                        self.assertEqual(again.run("123", ["example"], None), exits)
                    report = json.loads((root / "results/123.json").read_text())
                    row = report["tasks"]["example"]
                    # The verdict line is as it was: what a proof assumes has lists of its own, and the full new list is kept either way.
                    self.assertEqual((row["same"], report["changed"], report["otherAssumptions"], report["rewordedAssumptions"]), (True, [], other, reworded))
                    self.assertEqual(row["assumptions"]["stated"], [None] if new == (None,) else full(*new))
                    self.assertEqual(row["assumptions"].get("nothingStored"), [0] if stored == (None,) else None)
                    self.assertEqual(report["nothingStoredAssumptions"], ["example"] if stored == (None,) else [])
                    self.assertEqual(row["assumptions"]["same"], not other and not reworded and stored != (None,))
                    self.assertEqual([w["since"] for w in row["assumptions"]["reworded"]], [since] if since else [])
                    self.assertEqual("proved under other assumptions than the stored ones: example" in printed.getvalue(), bool(other))
        # A new attempt with another number of checks than the stored one has nothing to be held against one for one.
        self.assertEqual(again.compare_assumptions([{}], [{}, {}])["differ"], [{"checks": {"then": 1, "now": 2}}])

    def test_another_proof_of_the_same_changed_helper_is_no_difference_only_if_every_condition_can_be_checked_and_holds(self):
        old_key, new_key, deeper = "sha256:" + "a" * 64, "sha256:" + "b" * 64, "sha256:" + "c" * 64
        words = "T.helper(long), changed, is one function in both versions: a regression proof of its own (claim {}) shows its two versions agree"
        jdk = dict(again.JDK_INITIALIZED)

        def check(key, *more, domain="x: long", bounds={"unwind": 16, "complete": True}, observations={"result": "equal"}, **changed):
            callee = {"kind": "callee", "basis": "proved", "text": words.format(key), "id": key, **changed}
            return {"stated": {"domain": domain, "bounds": bounds, "observations": observations, "assumptions": [callee, jdk, *more]}}

        def cached(key, verdict="verified", complete=True, assumptions=(jdk,), named=None):
            return {"key": named or key, "outcome": {"verdict": verdict}, "detail": {"statement": {"bounds": {"complete": complete, "unwind": 16}, "assumptions": list(assumptions)}}}

        code = {"before": "1" * 64, "after": "2" * 64}
        rests = {"kind": "callee", "basis": "proved", "text": words.format(deeper), "id": deeper}
        other = {"kind": "library", "basis": "engine", "text": "another"}

        def compare(then=None, now=None, proofs=None, digests=(code, code)):
            proofs = {new_key: cached(new_key)} if proofs is None else proofs
            return again.compare_assumptions([then or check(old_key)], [now or check(new_key)], helper=proofs.get, code=digests)

        accepted = compare()
        self.assertEqual((accepted["differ"], accepted["same"]), ([], False))  # named by itself, never folded into "same"
        self.assertEqual(accepted["helperProofs"], [{"check": 0, "callee": words.format("sha256:"), "then": old_key, "now": new_key}])
        self.assertEqual(accepted["helperProofsKept"], {new_key: cached(new_key)})  # the proof leaves with the report
        # A helper's proof may rest on another helper's, of which the same holds; and the accepted rewordings stay what they are.
        chain = {new_key: cached(new_key, assumptions=(jdk, rests)), deeper: cached(deeper)}
        self.assertEqual(compare(proofs=chain)["differ"], [])
        self.assertEqual(compare(proofs=chain)["helperProofsKept"], chain)  # every proof of the chain leaves with the report
        # A statement can hold the same words under another kind: only the assumption itself has to carry the key as its ID.
        twin = check(new_key)
        twin["stated"]["assumptions"].append({"kind": "library", "basis": "engine", "text": words.format(new_key)})
        stored_twin = check(old_key)
        stored_twin["stated"]["assumptions"].append({"kind": "library", "basis": "engine", "text": words.format(new_key)})
        self.assertEqual(compare(stored_twin, twin)["differ"], [])
        (class_path, known), = again.REWORDED.items()
        both = compare(check(old_key, {"kind": "library", "basis": "engine", "text": known["then"]}), check(new_key, {"kind": "library", "basis": "engine", "text": class_path}))
        self.assertEqual((both["differ"], len(both["reworded"]), len(both["helperProofs"])), ([], 1, 1))
        self.assertTrue(compare(check(new_key), check(new_key), proofs={})["same"])  # the same key needs no helper at hand: nothing differs

        failing = {"other words around the digest": dict(now=check(new_key, text=words.format(new_key) + " mostly")),
                   "another kind": dict(now=check(new_key, kind="library")),
                   "another basis": dict(now=check(new_key, basis="assumed")),
                   "an id that is not the cited key": dict(now=check(new_key, id=old_key)),
                   "no id": dict(now=check(new_key, id=None)),
                   "no bytecode digest in the stored record": dict(digests=(None, code)),
                   "no bytecode digest in the new record": dict(digests=(code, None)),
                   "another bytecode before": dict(digests=(code, {**code, "before": "3" * 64})),
                   "another bytecode after": dict(digests=(code, {**code, "after": "3" * 64})),
                   "another domain": dict(now=check(new_key, domain="x: long, y: long")),
                   "other bounds": dict(now=check(new_key, bounds={"unwind": 8, "complete": True})),
                   "other observations": dict(now=check(new_key, observations={"result": "ignored"})),
                   "another assumption beside it": dict(now=check(new_key, other)),
                   "one assumption fewer beside it": dict(then=check(old_key, other)),
                   "the helper's proof is not at hand": dict(proofs={}),
                   "the proof kept there names another key": dict(proofs={new_key: cached(new_key, named=old_key)}),
                   "the helper's proof is a refutation": dict(proofs={new_key: cached(new_key, verdict="refuted")}),
                   "the helper's proof is not complete": dict(proofs={new_key: cached(new_key, complete=False)}),
                   "the helper's proof assumes more": dict(proofs={new_key: cached(new_key, assumptions=(jdk, other))}),
                   "the helper's proof states no list": dict(proofs={new_key: {**cached(new_key), "detail": {"statement": {"bounds": {"complete": True}}}}}),
                   "the proof its helper rests on is missing": dict(proofs={new_key: cached(new_key, assumptions=(jdk, rests))}),
                   "the helper cites the proof it rests on without its key as the ID": dict(proofs={new_key: cached(new_key, assumptions=(jdk, {**rests, "id": None})), deeper: cached(deeper)}),
                   "neither record states a domain": dict(then=check(old_key, domain=None), now=check(new_key, domain=None)),
                   "neither record states bounds": dict(then=check(old_key, bounds=None), now=check(new_key, bounds=None)),
                   "neither record states observations": dict(then=check(old_key, observations=None), now=check(new_key, observations=None)),
                   "the proof its helper rests on assumes more": dict(proofs={new_key: cached(new_key, assumptions=(jdk, rests)), deeper: cached(deeper, assumptions=(other,))}),
                   "the helper's proof rests on itself": dict(proofs={new_key: cached(new_key, assumptions=({"kind": "callee", "basis": "proved", "text": words.format(new_key)},))})}
        for name, changed in failing.items():
            with self.subTest(name):
                said = compare(**changed)
                self.assertTrue(said["differ"], name)
                self.assertNotIn("helperProofs", said)
                self.assertFalse(said["same"])

        # An assumption without words is a difference like any other, and stops nothing.
        wordless = {"stated": {"assumptions": [{"kind": "library", "basis": "engine", "text": None}]}}
        self.assertTrue(again.compare_assumptions([check(old_key)], [wordless])["differ"])
        self.assertEqual(again.compare_assumptions([wordless], [wordless])["differ"], [])

        # Through the route of a row of the older layout: the helper's proof is read from the cache that the build left.
        # A new record that states nothing where the stored one stated a list is a difference too.
        for name, helper, exits in (("with the helper's proof", cached(new_key), 0), ("without it", None, 1), ("a helper that assumes more", cached(new_key, assumptions=(jdk, other)), 1),
                                    ("the new record states nothing", "none", 1)):
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                folder = root / "examples/123-sample"
                folder.mkdir(parents=True)
                stored = {**second(attempt="old", commit="old"), "attempt": {**second(attempt="old", commit="old")["attempt"], "bytecode": {side: {"sha256": code[side]} for side in code}}}
                stored["evidence"]["stated"] = check(old_key)["stated"]
                answer = json.loads(json.dumps(stored))
                answer["attempt"] |= {"id": "new", "pipeline": {"sourceCommit": "new"}}
                answer["evidence"]["stated"] = check(new_key)["stated"]
                if helper == "none":
                    del answer["evidence"]["stated"]
                    helper = None
                    silent = True
                else:
                    silent = False
                (folder / "result.json").write_text(json.dumps(stored))
                (root / "examples/index.json").write_text("old")

                def build(*args, **kwargs):
                    (folder / "result.json").write_text(json.dumps(answer))
                    (folder / "verifier-output.txt").write_text("said")
                    if helper:
                        place = root / ".build-py/examples-x/attempts/123/attempt-y/copy/examples/apps/app/build/proof-cache/claims" / new_key[7:9]
                        place.mkdir(parents=True)
                        (place / f"{new_key[7:]}.json").write_text(json.dumps(helper))
                    return subprocess.CompletedProcess([], 0, stdout="")

                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                      patch.object(again, "declared", lambda batch, row: {}), patch.object(again, "logged", lambda *a: [{"search": {"native": {"paths": 1}}}]),
                      patch.dict(os.environ, {"VERIFY_WORKDIR": ""}),
                      patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.main(["run", "123"]), exits)
                report = json.loads((root / "results/123.json").read_text())
                row = report["tasks"][again.LAYOUT]
                self.assertEqual((row["same"], report["changed"]), (True, []))
                self.assertEqual((report["otherAssumptions"], report["helperProofAssumptions"]), ([again.LAYOUT] if exits else [], [] if exits else [again.LAYOUT]))
                self.assertEqual(row["assumptions"].get("helperProofsKept"), {new_key: helper} if helper else None)
                if silent:
                    self.assertEqual(row["assumptions"]["differ"], [{"checks": {"then": 1, "now": 0}}])
                self.assertEqual("rest on another proof of the same changed helper" in printed.getvalue(), not exits)

    def test_a_refutation_under_another_assumption_is_only_noted_if_a_real_jvm_reproduced_its_counterexample(self):
        logging = "nothing below INFO is logged (Logger.isLoggable is false for FINE)"

        def check(text=logging, verdict="violation", value=20, outcome="0", by="jvm", reproduced=True, shrink=0, **changed):
            said = {"target": "A#b", "verdict": verdict, "proof": "p", "search": {"engine": "native", "native": {"paths": 1}},
                    "counterexample": {"input": f"b(code={value})", "outcome": outcome, "values": [str(value)], "shrink_runs": shrink, "call": {"class": "A", "method": "b"}},
                    "replay": {"by": by, "reproduced": reproduced},
                    "stated": {"assumptions": [{"kind": "library", "basis": "engine", "text": text}, {"kind": "initialization", "basis": "engine", "text": "initialized"}]}}
            return {k: v for k, v in {**said, **changed}.items() if v is not None}

        more = logging[:-1] + ", and true for INFO)"
        differs = {"then": [{"kind": "library", "basis": "engine", "text": logging}], "now": [{"kind": "library", "basis": "engine", "text": more}]}
        noted = again.compare_assumptions([check()], [check(more, shrink=6)])  # how long the search shrank is no part of a counterexample
        self.assertEqual((noted["differ"], noted["same"]), ([], False))  # named by itself, never folded into "same"
        self.assertEqual(noted["refuted"], [{"check": 0, "counterexample": "b(code=20)", "stored": "b(code=20)", "sameCounterexample": True, **differs}])
        self.assertNotIn("refuted", again.compare_assumptions([check()], [check()]))  # nothing differs, nothing to note

        # Since the user's second word it is the new run's counterexample on a real JVM that counts, whatever the
        # stored one was. Both counterexamples are named, and whether they are the same.
        accepted = {"another input": (check(), check(more, value=21), "b(code=20)", False),
                    "another outcome": (check(), check(more, outcome="1"), "b(code=20)", False),
                    "the stored run replayed it in the interpreter": (check(by="interpreter"), check(more), "b(code=20)", True),
                    "the stored record has no replay": (check(replay=None), check(more), "b(code=20)", True),
                    "the stored record has no counterexample": (check(counterexample=None), check(more), None, False)}
        for name, (then, now, stored, same) in accepted.items():
            with self.subTest(name):
                said = again.compare_assumptions([then], [now])
                self.assertEqual((said["differ"], said["same"]), ([], False), name)
                self.assertEqual((said["refuted"][0]["stored"], said["refuted"][0]["sameCounterexample"], said["refuted"][0]["counterexample"]),
                                 (stored, same, now["counterexample"]["input"]))

        refused = {"a proof, not a refutation": (check(verdict="verified", counterexample=None, replay=None), check(more, verdict="verified", counterexample=None, replay=None)),
                   "the stored answer is a proof": (check(verdict="verified", counterexample=None, replay=None), check(more)),
                   "records that call it a proof, whatever else they keep": (check(verdict="verified"), check(more, verdict="verified")),
                   "a new record that calls it a proof": (check(), check(more, verdict="verified")),
                   "the new run replayed it in the interpreter": (check(), check(more, by="interpreter")),
                   "the new replay didn't reproduce it": (check(), check(more, reproduced=False)),
                   "a replay that only says so loosely": (check(), check(more, reproduced="true")),
                   "no record of a replay now": (check(), check(more, replay=None)),
                   "no counterexample in the new record": (check(), check(more, counterexample=None)),
                   "a new counterexample without its input": (check(), check(more, counterexample={"outcome": "0"})),
                   "no list stated now": (check(), {**check(more), "stated": {}})}
        for name, (then, now) in refused.items():
            with self.subTest(name):
                said = again.compare_assumptions([then], [now])
                self.assertTrue(said["differ"], name)
                self.assertNotIn("refuted", said)

        # Through the route of an example's task: listed under a name of its own, and the run passes.
        def emit(root, date, said):
            folder = root / "examples/123-sample/receipts/example" / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt("refuted", at=date, obligation="refuted")))
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"observations": [said]}}))

        for name, now, exits in (("the same counterexample from a JVM", check(more), 0), ("another counterexample from a JVM", check(more, value=21), 0),
                                 ("a counterexample that only the interpreter replayed", check(more, by="interpreter"), 1)):
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                emit(root, "2026-11-01", check())
                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                      patch.object(again.subprocess, "run", lambda *a, **k: emit(root, "2026-12-27", now) or subprocess.CompletedProcess([], 0, stdout="")),
                      contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.run("123", ["example"], None), exits)
                report = json.loads((root / "results/123.json").read_text())
                self.assertEqual((report["changed"], report["otherAssumptions"], report["refutedUnderOtherAssumptions"]), ([], ["example"] if exits else [], [] if exits else ["example"]))
                self.assertEqual("a counterexample that a real JVM reproduced" in printed.getvalue(), not exits)

    def test_a_proof_may_state_one_named_sentence_beside_its_stored_list_only_where_the_user_allowed_it(self):
        self.assertEqual({row: len(tasks) for row, tasks in again.ADDED[again.CHARSET].items()}, {"339": 5, "347": 7})  # twelve proofs, by the user's word
        self.assertEqual((again.added_for("339", "count-fix"), again.added_for("347", "positive-parent-parent")), (frozenset({again.CHARSET}),) * 2)
        # Not a task of another row with the same name (345's seven wait for the user), and not a refutation's task.
        self.assertEqual((again.added_for("345", "count-fix-fix"), again.added_for("339", "count-parent"), again.added_for("316", "rows-fix")), (frozenset(),) * 3)

        def check(*texts, verdict="verified", kind="library", basis="engine"):
            stated = [{"kind": "initialization", "basis": "engine", "text": "initialized"}, *({"kind": kind, "basis": basis, "text": text} for text in texts)]
            return {"target": "A#b", "verdict": verdict, "proof": "p", "search": {"engine": "native", "native": {"paths": 1}}, "stated": {"assumptions": stated}}

        allowed = frozenset({again.CHARSET})
        noted = again.compare_assumptions([check()], [check(again.CHARSET)], added=allowed)
        self.assertEqual((noted["differ"], noted["same"], noted["added"]), ([], False, [{"check": 0, "now": again.CHARSET}]))  # named, never the same
        self.assertNotIn("added", again.compare_assumptions([check(again.CHARSET)], [check(again.CHARSET)], added=allowed))  # stored too: nothing is added
        refused = {"the task is not one of the named ones": dict(now=check(again.CHARSET), added=frozenset()),
                   "another sentence": dict(now=check(again.CHARSET + " mostly")),
                   "the sentence and another one": dict(now=check(again.CHARSET, "another")),
                   "the sentence under another kind": dict(now=check(again.CHARSET, kind="callee")),
                   "the sentence on another basis": dict(now=check(again.CHARSET, basis="proved")),
                   "the sentence in place of a stored one": dict(then=check("stored"), now=check(again.CHARSET)),
                   "not a proof": dict(now=check(again.CHARSET, verdict="violation"))}
        for name, changed in refused.items():
            with self.subTest(name):
                said = again.compare_assumptions([changed.get("then", check())], [changed["now"]], added=changed.get("added", allowed))
                self.assertTrue(said["differ"], name)
                self.assertNotIn("added", said)

        # Through a task's run: 339's count-fix passes and is listed, the same answer for a task that isn't named fails.
        def emit(root, task, date, said):
            folder = root / "examples/339-sample/receipts" / task / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(at=date)))
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"observations": [said]}}))

        for task, exits in (("count-fix", 0), ("count-other", 1)):
            with self.subTest(task), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                emit(root, task, "2026-11-01", check())
                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root),
                      patch.object(again.subprocess, "run", lambda *a, **k: emit(root, task, "2026-12-27", check(again.CHARSET)) or subprocess.CompletedProcess([], 0, stdout="")),
                      contextlib.redirect_stdout(io.StringIO()) as printed, contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.run("339", [task], None), exits)
                report = json.loads((root / "results/339.json").read_text())
                self.assertEqual((report["changed"], report["otherAssumptions"], report["addedAssumptions"]), ([], [task] if exits else [], [] if exits else [task]))
                self.assertEqual("which the user allowed for these tasks" in printed.getvalue(), not exits)

    def test_a_selector_task_keeps_each_list_its_cases_state_once_and_another_assumption_in_one_case_fails_it(self):
        (class_path, known), = again.REWORDED.items()

        def result(revision="parent", cases=(0, 1, 2), status="established"):
            return {"schema": "native-selector-proof/v1", "identity": {"sourceClaim": "q", "inputsKey": "k", "revisions": [revision], "expected": "established"},
                    "task": "a", "revision": revision, "entry": "A#b(I)I", "guard": "code >= 0 && code < 3", "parameter": "code", "assertion": "result == 1",
                    "bounds": {"unwind": 8, "maxArrayLength": 8}, "envelope": [0, 2], "admitted": [0, 1, 2], "checker": {"commit": "old"},
                    "checked": [{"selector": n, "status": status, "raw": f"calls/k/cases/p{n}/native.json"} for n in cases], "status": status, "wallSeconds": 1.5}

        def put(root, run, said, texts):
            folder = root / "examples/123-sample/records/native-selectors" / said["revision"] / run
            (folder / "tasks/a").mkdir(parents=True)
            (folder / "tasks/a/result.json").write_text(json.dumps(said))
            for case in said["checked"]:
                (folder / case["raw"]).parent.mkdir(parents=True, exist_ok=True)
                stated = texts.get(case["selector"], texts["all"])
                check = {"target": "Calls#p", "verdict": "verified", "proof": "p", "search": {"native": {"paths": 1}}}
                if stated is not None:
                    check["stated"] = {"assumptions": [{"kind": "library", "basis": "engine", "text": text} for text in stated]}
                (folder / case["raw"]).write_text(json.dumps([check]))

        def lists(*texts):
            return [[{"kind": "library", "basis": "engine", "text": text} for text in texts]]

        # A task without an answer has no proof, so the lists of its cases are held against nothing: it fails as changed.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            put(root, "20261121T000000Z-bbbbbbbb", result(), {"all": (known["then"],)})
            (root / "examples/123-sample/target.json").write_text("upstream-build")
            (root / "stored.json").write_text("{}")
            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                  patch.object(again.subprocess, "run", lambda argv, **k: put(root, "20261227T000000Z-eeeeeeee", result(cases=(0,), status="open"), {"all": ("another",)})
                               or subprocess.CompletedProcess([], 0, stdout="")),
                  contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(again.main(["selectors", "123"]), 1)
            report = json.loads((root / "results/selectors/123.json").read_text())
            self.assertEqual((report["changed"], "assumptions" in report["tasks"]["a"], report.get("otherAssumptions")), (["a"], False, None))

        cases = (("every case as stored", {"all": (known["then"],)}, {"all": (known["then"],)}, 0, [], [], [{"cases": 3, "assumptions": lists(known["then"])}], None),
                 ("every case in today's words", {"all": (known["then"],)}, {"all": (class_path,)}, 0, [], ["a"], [{"cases": 3, "assumptions": lists(class_path)}], None),
                 ("one case under another assumption", {"all": (known["then"],)}, {"all": (known["then"],), 1: (known["then"], "more")}, 1, ["a"], [],
                  [{"cases": 2, "assumptions": lists(known["then"])}, {"cases": 1, "assumptions": lists(known["then"], "more")}], None),
                 ("stored cases that state none", {"all": None}, {"all": (known["then"],)}, 0, [], [], [{"cases": 3, "assumptions": lists(known["then"])}], 3))
        for name, stored, new, exits, other, reworded, stated, nothing in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                put(root, "20261121T000000Z-bbbbbbbb", result(), stored)
                (root / "examples/123-sample/target.json").write_text("upstream-build")
                (root / "stored.json").write_text("{}")

                def build(argv, **kwargs):
                    put(root, "20261227T000000Z-eeeeeeee", result(), new)
                    return subprocess.CompletedProcess([], 0, stdout="")

                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                      patch.object(again.subprocess, "run", build), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.main(["selectors", "123"]), exits)
                report = json.loads((root / "results/selectors/123.json").read_text())
                said = report["tasks"]["a"]["assumptions"]
                self.assertEqual((report["tasks"]["a"]["same"], report["changed"], report["otherAssumptions"], report["rewordedAssumptions"]), (True, [], other, reworded))
                self.assertEqual((said["stated"], said.get("nothingStored")), (stated, nothing))
                self.assertEqual(said["cases"], {"nothing stored": 3} if nothing else {"reworded": 3} if reworded else {"differs": 1, "same": 2} if other else {"same": 3})
                self.assertEqual(said["same"], not other and not reworded and not nothing)
                if reworded:
                    self.assertEqual(said["reworded"], [{"since": known["since"], "now": class_path, "cases": 3}])
                if other:
                    self.assertEqual([(d["selector"], d["check"], [a["text"] for a in d["now"]]) for d in said["differ"]], [(1, 0, ["more"])])

    # guards: esc-54f6257861de4aa69fc057253bd26ef3
    def test_a_refuted_selector_task_is_held_against_the_stored_refutation_whatever_value_each_stopped_at(self):
        jdk, more = "every JDK class is initialized already", "one sentence more"

        def result(value, status="refuted"):
            return {"schema": "native-selector-proof/v1", "identity": {"sourceClaim": "q", "inputsKey": "k", "revisions": ["parent"], "expected": status},
                    "task": "a", "revision": "parent", "entry": "A#b(I)I", "guard": "code >= 0 && code < 32", "parameter": "code", "assertion": "result == 1",
                    "bounds": {"unwind": 8, "maxArrayLength": 8}, "envelope": [0, 31], "admitted": list(range(32)), "checker": {"commit": "old"},
                    "checked": [{"selector": value, "status": status, "raw": f"calls/k/cases/p{value}/native.json"}], "status": status, "wallSeconds": 1.5}

        def put(root, run, said, texts, by="jvm"):
            folder = root / "examples/123-sample/records/native-selectors/parent" / run
            (folder / "tasks/a").mkdir(parents=True)
            (folder / "tasks/a/result.json").write_text(json.dumps(said))
            case = said["checked"][0]
            (folder / case["raw"]).parent.mkdir(parents=True, exist_ok=True)
            (folder / case["raw"]).write_text(json.dumps([{
                "target": "Calls#p", "verdict": "violation", "proof": "p", "search": {"native": {"paths": 1}},
                "counterexample": {"input": f"p{case['selector']}()", "outcome": "0"}, "replay": {"by": by, "reproduced": True},
                "stated": {"assumptions": [{"kind": "library", "basis": "engine", "text": text} for text in texts]}}]))

        runs = (("another value, the stored list", 2, (jdk,), "jvm", 0, {"same": 1}, [], [], []),
                # The fault: this one counted as having nothing stored, and no list of the report named it.
                ("another value, one sentence more, on a JVM", 2, (jdk, more), "jvm", 0, {"refuted under another assumption": 1}, [], ["a"], []),
                ("another value, one sentence more, in the interpreter only", 2, (jdk, more), "interpreter", 1, {"differs": 1}, ["a"], [], []),
                ("the stored value, one sentence more, on a JVM", 14, (jdk, more), "jvm", 0, {"refuted under another assumption": 1}, [], ["a"], []))
        for name, value, texts, by, exits, cases, other, refuted, nothing in runs:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                put(root, "20261121T000000Z-bbbbbbbb", result(14), (jdk,))
                (root / "examples/123-sample/target.json").write_text("upstream-build")
                (root / "stored.json").write_text("{}")
                with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again, "fixed", lambda commit: commit == "new"),
                      patch.object(again.subprocess, "run", lambda argv, **k: put(root, "20261227T000000Z-eeeeeeee", result(value), texts, by) or subprocess.CompletedProcess([], 0, stdout="")),
                      contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                    self.assertEqual(again.main(["selectors", "123"]), exits)
                report = json.loads((root / "results/selectors/123.json").read_text())
                said = report["tasks"]["a"]["assumptions"]
                self.assertEqual((report["changed"], report["otherAssumptions"], report["refutedUnderOtherAssumptions"], report["nothingStoredAssumptions"]), ([], other, refuted, nothing))
                self.assertEqual(said["cases"], cases)
                if refuted:
                    self.assertEqual((said["refuted"][0]["counterexample"], said["refuted"][0]["stored"], said["refuted"][0]["sameCounterexample"]),
                                     (f"p{value}()", "p14()", value == 14))

    def test_an_experiment_gets_the_solver_of_its_job_and_the_arguments_its_script_takes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            example = root / "examples/123-sample"
            (example / "records").mkdir(parents=True)
            stored = json.dumps([{"target": "A#score", "domain": "left: int", "assume": "left >= 0", "assert": "result == 1", "verdict": "verified", "search": {"native": {"paths": 1}}}])
            (example / "records/score-native.json").write_text(stored)
            (root / "experiments.json").write_text(json.dumps({"123-sample": {"resources": {}, "experiments": {
                "score": {"run": ["python3", "pilot.py", "--java-home", "{jdk21}", "--native", "{checker}", "--native-record", "{output}/score-native.json"],
                          "solver": "bitwuzla-finite", "stored": "examples/123-sample/records/score-native.json"}}}}))
            calls = []

            def pilot(argv, env, **kwargs):
                calls.append((argv[1:], env.get("JVMCONTRACT_SOLVER"), env.get("JVMCONTRACT_BITWUZLA")))
                Path(argv[-1]).write_text(stored)  # the folder is there: the pilot makes none
                return subprocess.CompletedProcess([], 0, stdout="")

            with (patch.object(again, "ROOT", root), patch.object(again, "HERE", root), patch.object(again.subprocess, "run", pilot),
                  patch("targets.runtime_jdk.home", lambda feature: f"/made/up/jdk-{feature}"), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                with patch.dict(again.os.environ, {"JVMCONTRACT": "/made/up/jvmcontract", "JVMCONTRACT_BITWUZLA": "/made/up"}):
                    self.assertEqual(again.main(["experiments", "123"]), 0)
                with patch.dict(again.os.environ, {"JVMCONTRACT": ""}), self.assertRaises(SystemExit):
                    again.main(["experiments", "123"])
            self.assertEqual(calls, [(["pilot.py", "--java-home", "/made/up/jdk-21", "--native", "/made/up/jvmcontract", "--native-record",
                                       str(root / "results/experiments/123-sample/score/score-native.json")], "bitwuzla-finite", "/made/up")])
            self.assertEqual(json.loads((root / "results/experiments/123.json").read_text())["changed"], [])

    def test_the_environment_names_bitwuzla_only_for_its_own_settings(self):
        there = str(Path.home() / "tools/bitwuzla/current")
        with contextlib.redirect_stderr(io.StringIO()):
            for ambient, solver, expected in (({"JVMCONTRACT_SOLVER": "bitwuzla", "JVMCONTRACT_BITWUZLA": "/made/up"}, None, (None, None)),
                                              ({"JVMCONTRACT_BITWUZLA": "/made/up"}, "cadical-finite", ("cadical-finite", None)),
                                              ({"JVMCONTRACT_BITWUZLA": "/made/up"}, "bitwuzla-words", ("bitwuzla-words", "/made/up")),
                                              ({"JVMCONTRACT_BITWUZLA": ""}, "bitwuzla-finite", ("bitwuzla-finite", there)),  # set and empty names no library
                                              ({}, "bitwuzla-finite", ("bitwuzla-finite", there))):
                with patch.dict(again.os.environ, ambient):
                    if "JVMCONTRACT_BITWUZLA" not in ambient:
                        again.os.environ.pop("JVMCONTRACT_BITWUZLA", None)
                    env = again.environment(solver)
                self.assertEqual((env.get("JVMCONTRACT_SOLVER"), env.get("JVMCONTRACT_BITWUZLA")), expected, (ambient, solver))

    # guards: esc-9bf6183f0053486bad3b53e1a9b6d3e4
    @cost("tool")
    def test_a_row_is_ready_only_if_its_step_reaches_the_checker_on_what_its_job_declares(self):
        sys.path.insert(0, str(again.HERE.parents[2] / "jobs"))
        import sandbox
        try:  # the real sandbox: every case below starts it once
            subprocess.run(["bwrap", "--version"], capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("bubblewrap (bwrap) is not installed, so the job's sandbox can't be made")
        if not sandbox.overlays()["can"]:
            self.skipTest("this machine can't lay a folder of writes over a checkout, so the job's sandbox can't be made")
        with tempfile.TemporaryDirectory() as directory:
            root, kept = Path(directory) / "checkout", Path(directory) / "outside"
            (root / "examples/e/receipts/t1/20261101T000000Z-old").mkdir(parents=True)
            (kept / "jdk/bin").mkdir(parents=True)
            (kept / "jdk/bin/java").write_text("")
            (kept / "solver").mkdir()
            target = {"claimKey": "q", "revisions": {"parent": "a"}, "dependencies": [{"revision": "parent", "role": "original", "sha256": "1"}]}
            stored = {"claim": {"target": target}}
            operation = {"base": {"path": "/usr/share/base-files"}, "reads": [str(kept / "jdk")]}
            needs = {"needs": [{"readiness": "k" * 64}], "environment": {"network": "none", "variables": {"JAVA_HOME": str(kept / "jdk")}}}
            # What the route does for a task, made up: a new record under receipts/, then the checker from the task's own folder.
            route = ("for t in {tasks}; do mkdir -p examples/e/receipts/$t/20261226T000000Z-new .build-py/x/targets/e/$t/a; "
                     "echo '{record}' > examples/e/receipts/$t/20261226T000000Z-new/result.json; "
                     "(cd .build-py/x/targets/e/$t/a && \"$JVMCONTRACT\" class-bindings) || echo \"e: task $t: none\"; done")
            record = lambda t: json.dumps({"claim": {"target": t}, "attempt": {}})

            def ask(run, tasks=None, **more):
                with (patch.object(again, "ROOT", root), patch.object(again, "inputs", lambda: {"operation": operation, "variables": {}, "fetch": {}}),
                      patch.object(again, "inputs_key", lambda operation: "k" * 64)):
                    return again.probe({**needs, **more, "steps": [{"name": "s", "run": run}]}, tasks, "e")

            # A step that needs nothing but the checker reaches the stand-in, which is never the checker: it says so and exits 97.
            said = ask('"$JVMCONTRACT" prove; echo "exit $?"')
            self.assertEqual((said["ready"], said["steps"], said["calls"], said["why"]), (True, 1, 1, []))
            # What the job doesn't declare isn't there, as in the runner: the step stops before the checker, and the row isn't ready.
            hidden = ask(f'test -d {kept}/solver && "$JVMCONTRACT" prove')
            self.assertEqual((hidden["ready"], hidden["calls"]), (False, 0))
            self.assertIn("never called the checker (exit 1)", hidden["why"][0])
            operation["reads"].append(str(kept / "solver"))
            self.assertTrue(ask(f'test -d {kept}/solver && "$JVMCONTRACT" prove')["ready"])
            # Neither is the home folder, nor a network interface besides the loopback.
            self.assertFalse(ask('(test -e "$HOME/.sdkman" || test -e "$HOME/.profile" || test -e "$HOME/.bashrc") && "$JVMCONTRACT" prove')["ready"])
            alone = "import socket, sys; sys.exit([name for _, name in socket.if_nameindex()] not in (['lo'], []))"
            self.assertTrue(ask(f'python3 -c "{alone}" && "$JVMCONTRACT" prove')["ready"])
            # A call without a JDK at JAVA_HOME, or with Bitwuzla named and no library, is no question the checker could answer.
            self.assertIn("no JDK at JAVA_HOME", ask('JAVA_HOME=/nowhere "$JVMCONTRACT" prove')["why"][0])
            self.assertIn("no Bitwuzla library", ask(f'{again.SOLVER}=bitwuzla-finite {again.BITWUZLA}={kept}/solver "$JVMCONTRACT" prove')["why"][0])
            (kept / "solver/libbitwuzla.so").write_text("")
            self.assertTrue(ask(f'{again.SOLVER}=bitwuzla-finite {again.BITWUZLA}={kept}/solver "$JVMCONTRACT" prove')["ready"])
            # A row with tasks is ready when each of them reached the checker with the claim and the bytes of its stored answer.
            both = ask(route.format(tasks="t1 t2", record=record(target)), {"t1": stored, "t2": stored})
            self.assertEqual((both["ready"], both["tasks"], both["reached"], both["calls"]), (True, 2, 2, 2))
            one = ask(route.format(tasks="t1", record=record(target)) + '; echo "e: task t2: not-executed (no JDK 21)"', {"t1": stored, "t2": stored})
            self.assertEqual((one["ready"], one["reached"]), (False, 1))
            self.assertEqual(one["why"], ["task t2 never called the checker: e: task t2: not-executed (no JDK 21)"])
            other = ask(route.format(tasks="t1", record=record({**target, "dependencies": [{"revision": "parent", "role": "original", "sha256": "2"}]})), {"t1": stored})
            self.assertEqual((other["ready"], other["reached"]), (False, 1))
            self.assertIn("not the claim, the revisions or the bytes of the stored answer", other["why"][0])
            # A job that declares nothing gets an empty home in the runner. It isn't run here: it is not ready.
            bare = ask('"$JVMCONTRACT" prove', needs=[])
            self.assertEqual(bare["ready"], False)
            self.assertIn("declares no inputs", bare["why"][0])
            # A second readiness the job names is bound as well, read-only, and one that inputs.json doesn't know is no input.
            (kept / "mirrors").mkdir()
            second = {"base": {"path": "/usr/share/base-files"}, "reads": [str(kept / "mirrors")]}
            sees = f'test -d {kept}/mirrors && ! touch {kept}/mirrors/x 2>/dev/null && "$JVMCONTRACT" prove'
            with (patch.object(again, "ROOT", root), patch.object(again, "inputs", lambda: {"operation": operation, "variables": {}, "fetch": {}, "mirrors": {"operation": second}}),
                  patch.object(again, "inputs_key", lambda o: ("m" if o is second else "k") * 64)):
                two = [{"readiness": "k" * 64}, {"readiness": "m" * 64}]
                self.assertEqual([again.probe({**needs, "needs": n, "steps": [{"name": "s", "run": sees}]}, None, "e")["ready"]
                                  for n in (two, two[:1], two[1:], [*two, {"readiness": "x" * 64}])], [True, False, False, False])
            # Nothing a step wrote stays in the checkout.
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["examples"])
            self.assertEqual([p.name for p in (root / "examples/e/receipts/t1").iterdir()], ["20261101T000000Z-old"])

    def test_the_newest_decided_receipt_counts(self):
        found = {"a": receipt("refuted", "2026-11-01"), "b": receipt("established", "2026-11-02"), "c": receipt(None, "2026-11-03")}
        self.assertEqual(again.newest(found)["attempt"]["id"], "2026-11-02")
        self.assertIsNone(again.newest({"c": receipt(None)}))


if __name__ == "__main__":
    unittest.main()
