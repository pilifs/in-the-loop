"""Shared promotion fixtures and the historical summary contract."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import promotion
import promotion_records
import sync
from test_checkpoint import Sandbox, kept

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
import default_run  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

SESSION = "11111111-2222-4333-8444-555555555555"
LOG_BYTES = b'{"made": "up"}\n'
LOG = hashlib.sha256(LOG_BYTES).hexdigest()
PASSED = {"tree": "c0ffee" * 6 + "c0ff", "commit": "0" * 40, "when": "2026-11-21T10:00:00+0000", "tally": "default tier: 9 of 9 passed"}


class GateEvidence(unittest.TestCase):
    def test_an_open_investigation_blocks_a_cached_receipt_and_one_recorded_during_the_gate(self):
        services = sync.services()
        state = {"id": "trial", "tree": PASSED["tree"], "commit": PASSED["commit"]}
        records = [PASSED]
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(promotion_records._COVERING, clear=True),
            mock.patch.dict(os.environ, ITL_TEST_RUNS=tmp),
            mock.patch.object(default_run, "records", return_value=records),
        ):
            folder = Path(tmp)
            issue = folder / "investigations" / ("a" * 32 + ".json")
            issue.parent.mkdir()

            def open_investigation():
                issue.write_text(json.dumps({"tree": state["tree"]}))

            with mock.patch.object(promotion, "run_default") as run:
                gate = promotion.gate(services, state, folder, None)
                self.assertTrue(gate["coveringReceiptHit"])
                self.assertEqual(gate["covering_run"], PASSED)
                open_investigation()
                self.assertIsNone(promotion_records.covering(services, state["tree"]))
                with self.assertRaisesRegex(promotion.Blocked, issue.stem):
                    promotion.gate(services, state, folder, None)
                run.assert_not_called()

            # Start with an empty receipt store. The default run can itself discover the problem.
            issue.unlink()
            records.clear()

            def finish_run(*args):
                open_investigation()
                records.append(PASSED)
                return 0

            with mock.patch.object(promotion, "run_default", side_effect=finish_run) as run:
                with self.assertRaisesRegex(promotion.Blocked, issue.stem):
                    promotion.gate(services, state, folder, None)
                run.assert_called_once_with(services, state["commit"], folder / "gate" / "default-run.log")


def paths(root: Path) -> dict:
    changes = root / "llm-dlc"
    return {"REPO": root, "CHANGES": changes, "TRACES": changes / "traces", "INDEX": changes / "index.json",
            "CHANGES_README": changes / "README.md", "ALLOWLIST": changes / "allowlist.json",
            "REVIEWED": changes / "reviewed-findings.json",
            "jj": lambda *args: subprocess.run([sync.JJ, "--quiet", *args], cwd=root, capture_output=True, text=True)}


_BOOTSTRAPPED: list[Path] = []  # the sandbox after the two steps every promotion test starts with, kept from the first


class Promotion(Sandbox):
    def prepared(self):
        return _BOOTSTRAPPED[0] if _BOOTSTRAPPED else super().prepared()

    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name)
        self.candidate = base / "candidate"
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        os.environ.update({"ITL_ORIGINALS_CACHE": str(base / "cache"), "ITL_ORIGINALS_STORE": f"dir:{base / 'store'}",
                           "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual", "ITL_PROMOTE_WORKSPACE": str(self.candidate)})
        self.covered, self.suite_passes = None, True
        for patch in (mock.patch.object(promotion_records, "covering", lambda s, tree: self.covered),
                      mock.patch("urllib.request.urlopen", side_effect=AssertionError("a promotion fixture attempted a network request")),
                      mock.patch.object(sync, "NODE", str(base / "no-external-wrangler"))):
            patch.start()
            self.addCleanup(patch.stop)
        if not _BOOTSTRAPPED:  # a commit and a checkpoint, 0.2 s: they change the repository and its remote alone
            self.commit("Ignore the logs", {".gitignore": "llm-dlc/traces/*/logs/\n"})
            self.assertEqual(self.run_checkpoint("--bootstrap")[0], 0)
            _BOOTSTRAPPED.append(kept(self.root, self.remote))

    def traced(self, message, files, stored=True):
        """A commit with a session's trailer, its manifest in the tree and (unless not `stored`) its log in the
        workspace that made it, where git does not see it."""
        if stored:
            log = self.root / f"llm-dlc/traces/{SESSION}/logs/{LOG}.jsonl.gz"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_bytes(gzip.compress(LOG_BYTES, mtime=0))
        manifest = {"schema": sync.SCHEMA, "session_id": SESSION, "logs": {LOG: {"bytes": len(LOG_BYTES), "url": None}}}
        return self.commit(f"{message}\n\nLLM-Trace: {SESSION} sha256:{LOG}",
                           {**files, f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})

    def checkpointed(self, rev="@-"):
        status, _, err = self.run_checkpoint("--rev", rev)
        self.assertEqual(status, 0, err)
        return self.remote_ref()


class Summary(Promotion):
    @cost("tool")
    def test_a_summary_over_its_budget_or_with_a_credentials_field_is_not_published(self):
        doc = {"schema": promotion_records.SUMMARY_SCHEMA, "kind": "promotion", "id": "x", "source": {}, "evidence": {}, "archive": {},
               "disposition": "published", "policy": {}}
        self.assertEqual(promotion_records.summary_problems(doc, 100), [])
        self.assertIn("over the", promotion_records.summary_problems(doc, promotion_records.SUMMARY_MAX + 1)[0])
        self.assertIn("holds `x-amz-signature`", promotion_records.summary_problems({**doc, "archive": {"url": "https://h/o?X-Amz-Signature=0"}}, 100))
        self.assertIn("no `archive`", promotion_records.summary_problems({k: v for k, v in doc.items() if k != "archive"}, 100))
        # In git such a file is refused at the checkpoint too, with the whole of the redactor's rules.
        self.commit("A bulky summary", {"llm-dlc/artifacts/2026/11/21/promotion-x.json": "x" * (promotion_records.SUMMARY_MAX + 1)})
        status, out, _ = self.run_checkpoint("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn("over what a publication summary may be", out)


if __name__ == "__main__":
    unittest.main()
