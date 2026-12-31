"""A result that might be a security problem leaves this machine only after a person has looked at it."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shlex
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
from factory.commands import results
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



class Settings(Store):
    def setUp(self):
        super().setUp()
        import held_policy
        import hold_impact
        self.history = held_policy
        self.enterContext(self.person())
        self.enterContext(mock.patch.object(held, "ROOT", self.root))
        self.enterContext(mock.patch.object(hold_impact, "policy_inputs", return_value=(None, None)))
        self.enterContext(mock.patch("getpass.getpass", return_value="private new reason"))
        held.add(self.root, CASE, "private initial reason", sessions=["first"])
        self.record = held.home() / "H1/policy-history.json"

    def act(self, *args, confirm="yes", code=0):
        from contextlib import redirect_stderr, redirect_stdout
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream), mock.patch("builtins.input", side_effect=["", confirm]):
            status = held.main(list(args))
        self.assertEqual(status, code, stream.getvalue())
        return stream.getvalue()

    def latest(self):
        return json.loads(self.record.read_text())["changes"][-1]

    def test_restoring_exceptions_and_waiting_preserves_notes_and_overlapping_sessions(self):
        old = held.home() / "H1/case"
        original = {p.name: p.read_bytes() for p in old.iterdir() if p.is_file()}
        self.act("keep", "H1", "--may-go", "runs", "--session", "second")
        first = self.latest()["id"]
        held.add(self.root, CASE, "private addition", sessions=["new"])
        self.act("keep", "H1", "--may-go", "other")
        second = self.latest()["id"]
        self.assertTrue(held.before_landing(self.root, [CASE + "/runs/x"]))
        (self.root / "other/fixture").mkdir(parents=True)
        held.add(self.root, "other/fixture", "other", sessions=["second"])
        held.decide(self.root, "H2", held.KEPT, "other")
        self.act("clear", "H1")
        self.assertTrue(held.before_an_upload(self.root, "second"))
        self.assertFalse(held.before_an_upload(self.root, "new"))
        preview = self.act("restore", "H1", second)
        self.assertIn("future files", preview)
        restored = held._find(self.root, "H1")
        self.assertEqual(restored["decided"]["mayGo"], ["runs"])
        self.assertEqual(restored["sessions"], ["first", "new", "second"])
        self.assertIn("private addition", restored["why"])
        self.assertFalse(held.before_landing(self.root, [CASE + "/runs/x"]))
        self.assertFalse(self.push({CASE + "/runs/future": "data"}))
        self.assertTrue(held.before_an_upload(self.root, "new"))
        self.act("restore", "H1", first)
        row = held._find(self.root, "H1")
        self.assertEqual((set(row), row["state"], row["decided"]), (held.FIELDS, held.WAITS, None))
        self.assertTrue(held.before_an_upload(self.root, "any"))
        self.assertTrue(self.push({CASE + "/runs/future": "data"}))
        self.assertEqual({p.name: p.read_bytes() for p in old.iterdir() if p.is_file()}, original)
        self.assertEqual(self.record.stat().st_mode & 0o777, 0o600)
        for private in (CASE, "private", "first", "second"):
            self.assertNotIn(private, self.record.read_text())
        self.assertIn(second, self.act("history", "H1"))

    def test_a_cut_on_either_side_of_the_replacement_reconciles_from_the_original_document(self):
        write = held._write
        for replaced in (False, True):
            def cut(folder, row):
                if replaced:
                    write(folder, row)
                raise OSError("interrupted")
            with mock.patch.object(held, "_write", side_effect=cut):
                self.act("keep", "H1", code=1)
            self.assertEqual(self.latest()["status"], "pending")
            self.assertEqual(held._find(self.root, "H1")["state"], held.KEPT if replaced else held.WAITS)
            self.act("history", "H1")
            self.assertEqual(self.latest()["status"], "applied" if replaced else "aborted")
        changed = held._find(self.root, "H1")
        changed["decided"]["mayGo"] = ["outside"]
        write(self.record.parent, changed)
        self.assertIn("Gap", self.act("history", "H1"))
        self.assertEqual(self.latest()["status"], "gap")

    def test_a_late_registration_rejects_the_preview_without_losing_a_participant(self):
        row = held._find(self.root, "H1")
        proposed, expected = self.history.choose(row, held.CLEARED)
        held.add(self.root, CASE, "later", sessions=["late"])
        with self.assertRaises(Problem):
            self.history.apply(row, proposed, expected, "reason")
        self.assertIn("late", held._find(self.root, "H1")["sessions"])
        self.act("clear", "H1", confirm="no", code=1)
        self.assertEqual(held._find(self.root, "H1")["state"], held.WAITS)

    def test_non_terminal_cannot_preview_or_restore_and_a_broken_history_cannot_weaken_a_hold(self):
        with mock.patch.object(held.person, "at_terminal", return_value=False):
            for args in (("history", "H1"), ("restore", "H1", "C1"), ("keep", "H1"), ("clear", "H1")):
                self.act(*args, code=1)
        self.assertFalse(self.record.exists())
        self.record.write_text("bad")
        self.act("clear", "H1", code=1)
        self.assertTrue(held.before_an_upload(self.root, "any"))
        held.add(self.root, CASE, "another note", sessions=["more"])
        self.assertIn("more", held._find(self.root, "H1")["sessions"])

    def test_only_a_protective_keep_can_start_again_after_history_damage(self):
        self.act("clear", "H1")
        self.assertEqual(self.latest()["id"], "C1")
        self.record.write_text("damaged")
        self.assertIn("policy-history.json", self.act("restore", "H1", "C1", code=1))
        self.act("keep", "H1", confirm="no", code=1)
        self.assertEqual(self.record.read_text(), "damaged")
        self.assertIn("preserves", self.act("keep", "H1"))
        old, = self.record.parent.glob("policy-history.damaged-*")
        self.assertEqual(old.read_text(), "damaged")
        self.assertIn("Gap", self.act("history", "H1"))
        self.assertTrue(held.before_an_upload(self.root, "first"))

    def test_unchanged_effect_survives_an_unrelated_landing_and_a_changed_release_stops(self):
        import hold_impact
        with mock.patch.object(hold_impact, "policy_effect", side_effect=[("before", []), ("after", [])]):
            self.assertIn("effects changed", self.act("clear", "H1", code=1))
        with mock.patch.object(hold_impact, "policy_inputs", side_effect=[(("one",), ()), (("two",), ())]), \
                mock.patch.object(hold_impact, "_compare", return_value=({}, {}, None)):
            self.act("clear", "H1")
        with mock.patch.object(hold_impact, "policy_effect", side_effect=AssertionError), \
                mock.patch("builtins.input", return_value="stop"):
            self.assertEqual(held.main(["keep", "H1"]), 1)
        self.assertEqual(held._find(self.root, "H1")["state"], held.CLEARED)

    def test_interrupted_replacement_and_an_outside_edit_are_not_guessed(self):
        with mock.patch.object(held, "_write", side_effect=OSError):
            self.act("keep", "H1", code=1)
        row = held._find(self.root, "H1")
        row.update(state=held.CLEARED, decided=dict(at=held.now(), why="independent"))
        held._write(self.record.parent, row)
        answer = self.act("history", "H1")
        self.assertIn("unknown", answer)
        self.assertIn("Gap", answer)
        self.act("restore", "H1", "C1", code=1)
        self.assertEqual(held._find(self.root, "H1"), row)

    def test_keep_from_waiting_must_recheck_the_release_of_other_sessions(self):
        import hold_impact
        self.assertTrue(held.before_an_upload(self.root, "other"))
        # Another outstanding request appeared while the person read the preview.
        with mock.patch.object(hold_impact, "policy_inputs", side_effect=[(None, ()), (None, (("added", "other"),))]):
            self.assertIn("effects changed", self.act("keep", "H1", code=1))
        self.assertTrue(held.before_an_upload(self.root, "other"))
        self.act("keep", "H1")
        self.assertFalse(held.before_an_upload(self.root, "other"))
        self.assertTrue(held.before_an_upload(self.root, "first"))


class Holds(Store):
    def test_explanation_shares_the_gates_and_counts_every_record_match(self):
        import hold_impact

        held.add(self.root, CASE, "private", sessions=["shared"])
        other = CASE + "-2"
        (self.root / other).mkdir()
        held.add(self.root, other, "private", sessions=["shared"])
        with self.person():
            held.decide(self.root, "H2", held.KEPT, "private", may_go=["public"])
        rows = held.holds(self.root)
        paths = [CASE + "/comparison.json", CASE + "/runs/x/one", other + "/runs/y/two", other + "/public/doc"]
        places = [(str(i), path) for i, path in enumerate(paths)]
        text = json.dumps({"id": "example", "outputs": [{"path": p} for p in paths]}).encode()
        detail = hold_impact.explain(rows, places + [("record", JOB)], lambda _: [text])
        for ident, row in zip(("H1", "H2"), rows):
            for oid, path in places:
                self.assertEqual(bool(held.landing_stops([row], [path])), path in detail[ident].landing)
                self.assertEqual(bool(held._stopped([row], [path])), (oid, path) in detail[ident].paths)
            self.assertEqual(detail[ident].records, {("record", JOB)})
        self.assertFalse(detail["H1"].landing)
        self.assertEqual(detail["H2"].landing, {paths[2]})
        self.assertEqual(detail["H2"].allowed, {paths[3]})
        self.assertIn("H1", held._in_record(rows, text)[0])
        self.assertNotIn("H2", held._in_record(rows, text)[0])
        self.assertFalse(held._in_record(rows, json.dumps({"id": "example", "outputs": [{"path": paths[3]}]}).encode()))
        self.assertRaises(ValueError, hold_impact.explain, rows, [("record", JOB)], lambda _: [])
        with mock.patch.object(held, "_in_record", side_effect=AssertionError("late record check")), \
                mock.patch.object(held, "unanswered", side_effect=AssertionError("late claim check")):
            self.assertTrue(self.push({paths[1]: "data", JOB: "bad"}))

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
            with mock.patch.object(results, "ROOT", self.root):
                self.assertIn("stays private", results.hold(CASE, why="another observation").lines[0])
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

    def test_what_a_session_finds_out_later_is_added_to_the_reason_and_no_answer_repeats_it(self):
        case, first, later = self.root / CASE, "a header skips the check", "the policy counts headers as in scope"
        with mock.patch.object(results, "ROOT", self.root):
            said = [results.hold(str(case.relative_to(self.root)), why=why) for why in (first, later, f" {later} ", first)]
        row, = held.waiting(self.root)
        self.assertEqual(set(row), held.FIELDS, "older code takes a new field for a damaged hold")
        self.assertRegex(row["why"], rf"(?s)^{first}\n\nAdded 20\S+ by .*s1.*:\n{later}$")
        self.assertEqual(["was added" in " ".join(one.lines) for one in said], [False, True, False, False])
        self.assertEqual(["says this already" in " ".join(one.lines) for one in said], [False, False, True, True])
        for one in said:
            self.assertFalse(re.search("header|policy", json.dumps([one.lines, one.data])))

    def test_sessions_that_add_at_the_same_time_all_keep_their_text(self):
        held.add(self.root, CASE, "a header skips the check")
        texts, start = [f"observation number {n}." for n in range(12)], threading.Barrier(12)

        def add(text):
            start.wait()
            held.add(self.root, CASE, text, sessions=[text])
        threads = [threading.Thread(target=add, args=(text,)) for text in texts]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        row, = held.waiting(self.root)
        self.assertEqual([text for text in texts if row["why"].count(text) != 1 or text not in row["sessions"]], [])

    def test_duplicate_replies_compare_whole_notes_under_the_lock(self):
        first = held.add(self.root, CASE, "initial note\nno policy found locally")
        # Two callers saw the same first note before either got the lock.
        with mock.patch.object(held, "holds", return_value=[first]):
            one, two = [held.add(self.root, CASE, "no policy found", sessions=[session]) for session in ("s2", "s3")]
        self.assertEqual((one["added"], two["added"]), (True, False))
        row, = held.waiting(self.root)
        self.assertEqual(row["sessions"], ["s1", "s2", "s3"])
        self.assertTrue(row["why"].endswith("\nno policy found"))
        self.assertEqual(set(row), held.FIELDS)
        self.assertFalse(held.add(self.root, CASE, first["why"])["added"])

    def test_two_first_reports_join_one_hold_even_when_both_copied_the_case(self):
        rename = Path.rename

        def late(path, target):
            with mock.patch.object(Path, "rename", rename):
                held.add(self.root, CASE, "from the second session", sessions=["s2"])
            return rename(path, target)

        with mock.patch.object(Path, "rename", late):
            held.add(self.root, CASE, "from the first session")
        row, = held.waiting(self.root)
        self.assertEqual(row["sessions"], ["s1", "s2"])
        self.assertIn("from the first session", row["why"])
        self.assertIn("from the second session", row["why"])

    def test_a_session_can_join_after_the_case_has_left_the_workspace(self):
        first = held.add(self.root, CASE, "first observation")
        case = self.root / CASE
        for file in case.iterdir():
            file.unlink()
        case.rmdir()
        joined = held.add(self.root, CASE, "later observation", sessions=["s2"])
        self.assertEqual((joined["id"], joined["added"], joined["sessions"]), (first["id"], True, ["s1", "s2"]))
        self.assertTrue((held.home() / first["id"] / "case/plan.json").is_file())
        with self.assertRaisesRegex(Problem, "name the case"):
            held.add(self.root, CASE + "-missing", "a different case")

    def test_the_reason_is_shown_only_after_an_answer_and_each_choice_says_what_it_does(self):
        # An optional comparison with no URL must not prevent reading the reason.
        (self.root / CASE / "comparison.json").write_text("[]")
        held.add(self.root, CASE, "a header skips the check", sessions=["s1", "s2"])
        said = io.StringIO()

        def run(*args, answer=lambda: ""):
            """What is on the screen when it asks, or None if it doesn't, and all of it at the end."""
            asked = []
            said.seek(0), said.truncate()
            with (self.person(), mock.patch.object(held, "ROOT", self.root), contextlib.redirect_stdout(said),
                  mock.patch("builtins.input", side_effect=lambda text: asked.append(said.getvalue() + text) or answer())):
                code = held.main(["show", *args])
            return code, asked[0] if asked else None, said.getvalue()

        def stop():
            raise KeyboardInterrupt
        listed = f"H1  {held.waiting(self.root)[0]['at']}  {CASE}\n"
        self.assertEqual(run(), (0, None, listed))
        code, before, all_ = run("H1")
        self.assertNotIn("header", before)
        for word in ("H1", CASE, "s1, s2", "every session's log", "private terminal"):
            self.assertIn(word, before)
        for word in ("a header skips the check", "logs of all sessions that saw it can be uploaded, with the reason", "stay on this machine", "--session"):
            self.assertIn(word, all_)
        self.assertEqual(code, 0)
        code, before, all_ = run("h1", answer=stop)
        self.assertEqual((code, "header" in all_, all_.startswith(before.partition("Press Enter")[0])), (1, False, True))
        code, _, all_ = run("H1", answer=lambda: "no")
        self.assertEqual((code, "header" in all_), (1, False))
        self.assertIn("private terminal: python3 llm-dlc/tools/held_results.py show H1", results.said([{"id": "H1"}])[0])
        with contextlib.redirect_stderr(said):
            self.assertEqual((held.main(["show", "H1"]), "header" in said.getvalue()), (1, False), "an agent has no terminal")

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


def ran(*outputs, purpose="verify", folder=EXPERIMENT, **record):
    """The record of a job that brought OUTPUTS back for the experiment."""
    return json.dumps({"id": "a-job", "job": {"spec": {"purpose": purpose}}, "outputs": [{"path": f"{folder}/{name}"} for name in outputs], **record})


class Experiments(Store):
    def asked(self, files, record=None):
        """The names a push asks for. FILES lie below the experiment."""
        found = self.push({**{f"{EXPERIMENT}/{name}": text if isinstance(text, str) else json.dumps(text) for name, text in files.items()},
                           **({JOB: record} if record else {})})
        return shlex.split(found[0].split("answered for ")[1].split(". Could")[0]) if found else []

    def test_a_push_asks_for_what_is_false_on_the_current_code_in_any_form_of_results(self):
        listed = {"checks": [{"id": "A1", "side": "parent", "outcome": "refuted"}, {"id": "A1", "side": "fix", "outcome": "established", "predicted": "refuted"},
                             {"id": "A2", "side": "fix", "role": "negative", "outcome": "refuted", "facts": {"verdict": "violation"}}]}
        keyed = {"answers": {"I1.3-late": {"parent": {"strict": {"verdict": "refuted"}}, "fix": {"jvm": {"answer": "broken"}, "strict": {"verdict": "open"}}},
                             "I1.4": {"fix": {"strict": {"verdict": "counterexample"}}}, "I1.5": {"fix": {"strict": {"verdict": "established"}}}}}
        self.assertEqual(self.asked({"runs/one/summary.json": listed}), ["A2"], "its role does not matter")
        self.assertEqual(self.asked({"runs/two/result.json": keyed}), ["I1.3-late", "I1.4"])
        for form in ({"claims": {"A1": "refuted at length 16", "A2": "established"}}, {"claims": {"A1": False, "A2": True}},
                     {"refuted": ["A1"], "established": ["A2"]}, {"violations": [{"claim": "A1", "run": 2}], "checked": 14},
                     [{"id": "A1", "parent": "refuted", "fix": "refuted"}], [{"id": "A1", "holds": False}, {"id": "A2", "holds": True}],
                     {"A1": {"strict": {"verdict": "open"}, "jvm": {"passed": 998, "failed": 2}}, "A2": {"jvm": {"passed": 1000, "failed": 0}}},
                     [{"id": "A1", "counterexample": {"n": 3}}, {"id": "A2", "counterexample": None}], [{"id": "A1", "outcome": "does not hold"}],
                     [{"id": "A1", "status": "original jvm refutation"}], [{"id": "A1", "finalVerdict": "nobody knows this word"}],
                     [{"id": "A1", "side": "parent", "verdict": "refuted", "again": {"side": "fix", "verdict": "refuted"}}],
                     [{"id": "A1", "role": "Remaining defect", "verdict": "established"}, {"id": "A2", "role": "Remaining defect", "verdict": "open"}],
                     [{"id": "A1", "verdict": "open", "jvmReadbacks": [{"args": [5], "value": True}, {"args": [6], "value": False}]}],
                     [{"id": "A1", "calls": [{"argument": 2, "returned": False}]}, {"id": "A2", "calls": [{"argument": 2, "returned": True}]}],
                     {"sides": {"fix": {"table": {"A1": {"calls": 9, "mismatches": 5}, "A2": {"calls": 9, "mismatches": 0}}}}},
                     [{"id": "A1", "matches": False}], {"standing": {"claims": {"A1": "different", "A2": "same"}}}):
            self.assertEqual(self.asked({"a.json": form}), ["A1"], form)
        self.assertEqual(self.asked({"a.json": {"A1.same-as-parent": {"fix": {"verdict": "refuted"}}}}), ["A1.same-as-parent"])
        for form in ({"A1/parent": "refuted"}, [{"id": "A1", "expected": "refuted", "ended": "violation", "verdict": "holds"}], [{"job": "j", "status": "failed"}],
                     [{"id": "A1", "prediction": "refuted"}], [{"id": "broken-import-1", "verdict": None}], {"A1": {"status": "false proposition rejected"}},
                     [{"id": "falseControl", "verdict": "violation"}], {"A1": {"falseControl": {"verdict": "violation"}}}):
            self.assertEqual(self.asked({"a.json": form}), [], form)

    def test_a_file_that_names_no_claim_stands_for_the_one_it_is_called_after_or_for_itself(self):
        said, rows = {"verdict": "violation"}, [{"id": "A1", "side": "fix", "verdict": "established"}, {"id": "a claim in words", "verdict": "established"}]
        raw = {f"raw/{name}.json": said for name in ("A1-fix", "A1-parent", "A10-fix", "A1-late")}
        self.assertEqual(self.asked({"summary.json": rows, **raw, "parent/own.json": said}), ["A1", "raw/A1-late.json", "raw/A10-fix.json"])
        self.assertEqual(self.asked({"with-parent/a.json": said, "with-parent.json": {"parent": said, "fix": said}}), ["with-parent.json", "with-parent/a.json"])
        self.assertIn("answered for A1.", self.push({"verification/experiments/new-and-parent/a.json": '{"id": "A1", "verdict": "refuted"}'})[0])
        self.assertEqual(self.asked({"cut off.json": "{", "rows.jsonl": '{"id": "r1", "answer": "false"}\n\n{"id": "r2", "answer": "holds"}'}), ["cut off.json", "r1"])

    def test_a_job_that_did_not_pass_and_one_whose_files_state_no_verdict_are_asked_for_too(self):
        kept = f"{JOB.removesuffix('result.json')}outputs/{EXPERIMENT}/raw/A7-pair.json"
        self.assertIn("nobody has answered for raw/A7-pair.json.", self.push({kept: '{"verdict": "violation"}', JOB: ran("raw/A7-pair.json")})[0])
        files = {"runs/one/raw.tar.gz": "", "runs/one/times.json": {"id": "A1", "status": "done"}}
        self.assertEqual([self.asked(files, ran(*files, purpose=purpose)) for purpose in ("verify", None, "test")], [["a-job"], ["a-job"], []])
        self.assertEqual(self.asked({**files, "runs/one/result.json": {"verdict": "verified"}}, ran(*files, "runs/one/result.json")), [])
        self.assertEqual(self.asked({}, ran("runs/one/raw.tar.gz")), [], "everyone can read its files already")
        self.assertEqual(self.push({f"{EXPERIMENT}/a.json": "{}", JOB.replace("result.json", "outputs/tool/result.json"): "[]"}), [], "not a job's own record")
        mixed = json.loads(ran("runs/one/raw.tar.gz"))
        mixed["outputs"].insert(0, {"path": f"{CASE}/runs/a.json"})
        self.assertIn("answered for a-job.", self.push({f"{EXPERIMENT}/runs/one/raw.tar.gz": "", f"{CASE}/runs/a.json": "{}", JOB: json.dumps(mixed)})[0])
        self.assertIn(f"cannot read the job's record {JOB}", self.push({f"{EXPERIMENT}/a.json": "{}", JOB: "{"})[0])

    def write(self, files, root=None):
        for name, content in files.items():
            path = (root or self.root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content if isinstance(content, str) else json.dumps(content))

    def test_an_answer_says_no_and_why_and_covers_only_the_names_it_gives(self):
        files = {"summary.json": [{"id": "A2", "verdict": "refuted", "seen": [{"id": "x", "outcome": "false"}]}, {"id": "Outer$Inner", "verdict": "refuted"}]}
        self.assertEqual(self.asked(files), ["A2", "A2/x", "Outer$Inner"])
        for folder in (EXPERIMENT, EXPERIMENT.replace("numbers", "letters")):
            for root in (self.root, self.root.parent / "other"):
                self.write({f"{folder}/{name}": rows for name, rows in files.items()}, root)
        for name, claim, why, said in (("numbers", "A2", "harmless", "say no and why"), ("numbers", "A2", "maybe: a header", "say no and why"),
                                       ("numbers/runs", "A2", NO, "by its folder"), ("numbers", "A3", NO, "no result here calls these false: A3.*--earlier")):
            with self.assertRaisesRegex(Problem, said):
                held.answer(self.root, name, [claim], why)
        held.answer(self.root, EXPERIMENT + "/", ["A2"], NO)
        held.answer(self.root.parent / "other", "numbers", ["A2/x"], NO)
        held.answer(self.root, "letters", ["A2/x"], NO)
        self.assertEqual(self.asked(files), ["A2/x", "Outer$Inner"], "another repository and another experiment answer for themselves")
        with (held.home() / "answers.jsonl").open("a") as file:
            file.write('{"repository": ')  # somebody was stopped here
        held.answer(self.root, "numbers", ["A2/x", "Outer$Inner"], NO)
        self.assertEqual(self.asked(files), [])

    def test_another_workspace_sees_what_is_open_and_can_hold_what_only_the_main_checkout_has(self):
        second = self.root.parent / "second"
        (self.root / ".jj/repo").mkdir(parents=True)
        (second / ".jj").mkdir(parents=True)
        (second / ".jj/repo").write_text("../../checkout/.jj/repo")
        for root, name, claim in ((self.root, f"{EXPERIMENT}/runs/one/a.json", "A1"), (second, f"{EXPERIMENT}/runs/two/b.json", "B1"),
                                  (self.root, f"{JOB.removesuffix('result.json')}outputs/{EXPERIMENT}/runs/one/c.json", "C1")):
            (root / name).parent.mkdir(parents=True)
            (root / name).write_text(json.dumps({"id": claim, "verdict": "refuted"}))
        with mock.patch.object(results, "ROOT", second):
            self.assertEqual((results.answer(EXPERIMENT).lines, results.answer("numbers").code), (["open: A1 B1 C1"], 1))
            with self.assertRaisesRegex(Problem, "no result here calls these false: B2"):
                results.answer("numbers", "B1", "B2", why=NO)
            self.assertEqual(results.answer("numbers", "B1", why=NO).lines, ["answered for 1", "open: A1 C1"])
            self.assertEqual(results.answer("numbers", "A1", "C1", "B2", why=NO, earlier=True).lines, ["answered for 3", "nothing is open"])
            with self.assertRaisesRegex(Problem, "no result of .*letters"):
                results.answer("letters")
        held.add(second, EXPERIMENT + "/runs/one", "a length skips the check")
        self.assertTrue((held.home() / "H1/case/a.json").is_file())
        # The collector puts the next result of the same run on the line together with those of other jobs.
        new = f"{EXPERIMENT}/runs/one/next.json"
        self.assertEqual((held.before_landing(self.root, [new]), "(H1)" in self.push({new: "{}"})[0]), ([], True))


    @cost("tool")
    def test_an_answer_holds_in_later_jobs_until_the_claim_or_its_code_changes(self):
        def git(*args):
            return subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()

        def commit(**files):
            self.write({where[name]: content for name, content in files.items()})
            git("add", "-A")
            git("commit", "-qm", "a step")
            return git("rev-parse", "HEAD")

        where = {name: f"{EXPERIMENT}/{path}" for name, path in {"plan": "registration.json", "late": "registration.late.json", "model": "A1.tla",
                                                                 "study": "cases/A1/Study.java", "other": "cases/A2/Study.java"}.items()}
        where["asset"] = "verification/shared/caller/comparison.json"  # a program that lies elsewhere, with its questions
        git("init", "-q")
        one, two, late = {"id": "A1", "post": "result"}, {"id": "A2", "post": "result"}, {"id": "A1/java-21", "post": "result"}
        route = {"route": {"asset": "verification/shared/caller"}}
        first = commit(plan={"checks": [one], **route}, late=[late], study="class Study {}", model="A1 == TRUE", asset={"questions": [{"id": "A1", "input": 5}]})
        added = commit(plan={"checks": [one, two], **route}, other="class Study {}")
        changed = [commit(**{name: new}) for name, new in {"study": "class Study { int x; }", "model": "A1 == FALSE", "late": [{**late, "post": "!result"}],
                                                            "asset": {"questions": [{"id": "A1", "input": 6}]}}.items()]
        files = {"runs/one/a.json": [{"id": name, "verdict": "refuted"} for name in ("A1", "A1/java-21", "unregistered-1")], "runs/A1/raw.json": {"verdict": "violation"}}
        everything = ["A1", "A1/java-21", "runs/A1/raw.json", "unregistered-1"]
        self.write({JOB: ran(*files, sourceCommit=first), **{f"{EXPERIMENT}/{name}": rows for name, rows in files.items()}})
        held.answer(self.root, "numbers", everything, NO)
        again = {commit: self.asked(files, ran(*files, sourceCommit=commit)) for commit in (first, added, *changed, "0" * 40)}
        self.assertEqual(again, {first: [], added: everything[2:], **dict.fromkeys((*changed, "0" * 40), everything)})
        self.assertEqual(self.asked(files), [], "what an author writes down repeats what the jobs said")

    def test_an_answer_covers_only_results_that_called_the_claim_false_by_then(self):
        name = "runs/one/a.json"
        later = {"runs/two/a.json": [{"id": "A2", "verdict": "refuted"}]}
        self.write({JOB: ran(name, sourceCommit="1" * 40), f"{EXPERIMENT}/{name}": {"id": "A1", "verdict": "refuted"},
                    JOB.replace("a-job", "b-job"): ran(*later, sourceCommit="2" * 40), **{f"{EXPERIMENT}/{name}": rows for name, rows in later.items()}})
        held.answer(self.root, "numbers", ["A1"], NO)
        asked = {commit: self.asked({name: {"id": "A1", "verdict": "refuted"}}, ran(name, sourceCommit=commit * 40)) for commit in "12"}
        self.assertEqual(asked, {"1": [], "2": ["A1"]}, "the second job said nothing about it")
        # A third job has replaced the first result since. A push still publishes both, and here only the second one can be seen.
        third, false = JOB.replace("a-job", "c-job"), json.dumps({"id": "A1", "verdict": "refuted"})
        self.write({f"{EXPERIMENT}/{name}": {"id": "A1", "verdict": "established"}, f"{EXPERIMENT}/runs/three/a.json": false,
                    third: ran("runs/three/a.json", sourceCommit="3" * 40)})
        (held.home() / "answers.jsonl").unlink()
        both = {f"{EXPERIMENT}/{name}": false, JOB: ran(name, sourceCommit="1" * 40), f"{EXPERIMENT}/runs/three/a.json": false,
                third: ran("runs/three/a.json", sourceCommit="3" * 40)}
        held.answer(self.root, "numbers", ["A1"], NO)
        self.assertIn("answered for A1. ", self.push(both)[0])
        self.assertIn("add --earlier", self.push(both)[0])
        held.answer(self.root, "numbers", ["A1"], NO, earlier=True)
        self.assertEqual(self.push(both), [])


class CasesAndExamples(Store):
    write, RUN = Experiments.write, "runs/20261224-010203-a-job"

    def test_a_push_asks_for_what_a_job_found_false_or_not_as_predicted(self):
        rows = [{"side": side, "id": claim, "outcome": {"return": "7"}, "prediction": said} for side, claim, said in (
            ("parent", "q1", "refuted"), ("fix", "q1", "matched"), ("fix", "q5", "refuted"), ("fix", "q6", "unexpected difference"), ("fix", "q7", "unassessed"))]
        checker = [{"id": "falseControl", "outcome": {"verdict": "violation"}}, {"id": "property", "outcome": {"verdict": "violation"}}]
        files = {f"{self.RUN}/{name}.json": json.dumps(data) for name, data in {
            "observations": {"deployments": {"pins": {"observations": rows}}}, "native-fix": {"items": checker}, "native-parent": {"items": checker},
            "receipts/late-parent/result": {"status": "refuted"}, "model": {"control": {"status": "false proposition rejected"}, "expected": "refuted"}}.items()}
        for folder in (CASE, CASE + "/assessments/again", "examples/7-tickets"):
            whole = {f"{folder}/{name}": text for name, text in files.items()}
            self.assertEqual(self.push(whole), [], "nobody ran it, so an author wrote it")
            [told] = self.push({**whole, JOB: ran(*files, folder=folder, purpose="test")})
            self.assertIn(f"{folder}: nobody has answered for property q5 q6.", told)
            self.assertIn(f"say so for each: {held.ANSWER} {folder} CLAIM", told)
            self.assertEqual("judge the case or" in told, folder.startswith(CASE))
        beside = {f"{JOB.removesuffix('result.json')}outputs/{CASE}/{name}": text for name, text in files.items()}
        self.assertIn("answered for property q5 q6.", self.push({**beside, JOB: ran(*files, folder=CASE)})[0], "it did not pass")
        elsewhere = {f"{CASE}/assessments/confirm/releases.json": '{"id": "q5", "matches": false}'}
        self.assertIn("/assessments/confirm: nobody", self.push({**elsewhere, JOB: ran("releases.json", folder=CASE + "/assessments/confirm")})[0])

    def test_a_judgment_or_the_command_answers_for_them(self):
        name = f"{self.RUN}/observations.json"
        rows = [{"side": "fix", "id": claim, "outcome": {"return": "7"}, "prediction": "refuted"} for claim in ("q5", "q6")]
        files = {f"{CASE}/{name}": json.dumps(rows), JOB: ran(name, folder=CASE, sourceCommit="1" * 40)}
        self.write(files)
        held.judged(self.root, CASE, {"q1": (NO, "a-job"), "q5": (NO, "a-job"), "q6": (NO, "another-job")})
        self.assertEqual(held.answers(self.root), {CASE: {"q5": {"1" * 40}}}, "a judgment speaks for the job it has seen")
        with mock.patch.object(results, "ROOT", self.root):
            self.assertEqual(results.answer(CASE).lines, ["open: q6"])
            self.assertEqual(results.answer(CASE + "/", "q6", why=NO).lines, ["answered for 1", "nothing is open"])
        self.assertEqual(self.push(files), [])
        with mock.patch.object(held, "home", return_value=self.root / JOB):
            held.judged(self.root, CASE, {"q5": (NO, "a-job")})  # nothing can be written there, so the push asks


class Push(test_checkpoint.Sandbox):
    @cost("tool")
    def test_local_impact_agrees_with_the_checkpoint_without_answering_claims(self):
        import hold_impact

        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root.parent / "xdg")}))
        base = self.bootstrapped()
        def git(*args):
            return subprocess.check_output(["git", "-C", self.root, *args]).decode().strip()
        for branch in ("develop", "main"):
            git("update-ref", f"refs/remotes/origin/{branch}", base)
        plan = CASE + "/plan.json"
        earlier = self.commit("ordinary", {"other": "plain"})
        self.jj("new", base)
        self.commit("side", {plan: "one\n"})
        side = self.commit("remove", {CASE + "/comparison.json": "{}"}, delete=[plan])
        self.jj("new", earlier, side)
        tip = self.commit("join")
        git("update-ref", "refs/itl/writer/v1/line", tip)
        held.add(self.root, CASE, "private", sessions=["participant"])
        with mock.patch.object(held.person, "at_terminal", return_value=True):
            held.decide(self.root, "H1", held.KEPT, "private")
        before = git("show-ref")
        report = hold_impact.report(self.root, compare=True)
        self.assertEqual(git("show-ref"), before)
        self.assertEqual((report["checkpoint"]["state"], report["checkpoint"]["earlier"]), ("blocked", 1))
        self.assertEqual(report["checkpoint"]["total"]["atTip"], 0)
        code, out, err = self.run_checkpoint("--dry-run", "--rev", tip)
        self.assertEqual((code, "H1" in out, CASE in out + err), (1, True, False))
        with mock.patch.object(held.person, "at_terminal", return_value=True):
            held.decide(self.root, "H1", held.CLEARED, "private")
        change = self.commit("claim", {CASE + "/review.json": json.dumps({"findings": [finding("RC-0000000001", "q")]})})
        report = hold_impact.report(self.root, compare=True, rev=change)
        self.assertEqual((report["checkpoint"]["state"], report["claims"]), ("no hold found", "not checked"))
        code, out, err = self.run_checkpoint("--dry-run", "--rev", change)
        self.assertEqual((code, "nobody has answered" in out), (1, True))
        self.assertEqual(self.remote_ref(), base)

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
