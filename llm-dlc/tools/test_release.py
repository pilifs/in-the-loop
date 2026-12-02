#!/usr/bin/env python3
"""Tests for release.py: the release inventory as a function of the frozen Git range and the recorded facts, on a real
jj repository with a bare git remote and a private archive on disk (test_promote's fixture). Every value is made up.
Run: python3 llm-dlc/tools/test_release.py"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import promote
import release
import sync
from test_promote import LOG, PASSED, SESSION, Promotion

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

Q = release.qualified


class Inventory(Promotion):
    def later_log(self, text: bytes) -> str:
        return hashlib.sha256(text).hexdigest()

    def manifest(self, logs: dict) -> str:
        return json.dumps({"schema": sync.SCHEMA, "session_id": SESSION, "logs": logs})

    def checkpointed(self, rev="@-"):
        """A checkpoint, and the archive's uploader after it, as on a machine at work: the checkpoint's receipt is an
        original of the commit, and is verified in the store before anyone asks."""
        import artifacts
        head = super().checkpointed(rev)
        archive = artifacts.Archive()
        try:
            archive.upload()
        finally:
            archive.close()
        return head

    def archive_rows(self) -> list[dict]:
        import artifacts
        archive = artifacts.Archive()
        try:
            return archive.rows()
        finally:
            archive.close()

    def run_inventory(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = release.cmd_inventory(sync, list(args))
        return status, out.getvalue(), err.getvalue()

    @cost("tool")
    def test_the_expected_set_is_the_frozen_range_and_a_later_append_by_the_same_session_changes_nothing(self):
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n", "verification/results/20261121-000000-made-up/result.json": "{}\n"})
        head = self.checkpointed()
        self.covered = PASSED
        doc = release.inventory(sync, base, head)
        e = doc["expected"]
        self.assertEqual((doc["schema"], doc["base"], doc["frozen"]), ("itl-release-inventory/v2", base, head))
        self.assertEqual((e["commits"], e["trailers"], e["trace_snapshots"], e["jobs"], e["sessions"]), (2, 1, 1, 1, 1))
        trace = doc["members"]["traces"][0]
        self.assertEqual((trace["digest"], trace["disposition"], trace["bytes"], trace["binding"]), (Q(LOG), "pending", "open", "listed"))
        self.assertEqual([m["jobs"] for m in doc["members"]["commits"]], [["20261121-000000-made-up"], []])
        self.assertEqual({m["binding"]["basis"] for m in doc["members"]["commits"]}, {"recorded"})  # the checkpoint bound them
        self.assertEqual((doc["closed"], doc["open"]), (False, [f"trace {SESSION}/{LOG}: named by a commit and published nowhere on record"]))
        self.assertEqual(doc["members"]["job_gaps"][0]["bytes"], "recorded-absent")  # a job with no original is a disclosed gap, not silence
        # The same session goes on: a later commit names a longer log, and its manifest in the later tree says so.
        longer = self.later_log(b'{"made": "up"}\n{"and": "more"}\n')
        self.commit(f"Second slice\n\nLLM-Trace: {SESSION} sha256:{longer}", {
            "lib/c.txt": "three\n", f"llm-dlc/traces/{SESSION}/manifest.json": self.manifest({LOG: {"url": None}, longer: {"url": None}})})
        facts = lambda: [r["logical"] for r in self.archive_rows() if r["kind"] == "release-facts"]
        self.assertEqual(facts(), [])  # the first checkpoint found no archive on this machine, and a fact starts none
        later = self.checkpointed()
        self.assertEqual(facts(), [f"facts/bindings/{later}.json"])  # with one at work, the durable copy is an ordinary occurrence
        again = release.inventory(sync, base, head)
        self.assertEqual((again["digest"], again["members"]), (doc["digest"], doc["members"]))  # the frozen set is what it was
        wider = release.inventory(sync, base, later)
        self.assertEqual((wider["expected"]["commits"], wider["expected"]["trace_snapshots"]), (3, 2))
        self.assertNotEqual(wider["digest"], doc["digest"])
        status, out, _ = self.run_inventory("--rev", head, "--json")
        self.assertEqual((status, json.loads(out)["inventory"]["digest"]), (0, doc["digest"]))

    @cost("tool")
    def test_a_publication_is_a_recorded_fact_and_a_later_withdrawal_stands_over_it(self):
        base = self.remote_ref("main")
        self.traced("A slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        self.covered = PASSED
        url = sync.log_url(SESSION, LOG)
        release.record_publication(sync, SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        doc = release.inventory(sync, base, head)
        trace = doc["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["url"], trace["evidence"]["basis"]), ("public", "verified", url, "recorded"))
        self.assertEqual((doc["open"], doc["closed"], doc["held"]["trace_bytes"]), ([], True, {"verified": 1}))
        # Withdrawn afterwards: the earlier fact is not rewritten, and it no longer authorizes anything.
        release.record_publication(sync, SESSION, LOG, "withdrawn", reason="a redaction miss", occurrence="20261202T000000Z-made-up")
        doc = release.inventory(sync, base, head)
        trace = doc["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["evidence"]["occurrence"]), ("withdrawn", "recorded-absent", "20261202T000000Z-made-up"))
        self.assertNotIn("url", trace)
        self.assertEqual(len(release._read(sync, "publications.jsonl")), 2)
        # What only an older record claims is said to be inferred, and from what.
        (release.facts_dir(sync) / "publications.jsonl").unlink()
        self.commit("The earlier writer's record", {f"llm-dlc/traces/{SESSION}/manifest.json": self.manifest({LOG: {"url": url}})})
        record = self.checkpointed()
        trace = release.inventory(sync, base, head, manifests_at=record)["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["evidence"]["basis"]), ("public", "claimed", "inferred"))

    @cost("tool")
    def test_what_was_made_of_a_log_is_a_fact_with_its_time_written_again_only_when_it_changes(self):
        import artifacts
        self.traced("A slice", {"lib/b.txt": "two\n"})
        self.assertIsNone(release.decision_lag(sync))  # no archive on this machine yet: nothing is sealed
        archive = artifacts.Archive()
        try:
            archive.seal_log(sync.log_path(SESSION, LOG), LOG, f"llm-dlc/traces/{SESSION}/logs/{LOG}.jsonl.gz", session=SESSION)
        finally:
            archive.close()
        self.assertEqual(release.decision_lag(sync)["now"], {"not judged yet": 1})
        record = lambda state, scanner="rules-1": release.record_decisions(sync, {(SESSION, LOG): state}, scanner)
        self.assertEqual((record("needs-a-person"), record("needs-a-person")), (1, 0))  # the same answer is not a new fact
        self.assertEqual((record("eligible"), record("eligible", "rules-2")), (1, 1))   # a decision arrived; the rules changed
        rows = release._read(sync, "decisions.jsonl")
        self.assertEqual([(r["state"], r["scanner"], r["digest"]) for r in rows],
                         [("needs-a-person", "rules-1", Q(LOG)), ("eligible", "rules-1", Q(LOG)), ("eligible", "rules-2", Q(LOG))])
        lag = release.decision_lag(sync)
        self.assertEqual((lag["sealed"], lag["decided"], lag["within_a_minute"], lag["now"]), (1, 1, 1.0, {"eligible": 1}))
        self.assertLessEqual(lag["seal_to_decision_seconds_p95"], 60)

    @cost("tool")
    def test_beside_an_earlier_inventory_every_difference_is_named_and_a_short_hash_is_never_guessed(self):
        base = self.remote_ref("main")
        twin = LOG[:12] + hashlib.sha256(b"twin").hexdigest()[12:]  # another log of the session that begins with the same 12 digits
        url = lambda sha: sync.log_url(SESSION, sha)
        self.commit(f"A slice\n\nLLM-Trace: {SESSION} sha256:{LOG}\nLLM-Trace: {SESSION} sha256:{twin}\nLLM-Trace: {SESSION}", {
            "lib/b.txt": "two\n", "verification/results/20261121-000000-made-up/result.json": "{}\n",
            f"llm-dlc/traces/{SESSION}/manifest.json": self.manifest({LOG: {"url": url(LOG)}, twin: {"url": url(twin)}})})
        head = self.checkpointed()
        doc = release.inventory(sync, base, head)
        self.assertEqual((doc["expected"]["trailers"], doc["expected"]["legacy_trailers"]), (2, 1))
        self.assertEqual(doc["members"]["legacy_trailers"], [{"kind": "legacy-trailer", "session": SESSION, "commit": head}])
        commits = [{"commit": m["commit"], "jobs": m["jobs"]} for m in doc["members"]["commits"]]
        old = {"schema": promote.INVENTORY_SCHEMA, "promotion": "20261121T000000Z-made-up", "commits": commits,
               "trace_logs": {"public": [f"{SESSION}/{LOG[:12]}"], "withdrawn": [f"{SESSION}/{'0' * 12}"]},
               "originals": {"occurrences": [], "gaps": ["20261121-000000-made-up", "20261120-000000-another"]}}
        shadow = release.compare(doc, old)
        self.assertEqual((shadow["commits"], shadow["jobs"]["same"]), ({"same": 2, "only_new": [], "only_old": []}, 1))
        self.assertEqual(shadow["traces"]["ambiguous_prefixes"], [f"{SESSION}/{LOG[:12]}"])  # two full digests begin so: neither is taken
        self.assertEqual(shadow["traces"]["only_old"], [f"{SESSION}/{'0' * 12}"])
        self.assertEqual(sorted(shadow["traces"]["only_new"]), sorted(f"{SESSION}/{Q(sha)}" for sha in (LOG, twin)))
        self.assertEqual((shadow["job_gaps"]["same"], shadow["job_gaps"]["only_old"]), (1, ["20261120-000000-another"]))
        self.assertEqual(shadow["unaccounted"], 5)
        # With whole hashes there is nothing to guess, and the same members are the same.
        exact = {**old, "trace_logs": {"public": [f"{SESSION}/{LOG}", f"{SESSION}/{twin}"], "withdrawn": []},
                 "originals": {"occurrences": [], "gaps": ["20261121-000000-made-up"]}}
        self.assertEqual(release.compare(doc, exact)["unaccounted"], 0)
        text = release.summary(doc, shadow)
        self.assertIn("5 difference(s) not accounted for", text)
        self.assertIn("1 trace line(s) from before logs were named by their hash", text)


if __name__ == "__main__":
    unittest.main()
