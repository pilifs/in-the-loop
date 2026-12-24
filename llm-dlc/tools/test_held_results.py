"""A result that might be a security problem leaves this machine only after a person has looked at it."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

import held_results as held
import test_checkpoint
import trace_uploader
from factory.base.problem import Problem
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

CASE = "verification/projects/acme/tool/7/before-after"
NO = "no: only the operator can set this value"
JOB = "verification/results/2026/12/23/a-job/result.json"


def finding(ident, claim, kind="unpredicted", shape="merge-only"):
    return {"id": ident, "claim": claim, "kind": kind, "shape": shape}


class Store(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder) / "checkout"
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": folder, "CLAUDE_CODE_SESSION_ID": "s1"}))
        (self.root / CASE).mkdir(parents=True)
        for name in ("comparison.json", "plan.json"):
            (self.root / CASE / name).write_text("{}")

    def person(self):
        return mock.patch.object(held.person, "at_terminal", return_value=True)

    def push(self, files, leaving=None, public=None):
        places = [(name, name) for name in files]
        return held.before_a_push(self.root, places, lambda rows: (files[name].encode() for name, _ in rows),
                                  lambda path: (leaving or {}).get(path), lambda path: (public or {}).get(path))


class Holds(Store):
    def test_a_held_case_can_neither_land_nor_leave_and_no_refusal_says_which_it_is(self):
        self.assertEqual(held.before_landing(self.root, [CASE + "/plan.json"]), [])
        row = held.add(self.root, CASE, "a header skips the check")
        self.assertEqual((row["id"], held.add(self.root, CASE, "again")["id"]), ("H1", "H1"))
        self.assertTrue((held.home() / "H1/case/plan.json").is_file())
        told = [held.before_landing(self.root, [CASE + "/plan.json"]), self.push({CASE + "/caller/A.java": ""}),
                self.push({JOB: json.dumps({"id": "a-job", "declared": [{"path": CASE + "/runs"}]})}), held.before_an_upload(self.root, "any"),
                held.before_a_job(self.root, CASE, {})]
        for why in told:
            self.assertEqual(len(why), 1)
            self.assertIn("H1", why[0])
            self.assertNotIn("acme", why[0])
            self.assertNotIn("header", why[0])
        # Its registration only says which change is compared, so the rest of the brief can land.
        self.assertEqual(held.before_landing(self.root, [CASE + "/comparison.json", CASE + "-2/plan.json"]), [])
        # The collector puts what a job measured on the line for every case at once. It only may not leave yet.
        values = CASE + "/assessments/second/runs/a-job/observations.json"
        self.assertEqual((held.before_landing(self.root, [values]), len(self.push({values: "{}"}))), ([], 1))
        caller = CASE + "/assessments/second/callers/alt/runs/a-job/observations.json"
        self.assertEqual((held.before_landing(self.root, [caller]), len(self.push({caller: "{}"}))), ([], 1))
        self.assertTrue(held.before_landing(self.root, [CASE + "/caller/runs/Example.java"]))
        self.assertTrue(held.before_landing(self.root, [CASE + "/assessments/runs/plan.json"]))
        record = json.dumps({"id": "a-job", "outputs": [{"path": values}]})
        self.assertTrue(self.push({JOB: record.replace("/", r"\/")}))
        self.assertEqual(self.push({JOB: record.replace(CASE, CASE + "-2")}), [])
        self.assertEqual(self.push({JOB: "{}"}), [])
        self.assertTrue(held.before_a_job(self.root, CASE + "/assessments/again", {}))
        self.assertTrue(held.before_landing(self.root, [CASE + "/public/comparison.json"]))
        review = json.dumps({"findings": [finding("RC-0000000001", "private-claim")]})
        self.assertEqual(self.push({CASE + "/review.json": review}), told[0])

    def test_only_a_person_decides_and_what_stays_private_keeps_its_sessions_logs(self):
        held.add(self.root, CASE, "a header skips the check")
        with self.assertRaisesRegex(Problem, "only a person"):
            held.decide(self.root, "H1", held.CLEARED, "looked at it")
        with self.person():
            held.decide(self.root, "h1", held.KEPT, "reported privately", ["reviewer"])
            self.assertEqual([bool(held.before_an_upload(self.root, s)) for s in ("s1", "reviewer", "other")], [True, True, False])
            repeated = held.add(self.root, CASE, "another observation", sessions=["second"])
            self.assertEqual((repeated["id"], repeated["state"]), ("H1", held.KEPT))
            self.assertTrue(held.before_an_upload(self.root, "second"))
            self.assertTrue(held.before_an_upload(self.root, "reviewer"))
            self.assertTrue(held.before_landing(self.root, [CASE + "/plan.json"]))
            # The line has what a job measured by then. It leaves only once the person says so, and the job's record with it.
            values = CASE + "/runs/a-job/observations.json"
            measured = {values: "", JOB: json.dumps({"id": "a-job", "outputs": [{"path": values}]})}
            self.assertEqual([len(self.push({name: text})) for name, text in measured.items()], [1, 1])
            held.decide(self.root, "H1", held.KEPT, "reported privately", may_go=["runs/"])
            self.assertEqual((self.push(measured), len(self.push({**measured, CASE + "/public/caller/A.java": ""}))), ([], 1))
            with self.assertRaisesRegex(Problem, "inside the case"):
                held.decide(self.root, "H1", held.KEPT, "reported privately", may_go=["runs/../.."])
            self.assertTrue(held.before_an_upload(self.root, "second"), "a new decision keeps the sessions")
            held.decide(self.root, "H1", held.CLEARED, "no input from outside")
        self.assertEqual((held.before_landing(self.root, [CASE + "/plan.json"]), held.before_an_upload(self.root, "s1")), ([], []))

    def test_every_workspace_sees_a_hold_other_repositories_do_not_and_a_damaged_one_stops_everything(self):
        second, other = self.root.parent / "second", self.root.parent / "other"
        (self.root / ".jj/repo").mkdir(parents=True)
        (second / ".jj").mkdir(parents=True)
        (second / ".jj/repo").write_text("../../checkout/.jj/repo")
        held.add(self.root, CASE, "a header skips the check")
        self.assertEqual([len(held.waiting(root)) for root in (self.root, second, other)], [1, 1, 0])
        original, = held.waiting(self.root)
        for damage in [None, {"repository": None}, {"case": ""}, {"state": held.CLEARED}, {"sessions": None}]:
            (held.home() / "H1/hold.json").write_text("{" if damage is None else json.dumps({**original, **damage}))
            for why in (held.before_landing(self.root, []), held.before_an_upload(other, "s1"), self.push({})):
                self.assertIn("cannot read the held results", why[0])
        with mock.patch.object(Path, "iterdir", side_effect=PermissionError("acme")):
            self.assertIn("cannot read the held results", held.before_an_upload(self.root, "s1")[0])

    def test_two_agents_at_once_get_two_numbers_and_a_folder_that_cannot_be_written_is_said(self):
        other = CASE + "-2"
        (self.root / other).mkdir()
        rename = Path.rename

        def late(path, target):  # another agent's hold takes the number first
            with mock.patch.object(Path, "rename", rename):
                held.add(self.root, other, "the same header")
            return rename(path, target)
        with mock.patch.object(Path, "rename", late):
            self.assertEqual(held.add(self.root, CASE, "a header skips the check")["id"], "H2")
        self.assertEqual([(row["id"], row["case"]) for row in held.waiting(self.root)], [("H1", other), ("H2", CASE)])
        with mock.patch.object(held, "home", return_value=Path("/proc/nowhere")), self.assertRaisesRegex(Problem, "tell the watcher only"):
            held.add(self.root, CASE, "a header skips the check")

    def test_an_upload_asks_before_each_log(self):
        uploader = SimpleNamespace(stopped=threading.Event(), services=SimpleNamespace(repo=SimpleNamespace(REPO=self.root)))
        trace_uploader.Uploader.stop_point(uploader, "s1", "ab" * 32)
        held.add(self.root, CASE, "a header skips the check")
        with self.assertRaisesRegex(RuntimeError, "H1"):
            trace_uploader.Uploader.stop_point(uploader, "another", "ab" * 32)


class Answers(Store):
    def test_only_a_no_with_a_reason_is_an_answer(self):
        self.assertEqual([held.answered(v) for v in (NO, "No, the caller owns the file", "no", "no: safe", "maybe: a header", "not sure at all", None)],
                         [True, True, False, False, False, False, False])

    def test_each_predicted_defect_needs_its_answer_before_a_job(self):
        plan = {"claims": [{"id": "q1", "role": "Intent"}, {"id": "q2", "role": "Remaining defect"}, {"id": "q3", "role": "remaining defect", "attack": NO}]}
        why, = held.before_a_job(self.root, CASE, plan)
        self.assertTrue(why.startswith("q2: Could somebody"))
        plan["claims"][1]["attack"] = NO
        self.assertEqual(held.before_a_job(self.root, CASE, plan), [])

    def test_a_push_asks_for_new_findings_only_and_takes_the_answer_of_the_plan_or_of_a_judgment(self):
        review = {"findings": [finding("RC-0000000001", "q1"), finding("RC-0000000002", "q2", "remaining-defect", "both"),
                               finding("RC-0000000003", "q3", "remaining-defect", "not-as-predicted"), finding("RC-0000000004", "q4"),
                               {"id": "RC-0000000005", "kind": "question", "shape": "question"}]}
        plan = {"claims": [{"id": c, "attack": NO} for c in ("q1", "q2", "q3")]}
        judged = {"decisions": {"RC-0000000001": {"assessments": [{"proposal": {}}, {"proposal": {"attack": NO}}]}}}
        files = {CASE + "/plan.json": json.dumps(plan).encode(), held.JUDGMENTS: json.dumps(judged).encode()}
        why, = self.push({CASE + "/review.json": json.dumps(review)}, files)
        self.assertIn("nobody has answered for q3, q4.", why, "a plan answers for what it predicted, not for what happened instead")
        for row in review["findings"]:
            row["observedSha256"] = "ab" * 32
        q3, q4 = {"claim": "q3", "attack": NO, "seen": "ab" * 6}, {"claim": "q4", "outcome": "own-setup", "seen": "ab" * 6}
        stamp = {"schema": held.JUDGMENT_SCHEMA, "by": "a session", "on": "2026-12-23"}
        beside = {**files, CASE + "/judgments.json": json.dumps({**stamp, "results": [q3, q4]}).encode()}
        self.assertEqual(self.push({CASE + "/review.json": json.dumps(review)}, beside), [], "a judgment answers for what did happen")
        for answers in ([q3, {**q4, "seen": "cd" * 6}], [q3, q4, q4], [q3, {"claim": "q4", "outcome": "own-setup"}]):
            beside[CASE + "/judgments.json"] = json.dumps({**stamp, "results": answers}).encode()
            why, = self.push({CASE + "/review.json": json.dumps(review)}, beside)
            self.assertIn("nobody has answered for q4.", why)
        public = {held.CANDIDATES: b"RC-0000000003 RC-0000000004"}
        self.assertEqual(self.push({CASE + "/review.json": json.dumps(review)}, files, public), [])
        self.assertTrue(self.push({CASE + "/review.json": "{"}))
        beside = "verification/noticed/acme/widgets/judgments.json"
        why, = self.push({beside: json.dumps({"noticed": [{"name": "small", "attack": NO}, {"name": "large"}]})})
        self.assertIn(beside + ": nobody has answered for large.", why)


EXPERIMENT = "verification/experiments/numbers"


def ran(*outputs, purpose="verify"):
    """The record of a job that brought OUTPUTS back for the experiment."""
    return json.dumps({"id": "a-job", "job": {"spec": {"purpose": purpose}}, "outputs": [{"path": f"{EXPERIMENT}/{name}"} for name in outputs]})


class Experiments(Store):
    def asked(self, files, record=None):
        """The names a push asks for. FILES lie below the experiment."""
        found = self.push({**{f"{EXPERIMENT}/{name}": text if isinstance(text, str) else json.dumps(text) for name, text in files.items()},
                           **({JOB: record} if record else {})})
        return found[0].split("answered for ")[1].split(". Could")[0].split() if found else []

    def test_a_push_asks_for_what_is_false_on_the_current_code_in_any_form_of_results(self):
        listed = {"checks": [{"id": "A1", "side": "parent", "outcome": "refuted"}, {"id": "A1", "side": "fix", "outcome": "established", "predicted": "refuted"},
                             {"id": "A2", "side": "fix", "role": "negative", "outcome": "refuted", "facts": {"verdict": "violation"}}]}
        keyed = {"answers": {"I1.3-late": {"parent": {"strict": {"verdict": "refuted"}}, "fix": {"jvm": {"answer": "broken"}, "strict": {"verdict": "open"}}},
                             "I1.4": {"fix": {"strict": {"verdict": "counterexample"}}}, "I1.5": {"fix": {"strict": {"verdict": "established"}}}}}
        self.assertEqual(self.asked({"runs/one/summary.json": listed}), ["A2"], "its role does not matter")
        self.assertEqual(self.asked({"runs/two/result.json": keyed}), ["I1.3-late", "I1.4"], "a verdict nobody knows is asked for")
        # The checker's own output names no claim. Its file is called after one, or stands for itself.
        raw = {"runs/one/raw/A1-parent.json": {"verdict": "violation"}, "runs/one/raw/A9-fix.json": {"verdict": "violation"}}
        self.assertEqual(self.asked({"runs/one/summary.json": listed, **raw}), ["A2", "runs/one/raw/A9-fix.json"])
        self.assertEqual(self.asked({"runs/one/summary.json": "{", "runs/one/rows.jsonl": '{"id": "r1", "answer": "false"}\n\n{"id": "r2", "answer": "holds"}'}), ["r1", "runs/one/summary.json"])

    def test_a_proof_whose_files_state_no_verdict_is_asked_for_by_its_job(self):
        files = {"runs/one/raw.tar.gz": "", "runs/one/times.json": {"id": "A1", "status": "done"}}
        self.assertEqual(self.asked(files, ran(*files)), ["a-job"])
        self.assertEqual(self.asked(files, ran(*files, purpose="measure")), [])
        self.assertEqual(self.asked({**files, "runs/one/result.json": {"verdict": "verified"}}, ran(*files, "runs/one/result.json")), [])
        self.assertEqual(self.asked({}, ran("runs/one/raw.tar.gz")), [], "everyone can read its files already")

    def test_an_answer_says_no_and_why_and_holds_for_what_lies_below_the_claim(self):
        files = {"runs/one/summary.json": [{"id": "A2", "verdict": "refuted", "seen": [{"id": "x", "outcome": "false"}]}, {"id": "A20", "verdict": "refuted"}]}
        self.assertEqual(self.asked(files), ["A2", "A20"])
        for name, why, said in (("numbers", "harmless", "say no and why"), ("numbers", "maybe: a header", "say no and why"), ("numbers/runs", NO, "by its folder")):
            with self.assertRaisesRegex(Problem, said):
                held.answer(self.root, name, ["A2"], why)
        held.answer(self.root, EXPERIMENT + "/", ["A2"], NO)
        held.answer(self.root.parent / "other", "numbers", ["A20"], NO)
        held.answer(self.root, "letters", ["A20"], NO)
        self.assertEqual(self.asked(files), ["A20"], "another repository and another experiment answer for themselves")
        held.answer(self.root, "numbers", ["A20"], NO)
        self.assertEqual(self.asked(files), [])
        (held.home() / "answers.jsonl").write_text("{")
        self.assertIn("cannot read the answers", self.push({f"{EXPERIMENT}/a.json": "{}"})[0])

    def test_a_result_that_only_the_main_checkout_has_can_be_held_from_another_workspace(self):
        second, result = self.root.parent / "second", EXPERIMENT + "/runs/one/summary.json"
        (self.root / ".jj/repo").mkdir(parents=True)
        (second / ".jj").mkdir(parents=True)
        (second / ".jj/repo").write_text("../../checkout/.jj/repo")
        (self.root / result).parent.mkdir(parents=True)
        (self.root / result).write_text("{}")
        held.add(second, EXPERIMENT + "/runs/one", "a length skips the check")
        self.assertTrue((held.home() / "H1/case/summary.json").is_file())
        self.assertIn("(H1)", self.push({result: "{}"})[0])


class Push(test_checkpoint.Sandbox):
    @cost("tool")
    def test_the_real_push_and_the_check_before_landing_stop_at_a_held_case(self):
        from factory.landing import writer_checks
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root.parent / "xdg")}))
        self.run_checkpoint("--bootstrap")
        base = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        # Reusing the base's bytes creates no Git blob. The path still travels in the first commit.
        self.commit("add a case", {CASE + "/plan.json": (self.root / "lib/a.txt").read_bytes()})
        tip = self.commit("remove the plan", {CASE + "/comparison.json": "{}"}, delete=[CASE + "/plan.json"])
        held.add(self.root, CASE, "a header skips the check", sessions=[])
        status, out, err = self.run_checkpoint("--rev", tip)
        self.assertEqual((status, "(H1)" in out, "acme" in out + err), (1, True, False), out + err)
        git = lambda *args: subprocess.run(["git", "-C", self.root, *args], capture_output=True, check=True).stdout
        authority = mock.Mock(root=self.root, call=git, changes=lambda old, new: [CASE + "/comparison.json"])
        evidence = writer_checks.Evidence(authority, test_checkpoint.sync.services(), preview=True)
        request = {"before": base, "candidate": tip, "policy": evidence.policy(tip), "paths": [CASE], "tree": "t"}
        with self.assertRaisesRegex(writer_checks.WriterError, "H1"):
            evidence.evaluate(request, False)
        with mock.patch.object(held.person, "at_terminal", return_value=True):
            held.decide(self.root, "H1", held.CLEARED, "no input from outside")
        self.assertEqual(self.run_checkpoint("--rev", tip)[0], 0)


if __name__ == "__main__":
    unittest.main()
