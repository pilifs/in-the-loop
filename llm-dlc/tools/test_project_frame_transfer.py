"""Exercise the publication checks against copies of a sealed two-frame receipt."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
import project_frame_transfer as transfer


class FramePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        results = ROOT / "llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/4/results"
        sealed = json.loads((results / "ee44f0ab4600f6d7206c22ad761d1460f1310aa0ad223cd8053ca9890665f746.json").read_bytes())
        case = ROOT / sealed["members"][0]["case"]
        cls.pair = json.loads((case / "comparison.json").read_bytes())
        cls.review = json.loads((case / "review.json").read_bytes())
        cls.question = json.loads((case / "frame-question.json").read_bytes())
        cls.expected = json.loads((case / "frame-readback.json").read_bytes())
        cls.packet = json.loads((case / cls.expected["receipt"]).read_bytes())
        cls.bindings = json.loads((case / cls.expected["bindings"]).read_bytes())
        cls.deployment = json.loads((case / "plan.json").read_bytes())["registration"]["deployment"]
        cls.model = json.loads((ROOT / cls.packet["model"]["path"]).read_bytes())["exploration"]["successorCover"]
        cls.dump = (ROOT / cls.packet["modelStates"]["path"]).read_text()

    def checked(self, packet):
        return transfer.check_marked_cases(packet, self.dump, self.question, self.model)

    def test_original_counts_require_every_typed_prefix_and_an_independently_checked_model(self):
        self.assertEqual(self.checked(self.packet), self.expected["coverage"])
        with self.assertRaisesRegex(ValueError, "permission cover"):
            transfer.check_marked_cases(self.packet, self.dump, self.question, {**self.model, "semanticStates": 1})
        bad = deepcopy(self.packet)
        bad["cases"][0]["frames"][1]["enabled"] = [True]
        with self.assertRaisesRegex(ValueError, "enabled labels"):
            self.checked(bad)
        bad = deepcopy(self.packet)
        bad["cases"][0]["frames"][1]["path"] = [False]
        with self.assertRaisesRegex(ValueError, "integer actor"):
            self.checked(bad)
        bad = deepcopy(self.packet)
        bad["cases"][0]["frames"].pop(2)
        with self.assertRaisesRegex(ValueError, "actor-labelled prefix"):
            self.checked(bad)

    def test_equal_pool_references_and_equal_endpoints_cannot_hide_a_wrong_installation_or_label(self):
        bad = deepcopy(self.packet)
        bad["cases"][0]["frames"][-1]["pending"]["installation"] = "fresh"
        with self.assertRaisesRegex(ValueError, "wrong ownership"):
            self.checked(bad)
        bad = deepcopy(self.packet)
        bad["cases"][0]["permissionChecks"][0]["prefixes"][-1]["label"] = 1000
        with self.assertRaisesRegex(ValueError, "edge label"):
            self.checked(bad)
        bad = deepcopy(self.packet)
        del bad["cases"][0]["rejectedControls"]["same-pool-mark"]
        with self.assertRaisesRegex(ValueError, "fault control"):
            self.checked(bad)

    def test_controls_must_be_separate_admitted_and_observed_on_both_original_sides(self):
        claim = next(c for c in self.review["claims"] if c["id"] == self.expected["claim"])
        job = self.expected["job"]
        transfer.unchanged_controls(self.question, claim, self.review, job)
        for controls in ([], [claim["id"]], [claim["control"], claim["control"]], ["q3"]):
            with self.subTest(controls=controls), self.assertRaisesRegex(ValueError, "separate admitted controls"):
                transfer.unchanged_controls({**self.question, "independentControls": controls}, claim, self.review, job)
        bad = deepcopy(self.review)
        bad["environmentAdmission"]["eligible"].remove(claim["id"])
        with self.assertRaisesRegex(ValueError, "admitted controls"):
            transfer.unchanged_controls(self.question, claim, bad, job)
        bad = deepcopy(self.review)
        control = next(c for c in bad["claims"] if c["id"] == claim["control"])
        del control["sides"]["parent"]
        with self.assertRaisesRegex(ValueError, "unchanged control"):
            transfer.unchanged_controls(self.question, claim, bad, job)

    def test_binding_checks_the_original_coordinate_and_jdk_access_mode(self):
        def pinned(record):
            return (ROOT / record["path"]).read_bytes()
        transfer.check_accessors(self.bindings, self.deployment, self.question, pinned)
        for field, value, message in (("pc", 0, "array accessor"), ("member", ["another"], "array accessor")):
            bad = deepcopy(self.bindings)
            bad["accessors"]["compareAndSet"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                transfer.check_accessors(bad, self.deployment, self.question, pinned)
        wrong_cell = {**self.question, "array": {**self.question["array"], "index": 1}}
        with self.assertRaisesRegex(ValueError, "coordinate"):
            transfer.check_accessors(self.bindings, self.deployment, wrong_cell, pinned)

    def test_local_side_summary_cannot_qualify_a_missing_or_staged_collector(self):
        for jobs in ([], [{"id": self.expected["job"], "result": {"where": "staged"}}]):
            report = deepcopy(self.review)
            with self.subTest(jobs=jobs), self.assertRaisesRegex(ValueError, "collect the frame-transfer job"):
                transfer.attach(ROOT, self.pair, report, {"jobs": jobs})
            self.assertNotIn("conditionalFrameTransfer", report)


class ExchangePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = ROOT / "verification/projects/fasterxml/jackson-core/1825"
        case = project / "a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5"
        run = case / "runs/20261206-193601-pr-jackson-core-1825-review-c8705cfa"
        cls.question = json.loads((case / "exchange-question.json").read_bytes())
        cls.packet = json.loads((run / "frame-transfer.json").read_bytes())
        cls.dump = (ROOT / cls.packet["modelStates"]["path"]).read_text()
        cls.cover = json.loads((ROOT / cls.packet["model"]["path"]).read_bytes())["exploration"]["successorCover"]
        cls.handoff = json.loads((case / "handoff.json").read_bytes())
        cls.binding = json.loads((run / "original-bindings.json").read_bytes())
        cls.classes = (run / "return-classes.zip").read_bytes()
        cls.observation = (run / "jvm-return-types.txt").read_bytes()

    def checked(self, packet, question=None):
        return transfer.check_exchange_cases(packet, self.dump, question or self.question, self.cover)

    def test_empty_exchange_and_rejected_peer_remain_labelled_even_on_permission_self_loops(self):
        self.assertEqual(self.checked(self.packet), {
            "initialCases": 8, "completeOrders": 24, "prefixes": 72, "labelledEdges": 64,
            "selectedInstallationCases": 12, "completeMarkedOrders": 36, "markedPrefixes": 108,
            "labelledMarkedEdges": 96, "rejectedOmittedEdges": 8, "rejectedMarkSubstitutions": 2})
        for occupied, path in ((False, [0]), (True, [1])):
            packet = deepcopy(self.packet)
            case = next(c for c in packet["cases"] if c["occupied"] is occupied and c["releaseActor"] == 0)
            edge = next(p for p in case["permissionChecks"][0]["prefixes"] if p["path"] == path)
            edge.update(event="stutter", label=None)
            with self.subTest(occupied=occupied), self.assertRaisesRegex(ValueError, "wrong permission label"):
                self.checked(packet)
        case["frames"] = [r for r in case["frames"] if r["path"][:1] != [1]]
        with self.assertRaisesRegex(ValueError, "actor-labelled prefix"):
            self.checked(packet)

    def test_same_reference_cannot_change_origin_and_a_terminal_prediction_must_match(self):
        packet = deepcopy(self.packet)
        case = next(c for c in packet["cases"] if c["occupied"] and c["replacement"] == "A" and c["releaseActor"] == 0)
        row = next(r for r in case["frames"] if r["path"] == [0, 1, 0])
        row["pending"]["installation"] = "peer"
        with self.assertRaisesRegex(ValueError, "wrong returned installation"):
            self.checked(packet)
        question = deepcopy(self.question)
        question["outcomes"][-1]["local1"] = "null"
        with self.assertRaisesRegex(ValueError, "compiled endpoint"):
            self.checked(self.packet, question)

    def test_return_cast_binds_actual_loader_original_interface_and_exchange_descriptor(self):
        def checked(binding, handoff, observation):
            transfer.check_return_type(self.question, binding, handoff, self.classes, observation)
        checked(self.binding, self.handoff, self.observation)
        observed = self.observation.replace(b"loader=app ", b"loader=other ")
        binding = {**self.binding, "loaderObservationSha256": transfer.digest(observed)}
        with self.assertRaisesRegex(ValueError, "JVM return, loader or class identity"):
            checked(binding, self.handoff, observed)
        handoff = deepcopy(self.handoff)
        task = next(t for t in handoff["tasks"] if t["task"] == "caller-runtime")
        fixed = next(o["contents"] for o in task["outputs"] if o["contents"]["revision"] == self.question["revisions"]["fix"])
        fixed["jars"][0]["members"][self.question["loader"]["interface"] + ".class"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "original class hierarchy"):
            checked(self.binding, handoff, self.observation)
        binding = deepcopy(self.binding)
        binding["classInstructions"][0]["member"][-1] = "([Ljava/lang/Object;ILjava/lang/Object;)Ljava/lang/Object;"
        with self.assertRaisesRegex(ValueError, "exchange or its narrowed return"):
            checked(binding, self.handoff, self.observation)
