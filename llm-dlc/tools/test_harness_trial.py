"""Two client processes, one deterministic provider, a disposable pipeline and a local Git writer."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from factory import harness_fixture, harness_trial
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# Stock builds are only selected by the explicit job command. Neither PATH
# nor an environment variable can change which binary default tests run.
ARCHIVE = None


class Compaction(unittest.TestCase):
    def test_summary_follows_the_requested_template(self):
        request = "Summarize what happened.\n## Work State\n"
        for content in (request, [dict(type="text", text=request)]):
            reply = harness_fixture.compaction_reply([dict(role="user", content=content)])
            self.assertEqual(reply.splitlines(), ["## Work State", "", harness_fixture.COMPACTED])
        plain = [dict(role="user", content="Summarize the conversation.")]
        self.assertEqual(harness_fixture.compaction_reply(plain), harness_fixture.COMPACTED)


class Trial(unittest.TestCase):
    def check_trial(self, client):
        if not ARCHIVE and not shutil.which("bwrap"):
            self.skipTest("requires Linux bubblewrap")
        command = [sys.executable, "-I", harness_trial.__file__, client]
        if ARCHIVE:
            command.extend(["--archive", str(ARCHIVE)])
        report = json.loads(subprocess.check_output(command, timeout=110))
        self.assertEqual(report["client"], client)
        self.assertEqual(report["build"]["kind"], "stock" if ARCHIVE else "stand-in")
        self.assertEqual(report["network"], "loopback only")
        self.assertEqual(report["provider"], ["first", "result", "compact", "resume"])
        self.assertEqual([report[k] for k in ("prompts", "shells", "jobs", "commits")], [2, 1, 1, 1])
        self.assertEqual(report["scope"]["session"], report["receipt"]["trace"])
        self.assertTrue(report["receipt"]["inFlight"] and report["historyExtended"])
        self.assertTrue(report["summarySeenOnResume"])
        self.assertTrue(report["reconciledOffline"])
        self.assertFalse(report["queueEligible"])
        self.assertTrue({"worktree B", "wrong profile", "changed build", "competing writer"} <= set(report["refused"]))
        for marker in ("ses_fixture", "pi:custom", "/lab/", "Submit the disposable", "Committed one job."):
            self.assertNotIn(marker, json.dumps(report))
        return report

    @cost("tool")
    def test_opencode(self):
        report = self.check_trial("opencode")
        self.assertEqual(report["evidence"], "session messages and outcome")
        self.assertEqual(report["recovered"], "inbox ID")
        self.assertIn("missing session", report["refused"])
        self.assertIn("moved location", report["refused"])
        if ARCHIVE:
            Path("opencode.json").write_text(json.dumps(report, indent=2) + "\n")

    @cost("tool")
    def test_pi(self):
        report = self.check_trial("pi")
        self.assertEqual(report["recovered"], "entries and active branch")
        self.assertIn("sibling branch", report["refused"])
        self.assertTrue({"missing file", "empty file", "changed prefix", "stale cursor"} <= set(report["refused"]))
        if ARCHIVE:
            Path("pi.json").write_text(json.dumps(report, indent=2) + "\n")
        else:
            self.assertIn("wrong active leaf", report["refused"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--stock"]:
        _, _, client, path = sys.argv
        if client not in harness_trial.PINS:
            sys.exit("unknown client")
        ARCHIVE = Path(path)
        sys.argv[1:] = ["Trial.test_" + client]
    unittest.main()
