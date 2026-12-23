"""Replay the December Java receipts and remove the five without a direct review signal."""
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / ".itl/projects/java"
sys.path[:0] = [str(JAVA / "python"), str(ROOT / "llm-dlc/tools")]
import project_receipts
import protection
from itl_support import Study
from factory.briefs import writer_attention
from factory.landing.writer_ledger import Ledger, encoded

# One synthetic landing in fixture order. The facts pin includes event IDs,
# revision and ordered observations from the original Python handler.
REVISION = "c35673ddba7171b07ab15552044026c3f02862d7"
INVENTORY = "ce273edb4dee01e63682b0ee18f1280894fabe801762da2770063b0cf2407c1f"
FACTS = "c6b0f1fc3430f4218e9410db4ba9260d6236b2e47ac77ad58d77fd4a8e8d5945"
INDIRECT = [
    "20261203-093000-verification-intake-commons-codec-455-la-71fbd946",
    "20261203-093000-verification-intake-micronaut-core-14581-b5265a90",
    "20261203-170600-guided-java-pr-calib-commons-numbers-225-66205ddd",
    "20261204-230517-java-pr-proof-transf-p18-reactor-4440-lan-df6ee974",
    "20261215-005647-spring-05-data-d10-landed-tests-d85b2896",
]


class JavaReceipts(unittest.TestCase):
    def setUp(self):
        self.inventory = project_receipts.project()
        self.assertEqual(self.inventory.revision, INVENTORY)

    def test_delivery_and_retry_keep_all_seventeen_facts(self):
        receipts = [r for r in self.inventory.rows() if r["kind"] == "evidence"]
        pins = {r["id"]: r["facts"]["sha256"] for r in receipts}
        self.assertEqual(len(pins), 17)
        paths = [r["source"] for r in receipts]
        blobs = {REVISION + ":" + p: (ROOT / p).read_bytes() for p in paths}
        event = dict(repository="receipt-probe", after=REVISION, evidence=dict(changedPaths=paths))

        def read(command, kind, name):
            self.assertEqual((command, kind), ("cat-file", "blob"))
            return SimpleNamespace(returncode=0, stdout=blobs[name])

        with Ledger(":memory:") as ledger:
            host = SimpleNamespace(command=read, ledger=lambda: nullcontext(ledger))
            for _ in range(2):
                answer = writer_attention.landing(host, event)
                self.assertEqual(answer, dict(revision=REVISION, jobReceipts=pins))
                facts = ledger.lookup()
                self.assertEqual({f["job"]: f["receipt"] for f in facts}, pins)
                self.assertEqual(sha256(encoded(facts).encode()).hexdigest(), FACTS)
                self.assertEqual(ledger.status(), [])

    def test_withholding_indirect_receipts_removes_only_budget_support(self):
        # The historical reader checks the original review and its citations independently.
        questions = protection.report()["questions"]
        self.assertEqual(len(questions), 13)
        for view in ("budget", "attempt"):
            spec = json.loads((JAVA / f"questions/{view}.json").read_bytes())
            study = Study(self.inventory, spec)
            intact = {key for key, row in questions.items() if row[view]["state"] == "covered"}
            self.assertEqual(len(intact), 6)
            for hidden in ([], INDIRECT):
                cases = study.answer(without=hidden)["cases"]
                self.assertEqual(cases.keys(), questions.keys())
                covered = {key for key, row in cases.items() if row["state"] == "covered"}
                self.assertEqual(covered, set() if hidden and view == "budget" else intact)


if __name__ == "__main__":
    unittest.main()
