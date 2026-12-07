"""Shared promotion fixtures and the historical summary contract."""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import artifacts
import checkpoint
import promotion_records
import sync
from test_checkpoint import Sandbox

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

SESSION = "11111111-2222-4333-8444-555555555555"
LOG_BYTES = b'{"made": "up"}\n'
LOG = hashlib.sha256(LOG_BYTES).hexdigest()
PASSED = {"tree": "c0ffee" * 6 + "c0ff", "commit": "0" * 40, "when": "2026-11-21T10:00:00+0000", "tally": "default tier: 9 of 9 passed"}


def paths(root: Path) -> dict:
    changes = root / "llm-dlc"
    return {"REPO": root, "CHANGES": changes, "TRACES": changes / "traces", "INDEX": changes / "index.json",
            "CHANGES_README": changes / "README.md", "ALLOWLIST": changes / "allowlist.json",
            "REVIEWED": changes / "reviewed-findings.json",
            "jj": lambda *args: subprocess.run([sync.JJ, "--quiet", *args], cwd=root, capture_output=True, text=True)}


class Promotion(Sandbox):
    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name)
        self.candidate = base / "candidate"
        os.environ.pop("ITL_ORIGINALS_OFF", None)
        os.environ.update({"ITL_ORIGINALS_CACHE": str(base / "cache"), "ITL_ORIGINALS_STORE": f"dir:{base / 'store'}",
                           "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual", "ITL_PROMOTE_WORKSPACE": str(self.candidate)})
        self.covered, self.suite_passes, self.suite_runs, self.upload_fails, self.check_status = None, True, 0, False, 0
        mine = {"cmd_check": lambda *a, **k: self.check_status, "cmd_upload": self.fake_upload, "write_index": self.fake_index,
                "cmd_sync": lambda *a, **k: None,
                "publication_gate": lambda rev: [], "cmd_regenerate": lambda args: self.fake_index() or 0}
        self.mine = [mock.patch.object(sync, name, value) for name, value in mine.items()]
        self.mine.append(mock.patch.object(promotion_records, "covering", lambda s, tree: self.covered))
        for p in self.mine:
            p.start()
        self.commit("Ignore the logs", {".gitignore": "llm-dlc/traces/*/logs/\n"})
        self.assertEqual(self.run_checkpoint("--bootstrap")[0], 0)

    def tearDown(self):
        for p in reversed(self.mine):
            p.stop()
        super().tearDown()

    # ----- stand-ins for the candidate checkout's own tools

    def fake_upload(self, include_at=False, full=False):
        failed = 0
        for sid, m in sync.all_manifests().items():
            for sha, info in (m.get("logs") or {}).items():
                if not info.get("url") and not info.get("withdrawn"):
                    if self.upload_fails or not sync.log_path(sid, sha).exists():
                        failed += 1
                        continue
                    info["url"] = f"https://cdn.example/{sid}/{sha}.jsonl.gz"
            sync.save_manifest(sid, m)
        return 1 if failed else 0

    def fake_index(self):
        rows = {sid: sorted(sha for sha, i in (m.get("logs") or {}).items() if i.get("url")) for sid, m in sync.all_manifests().items()}
        sync.INDEX.parent.mkdir(parents=True, exist_ok=True)
        sync.INDEX.write_text(json.dumps(rows, sort_keys=True) + "\n")

    def fake_default_run(self, s, log):
        self.suite_runs += 1
        log.write_text("made-up output of the default run\n")
        if self.suite_passes:
            self.covered = PASSED
        return 0 if self.suite_passes else 1

    # ----- helpers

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

    def show(self, rev, path):
        r = subprocess.run(["git", "-C", str(self.root), "show", f"{rev}:{path}"], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None

    def parents(self, rev):
        return subprocess.run(["git", "-C", str(self.root), "rev-parse", f"{rev}^@"], capture_output=True, text=True).stdout.split()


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
