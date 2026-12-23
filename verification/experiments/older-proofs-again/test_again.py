import unittest

import again


def receipt(status="established", at="2026-11-20", obligation="established", vacuous=False):
    return {"attempt": {"id": at, "startedAt": at, "tools": {"jvmcontract": "made up"}},
            "conclusion": {"status": status, "vacuous": vacuous, "obligations": [{"kind": "property", "name": "p", "status": obligation}]}}


class Compare(unittest.TestCase):
    def test_a_verdict_is_the_same_only_with_its_obligations_and_a_task_without_one_is_not(self):
        self.assertTrue(again.compare(receipt(), receipt(at="2026-12-24"))["same"])
        for now in (receipt("refuted"), receipt(obligation="open"), receipt(vacuous=True), None):
            self.assertFalse(again.compare(receipt(), now)["same"])

    def test_the_newest_decided_receipt_counts(self):
        found = {"a": receipt("refuted", "2026-11-01"), "b": receipt("established", "2026-11-02"), "c": receipt(None, "2026-11-03")}
        self.assertEqual(again.newest(found)["attempt"]["id"], "2026-11-02")
        self.assertIsNone(again.newest({"c": receipt(None)}))


if __name__ == "__main__":
    unittest.main()
