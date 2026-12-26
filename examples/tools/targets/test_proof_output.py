#!/usr/bin/env python3
"""One archived checker row, and three copies of it changed in one place each, through every reader of proof output
as it is called in use: the ordinary decoder and ingestion, the live native-selector check, the validation of an
archived selector record, the benchmark's run and the solver comparison (llm-dlc/loops/lib-architecture-fast-follow.md,
part 1).

The row is the first established case of example 359's `contents-fix` selector record: wire version 1, exit 0, one
of 2,865 admitted and checked cases. Before the readers shared one (lib/python/jvmcontract_io.py), three of them
answered differently for the same bytes: the ordinary decoder refused wire version 999 where the selector and the
benchmark read it as established and correct; a `complete` of the string "false" was established through Python's
truthiness; and a process that exited with 2 beside a verified payload was scored correct by the benchmark.

    python3 examples/tools/targets/test_proof_output.py
"""

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
import checker_output  # noqa: E402
from targets import case_pack, interfaces, native_selectors, runtime, workflow, workflow_ingest  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402

RECEIPT = "records/native-selectors/fix/20261121T110735Z-f1bc304b"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def changed(answer, **how):
    """The row with one thing changed: `version`, or `complete`."""
    row = copy.deepcopy(answer)
    if "version" in how:
        row["wire_version"] = how["version"]
    if "complete" in how:
        row["stated"]["bounds"]["complete"] = how["complete"]
    return row


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = next(TOOLS.parent.glob("359-*"))
        cls.plan = workflow.plan_task(cls.folder, json.loads((cls.folder / "example.json").read_text()),
                                      json.loads((cls.folder / "target.json").read_text()), "contents-fix")
        cls.receipt = cls.folder / RECEIPT
        cls.doc = json.loads((cls.receipt / "tasks/contents-fix/result.json").read_text())
        cls.row = next(r for r in cls.doc["checked"] if r["status"] == "established")
        cls.raw = case_pack.read(cls.receipt, cls.row["raw"])
        (cls.answer,) = json.loads(cls.raw)
        # The table: (label, the row as printed, the process's exit).
        cls.rows = (
            ("the original v1 row, exit 0", cls.answer, 0),
            ("only wire_version changed to 999", changed(cls.answer, version=999), 0),
            ('only stated.bounds.complete changed from true to "false"', changed(cls.answer, complete="false"), 0),
            ("the original row, process exit changed to 2", cls.answer, 2),
        )

    def test_the_row_is_what_the_table_says_it_starts_from(self):
        self.assertEqual((self.answer["wire_version"], self.row["exit"], self.answer["verdict"]), (1, 0, "verified"))
        self.assertIs(self.answer["stated"]["bounds"]["complete"], True)
        self.assertEqual((len(self.doc["admitted"]), len(self.doc["checked"])), (2865, 2865))

    def test_the_ordinary_decoder_and_ingestion(self):
        expected = (
            ("completed", "verified", None),
            ("invalid-output", None, "unsupported checker wire version 999"),
            ("invalid-output", None, "stated.bounds.complete of another type"),
            ("tool-error", None, "exit code 2"),
        )
        for (label, answer, code), (status, verdict, reason) in zip(self.rows, expected):
            with self.subTest(label), tempfile.TemporaryDirectory() as scratch:
                text = json.dumps([answer])
                (Path(scratch) / "stdout").write_text(text)
                # The run decodes what the process printed (runtime.run_verifier), and ingestion reads the record.
                observations, problem = runtime._outcomes(text, runtime.VERIFIER_KINDS[self.plan.kind])
                if "999" in label:
                    self.assertEqual((observations, problem), (None, "unsupported checker wire version 999"))
                else:
                    self.assertEqual(len(observations), 1)
                record = interfaces.ExecutionRecord(kind="verifier", revision=None, argv=("jvmcontract", "prove"), status="exited",
                                                    exitCode=code, seconds=0.1, stdout="stdout", stderr="stderr", identities={},
                                                    observations=observations, directory=scratch)
                fields, _, _ = workflow_ingest.verifier_outcome(self.plan, {}, [record])
                self.assertEqual((fields["execution"]["status"], fields["verdict"]), (status, verdict), fields["execution"])
                if reason:
                    self.assertIn(reason, fields["execution"]["reason"])

    def test_the_live_native_selector_check(self):
        expected = (
            ("established", None, 1),
            ("open", "unsupported checker wire version 999", None),
            ("open", "stated.bounds.complete of another type", None),
            ("open", "exit code 2", None),
        )
        for (label, answer, code), (status, blocker, version) in zip(self.rows, expected):
            with self.subTest(label), tempfile.TemporaryDirectory() as scratch:
                def ran(argv, cwd, out, err, timeout, env=None, usage=None):
                    Path(out).write_text(json.dumps([answer]))
                    return "exited", code, 0.01
                with mock.patch.object(runtime, "_run_one", ran), mock.patch.object(runtime, "_verifier_env", lambda jdk: {}):
                    row = native_selectors.native_case("jvmcontract", {}, [], Path(scratch) / "compiled", self.row["selector"],
                                                       self.doc["bounds"], 30, Path(scratch) / "work/case", Path(scratch) / "case")
                self.assertEqual((row["status"], row.get("wireVersion")), (status, version), row)
                if blocker:
                    self.assertIn(blocker, row["firstBlocker"])
                else:
                    self.assertNotIn("firstBlocker", row)
                    self.assertEqual(row["assumptions"], self.row["assumptions"])

    def archived(self, scratch, answer, code):
        """The record copied whole into `scratch`, with the first established case's retained output and exit as
        given (and the digest the record keeps of that output, so that only what the output says is in question)."""
        target = Path(scratch)
        for name in ("calls", "tasks/contents-fix"):
            shutil.copytree(self.receipt / name, target / name)
        doc = copy.deepcopy(self.doc)
        row = next(r for r in doc["checked"] if r["selector"] == self.row["selector"])
        loose = target / row["raw"]   # read before the pack its siblings are in (case_pack.read)
        loose.parent.mkdir(parents=True)
        loose.write_bytes(self.raw if answer is self.answer else json.dumps([answer]).encode())
        row.update(exit=code, rawSha256=hashlib.sha256(loose.read_bytes()).hexdigest())
        result = target / "tasks/contents-fix/result.json"
        result.write_text(json.dumps(doc))
        return result

    def test_the_validation_of_an_archived_selector_record(self):
        expected = (None, "unsupported checker wire version 999", "does not follow from the retained checker record",
                    "does not follow from the retained checker record")
        for (label, answer, code), refusal in zip(self.rows, expected):
            with self.subTest(label), tempfile.TemporaryDirectory() as scratch:
                result = self.archived(scratch, answer, code)
                if refusal:
                    with self.assertRaisesRegex(ValueError, refusal):
                        native_selectors.validate_result(self.folder, self.plan, result)
                else:
                    validated = native_selectors.validate_result(self.folder, self.plan, result)
                    self.assertEqual((validated["status"], validated["admitted"], validated["checked"]), ("established", 2865, 2865))

    def test_the_record_as_it_is_kept_still_qualifies_every_case(self):
        kept = native_selectors.validate_result(self.folder, self.plan, self.receipt / "tasks/contents-fix/result.json")
        self.assertEqual((kept["status"], kept["admitted"], kept["checked"], kept["firstBlocker"]), ("established", 2865, 2865, None))

    def measured(self, answer, code):
        return {"exit": code, "killed": False, "stdout": json.dumps([answer]), "stderr": "", "seconds": 0.1, "cpuSeconds": 0.1, "peakMB": 20.0}

    BENCHMARK = (("correct", None, "verified"), ("unsupported", "unsupported wire version", "none"),
                 ("unsupported", "malformed outcome", "none"), ("unsupported", "tool failure", "none"))

    def test_the_benchmark_run_with_expected_verified(self):
        run = module("benchmark_run_table", REPO / "lib/benchmark/run.py")
        case = {"id": "table/selector-row", "kind": "property", "target": self.answer["target"], "assert": "result == 1", "expected": "verified"}
        options = SimpleNamespace(jvmcontract="jvmcontract", jbmc="jbmc", timeout=30)
        for (label, answer, code), (scored, reason, verdict) in zip(self.rows, self.BENCHMARK):
            with self.subTest(label), tempfile.TemporaryDirectory() as scratch:
                with mock.patch.object(run, "measure", lambda cmd, limit: self.measured(answer, code)):
                    record = run.run_one(case, "native", "strict", None, {"conformance": Path(scratch)}, Path(scratch), options)
                self.assertEqual((record["class"], record.get("reason"), record["verdict"], record["exit"]), (scored, reason, verdict, code))
                self.assertIsNone(record["witness"])
                if scored == "unsupported" and "999" not in label:   # what was printed stays, for diagnosis, as no verdict
                    self.assertEqual(record["printed"], {"verdict": "verified", "wireVersion": 1})

    def test_the_solver_comparison_reads_through_the_benchmark(self):
        compare = module("solver_compare_table", REPO / "lib/solvers/compare.py")
        run = compare.benchmark()
        case = {"id": "table/selector-row", "kind": "property", "target": self.answer["target"], "assert": "result == 1", "expected": "verified"}
        options = SimpleNamespace(jvmcontract="jvmcontract", timeout=30)
        for (label, answer, code), (scored, reason, verdict) in zip(self.rows, self.BENCHMARK):
            with self.subTest(label), tempfile.TemporaryDirectory() as scratch:
                with mock.patch.object(run, "measure", lambda cmd, limit: self.measured(answer, code)):
                    record = compare.check(run, case, "cadical", {"conformance": Path(scratch)}, Path(scratch) / "work", None, options)
                self.assertEqual((record["class"], record.get("reason"), record["verdict"]), (scored, reason, verdict))


class Distinctions(unittest.TestCase):
    """What the readers must keep apart once they share one (the brief's acceptance): the same reading whichever
    consumer asks."""

    METHOD = "verificationselectors.Calls#p6()"
    BOUNDS = {"unwind": 96, "maxArrayLength": 96}

    def row(self, **fields):
        row = {"wire_version": 1, "target": self.METHOD, "assert": "result == 1", "verdict": "verified", "proof": "all paths", "output": "",
               "stated": {"gap_mode": "strict", "checker": {"engine": "native"}, "bounds": {"unwind": 96, "complete": True},
                          "domain": {"parameters": []}, "observations": {"exceptions": "none may be thrown"},
                          "vacuity": {"status": "non-vacuous"}},
               "search": {"properties": 1, "max_array_length": 96}}
        row.update(fields)
        return row

    def status(self, row, code):
        return native_selectors.disposition(row, self.METHOD, self.BOUNDS, code)[0]

    def test_a_selector_row_is_established_only_by_fields_of_the_contracts_types(self):
        self.assertEqual(self.status(self.row(), 0), "established")
        untagged = self.row()
        del untagged["wire_version"]   # version 0, from before the field: the same fields, read the same
        self.assertEqual(self.status(untagged, 0), "established")
        for change in ({"wire_version": 2}, {"wire_version": "1"}, {"proof": None}, {"proof": ""}, {"verdict": "Verified"}):
            self.assertEqual(self.status(self.row(**change), 0), "open", change)
        for path, value in ((("stated", "bounds", "complete"), "true"), (("stated", "bounds", "complete"), 1), (("stated", "bounds", "complete"), None),
                            (("stated", "vacuity", "status"), "unknown"), (("stated", "vacuity"), None), (("stated", "bounds", "unwind"), "96"),
                            (("search", "properties"), True), (("search", "max_array_length"), 96.0)):
            row = self.row()
            at = row
            for key in path[:-1]:
                at = at[key]
            at[path[-1]] = value
            self.assertEqual(self.status(row, 0), "open", (path, value))
        self.assertEqual(self.status(self.row(), 1), "open")   # verified at exit 1: no status follows

    def test_retained_boolean_cases_require_versioned_strict_outcomes_matching_the_row(self):
        outcome = {**self.row(), "assert": "result"}
        row = {"selector": 6, "target": self.METHOD, "status": "established", "exit": 0, "wireVersion": 1}

        def check(answer, metadata):
            return native_selectors.retained_case(
                json.dumps([answer]).encode(), metadata, self.BOUNDS, "result", batched=True
            )

        self.assertEqual(check(outcome, row), ("established", None, outcome))
        for treatment in ("assumed", "contract"):
            search = {**outcome["search"], "gaps": [{"id": "jdk:A", "treatment": treatment}]}
            with self.assertRaisesRegex(ValueError, "native status"):
                check({**outcome, "search": search}, row)
        for change in ({"wireVersion": True}, {"wireVersion": 0}, {"selector": 5}, {"target": "Other#p6()"},
                       {"assumptions": ["different"]}, {"status": "refuted"}):
            with self.subTest(change), self.assertRaises(ValueError):
                check(outcome, {**row, **change})
        del outcome["wire_version"]
        with self.assertRaisesRegex(ValueError, "wire version"):
            check(outcome, row)

    def test_a_refutation_needs_a_replay_whose_reproduced_is_the_boolean_true(self):
        refuted = self.row(verdict="violation", proof=None, counterexample={"inputs": []}, replay={"by": "jvm", "reproduced": True})
        self.assertEqual(self.status(refuted, 1), "refuted")
        self.assertEqual(self.status({**refuted, "replay": {"by": "interpreter", "reproduced": True}}, 1), "needs-jvm-replay")
        for reproduced in ("true", 1, False, None):
            self.assertEqual(self.status({**refuted, "replay": {"by": "jvm", "reproduced": reproduced}}, 1), "open", reproduced)
        self.assertEqual(self.status(refuted, 0), "open")

    def test_a_mixed_properties_run_keeps_each_rows_result_in_order_at_exit_1(self):
        rows = [{"wire_version": 1, "verdict": v, "output": f"{n}\n"} for n, v in enumerate(("verified", "violation", "verified", "unverifiable"))]
        decoded, ended = checker_output.wire.read(json.dumps(rows), "prove", 1)
        self.assertTrue(ended.ok)
        self.assertEqual([o["verdict"] for o in decoded.outcomes], ["verified", "violation", "verified", "unverifiable"])
        self.assertEqual(checker_output.property_headline([o["verdict"] for o in decoded.outcomes]), "violation")
        self.assertEqual(checker_output.wire.read(json.dumps(rows), "prove", 0)[1].status, "contradictory-exit")

    def test_the_benchmark_scores_a_valid_refutation_at_exit_1_and_nothing_beside_a_wrong_exit_or_a_kill(self):
        run = module("benchmark_run_scores", REPO / "lib/benchmark/run.py")
        case = {"id": "c", "kind": "property", "expected": "violation"}

        def scored(rows, code, killed=False):
            stdout = json.dumps(rows)
            measured = {"exit": code, "killed": killed, "stdout": stdout, "stderr": "", "seconds": 0.1, "cpuSeconds": 0.1, "peakMB": 1.0}
            record = run.classify(case, run.outcome_of(case, stdout), measured)
            return record["class"], record.get("reason")

        violation = {"wire_version": 1, "verdict": "violation", "output": ""}
        verified = {"wire_version": 1, "verdict": "verified", "output": ""}
        self.assertEqual(scored([violation], 1), ("correct", None))
        self.assertEqual(scored([{"verdict": "violation", "output": ""}], 1), ("correct", None))   # untagged, version 0
        self.assertEqual(scored([verified], 0), ("false-success", None))
        self.assertEqual(scored([violation], 0), ("unsupported", "contradictory exit"))
        self.assertEqual(scored([verified], 1), ("unsupported", "contradictory exit"))
        self.assertEqual(scored([violation], 2), ("unsupported", "tool failure"))
        self.assertEqual(scored([violation], -9, killed=True), ("unsupported", "out of time"))
        self.assertEqual(scored([violation, verified], 1), ("unsupported", "not one outcome"))   # one property, its one row
        assuming = {**verified, "search": {"gaps": [{"id": "jdk:A", "treatment": "assumed"}]}}
        self.assertEqual(scored([assuming], 0), ("false-success-assuming", None))
        hit = {**violation, "reuse": {"kind": "exact", "key": "sha256:ab", "from": "x"}}   # a cache hit, with no fresh search
        self.assertEqual(scored([hit], 1), ("correct", None))
        self.assertIs(checker_output.wire.facts(hit)["fresh"], False)


class IntervalQualification(unittest.TestCase):
    def test_cover_with_equal_totals_cannot_lose_a_mask_or_change_decoder(self):
        from targets import interval_cover
        guard = "code >= 0 && code < 8"
        expected = [{"lo": 0, "hi": 2}, {"lo": 2, "hi": 8}]
        slipped = [{"lo": 0, "hi": 3}, {"lo": 2, "hi": 7}]
        with self.assertRaisesRegex(ValueError, "intervals differ"):
            interval_cover.check_cover(guard, slipped, expected)
        rows = [dict(cell, binding="stream") for cell in expected]
        inspect = lambda leaf, cell: ("established", None)
        self.assertEqual(interval_cover.qualify(guard, expected, expected, "stream", rows, inspect)["provedSelectors"], 8)
        missing = interval_cover.qualify(guard, expected, expected, "stream", rows[:1], inspect)
        self.assertEqual((missing["status"], missing["residual"][0]["lo"]), ("open", 2))
        with self.assertRaisesRegex(ValueError, "foreign"):
            interval_cover.qualify(guard, expected, expected, "bom", rows, inspect)

    def test_default_batch_jobs_clamps_verify_cpus_and_handles_empty_or_fractional_values(self):
        for raw, want in [("", 1), ("0.5", 1), ("0", 1), ("4", 4), ("4.9", 4), ("128", 64), ("invalid", 1)]:
            with mock.patch.dict(os.environ, {"VERIFY_CPUS": raw}):
                self.assertEqual(native_selectors._default_batch_jobs(), want, raw)

    def test_jvm_inspect_type_references_matches_exact_descriptor_names_not_suffixes(self):
        from targets import jvm_inspect
        fake = {
            "typeReferences": {"Foo": ["method declaration"]},
            "methods": [
                {"name": "exact", "descriptor": "(LFoo;)V"},
                {"name": "suffix", "descriptor": "(Lcom/example/LFoo;)V"},
            ],
            "fields": [
                {"name": "other", "descriptor": "Lcom/example/LFoo;"},
            ],
        }
        with mock.patch.object(jvm_inspect, "decoded", return_value=fake):
            refs = jvm_inspect.type_references(b"", "Foo")
        self.assertEqual(refs, {"kinds": ["method declaration"], "methods": ["exact(LFoo;)V"], "fields": []})


class BatchEnvelopeAndBooleanPredicates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = next(TOOLS.parent.glob("359-*"))
        cls.plan = workflow.plan_task(
            cls.folder,
            json.loads((cls.folder / "example.json").read_text()),
            json.loads((cls.folder / "target.json").read_text()),
            "contents-fix",
        )
        cls.receipt = cls.folder / RECEIPT
        doc = json.loads((cls.receipt / "tasks/contents-fix/result.json").read_text())
        row = next(r for r in doc["checked"] if r["status"] == "established")
        (cls.answer,) = json.loads(case_pack.read(cls.receipt, row["raw"]))

    def _batch_doc(self):
        verified = copy.deepcopy(self.answer)
        verified["target"] = "FieldLaw#reciprocal(int)"
        verified["assume"] = "choice >= 0 && choice <= 1"
        verified["assert"] = "result"
        violation = {
            "wire_version": 1,
            "verdict": "violation",
            "target": "FieldLaw#reciprocal(int)",
            "assume": "choice >= 0 && choice <= 1",
            "assert": "false",
            "output": "violated",
            "counterexample": {"inputs": [{"name": "choice", "type": "int", "value": 0}]},
        }
        return {
            "schema": "jvmcontract-batch-result/v1",
            "deployment": "sha256:abc",
            "partition": None,
            "workers": 2,
            "items": [
                {"id": "property", "seconds": 0.25, "exit": 0, "outcome": verified},
                {"id": "falseControl", "seconds": 0.12, "exit": 1, "outcome": violation},
            ],
        }

    def test_boolean_partition_rejects_mistyped_range_and_missing_member_metadata(self):
        guard = "q == 1"
        doc = self._batch_doc()
        doc["items"] = []
        partition = dict(lo=1, hi=1, emitOnly=True, parameter="q", guard=guard, entry="Law#test(int)",
                         descriptor="(I)Z", interface=False, admitted=[1])

        def emit(command, directory, raw, *args, **kwargs):
            raw.write_text(json.dumps(doc))
            return "exited", 0, 0.01

        for key, bad in (("lo", True), ("hi", 1.0), ("emitOnly", 1), ("admitted", [True]),
                         ("descriptor", None), ("interface", None)):
            doc["partition"] = {**partition, key: bad}
            if bad is None:
                del doc["partition"][key]
            with self.subTest(key), tempfile.TemporaryDirectory() as temp, mock.patch.object(runtime, "_run_one", emit):
                root = Path(temp)
                with self.assertRaisesRegex(ValueError, "requested selector"):
                    native_selectors.selector_batch(
                        "jvmcontract", {"home": temp}, [root], "Law", "test", "q", guard, 1, 1,
                        {"unwind": 32, "maxArrayLength": 96}, 30, root, root / "task", root / "shared",
                        {1: {}}, 1, descriptor="(I)Z", interface=False,
                    )

    def test_shared_batch_reader_rejects_missing_duplicated_substituted_wrong_guard_and_mismatched_exit(self):
        wire = checker_output.wire
        claims = [
            {"id": "property", "target": "FieldLaw#reciprocal(int)", "assume": "choice >= 0 && choice <= 1", "assert": "result"},
            {"id": "falseControl", "target": "FieldLaw#reciprocal(int)", "assume": "choice >= 0 && choice <= 1", "assert": "false"},
        ]
        good = self._batch_doc()
        dec, comp = wire.read_batch(json.dumps(good), 1, expected_count=2, expected_claims=claims)
        self.assertTrue(comp.ok, comp)
        self.assertEqual([i.id for i in dec.items], ["property", "falseControl"])

        # Mismatched aggregate exit (0 when an item exited 1).
        _, bad_exit = wire.read_batch(json.dumps(good), 0, expected_count=2, expected_claims=claims)
        self.assertEqual(bad_exit.status, "contradictory-exit")

        # Missing item.
        missing = copy.deepcopy(good)
        missing["items"] = missing["items"][:1]
        _, bad_missing = wire.read_batch(json.dumps(missing), 0, expected_count=2, expected_claims=claims)
        self.assertEqual(bad_missing.status, "invalid-output")

        # Duplicated item ID.
        dup = copy.deepcopy(good)
        dup["items"][1]["id"] = "property"
        _, bad_dup = wire.read_batch(json.dumps(dup), 1, expected_count=2)
        self.assertEqual(bad_dup.status, "invalid-output")
        self.assertIn("duplicate", bad_dup.reason)

        # Reordered / substituted item ID.
        reordered = copy.deepcopy(good)
        reordered["items"].reverse()
        _, bad_order = wire.read_batch(json.dumps(reordered), 1, expected_count=2, expected_claims=claims)
        self.assertEqual(bad_order.status, "invalid-output")

        # Wrong guard on an item.
        wrong_guard = copy.deepcopy(good)
        wrong_guard["items"][0]["outcome"]["assume"] = "choice >= 1 && choice <= 1"
        _, bad_guard = wire.read_batch(json.dumps(wrong_guard), 1, expected_count=2, expected_claims=claims)
        self.assertEqual(bad_guard.status, "invalid-output")
        self.assertIn("guard", bad_guard.reason)

        # Per-item contradictory exit (`verified` with exit 1).
        item_mismatch = copy.deepcopy(good)
        item_mismatch["items"][0]["exit"] = 1
        _, bad_item = wire.read_batch(json.dumps(item_mismatch), 1, expected_count=2, expected_claims=claims)
        self.assertEqual(bad_item.status, "invalid-output")

        # Unsupported wire version in an item.
        future = copy.deepcopy(good)
        future["items"][0]["outcome"]["wire_version"] = 999
        _, bad_ver = wire.read_batch(json.dumps(future), 1, expected_count=2)
        self.assertEqual(bad_ver.status, "unsupported-version")

        # An interval from another property must be rejected even if its id and guard match.
        from targets import interval_cover
        guard = "code >= 0 && code < 2"
        cells = [{"lo": 0, "hi": 2}]
        argv = ["jvmcontract", "prove", "Original#test(int)", "--assert", "result", "--assume", guard, "--timeout", "1"]
        item = good["items"][0]
        item["id"] = "0:1"
        item["outcome"]["assume"] = interval_cover.restricted(guard, cells[0])

        def swapped(command, directory, raw, *args):
            raw.write_text(json.dumps({**good, "items": [item]}))
            return "exited", 0, 0.01

        with tempfile.TemporaryDirectory() as temp, mock.patch.object(runtime, "_run_one", swapped):
            with self.assertRaisesRegex(ValueError, "target"):
                interval_cover.batch(guard, cells, cells, argv, Path(temp), {})
            item["outcome"].update(target=argv[2], **{"assert": "true"})
            with self.assertRaisesRegex(ValueError, "assertion"):
                interval_cover.batch(guard, cells, cells, argv, Path(temp), {})

    def test_replay_reader_rejects_exceptions_stdout_noise_and_mismatched_inputs(self):
        wire = checker_output.wire
        base = {
            "schema": "jvmcontract-predicate-replay/v1",
            "wire_version": 1,
            "status": "completed",
            "target": "FieldLaw#reciprocal(int)",
            "class": "FieldLaw",
            "method": "reciprocal",
            "descriptor": "(I)Z",
            "interfaceMethod": False,
            "jdk": {"release": "21.0.13+9-LTS", "javaHomeReleaseSha256": "a" * 64},
            "callerClasses": {"FieldLaw.class": "b" * 64},
            "orderedArchives": [{"file": "module.jar", "sha256": "c" * 64}],
            "calls": [
                {"argument": -5, "status": "returned", "returned": False, "loadedClassOrigin": "/work/classes",
                 "loadedOrigins": {"FieldLaw": ["/work/classes"]}},
                {"argument": 1, "status": "returned", "returned": True, "loadedClassOrigin": "/work/classes",
                 "loadedOrigins": {"FieldLaw": ["/work/classes"]}},
            ],
        }
        dec, comp = wire.read_replay(json.dumps(base), 0, target="FieldLaw#reciprocal(int)", expected_inputs=[-5, 1])
        self.assertTrue(comp.ok, comp)
        self.assertEqual([c["returned"] for c in dec.calls], [False, True])

        # Thrown exception cannot supply a successful readback.
        threw = copy.deepcopy(base)
        threw["status"] = "failed"
        threw["calls"][0] = {
            "argument": -5,
            "status": "threw",
            "returned": None,
            "exception": {"class": "java.lang.IllegalStateException", "message": "boom"},
            "loadedClassOrigin": "/work/classes",
        }
        _, comp_threw = wire.read_replay(json.dumps(threw), 1, target="FieldLaw#reciprocal(int)", expected_inputs=[-5, 1])
        self.assertFalse(comp_threw.ok)
        self.assertEqual(comp_threw.status, "replay-failed")

        # Tampered `returned: True` on a threw or failed call is rejected as invalid-output.
        forged = copy.deepcopy(threw)
        forged["calls"][0]["returned"] = True
        _, comp_forged = wire.read_replay(json.dumps(forged), 1)
        self.assertFalse(comp_forged.ok)
        self.assertEqual(comp_forged.status, "invalid-output")

        # Wrong descriptor `(I)I` rejected.
        wrong_desc = copy.deepcopy(base)
        wrong_desc["descriptor"] = "(I)I"
        _, comp_desc = wire.read_replay(json.dumps(wrong_desc), 0)
        self.assertEqual(comp_desc.status, "invalid-output")

    def test_sampled_selector_record_remains_a_sample_and_cannot_claim_established(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            copied = root / "records/native-selectors/fix/20261121T110735Z-f1bc304b"
            shutil.copytree(self.receipt, copied)
            result_file = copied / "tasks/contents-fix/result.json"
            doc = json.loads(result_file.read_text())
            doc["checked"] = doc["checked"][:5]
            doc["status"] = "established"
            result_file.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "incomplete native coverage"):
                native_selectors.validate_result(self.folder, self.plan, result_file)
            doc["status"] = "sampled"
            result_file.write_text(json.dumps(doc))
            validated = native_selectors.validate_result(self.folder, self.plan, result_file)
            self.assertEqual((validated["status"], validated["checked"], validated["admitted"]), ("sampled", 5, 2865))

    # guards: esc-6719eacf17b4409c8a8dc9db93e45f9f
    def test_a_stale_checker_is_told_from_a_missing_one_and_from_a_wrong_answer(self):
        """The live test below, with a made-up checker whose answer is always wrong."""
        import subprocess
        from targets import runtime_jdk

        live = "test_sparse_guard_negative_selectors_interface_specialization_and_live_replay"
        wrong = "the batch verifier failed with exit code 2"
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        exe, listed, source = folder / "jvmcontract", folder / "jvmcontract.d", folder / "a source.rs"
        made = {"JVMCONTRACT": str(exe), "JVMCONTRACT_LIB_TREE": "", "VERIFY_SOURCE_COMMIT": ""}
        job = {**made, "JVMCONTRACT_LIB_TREE": "a" * 40, "VERIFY_SOURCE_COMMIT": "b" * 40}
        for target, name, answer in ((runtime_jdk, "home", {"return_value": "/made-up"}), (runtime_jdk, "identity", {"return_value": {}}),
                                     (subprocess, "run", {}), (native_selectors, "selector_batch", {"side_effect": ValueError(wrong)})):
            self.enterContext(mock.patch.object(target, name, **answer))
        spaced = str(source).replace(" ", "\\ ")
        own = f"{exe}: {spaced}"
        for what, env, built, changed, rule, says in (
                ("absent", made, None, 1, own, "no built jvmcontract"), ("stale", made, 1, 2, own, f"1 of its 1 sources changed after {exe} was built, such as {source}."),
                ("a source is gone", made, 2, 1, f"{own} /made-up/gone.rs", "1 of its 2 sources"), ("current", made, 2, 1, own, None),
                ("built by a job", job, 1, 2, own, None), ("no rule", made, 1, 2, None, None), ("copied from another place", made, 1, 2, f"/made-up/jvmcontract: {spaced}", None),
                ("two rules", made, 2, 1, f"{own}\n/made-up/other: /made-up/gone.rs", None), ("no paths", made, 2, 1, f"{exe}: not a rule", None), ("no text", made, 1, 2, "\udcff", None)):
            for file in (exe, listed, source):
                file.unlink(missing_ok=True)
            if built:
                exe.touch(mode=0o755), os.utime(exe, (built, built))
            if changed:
                source.touch(), os.utime(source, (changed, changed))
            if rule:
                listed.write_text(f"{rule}\n", errors="surrogateescape")
            result = unittest.TestResult()
            with self.subTest(what), mock.patch.dict(os.environ, env):
                type(self)(live).run(result)
                if says:
                    self.assertEqual((len(result.skipped), result.errors), (1, []))
                    self.assertIn(says, result.skipped[0][1])
                else:
                    self.assertEqual((len(result.errors), result.skipped), (1, []))
                    self.assertIn(wrong, result.errors[0][1])

    @cost("tool")
    def test_sparse_guard_negative_selectors_interface_specialization_and_live_replay(self):
        from targets import runtime_jdk

        self.assertEqual(native_selectors.selector_envelope("q == 1 || q == 5", "q"), (1, 5))
        self.assertEqual(native_selectors.expected_admitted("q == 1 || q == 5", "q", 1, 5), [1, 5])
        self.assertEqual(native_selectors.selector_envelope("q == -3 || q == 1 || q == 5", "q"), (-3, 5))
        self.assertEqual(native_selectors.expected_admitted("q == -3 || q == 1 || q == 5", "q", -3, 5), [-3, 1, 5])
        with self.assertRaises(ValueError):
            native_selectors.selector_envelope("q == 1 || q > 0", "q")
        with self.assertRaisesRegex(ValueError, "leading zero"):
            native_selectors.selector_envelope("q == 010 || q == 8", "q")

        exe, unfit = runtime.jvmcontract(), runtime.jvmcontract_unfit()
        jdk_home = runtime_jdk.home("21") or runtime_jdk.home("17")
        if unfit or not jdk_home:
            self.skipTest(unfit or "no JDK")
        jdk = runtime_jdk.identity(jdk_home)
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch)
            src_dir = work / "src"
            cls_dir = work / "classes"
            src_dir.mkdir()
            cls_dir.mkdir()
            (src_dir / "SparseInterfaceLaw.java").write_text(
                "public interface SparseInterfaceLaw {\n"
                "  static boolean holds(int q) { return q == -3 || q == 5; }\n"
                "  static boolean sparse(int q) { return q == 1 || q == 5; }\n"
                "  static boolean noisy(int q) { System.out.println(\"true\"); return true; }\n"
                "}\n"
            )
            (src_dir / "StaleMainLaw.java").write_text(
                "public final class StaleMainLaw {\n"
                "  public static void main(String[] args) { System.out.println(\"true\"); }\n"
                "  public static boolean check(int q) { return q == 5; }\n"
                "}\n"
            )
            import subprocess
            subprocess.run(
                [str(Path(jdk_home) / "bin/javac"), "-g", "-parameters", "-d", str(cls_dir),
                 str(src_dir / "SparseInterfaceLaw.java"), str(src_dir / "StaleMainLaw.java")],
                check=True,
            )

            # 1. Live `(I)Z` specialization on interface static method with sparse guard `q == 1 || q == 5` and negative selectors.
            cases = {}
            admitted, gate, calls_file, _ = native_selectors.selector_batch(
                str(exe), jdk, [cls_dir], "SparseInterfaceLaw", "sparse", "q", "q == 1 || q == 5",
                1, 5, {"unwind": 16, "maxArrayLength": 16}, 30, work / "spec1",
                work / "task1", work / "shared1", cases, 2, descriptor="(I)Z", interface=True,
            )
            self.assertEqual(admitted, [1, 5])
            self.assertEqual(cases[1]["status"], "established")
            self.assertEqual(cases[5]["status"], "established")
            # Interface constant-pool tag check: passing interface=False must reject tag 11!
            with self.assertRaisesRegex(ValueError, "interface kind"):
                native_selectors.bytecode_selectors(
                    calls_file.read_bytes(), "Calls", 1, 5, ("SparseInterfaceLaw", "sparse", "(I)Z"), interface=False
                )

            neg_cases = {}
            neg_admitted, gate, calls, _ = native_selectors.selector_batch(
                str(exe), jdk, [cls_dir], "SparseInterfaceLaw", "holds", "q", "q == -3 || q == 1 || q == 5",
                -3, 5, {"unwind": 16, "maxArrayLength": 16}, 30, work / "spec2",
                work / "task2", work / "shared2", neg_cases, 2, descriptor="(I)Z", interface=True,
            )
            self.assertEqual(neg_admitted, [-3, 1, 5])
            self.assertEqual(neg_cases[-3]["status"], "established")
            self.assertIn(neg_cases[1]["status"], ("refuted", "needs-jvm-replay"))
            self.assertEqual(neg_cases[5]["status"], "established")

            # Read the signed selector's actual violation back with the JDK identity used by check().
            replay = native_selectors.direct_boolean_replay(
                str(exe), jdk, [cls_dir], "SparseInterfaceLaw", "holds", 1, work / "replay"
            )
            entry = "SparseInterfaceLaw#holds(I)Z"
            guard = "q == -3 || q == 1 || q == 5"
            claim = {"assert": "result", "assume": guard, "bounds": {"unwind": 16, "maxArrayLength": 16}}
            plan = SimpleNamespace(revisions=["fix"], task="holds", claim=claim)
            result = work / "tasks/holds/result.json"
            result.parent.mkdir(parents=True)
            record = {
                "identity": {}, "task": "holds", "revision": "fix", "entry": entry, "interface": True,
                "guard": guard, "parameter": "q", "assertion": "result", "bounds": claim["bounds"],
                "admitted": neg_admitted, "envelope": [-3, 5], "classpath": [{"path": "classes"}],
                "JDK": jdk["release"], "emitter": "jvmcontract-batch-result/v1",
                "entryClassSha256": runtime.sha256(cls_dir / "SparseInterfaceLaw.class"),
                "callsClass": str(calls.relative_to(work)), "callsSha256": runtime.sha256(calls),
                "admissionClass": str(gate.relative_to(work)), "admissionSha256": runtime.sha256(gate),
                "checked": [{**neg_cases[1], "raw": "shared2/cases/p1/native.json"}],
                "originalJVMReplay": replay, "status": "refuted",
            }
            with mock.patch.object(native_selectors.finite_check, "claim_identity", return_value={}), \
                    mock.patch.object(native_selectors.recipes, "translate", return_value=SimpleNamespace(entry=entry)):
                result.write_text(json.dumps(record))
                self.assertEqual(native_selectors.validate_result(work, plan, result)["status"], "refuted")
                for change in ({"JDK": {"JAVA_VERSION": "stale"}}, {"entryClassSha256": "0" * 64},
                               {"interface": None}, {"admitted": [-3, True, 5]}):
                    result.write_text(json.dumps({**record, **change}))
                    with self.assertRaises(ValueError):
                        native_selectors.validate_result(work, plan, result)

            # 2. Live direct `(I)Z` replay: ignores stale main, rejects stdout noise, and refuses missing member.
            env = runtime._verifier_env(jdk)
            run_stale = subprocess.run(
                [str(exe), "replay", "StaleMainLaw#check(int)", "--classes", str(cls_dir),
                 "--input", "-3", "--input", "1", "--input", "5", "--json"],
                env=env, capture_output=True, text=True,
            )
            dec_stale, comp_stale = checker_output.wire.read_replay(
                run_stale.stdout, run_stale.returncode, target="StaleMainLaw#check(int)", expected_inputs=[-3, 1, 5]
            )
            self.assertTrue(comp_stale.ok, comp_stale)
            self.assertEqual([c["returned"] for c in dec_stale.calls], [False, False, True])

            run_noisy = subprocess.run(
                [str(exe), "replay", "SparseInterfaceLaw#noisy(int)", "--classes", str(cls_dir), "--input", "1", "--json"],
                env=env, capture_output=True, text=True,
            )
            _, comp_noisy = checker_output.wire.read_replay(run_noisy.stdout, run_noisy.returncode)
            self.assertFalse(comp_noisy.ok)
            self.assertEqual(comp_noisy.status, "replay-failed")

            run_missing = subprocess.run(
                [str(exe), "replay", "SparseInterfaceLaw#missing(int)", "--classes", str(cls_dir), "--input", "1", "--json"],
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(run_missing.returncode, 2)
            _, comp_missing = checker_output.wire.read_replay(run_missing.stdout, run_missing.returncode)
            self.assertFalse(comp_missing.ok)
            self.assertEqual(comp_missing.status, "tool-error")


if __name__ == "__main__":
    unittest.main()
