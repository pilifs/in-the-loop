#!/usr/bin/env python3
"""Tests for reviewed false positives and the allow list in sync.py. Run: python3 llm-dlc/tools/test_review.py
Values are split in the source so that this file's own transcript raises no finding."""
import io
import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import redaction_rules
from factory.older import sync

# No test reaches R2: the real token file, if this machine has one, is never read.
sync.R2_CREDENTIALS = Path(tempfile.gettempdir()) / "llm-traces-tests-no-r2-credentials"

HOME_A, HOME_B = "/ho" + "me/alpha", "/ho" + "me/bravo"

_STATE = None


def setUpModule():
    """No test writes this machine's state: a person's command records its decision there (sync.record_decisions),
    and a made-up decision recorded for real would vouch for nothing but would not belong there either."""
    global _STATE
    _STATE = tempfile.TemporaryDirectory(prefix="llm-traces-tests-state-")
    sync.STATE = Path(_STATE.name)


def tearDownModule():
    _STATE.cleanup()


def line(text):
    return json.dumps({"text": text})


class Review(unittest.TestCase):
    def setUp(self):
        self.r = sync.Redactor()
        self.r.reviewed = {}

    def test_a_reviewed_value_is_left_out_and_counted(self):
        self.assertIn("other-home-dir", self.r.review_hits(line(HOME_A)))
        self.r.reviewed = {sync.finding_id("other-home-dir", HOME_A): {}}
        self.assertEqual(self.r.review(line(HOME_A)), [])
        self.assertEqual(self.r.skipped["other-home-dir"], 1)

    def test_a_different_value_still_warns(self):
        self.r.reviewed = {sync.finding_id("other-home-dir", HOME_A): {}}
        self.assertEqual(list(self.r.review_hits(line(HOME_B))), ["other-home-dir"])

    def test_a_review_covers_one_kind_only(self):
        self.r.reviewed = {sync.finding_id("public-ip", HOME_A): {}}
        self.assertIn("other-home-dir", self.r.review_hits(line(HOME_A)))

    def test_a_decision_id_is_not_a_long_token_but_a_key_with_its_shape_is(self):
        self.assertEqual(list(self.r.review_hits(line("single-twenty-example-fast-follow-D004"))), [])
        made_up = "single-twenty-example-fast-follow-Dq4Zx7"
        self.assertIn("long-token", self.r.review_hits(line(made_up + "Kp2Lm9Nb")))

    def test_an_error_can_be_reviewed_too(self):
        address = "someone" + "@" + "corp.test"
        self.assertIn("email", self.r.leaks(line(address)))
        self.r.reviewed = {sync.finding_id("email", address): {}}
        self.assertNotIn("email", self.r.leaks(line(address)))

    def test_a_local_secret_can_never_be_waived(self):
        secret = "made-up-" + "value"
        self.r.literals = [("local-secret", re.compile(secret), "x")]
        self.r.reviewed = {sync.finding_id("local-secret", secret): {}}
        self.assertEqual(self.r.leaks(line(secret)), ["local-secret"])


class DecisionPaths(unittest.TestCase):
    def test_manifest_copy_and_commit_refusal_use_the_same_home_boundary(self):
        user = "map" + "le"
        home = "/ho" + "me/" + user
        dashed = home.replace("/", "-")
        with mock.patch.object(Path, "home", return_value=Path(home)):
            policy = sync.redactor.Redactor(([(a, b, 0, "home") for a, b in sync.home_literals()], user), {})
            self.assertEqual(sync.without_home(home + "/src " + dashed + "-src"), "~/src -home-user-src")
            for sibling in (home + "tree", home + "-sibling", dashed + "tree"):
                self.assertEqual(sync.without_home(sibling), sibling)
                self.assertNotIn("home", sync.decision_file_leaks(sibling, policy))

    def test_decision_text_allows_home_and_still_reports_overlapping_and_separate_credentials(self):
        home, user = HOME_B, Path(HOME_B).name
        secret = home + "/private-fixture"
        self.enterContext(mock.patch.object(Path, "home", return_value=Path(home)))
        pairs = [(value, shown, 0, "home") for value, shown in sync.home_literals()]
        policy = sync.redactor.Redactor((pairs + [(user, "user", 0, "email"), (secret, "masked", 0, "local-secret")], user), {})
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, path in {"REPO": root, "DECISIONS": root / "decisions", "ALLOWLIST": root / "allowlist.json",
                           "REVIEWED": root / "reviewed-findings.json"}.items():
            self.enterContext(mock.patch.object(sync, name, path))
        for listed in (sync.ALLOWLIST, sync.REVIEWED):
            listed.write_text(json.dumps({"reason": f"Read {home}/record and -home-bravo-project"}))
        self.assertEqual(sync.check_global_files({}, policy, rendered=False), [])
        self.assertIn("email", sync.decision_file_leaks(f"{home}/record and separately {user}", policy))
        self.assertIn("local-secret", sync.decision_file_leaks(secret, policy))
        self.assertIn("home", policy.leaks(home + "/record"))


class Authorization(unittest.TestCase):
    def accept(self):
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            return sync.cmd_review(["accept", "abcd1234", "--reason", "test"]), err.getvalue()

    def test_a_shell_with_no_terminal_is_refused(self):
        for options in (["--show-values"], ["--checkpoint", "HEAD", "--show-values"]):
            with self.subTest(options=options), mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(sync.cmd_review(options), 2)
        with mock.patch("sys.stdin.isatty", return_value=False), mock.patch("sys.stdout.isatty", return_value=False):
            code, err = self.accept()
        self.assertEqual(code, 1)
        self.assertIn("refused", err)

    def test_an_agent_with_a_terminal_is_refused(self):
        with mock.patch("sys.stdin.isatty", return_value=True), mock.patch("sys.stdout.isatty", return_value=True), \
                mock.patch.dict("os.environ", {"CLAUDECODE": "1"}):
            code, err = self.accept()
        self.assertEqual(code, 1)
        self.assertIn("refused", err)

    def test_a_person_is_asked_and_can_decline(self):
        fid = sync.finding_id("other-home-dir", HOME_A)
        open_now = {fid: {"level": "warn", "kind": "other-home-dir", "masked": sync._mask(HOME_A), "value": HOME_A,
                          "count": 1, "where": {"s"}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewed.json"
            with mock.patch.object(sync, "REVIEWED", path), mock.patch.object(sync, "REPO", Path(tmp)), \
                    mock.patch.object(sync, "person_at_terminal", return_value=True), \
                    mock.patch.object(sync, "open_findings", return_value=open_now), \
                    mock.patch("sys.stdout", io.StringIO()):
                reason = f"Documented in {HOME_B}/notes"
                with mock.patch("builtins.input", return_value="no"):
                    self.assertEqual(sync.cmd_review(["accept", fid[:8], "--reason", reason]), 1)
                self.assertFalse(path.exists())
                with mock.patch("builtins.input", return_value=sync.CONFIRMATION):
                    self.assertEqual(sync.cmd_review(["accept", fid[:8], "--reason", reason]), 0)
                entry = sync.load_reviewed()[fid]
                self.assertNotIn(HOME_A, path.read_text())
                self.assertEqual((entry["kind"], entry["reason"]), ("other-home-dir", reason))
                self.assertEqual(sync.reviewed_problems(), [])
                for flags, shown in (([], False), (["--show-values"], True)):  # masked unless the person asks (VF-077)
                    with mock.patch("builtins.input", return_value="no"), mock.patch("sys.stdout", io.StringIO()) as out:
                        self.assertEqual(sync.cmd_review(["accept", fid[:8], *flags, "--reason", "about --show-values"]), 1)
                    self.assertEqual(HOME_A in out.getvalue(), shown)
                # Even a literal flag is part of the reason after --reason.
                with mock.patch.object(sync, "checkpoint_review", return_value=(open_now, [])), \
                        mock.patch("builtins.input", return_value="no") as prompt, mock.patch("sys.stdout", io.StringIO()) as out:
                    self.assertEqual(sync.cmd_review(["accept", fid[:8], "--checkpoint", "HEAD", "--reason", "--show-values"]), 1)
                    self.assertIn("--show-values", prompt.call_args.args[0])
                    self.assertNotIn(HOME_A, out.getvalue())
                open_now[fid]["level"] = "redacted"  # in the logs as a marker: accepting it would only let later ones keep it
                with mock.patch("sys.stderr", io.StringIO()) as err:
                    self.assertEqual(sync.cmd_review(["accept", fid[:8], "--reason", reason]), 1)
                self.assertIn("allow propose", err.getvalue())


class Allowlist(unittest.TestCase):
    """The allow list: an agent proposes by id, a person approves, and neither needs a scan."""
    IP = "203.0." + "113.7"  # documentation range, which the rules do not treat as reserved

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.path, self.fid = tmp / "allowlist.json", sync.finding_id("public-ip", self.IP)
        self.cache = {self.fid: {"level": "warn", "kind": "public-ip", "value": self.IP, "count": 2, "where": ["s"]}}
        (tmp / "cache.json").write_text(json.dumps(self.cache))
        self.patches = [mock.patch.object(sync, "ALLOWLIST", self.path), mock.patch.object(sync, "REPO", tmp),
                        mock.patch.object(sync, "REVIEWED", tmp / "reviewed.json"),
                        mock.patch.object(sync, "FINDINGS_CACHE", tmp / "cache.json"),
                        mock.patch.object(sync, "open_findings", side_effect=AssertionError("scanned")),
                        mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO())]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def as_person(self, answer=sync.CONFIRMATION):
        return mock.patch.object(sync, "person_at_terminal", return_value=True), \
            mock.patch("builtins.input", return_value=answer)

    def test_a_proposal_holds_no_value_and_does_not_hide_the_finding(self):
        reason = f"Documented in {HOME_B}/notes"
        with mock.patch.object(sync, "home_literals", return_value=[(HOME_B, "~")]):
            self.assertEqual(sync.cmd_allow(["propose", self.fid[:8], "--reason", reason]), 0)
        self.assertEqual(sync.load_allowlist()[self.fid]["reason"], reason)
        self.assertNotIn(self.IP, self.path.read_text())
        self.assertEqual(sync.load_allowlist()[self.fid]["status"], "proposed")
        self.assertIn("public-ip", sync.Redactor().review_hits(line(self.IP)))
        errors, warnings = sync.allowlist_problems(sync.Redactor())
        self.assertEqual(errors, [])
        self.assertTrue(any("allow approve" in w for w in warnings))

    def test_an_agent_cannot_approve(self):
        sync.cmd_allow(["propose", self.fid[:8], "--reason", "a version"])
        with mock.patch.dict("os.environ", {"CLAUDECODE": "1"}):
            self.assertEqual(sync.cmd_allow(["approve"]), 1)
        self.assertEqual(sync.load_allowlist()[self.fid]["status"], "proposed")

    def test_a_person_approves_without_a_scan_and_the_value_is_left_out(self):
        sync.cmd_allow(["propose", self.fid[:8], "--reason", "a version"])
        for flags, shown in (([], False), (["--show-values"], True)):  # masked unless the person asks (VF-077)
            terminal, answer = self.as_person("no")
            with terminal, answer, mock.patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(sync.cmd_allow(["approve", *flags]), 1)
            self.assertEqual(self.IP in out.getvalue(), shown)
        terminal, answer = self.as_person()
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["approve"]), 0)
        entry = sync.load_allowlist()[self.fid]
        self.assertEqual((entry["status"], entry["value"]), ("approved", self.IP))
        r = sync.Redactor()
        self.assertEqual(r.review(line(self.IP)), [])
        self.assertEqual(r.skipped["public-ip"], 1)
        self.assertEqual(sync.allowlist_problems(r), ([], []))

    def approve_in(self, at, args=("approve",)):
        """Approve the proposal with @ as given ({"description", "changed"}); what was committed, how."""
        sync.cmd_allow(["propose", self.fid[:8], "--reason", "a version"])
        jj_calls, commits = [], []
        rel = str(sync.ALLOWLIST.relative_to(sync.REPO))
        terminal, answer = self.as_person()
        with terminal, answer, mock.patch.object(sync, "has_jj", return_value=True), \
                mock.patch.object(sync, "jj_commits", return_value=[{"description": at["description"]}]), \
                mock.patch.object(sync, "uncommitted_work", return_value=[rel] + at["changed"]), \
                mock.patch.object(sync, "jj", side_effect=lambda *a: jj_calls.append(a) or mock.Mock(returncode=0)), \
                mock.patch.object(sync, "cmd_commit", side_effect=lambda a: commits.append(a) or 0):
            self.assertEqual(sync.cmd_allow(list(args)), 0)
        self.assertEqual(sync.load_allowlist()[self.fid]["status"], "approved")
        return jj_calls, commits

    def propose_in(self, at, *extra, reason="a version"):
        """Propose the finding with @ as given, in a jj checkout; what was committed, how."""
        jj_calls, commits = [], []
        rel = str(sync.ALLOWLIST.relative_to(sync.REPO))
        with mock.patch.object(sync, "has_jj", return_value=True), \
                mock.patch.object(sync, "jj_commits", return_value=[{"description": at["description"]}]), \
                mock.patch.object(sync, "uncommitted_work", return_value=[rel] + at["changed"]), \
                mock.patch.object(sync, "jj", side_effect=lambda *a: jj_calls.append(a) or mock.Mock(returncode=0)), \
                mock.patch.object(sync, "cmd_commit", side_effect=lambda a: commits.append(a) or 0):
            self.assertEqual(sync.cmd_allow(["propose", self.fid[:8], "--reason", reason, *extra]), 0)
        self.assertEqual(sync.load_allowlist()[self.fid]["status"], "proposed")
        return jj_calls, commits

    def test_a_proposal_commits_itself_so_a_run_is_not_left_with_it_uncommitted(self):
        # 2026-11-27: a setup agent's separate commit of its proposal was denied, and the uncommitted allow list kept
        # its run from landing. The proposing command commits it, as an approval does, with the value masked.
        reason = f"See {HOME_B}/versions"
        self.enterContext(mock.patch.object(sync, "home_literals", return_value=[(HOME_B, "~")]))
        jj_calls, commits = self.propose_in({"description": "", "changed": []}, reason=reason)
        self.assertEqual((jj_calls, len(commits)), ([], 1))
        # Another session can edit a file before the writer takes its snapshot.
        self.assertEqual(commits[0][:3], ["--only", str(sync.ALLOWLIST.relative_to(sync.REPO)), "-m"])
        summary, body = commits[0][3], commits[0][-1]
        self.assertIn(reason, body)
        self.assertTrue(summary.startswith("Allow list: ") and " proposed " in summary and self.fid[:8] in summary)
        self.assertIn("waives nothing until a person approves it", body)
        self.assertNotIn(self.IP, "\n".join(commits[0]))
        jj_calls, commits = self.propose_in({"description": "", "changed": ["src/Other.java"]}, reason=reason)
        self.assertIn(reason, commits[0][-1])
        self.assertEqual((jj_calls, commits[0][:2]), ([], ["--only", str(sync.ALLOWLIST.relative_to(sync.REPO))]))  # the other work stays in @
        jj_calls, commits = self.propose_in({"description": "", "changed": []}, "--no-commit")
        self.assertEqual((jj_calls, commits), ([], []))

    def test_an_approval_commits_itself_so_push_is_not_held_up(self):
        jj_calls, commits = self.approve_in({"description": "", "changed": []})
        self.assertEqual(jj_calls, [])
        self.assertEqual(len(commits), 1)
        self.assertEqual(commits[0][:3], ["--only", str(sync.ALLOWLIST.relative_to(sync.REPO)), "-m"])
        self.assertTrue(commits[0][3].startswith("Allow list: ") and self.fid[:8] in commits[0][3])
        self.assertNotIn(self.IP, "\n".join(commits[0]))  # the message names the value masked

    def test_an_approval_with_other_work_in_at_commits_the_allow_list_alone(self):
        jj_calls, commits = self.approve_in({"description": "", "changed": ["src/Other.java"]})
        self.assertEqual(jj_calls, [])  # through the ordinary commit, which takes its turn: never a `jj commit` of its own (VF-121)
        self.assertEqual((len(commits), commits[0][:3]), (1, ["--only", str(sync.ALLOWLIST.relative_to(sync.REPO)), "-m"]))

    def test_an_approval_leaves_a_described_at_or_no_commit_alone(self):
        for at, args in (({"description": "someone's message", "changed": []}, ("approve",)),
                         ({"description": "", "changed": []}, ("approve", "--no-commit"))):
            self.tearDown()
            self.setUp()
            self.assertEqual(self.approve_in(at, args), ([], []), args)

    def test_a_person_can_add_a_value_before_it_is_found(self):
        terminal, answer = self.as_person()
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["add", self.IP, "--kind", "public-ip", "--reason", "a version"]), 0)
            self.assertEqual(sync.cmd_allow(["add", HOME_A, "--kind", "public-ip", "--reason", "x"]), 1)
        self.assertEqual(list(sync.load_allowlist()), [self.fid])

    def test_a_kind_the_redactor_removes_cannot_be_listed(self):
        address = "someone" + "@" + "corp.test"
        fid = sync.finding_id("email", address)
        sync.FINDINGS_CACHE.write_text(json.dumps({fid: {"level": "ERROR", "kind": "email", "value": address,
                                                         "count": 1, "where": ["s"]}}))
        self.assertEqual(sync.cmd_allow(["propose", fid[:8], "--reason", "x"]), 1)
        self.assertFalse(self.path.exists())

    def test_an_unknown_id_scans_once(self):
        with mock.patch.object(sync, "open_findings", return_value={}) as scan:
            self.assertEqual(sync.cmd_allow(["propose", "ffffffff", "--reason", "x"]), 1)
        scan.assert_called_once()

    def test_a_proposal_with_its_value_is_an_error_and_an_entry_named_another_way_is_a_note(self):
        base = {"kind": "public-ip", "reason": "r", "proposed_by": "a", "proposed_on": "2000-01-01"}
        sync.save_allowlist({self.fid: {**base, "status": "proposed", "value": self.IP},
                             "b" * 32: {**base, "status": "approved", "value": self.IP, "authorized_by": "p",
                                        "approved_on": "2000-01-01"}})
        errors, notes = sync.allowlist_problems(sync.Redactor())
        self.assertEqual(len(errors), 1)
        self.assertIn("nobody has judged", errors[0])
        # An approved entry counts by its value: a name that is neither this machine's nor the plain hash is another
        # machine's (an error until 2026-12-04, which made a list with approvals from two machines one on both).
        self.assertTrue(any("another machine's key" in n for n in notes), notes)


class Decisions(unittest.TestCase):
    """A decision in the allow list or the reviewed findings is a person's: published already, or recorded on this
    machine by the command the person ran. One written into the file any other way is an error of `check`."""
    IP = "203.0." + "113.9"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        # The ids of review kinds are made under the key in the state folder: the tests' folder, from here on.
        early = mock.patch.object(sync, "STATE", tmp / "state")
        early.start()
        self.addCleanup(early.stop)
        self.fid = sync.finding_id("public-ip", self.IP)
        self.published = {}  # {file name: document} at the newest published commit
        self.lines = {}      # {revision: {file name: document}}: the files in another line's commit
        self.asked = []

        def jj(*args):
            self.asked.append(args)
            rev = args[args.index("-r") + 1]
            doc = (self.published if rev == "base" else self.lines.get(rev, {})).get(Path(args[-1]).name)
            return mock.Mock(returncode=0 if doc is not None else 1, stdout=json.dumps(doc) if doc is not None else "",
                             stderr="" if doc is not None else f"Error: No such path: {args[-1]}\n")  # jj's own words for a file the commit lacks
        (tmp / "cache.json").write_text(json.dumps({self.fid: {"level": "warn", "kind": "public-ip", "value": self.IP, "count": 1, "where": ["s"]}}))
        self.patches = [mock.patch.object(sync, "ALLOWLIST", tmp / "allowlist.json"), mock.patch.object(sync, "REPO", tmp),
                        mock.patch.object(sync, "REVIEWED", tmp / "reviewed-findings.json"),
                        mock.patch.object(sync, "STATE", tmp / "state"), mock.patch.object(sync, "FINDINGS_CACHE", tmp / "cache.json"),
                        mock.patch.object(sync, "has_jj", return_value=True), mock.patch.object(sync, "jj", side_effect=jj),
                        mock.patch.object(sync, "jj_commits", side_effect=lambda revset: self.asked.append(revset) or [{"commit_id": "base", "description": ""}]),
                        mock.patch.object(sync, "commit_allowlist", return_value=0),
                        mock.patch.object(sync, "uncommitted_work", return_value=["src/Other.java"]),
                        mock.patch.object(sync, "cmd_commit", side_effect=lambda args: self.commits.append(args) or 0),
                        mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO())]
        self.commits = []
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def as_person(self, answer=sync.CONFIRMATION):
        return mock.patch.object(sync, "person_at_terminal", return_value=True), mock.patch("builtins.input", return_value=answer)

    def by_hand(self):
        """What a patch to the file would write: an entry that looks approved."""
        entry = {"kind": "public-ip", "masked": sync._mask(self.IP), "status": "approved", "reason": "made up", "proposed_by": "agent",
                 "proposed_on": "2000-01-01", "value": self.IP, "authorized_by": "Made Up", "approved_on": "2000-01-01"}
        sync.save_allowlist({self.fid: entry})
        return entry

    def test_an_approval_a_person_made_is_recorded_and_one_written_by_hand_is_an_error(self):
        sync.cmd_allow(["propose", self.fid[:8], "--reason", "a version"])
        self.assertEqual(sync.decision_problems(), [])  # a proposal is nobody's decision yet
        terminal, answer = self.as_person()
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["approve"]), 0)
        self.assertEqual(sync.decision_problems(), [])
        self.assertNotIn(self.IP, sync._decided_path().read_text())  # the record holds a digest, not the value
        # the same entry with another reason, or any entry nobody approved here: not a person's
        entry = sync.load_allowlist()[self.fid]
        sync.save_allowlist({self.fid: {**entry, "reason": "changed afterwards"}})
        (problem,) = sync.decision_problems()
        self.assertIn(f"allowlist.json: {self.fid[:8]} (public-ip)", problem)
        self.assertIn("allow vouch", problem)
        self.assertNotIn(self.IP, problem)
        sync.save_allowlist({self.fid: entry})
        self.assertEqual(sync.decision_problems(), [])

    def test_a_published_decision_needs_no_record_and_the_commits_are_asked_only_when_the_files_change(self):
        entry = self.by_hand()
        self.assertEqual(len(sync.decision_problems()), 1)
        self.published["allowlist.json"] = {"schema": sync.ALLOWLIST_SCHEMA, "entries": {self.fid: entry}}
        self.assertEqual(sync.decision_problems(), [])
        self.assertIn(f"heads({sync.DECISIONS_PUBLISHED} & ::(@))", self.asked)
        self.asked.clear()
        self.assertEqual(sync.decision_problems(), [])  # found in order once: not asked again
        self.assertEqual(self.asked, [])
        sync.save_allowlist({self.fid: {**entry, "value": self.IP + "0"}})  # the published entry, altered
        self.assertEqual(len(sync.decision_problems()), 1)
        with mock.patch.object(sync, "has_jj", return_value=False):  # a copy with no history to ask
            self.assertEqual(sync.decision_problems(), [])

    def test_a_decision_nobody_took_waives_nothing_and_a_persons_does(self):
        self.by_hand()
        self.assertIn("public-ip", sync.Redactor().review_hits(line(self.IP)))  # the finding stays raised
        terminal, answer = self.as_person()
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["vouch"]), 0)
        r = sync.Redactor()
        self.assertEqual(r.review(line(self.IP)), [])  # a person's decision: the value is left out
        # the same for a reviewed finding written by hand
        fid = sync.finding_id("other-home-dir", HOME_A)
        sync.save_reviewed({fid: {"kind": "other-home-dir", "masked": "x", "reason": "by hand", "authorized_by": "Made Up", "date": "2000-01-01"}})
        self.assertNotIn(fid, sync.Redactor().reviewed)

    def test_a_lines_commit_is_asked_before_it_is_landed(self):
        entry = self.by_hand()
        doc = json.loads(sync.ALLOWLIST.read_text())
        sync.ALLOWLIST.unlink()  # this working copy has nothing: the question is about the other line's commit
        self.lines["stream@-"] = {"allowlist.json": doc}
        out = io.StringIO()
        with mock.patch("sys.stdout", out):
            self.assertEqual(sync.cmd_decisions(["--at", "stream@-"]), 1)
        self.assertIn(f"allowlist.json: {self.fid[:8]} (public-ip)", out.getvalue())
        self.assertIn(f"heads({sync.DECISIONS_PUBLISHED} & ::(stream@-))", self.asked)
        self.published["allowlist.json"] = doc  # published on the line's own ancestors: nothing to ask about
        self.assertEqual(sync.cmd_decisions(["--at", "stream@-"]), 0)
        self.published.clear()
        sync.record_decisions("allowlist.json", {self.fid: entry})  # or a person's, recorded on this machine
        self.assertEqual(sync.cmd_decisions(["--at", "stream@-"]), 0)
        self.assertEqual(sync.cmd_decisions(["--at"]), 2)

    def test_a_person_vouches_and_an_agent_cannot(self):
        self.by_hand()
        with mock.patch.dict("os.environ", {"CODEX_THREAD_ID": "made-up"}):
            self.assertEqual(sync.cmd_allow(["vouch"]), 1)
        self.assertEqual(len(sync.decision_problems()), 1)
        terminal, answer = self.as_person("no")
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["vouch"]), 1)
        self.assertEqual(len(sync.decision_problems()), 1)
        terminal, answer = self.as_person()
        with terminal, answer:
            self.assertEqual(sync.cmd_allow(["vouch"]), 0)
            self.assertEqual(sync.decision_problems(), [])
            self.assertEqual(sync.cmd_allow(["vouch"]), 0)  # nothing left to vouch for

    def test_an_accepted_finding_is_a_decision_too(self):
        fid = sync.finding_id("other-home-dir", HOME_A)
        open_now = {fid: {"level": "warn", "kind": "other-home-dir", "masked": sync._mask(HOME_A), "value": HOME_A, "count": 1, "where": {"s"}}}
        terminal, answer = self.as_person()
        with terminal, answer, mock.patch.object(sync, "open_findings", return_value=open_now):
            self.assertEqual(sync.cmd_review(["accept", fid[:8], "--reason", "test"]), 0)
        self.assertEqual(sync.decision_problems(), [])
        commits = self.commits
        self.assertEqual(len(commits), 1)
        self.assertEqual(commits[0][:2], ["--only", str(sync.REVIEWED.relative_to(sync.REPO))])  # it commits itself, and nothing else
        self.assertIn(fid[:8], commits[0][3])
        self.assertNotIn(HOME_A, "\n".join(commits[0]))
        other = sync.finding_id("other-home-dir", HOME_B)
        sync.save_reviewed({**sync.load_reviewed(), other: {"kind": "other-home-dir", "masked": "x", "reason": "by hand",
                                                            "authorized_by": "Made Up", "date": "2000-01-01"}})
        (problem,) = sync.decision_problems()
        self.assertIn(f"reviewed-findings.json: {other[:8]}", problem)
        self.assertIn("sync.py review accept", problem)


class Problems(unittest.TestCase):
    def problems(self, findings):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewed.json"
            with mock.patch.object(sync, "REVIEWED", path):
                sync.save_reviewed(findings)
                return sync.reviewed_problems()

    def test_each_entry_must_say_who_decided_and_why(self):
        self.assertTrue(any("no reason" in p for p in self.problems(
            {"a" * 32: {"kind": "public-ip", "authorized_by": "x", "date": "2000-01-01"}})))

    def test_a_list_cannot_waive_a_secret(self):
        self.assertTrue(any("no review can" in p for p in self.problems(
            {"a" * 32: {"kind": "local-secret", "reason": "r", "authorized_by": "x", "date": "2000-01-01"}})))


class Stamp(unittest.TestCase):
    current = redaction_rules.source_hash()

    def old_and_new_files(self, directory):
        old, new = Path(directory) / "old", Path(directory) / "new"
        old.write_text("x")
        new.write_text("x")
        os.utime(old, (1000, 1000))
        os.utime(new, (3000, 3000))
        return old, new

    def stamped(self, rules_hash):
        generated = datetime.fromtimestamp(2000, timezone.utc).isoformat()
        return (mock.patch.object(redaction_rules, "RULES_HASH", rules_hash),
                mock.patch.object(redaction_rules, "RULES_GENERATED", generated))

    def test_a_file_older_than_the_stamp_counts_as_checked(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = self.old_and_new_files(d)
            hash_patch, date_patch = self.stamped(self.current)
            with hash_patch, date_patch:
                self.assertTrue(redaction_rules.older_than_stamp(old))
                self.assertFalse(redaction_rules.older_than_stamp(new))

    def test_rules_edited_since_the_stamp_void_its_date(self):
        with tempfile.TemporaryDirectory() as d:
            old, _ = self.old_and_new_files(d)
            hash_patch, date_patch = self.stamped("0" * 64)
            with hash_patch, date_patch:
                self.assertFalse(redaction_rules.older_than_stamp(old))

    def test_a_stamp_replaces_the_last_one_and_is_not_hashed(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "rules.py"
            copy.write_text(Path(redaction_rules.__file__).read_text())
            with mock.patch.object(redaction_rules, "__file__", str(copy)):
                redaction_rules.write_stamp()
                redaction_rules.write_stamp()
                self.assertEqual(redaction_rules.source_hash(), self.current)
            text = copy.read_text()
            self.assertEqual(len(re.findall(r'^RULES_GENERATED = "\d', text, re.M)), 1)
            self.assertIn(f'RULES_HASH = "{self.current}"', text)

    def test_an_edit_above_the_stamp_changes_the_hash(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "rules.py"
            text = Path(redaction_rules.__file__).read_text()
            policy = redaction_rules.REDACTION_POLICY
            copy.write_text(text.replace(f"REDACTION_POLICY = {policy}", f"REDACTION_POLICY = {policy + 1}"))
            with mock.patch.object(redaction_rules, "__file__", str(copy)):
                self.assertNotEqual(redaction_rules.source_hash(), self.current)


class Sessions(unittest.TestCase):
    def test_sessions_of_one_minute_have_different_words_and_a_random_id_keeps_eight_characters(self):
        self.assertEqual([sync.decisions_store.session_word(s) for s in ("01a20c2d-af08-7ce1-8dbf-d2c3fac4a7ec", "01a20c2d-b1c4-7f02-8dbf-d2c3fac4a7ec",
                                                                         "d47ff0bb-01df-4e9c-96e3-cf4b6b030420")],
                         ["01a20c2d-af08", "01a20c2d-b1c4", "d47ff0bb"])


class Excerpts(unittest.TestCase):
    def setUp(self):
        self.r = sync.Redactor()

    def test_a_finding_and_its_neighbours_are_masked(self):
        text = f"before {HOME_A}/x and {HOME_B}/y after"
        excerpt = sync.masked_excerpt(self.r, text, text.index(HOME_A), len(HOME_A))
        self.assertNotIn(HOME_A, excerpt)
        self.assertNotIn(HOME_B, excerpt)
        self.assertIn("before", excerpt)

    def test_a_value_after_a_json_escape_is_masked_too(self):
        for escape in ("\\n", "\\\\n", "\\\\\\n"):
            text = "first" + escape + HOME_A + ": 0" + escape + HOME_B + ": 1"
            excerpt = sync.masked_excerpt(self.r, text, text.index(HOME_A), len(HOME_A))
            self.assertNotIn(HOME_A, excerpt)
            self.assertNotIn(HOME_B, excerpt)

    def test_a_word_cut_by_the_edge_is_dropped(self):
        text = "x" * 100 + " kept " + HOME_A + " kept " + "y" * 100
        excerpt = sync.masked_excerpt(self.r, text, text.index(HOME_A), len(HOME_A), reach=20)
        self.assertNotIn("xx", excerpt)
        self.assertNotIn("yy", excerpt)
        self.assertIn("kept", excerpt)

    def test_a_repeated_line_is_counted_each_time(self):
        _, reviewable = self.r.hits_of_text(line(HOME_A) + "\n" + line(HOME_A) + "\n")
        self.assertEqual(reviewable["other-home-dir"][HOME_A], 2)


class CommitAllowlist(unittest.TestCase):
    def test_hundreds_of_approvals_commit_with_a_message_jj_can_take(self):
        chosen = {f"{i:032x}": {"kind": "long-token", "masked": "gAA…" + "x" * 40, "reason": "made up " * 30}
                  for i in range(600)}
        calls = []
        with mock.patch.object(sync, "cmd_commit", side_effect=lambda args: calls.append(args) or 0), \
             mock.patch.object(sync, "uncommitted_work", return_value=["other/file"]), \
             mock.patch.object(sync, "jj_commits", return_value=[{"description": ""}]), mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(sync.commit_allowlist(chosen, "Made Up"), 0)
        [(only, _, _, summary, _, body)] = calls
        self.assertEqual(only, "--only")
        self.assertLess(len((summary + body).encode()), 128 * 1024)
        self.assertIn("and 592 more", summary)
        self.assertIn("... and 550 more", body)

    def test_a_decision_is_committed_without_the_lock_that_the_commit_writer_takes_itself(self):
        # On 2026-12-24 `allow rekey` waited nine minutes for itself, and every landing waited behind it.
        import fcntl
        from factory.landing import writer_workspace

        def free(path):
            with open(path, "a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return False
                return True

        def writer(args):
            seen.append((free(held.lock_path), sync.operation, held.owner_path.exists()))
            if len(seen) == 2:
                raise InterruptedError
            return 0

        for authority, expected in ((object(), (True, None, False)), (None, None)):
            seen = []
            with (tempfile.TemporaryDirectory() as tmp, mock.patch.object(sync, "STATE", Path(tmp)), mock.patch.object(sync, "cmd_commit", side_effect=writer),
                  mock.patch.object(writer_workspace, "configured", return_value=authority),
                  mock.patch.object(sync, "jj_commits", return_value=[{"description": ""}]), sync.Operation("allow") as held):
                self.assertEqual(sync.commit_decision("Summary", "Body", sync.REVIEWED), 0)
                with self.assertRaises(InterruptedError):
                    sync.commit_decision("Summary", "Body", sync.REVIEWED)
                # With no writer, the commit is one of this operation's own steps.
                self.assertEqual(seen, [expected or (False, held, True)] * 2)
                self.assertEqual((free(held.lock_path), sync.operation, held.owner_path.exists()), (False, held, True))


if __name__ == "__main__":
    unittest.main()
