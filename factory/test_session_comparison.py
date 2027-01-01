"""Repeat comparisons on invented cuts and journal reports. Never use the machine's own captures."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import commands, run  # noqa: F401
from factory.clients import session_tools
from factory.older import sync
from factory.services import session_comparison as checks
import artifacts
import capture_store
import git_objects
import held_results
import promotion
import trace_cut

REVISION = "a" * 40
PRIVATE = "invented message never shown by the comparison"


def fixture(client):
    return json.loads((ROOT / "replays/session-tools" / f"made-up-{client}.json").read_text())["input"]


class LiveInputs(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        sample = fixture("claude")
        self.sid, self.report = sample["session"], sample["report"]
        sample["records"][0]["message"]["content"][0]["input"] = {"command": PRIVATE}
        self.data = b"".join(json.dumps(row).encode() + b"\n" for row in sample["records"])
        self.sha = sha256(self.data).hexdigest()
        log = dict(sha256=self.sha, bytes=len(self.data), lines=2, generation=1, stream=self.sid, cutId="f" * 64)
        self.manifest = dict(schema="llm-trace-manifest/v1", log=log, logs={self.sha: log.copy()}, session_id=self.sid,
                             client=dict(tool="claude-code"), redaction_policy=sync.REDACTION_POLICY)
        cut = dict(log, session=self.sid, schema=capture_store.FORMAT, segments=[{}])
        self.trailer = f"LLM-Trace: {self.sid} sha256:{self.sha}"
        self.real_directory = checks.directory
        self.stub(checks, "directory", return_value=self.directory)
        self.stub(checks, "watcher_root", return_value=ROOT)
        self.git_mock = self.stub(git_objects, "git", side_effect=self.git)
        self.stub(artifacts, "off", return_value=False)
        self.closed = self.stub(artifacts.TraceClosures, "closed", return_value=False)
        self.held = self.stub(held_results, "before_an_upload", return_value=[])
        self.decisions = self.stub(promotion, "publications", return_value={})
        self.tags = self.stub(promotion, "released", return_value={})
        self.restore = self.stub(capture_store.CaptureStore, "restore", return_value=(cut, self.data))
        self.head = self.stub(subprocess, "check_output", return_value=self.report["head"])
        self.journal = self.stub(checks.itl_events.Events, "tools", return_value=self.report)

    def stub(self, module, name, **options):
        return self.enterContext(patch.object(module, name, **options))

    def git(self, root, command, *args, **kwargs):
        if command == "show":
            self.assertIn(args[-2], (REVISION, REVISION[:12]))
            data = REVISION + "\nsubject\n\n" + self.trailer + "\n"
        elif command == "ls-tree":
            self.assertEqual(args[0], REVISION)
            data = "100644 blob " + "0" * 40
        else:
            self.assertEqual((command, *args), ("cat-file", "blob", f"{REVISION}:llm-dlc/traces/{self.sid}/manifest.json"))
            data = json.dumps(self.manifest)
        return subprocess.CompletedProcess([], 0, stdout=data.encode())

    def ask(self, *args, code=0):
        lines = []
        result = run.run(["test", *args], out=lines.append, err=lines.append)
        self.assertEqual(result, code, lines)
        text = "\n".join(lines)
        for private in (self.sid, self.report["session"], "trial-call", PRIVATE):
            self.assertNotIn(private, text)
        return text

    def pin(self):
        return self.ask("pin-session", "trial", REVISION[:12])

    def test_recheck_pins_both_inputs_and_keeps_no_content(self):
        preview = json.loads(self.ask("sessions", "--rev", REVISION, "--json"))
        self.assertEqual(preview["summary"]["counts"], {"agree": 1})
        self.assertEqual(list(self.directory.iterdir()), [])
        self.assertIn("pinned", self.pin())
        ref, = self.directory.iterdir()
        original = ref.read_text()
        self.assertEqual(ref.stat().st_mode & 0o777, 0o600)
        for private in (PRIVATE, self.sid, self.report["session"], "trial-call", "trial-response"):
            self.assertNotIn(private, original)
        self.assertIn("already exists", self.ask("pin-session", "trial", REVISION, code=3))
        self.head.reset_mock()
        self.head.side_effect = AssertionError("read the moving head twice")
        self.assertIn("unchanged", self.ask("sessions"))
        self.restore.assert_called_with(self.sid, self.sha, "f" * 64)
        self.journal.assert_called_with(self.report["session"], at=self.report["head"])
        self.assertEqual(ref.read_text(), original)

    def test_a_changed_decision_cannot_pass_even_with_equal_totals(self):
        self.pin()
        result = checks._snapshot(self.sid, "claude-code", self.manifest["log"])
        start, end = result.observations
        other = replace(result, observations=(replace(start, response=None), end))
        failed = replace(result, observations=(start, replace(end, status="failed")))
        with patch.object(checks, "_snapshot", return_value=other):
            self.assertIn("same comparison counts", self.ask("sessions", "trial", code=1))
        with patch.object(checks, "_snapshot", return_value=failed):
            changed = json.loads(self.ask("sessions", "trial", "--json", code=1))["checks"][0]
            self.assertEqual(changed["deltas"]["reportedFailures"], 1)
        with patch.object(checks, "_snapshot", return_value=session_tools.claude(self.sid, [])):
            changed = json.loads(self.ask("sessions", "trial", "--json", code=1))["checks"][0]
            self.assertEqual(changed["deltas"]["agree"], -1)
            self.assertEqual(changed["deltas"]["empty-snapshot"], 1)
        self.assertIn("unchanged", self.ask("sessions", "trial"))

    def test_a_resume_disagreement_cannot_pass_or_create_a_reference(self):
        read = checks.itl_sessions.read_jsonl

        def drift(*args, **options):
            result = read(*args, **options)
            if "previous" not in options:
                return result
            start, end = result.snapshot.observations
            altered = replace(result.snapshot, observations=(replace(start, response=None), end))
            return replace(result, snapshot=altered)

        with patch.object(checks.itl_sessions, "read_jsonl", side_effect=drift):
            self.assertIn("differs from the full read", self.ask("pin-session", "trial", REVISION, code=3))
        self.assertEqual(list(self.directory.iterdir()), [])
        self.journal.assert_not_called()
        self.pin()
        with patch.object(checks.itl_sessions, "read_jsonl", side_effect=drift):
            self.ask("sessions", "trial", code=3)
        with patch.object(checks.itl_sessions, "read_jsonl", side_effect=checks.itl_sessions.ReadGap(PRIVATE)):
            self.assertIn("cannot resume", self.ask("sessions", "trial", code=3))
        self.assertIn("unchanged", self.ask("sessions", "trial"))

    def test_wrong_cut_or_session_is_unavailable_without_echoing_private_errors(self):
        self.pin()
        cut, data = self.restore.return_value
        for bad in (None, (dict(cut, generation=2), data), (dict(cut, stream="other"), data),
                    (cut, b"!" + data[1:]), (cut, data[:-1])):
            self.restore.return_value = bad
            self.ask("sessions", code=3)
        self.restore.return_value = cut, data
        self.restore.side_effect = ValueError(PRIVATE)
        self.ask("sessions", code=3)
        self.restore.side_effect = None
        for report in (dict(self.report, head="4" * 64), dict(self.report, session="0" * 32),
                       dict(self.report, invocations=[])):
            self.journal.return_value = report
            self.ask("sessions", code=3)
        self.journal.side_effect = TimeoutError(PRIVATE)
        self.ask("sessions", code=3)

    def test_withdrawn_and_superseded_evidence_is_rechecked_before_and_after_use(self):
        self.pin()
        self.restore.reset_mock()
        for check, stopped in ((self.closed, True), (self.held, [PRIVATE]),
                               (self.decisions, {(self.sid, "sha256:" + self.sha): {"disposition": "withdrawn"}}),
                               (self.decisions, {(self.sid, "sha256:" + self.sha): {"disposition": "unpublished"}}),
                               (self.tags, {(self.sid, self.sha): {"disposition": "resealed"}})):
            old, check.return_value = check.return_value, stopped
            self.ask("sessions", code=3)
            check.return_value = old
        self.restore.assert_not_called()
        other = self.directory / "other-checkout"
        checks.observe(other, REVISION)
        self.assertEqual(self.tags.call_args.args[0].repo.REPO, other)
        self.restore.reset_mock()
        self.closed.side_effect = [False, True]
        self.ask("sessions", code=3)
        self.restore.assert_called_once()

    def test_ambiguous_traces_and_damaged_manifests_stop_before_restore(self):
        self.trailer += "\n" + self.trailer
        self.ask("sessions", "--rev", REVISION, code=3)
        self.ask("sessions", "--rev", REVISION, "--trace", "3", code=3)
        self.restore.assert_not_called()
        self.ask("sessions", "--rev", REVISION, "--trace", "2", "--at", self.report["head"])
        self.head.assert_not_called()
        self.restore.reset_mock()
        self.trailer = self.trailer.splitlines()[0]
        good = deepcopy(self.manifest)
        for field, invalid in (("stream", "helper"), ("cutId", "f"), ("withdrawn", True), ("resealed", "1" * 64),
                               ("bytes", checks.LIMIT + 1)):
            self.manifest = deepcopy(good)
            self.manifest["logs"][self.sha][field] = self.manifest["log"][field] = invalid
            self.ask("sessions", "--rev", REVISION, code=3)
        self.manifest = dict(good, redaction_policy=-1)
        self.ask("sessions", "--rev", REVISION, code=3)
        self.restore.assert_not_called()

    def test_no_empty_success_or_overwriting_references(self):
        self.ask("sessions", code=3)
        self.ask("pin-session", "../new", REVISION, code=3)
        self.ask("sessions", "missing", "--at", self.report["head"], code=2)
        self.ask("sessions", "--rev", REVISION, "--trace", "abc", code=2)
        self.ask("sessions", "--rev", REVISION, "--trace", "0", code=2)
        (self.directory / "link.json").symlink_to(self.directory / "nowhere")
        self.ask("pin-session", "link", REVISION, code=3)
        (self.directory / "link.json").unlink()
        with patch.object(checks, "directory", side_effect=checks.Unavailable("outside the checkout")):
            self.ask("sessions", code=3)
        with patch("factory.base.pairing.common_dir", return_value=ROOT / ".git"):
            for bad_state in ("relative/state", str(ROOT / "state"), str(ROOT / ".git/state")):
                with patch.dict(os.environ, {"XDG_STATE_HOME": bad_state}):
                    with self.assertRaises(checks.Unavailable):
                        self.real_directory(self.directory / "sibling-ws")
        self.restore.assert_not_called()
        self.git_mock.assert_not_called()
        self.report["invocations"] = []
        self.ask("pin-session", "empty", REVISION, code=3)
        self.assertEqual(list(self.directory.iterdir()), [])
        self.report["invocations"] = fixture("claude")["report"]["invocations"]
        self.pin()
        self.assertIn("unchanged", self.ask("sessions", "missing", "trial", code=3))
        ref, = self.directory.iterdir()
        doc = json.loads(ref.read_text())
        doc["reference"]["trace"] = 0
        doc["digest"] = checks.key(doc["reference"])
        ref.write_text(checks.encoded(doc))
        self.restore.reset_mock()
        self.git_mock.reset_mock()
        self.ask("sessions", code=3)
        self.restore.assert_not_called()
        self.git_mock.assert_not_called()
        ref.write_text(ref.read_text().replace(REVISION, "b" * 40))
        self.ask("sessions", code=3)
        self.restore.assert_not_called()


class ProjectedEffects(unittest.TestCase):
    def test_the_actual_capture_normalizer_preserves_the_expected_identity(self):
        for client in ("codex", "claude"):
            sample = fixture(client)
            if client == "claude":
                # The direct reader also takes minimal blocks. The capture filter requires a role.
                for row in sample["records"]:
                    row["message"]["role"] = row["type"]
            rows, end = trace_cut.normalize(sample["records"])
            self.assertEqual(end, len(sample["records"]))
            reader = checks.READERS["claude-code" if client == "claude" else client]
            summary = checks.summarize(reader(sample["session"], rows), sample["report"])["summary"]
            self.assertEqual(summary["counts"], {"partial": 1} if client == "codex" else {"agree": 1})
            self.assertEqual(summary["reportedFailures"], int(client == "codex"))

    def test_a_sealed_codex_effect_cannot_supply_a_missing_exit_or_invent_an_id(self):
        def row(ident, error, name="Bash"):
            block = dict(type="tool_use", name=name, id=ident, codexResult=dict(is_error=error, content=PRIVATE))
            return dict(type="assistant", message=dict(content=[block]))
        snapshot = session_tools.codex_cut("trial-session", [row("trial-call", False), row("patch", True, "apply_patch"),
                                                            row("codex-item-2", True), row("bad", "false"), None])
        self.assertEqual([(o.tool, o.status, o.exit) for o in snapshot.observations], [
            ("command_execution", None, None), ("file_change", "failed", None), ("command_execution", None, None)])
        self.assertEqual(snapshot.gaps, ((3, "missing-id"), (4, "invalid-result"), (5, "invalid-record")))
        self.assertNotIn(PRIVATE, repr(snapshot))
        self.assertEqual(checks.summarize(snapshot, fixture("codex")["report"])["summary"]["paired"], 1)
