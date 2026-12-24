"""What a review is made from, for the kinds of evidence that no real review has had, and what makes the rule refuse."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.rules import review_inputs, reviews  # noqa: E402
from factory.rules.files import Files  # noqa: E402
import certificate_details  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PAIR = {"url": "https://github.com/fixture/project/pull/4", "schema": "project-pr-comparison/v1", "kind": "landed", "entry": "fixture", "before": "1" * 40, "after": "2" * 40}
CASE = f"verification/projects/fixture/project/4/{PAIR['before']}-{PAIR['after']}"
ONE, TWO = "20261220-120000-one", "20261220-120000-two"


def result(job: str, says: str = "", folder: str = "") -> dict:
    """The landed result of a job, which SAYS the ID of another one if something is wrong."""
    return {f"verification/results/{folder}{job}/result.json": json.dumps({"id": says or job, "status": "passed", "sourceCommit": "c" * 40, "outputs": [], "folder": folder})}


class Requests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "-q")

    def git(self, *args) -> str:
        return subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                              input="x", capture_output=True, text=True, check=True).stdout.strip()

    def ask(self, plan: dict, *results: dict, **evidence) -> tuple:
        """The request for a review of the case with this plan, once these RESULTS have landed. Its name, and what it rests on."""
        for name, text in ({CASE + "/comparison.json": json.dumps(PAIR), CASE + "/plan.json": json.dumps(plan)} | {k: v for r in results for k, v in r.items()}).items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.git("add", "-A")
        revision, files = self.git("commit-tree", self.git("write-tree")), Files(self.root)
        found = reviews.ready(files, revision, {"case": CASE} | evidence)
        with tempfile.TemporaryDirectory(dir=self.root) as home:
            name, item, payload = review_inputs.request(files, revision, found["pair"], {"jobs": found["jobs"]}, Path(home))
        self.assertEqual(item, "review/" + CASE)
        return name, payload["receipts"]

    @cost("tool")
    def test_an_attempt_that_is_kept_from_another_review_belongs_to_the_inputs(self):
        self.assertEqual(self.ask({"retainedAttempt": {"job": ONE}}, result(ONE), result(TWO))[1], [ONE])

    @cost("tool")
    def test_witnesses_belong_to_the_inputs_and_new_code_for_them_makes_a_new_request(self):
        plan = {"firstEvidence": {"rules": [{"collector": {"job": ONE}, "certificateDetails": {"witnesses": [{"collector": {"job": TWO}}]}}]}}
        name, receipts = self.ask(plan, result(ONE), result(TWO))
        self.assertEqual((receipts, self.ask(plan)[0]), ([ONE, TWO], name))
        with mock.patch.object(certificate_details, "IMPLEMENTATION", "other code"):
            self.assertNotEqual(self.ask(plan)[0], name)

    @cost("tool")
    def test_what_does_not_fit_together_is_refused_with_its_reason(self):
        named = {"job": ONE, "receipt": hashlib.sha256(result(ONE)[f"verification/results/{ONE}/result.json"].encode()).hexdigest()}
        wrong_launch = {"firstEvidence": {"rules": [{"collector": {"job": ONE}, "launch": {"path": "verification/launch.json", "sha256": "0" * 64}}]}}
        for reason, plan, results, evidence in (
                ("job-invalid", {"retainedAttempt": {"job": "../one"}}, [], {}),
                ("not-collected", {}, [], named),
                ("inputs-invalid", wrong_launch, [{"verification/launch.json": "{}"}], {}),
                ("another-job", {}, [result(ONE, says=TWO)], named),
                ("result-differs", {}, [result(ONE)], named | {"receipt": "0" * 64}),
                ("copies-differ", {}, [result(ONE), result(ONE, folder="2026/12/20/")], named)):
            with self.subTest(reason), self.assertRaises(review_inputs.Refused) as no:
                self.ask(plan, *results, **evidence)
            self.assertEqual((no.exception.reason, review_inputs.refusal(str(no.exception))), (reason, reason))

    @cost("tool")
    def test_what_was_not_a_refusal_has_no_word(self):
        self.assertIsNone(review_inputs.refusal("a rule could not read the landed files"))


if __name__ == "__main__":
    unittest.main()
