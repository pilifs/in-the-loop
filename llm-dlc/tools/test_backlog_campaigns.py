"""Exercise mismatched campaign claims in memory using small invented records."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import backlog_campaigns as campaign


class CampaignBindings(unittest.TestCase):
    def setUp(self):
        self.plan = SimpleNamespace(task="query", revisions=("before",),
                                    claim={"key": "source", "target": "Entry#read", "assert": "result == 1"})
        self.sibling = SimpleNamespace(task="observed", revisions=("before",),
                                       claim={**self.plan.claim, "key": "conditional", "observedInitializers": {"A": "a"},
                                              "bounds": {"unwind": 32}})
        self.row = {"claimKey": "source", "revisions": ["before"],
                    "observedStartupNative": {"status": "established", "file": "result.json",
                                              "sha256": "digest", "restsOn": ["recorded state"]}}
        self.record = {"claim": {"target": {"task": "observed", "claimKey": "conditional"}},
                       "attempt": {"execution": {"status": "completed"}, "engine": "native"},
                       "conclusion": {"status": "established", "vacuous": False}}
        self.files = {"result.json": self.record, "plan.json": {"key": "inputs"}}
        for module, name, function in (
            (campaign, "_read", lambda path: self.files[path.name]),
            (campaign.workflow, "inside", lambda root, file: root / file),
            (campaign.workflow, "file_sha256", lambda _: "digest"),
            (campaign.workflow, "inputs_key", lambda _: "inputs"),
        ):
            mock = patch.object(module, name, function)
            mock.start()
            self.addCleanup(mock.stop)

    def conditional(self):
        return campaign._conditional(Path("."), Path("."), self.row, self.plan, self.sibling)

    def test_conditional_answer_preserves_companion_bounds(self):
        answer = self.conditional()
        self.assertEqual((answer["scope"], answer["bounds"]), ("conditional", {"unwind": 32}))
        self.sibling.claim["nullable"] = ["x"]
        with self.assertRaisesRegex(ValueError, "different startup question"):
            self.conditional()
        self.sibling.claim.pop("nullable")
        self.sibling.revisions = ("after",)
        with self.assertRaisesRegex(ValueError, "different startup question"):
            self.conditional()

    def test_stale_and_vacuous_results_are_rejected(self):
        self.files["plan.json"]["key"] = "previous"
        with self.assertRaisesRegex(ValueError, "different receipt binding"):
            self.conditional()
        self.files["plan.json"]["key"] = "inputs"
        self.record["conclusion"]["vacuous"] = True
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.conditional()

    def test_refutation_needs_independent_replay(self):
        self.record["conclusion"]["status"] = "refuted"
        self.record["evidence"] = {"replay": {"by": "interpreter", "reproduced": True}}
        self.row["observedStartupNative"]["status"] = "refuted"
        with self.assertRaisesRegex(ValueError, "JVM refutation"):
            self.conditional()

    def test_receiver_match_alone_never_closes_a_numbered_task(self):
        self.files["results.json"] = {"deeper": {"hex": {"current": {
            "read": {"verdict": "verified", "firstUnproved": None}}}}}
        target = {"history": {"revisions": {"before": {}}}}
        result = campaign._related(Path("."), "400", target, self.plan)
        self.assertEqual((result["campaignVerdict"], result["scope"], result["status"]),
                         ("verified", "related", "open"))

    def test_changed_measurement_cannot_borrow_a_collector(self):
        self.files.update({"measurement": {"job": "worker", "source": "frozen"},
                           "receipt": {"id": "worker", "sourceCommit": "frozen", "status": "passed",
                                       "outputs": [{"path": "measurement", "sha256": "different"}]}})
        with self.assertRaisesRegex(ValueError, "not bound to collector"):
            campaign._semantics(Path("."), Path("."), {"verification": {"worker": {"receipt": "receipt"}}},
                                {"evidence": "measurement", "source": "frozen"}, self.plan)
        artifact = {"fixture": "adapter/A", "compileLibraries": ["a", "b"], "runtimeLibraries": ["a", "b"],
                    "libraries": {"a": {"sha256": "jar1"}, "b": {"sha256": "jar2"}}}
        plan = SimpleNamespace(artifacts=[artifact], claim={"target": "pkg.A#m", "sha256": "csha", "statement": "s",
                                      "assume": None, "bounds": {"unwind": 8, "maxArrayLength": 4}})
        self.files.update({
            "measurement": {"job": "worker", "source": "frozen", "subject": "g", "classes": ["A"],
                            "classpath": ["adapter", {"sha256": "jar1"}, {"sha256": "jar2"}],
                            "jvmSha256": "j", "adapterSha256": "digest", "claimsSha256": {"m": "csha"},
                            "scope": {"example": "390", "owner": "pkg.A", "unwind": 8, "bound": 4},
                            "runs": [{"engine": "native", "method": "m", "verdict": "verified",
                                      "disposition": "correct",
                                      "stated": {"bounds": {"complete": True}, "vacuity": {"status": "vacuous"}}}]},
            "receipt": {"id": "worker", "sourceCommit": "frozen", "status": "passed",
                        "outputs": [{"path": "measurement", "sha256": "digest"}]},
        })
        final = {"evidence": "measurement", "source": "frozen", "family": "390", "graph": "g", "method": "m",
                 "statement": "s", "guard": "", "classes": ["A"], "jvm": "j", "native": {"status": "proved"}}
        def check():
            return campaign._semantics(Path("."), Path("."), {"verification": {"worker": {"receipt": "receipt"}}},
                                       final, plan)

        with patch.object(Path, "rglob", autospec=True, return_value=[Path("Adapter.java")]) as files:
            with self.assertRaisesRegex(ValueError, "unqualified Java semantics decision"):
                check()
            self.files["measurement"]["runs"][0]["stated"]["vacuity"]["status"] = "non-vacuous"
            self.assertEqual(check()["status"], "established")
            files.assert_called_with(Path("adapter/A").resolve(), "*.java")
            self.files["measurement"]["classpath"][1:] = [{"sha256": "jar2"}, {"sha256": "jar1"}]
            with self.assertRaisesRegex(ValueError, "classpath"):
                check()


if __name__ == "__main__":
    unittest.main()
