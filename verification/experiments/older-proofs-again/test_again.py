import contextlib
import io
import json
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import again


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
        def emit(task, date, solver, status="established"):
            folder = root / "examples/123-sample/receipts" / task / date
            (folder / "records").mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(receipt(status, at=date)))
            environment = {"LANG": "C.UTF-8", **({again.SOLVER: solver} if solver else {})}
            (folder / "records/verifier.json").write_text(json.dumps({"record": {"identities": {"environment": environment},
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

    def test_a_job_of_its_own_is_asked_again_without_its_condition_in_place_of_the_queued_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "verification/jobs/2026/12/23").mkdir(parents=True)
            queued = {"$schema": "s", "schema": "verification-job/v1", "id": "j147", "title": "t", "submitted": {"at": "then"}, "priority": -1,
                      "links": {"examples": ["147"], "afterBriefs": ["p"]}, "steps": [{"name": "n", "run": "r"}], "format": 13}
            (root / "verification/jobs/2026/12/23/j147.json").write_text(json.dumps(queued))
            (root / "verification/jobs/2026/12/23/row.json").write_text(json.dumps({**queued, "id": "row", "batch": {"id": "b", "row": "1"}}))
            (root / "verification/jobs/2026/12/23/free.json").write_text(json.dumps({**queued, "id": "free", "links": {}}))
            with patch.object(again, "ROOT", root):
                self.assertEqual(again.single("j147"), {"schema": "verification-job/v1", "title": "t", "priority": -1, "links": {"examples": ["147"]},
                                                        "steps": [{"name": "n", "run": "r"}], "supersedes": "j147"})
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
            put("examples/123-sample/target.json", {"tasks": [{"id": "a", "besideRoute": {"job": "j1"}}, {"id": "b", "besideRoute": {"job": "new"}}, {"id": "c"}]})
            put("verification/jobs/j1.json", {"requires": ["java"], "resources": {"memory": "4G", "notes": "n"}, "outputs": [f"{work}/a/o.json", f"{work}/b/o.json"],
                                              "steps": [{"name": x, "run": f"python3 p/prove.py {x} --work {work}"} for x in "ab"]})
            put("verification/results/j1/result.json", {"sourceCommit": "old"})
            put("verification/results/new/result.json", {"sourceCommit": "new"})
            with patch.object(again, "ROOT", root), patch.object(again, "fixed", lambda commit: commit == "new"):
                row, = again.beside("2026-12-23T00:00:00+00:00")["rows"]
        fresh = f"verification/.work-123/{again.BESIDE}"
        self.assertEqual(row["override"], {"steps": [{"name": "a", "run": f"python3 p/prove.py a --work {fresh}"}], "outputs": [f"{fresh}/a/o.json"],
                                           "requires": ["java"], "resources": {"memory": "4G"}})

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

    def test_the_newest_decided_receipt_counts(self):
        found = {"a": receipt("refuted", "2026-11-01"), "b": receipt("established", "2026-11-02"), "c": receipt(None, "2026-11-03")}
        self.assertEqual(again.newest(found)["attempt"]["id"], "2026-11-02")
        self.assertIsNone(again.newest({"c": receipt(None)}))


if __name__ == "__main__":
    unittest.main()
