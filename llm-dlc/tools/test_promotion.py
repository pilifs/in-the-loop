#!/usr/bin/env python3
"""Tests for promotion.py: the release inventory as a function of the frozen Git range and the recorded facts, on a real
jj repository with a bare git remote and a private archive on disk (the shared promotion fixture). Every value is made up.
Run: python3 llm-dlc/tools/test_promotion.py"""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import artifacts
import promotion_records
import redactor
import promotion
from factory.older import sync
from test_promotion_records import LOG, LOG_BYTES, PASSED, SESSION, Promotion, paths

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

Q = promotion.qualified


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
            status = sync.run("release", ["inventory", *args])
        return status, out.getvalue(), err.getvalue()

    @cost("tool")
    def test_the_expected_set_is_the_frozen_range_and_a_later_append_by_the_same_session_changes_nothing(self):
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n", "verification/results/20261121-000000-made-up/result.json": "{}\n"})
        head = self.checkpointed()
        self.covered = PASSED
        doc = promotion.inventory(sync.services(), base, head)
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
        again = promotion.inventory(sync.services(), base, head)
        self.assertEqual((again["digest"], again["members"]), (doc["digest"], doc["members"]))  # the frozen set is what it was
        wider = promotion.inventory(sync.services(), base, later)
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
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        doc = promotion.inventory(sync.services(), base, head)
        trace = doc["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["url"], trace["evidence"]["basis"]), ("public", "verified", url, "recorded"))
        self.assertEqual((doc["open"], doc["closed"], doc["held"]["trace_bytes"]), ([], True, {"verified": 1}))
        # Withdrawn afterwards: the earlier fact is not rewritten, and it no longer authorizes anything.
        promotion.record_publication(sync.services(), SESSION, LOG, "withdrawn", reason="a redaction miss", occurrence="20261202T000000Z-made-up")
        doc = promotion.inventory(sync.services(), base, head)
        trace = doc["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["evidence"]["occurrence"]), ("withdrawn", "recorded-absent", "20261202T000000Z-made-up"))
        self.assertNotIn("url", trace)
        self.assertEqual(len(promotion._read(sync.services(), "publications.jsonl")), 2)
        # What only an older record claims is said to be inferred, and from what.
        (promotion.facts_dir(sync.services()) / "publications.jsonl").unlink()
        self.commit("The earlier writer's record", {f"llm-dlc/traces/{SESSION}/manifest.json": self.manifest({LOG: {"url": url}})})
        record = self.checkpointed()
        trace = promotion.inventory(sync.services(), base, head, manifests_at=record)["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["evidence"]["basis"]), ("public", "claimed", "inferred"))

    @cost("tool")
    def test_a_log_taken_off_the_cdn_is_a_fact_whether_or_not_a_reason_was_given(self):
        self.traced("A slice", {"lib/b.txt": "two\n"})
        url = sync.log_url(SESSION, LOG)
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        self.assertEqual(sync.load_manifest(SESSION)["logs"][LOG]["url"], url)  # read from the fact: the manifest on disk has none
        bucket = mock.Mock()
        with mock.patch.object(sync, "R2Client", autospec=True) as transport, \
                mock.patch.object(sync, "purge_url", lambda url: None), mock.patch.object(sync, "UPLOADS", Path(self.tmp.name) / "uploads.json"), \
                contextlib.redirect_stdout(io.StringIO()):
            transport.configured.return_value = True
            transport.from_file.return_value = bucket
            with mock.patch.object(sync, "person_at_terminal", return_value=False), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(sync.cmd_unpublish([SESSION, LOG]), 1)
            self.assertIn("a person must take down a public log", err.getvalue())
            bucket.delete.assert_not_called()
            self.assertEqual(sync.load_manifest(SESSION)["logs"][LOG]["url"], url)
            with mock.patch.object(sync, "person_at_terminal", return_value=True):
                self.assertEqual(sync.cmd_unpublish([SESSION, LOG]), 0)
        bucket.delete.assert_called_once()
        # Until 2026-12-02 only a withdrawal with a reason was recorded: the fact of the upload stayed the latest, every
        # reader of the manifest got the URL back, and no upload would have sent the log again.
        self.assertEqual(promotion.publications(sync.services())[SESSION, Q(LOG)]["disposition"], "unpublished")
        self.assertIsNone(sync.load_manifest(SESSION)["logs"][LOG].get("url"))
        self.assertEqual(promotion.published_urls(sync.services()), {})

    @cost("tool")
    def test_the_facts_sealed_in_the_archive_are_read_back_when_the_machine_has_lost_its_own(self):
        import artifacts
        self.traced("A slice", {"lib/b.txt": "two\n"})
        self.checkpointed()  # the first finds no archive and seals nothing; from here on one is at work
        self.commit("More", {"lib/c.txt": "three\n"})
        head = self.checkpointed()
        url, other = sync.log_url(SESSION, LOG), "ab" * 32
        clock = iter(f"2026-12-02T10:00:{n:02d}Z" for n in range(60))
        with mock.patch.object(promotion, "utc", lambda: next(clock)):
            first = [promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed"),
                     promotion.record_publication(sync.services(), SESSION, LOG, "unpublished", url=url),
                     promotion.record_publication(sync.services(), SESSION, other, "withdrawn", reason="a redaction miss", occurrence="20261202T000000Z-" + "0" * 16)]
            # Of a session this checkout knows nothing of: its publication says nothing here, its withdrawal does.
            elsewhere = [promotion.record_publication(sync.services(), "a-session-from-elsewhere", other, "public", url="https://example.invalid/x"),
                         promotion.record_publication(sync.services(), "a-session-from-elsewhere", "cd" * 32, "withdrawn", reason="withheld before its commit")]
            promotion.seal_publications(sync.services(), first[:2])
            promotion.seal_publications(sync.services(), first[2:] + elsewhere)
            # Sealed and not yet verified in the store: counted, and not read. Nothing is lacking here: the files hold it all.
            seen = promotion.restore_facts(sync.services(), write=False)
            self.assertEqual((seen["pending"], seen["lacking"]), (2, {"bindings": 0, "publications": 0}))
            archive = artifacts.Archive()
            try:
                archive.upload()
            finally:
                archive.close()
            before = (promotion.bindings(sync.services())[head], promotion.publications(sync.services()))
            # The machine loses its state folder's facts. It goes on, and publishes the log again, before anyone restores.
            shutil.rmtree(promotion.facts_dir(sync.services()))
            again = promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        self.assertEqual((promotion.bindings(sync.services()), set(promotion.publications(sync.services()))), ({}, {(SESSION, Q(LOG))}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(sync.run("release", ["facts"]), 0)
        self.assertIn("lacking here: 1 binding(s), 4 publication record(s), 2 of them withdrawals", out.getvalue())
        self.assertIn("left where they are: 1 record(s)", out.getvalue())
        self.assertEqual(promotion.bindings(sync.services()), {})  # asked without --restore, it only reads
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.run("release", ["facts", "--restore"]), 0)
        self.assertEqual(promotion.bindings(sync.services())[head], before[0])
        now = promotion.publications(sync.services())
        # The withdrawal is back. The older records were written after the newer one, and do not stand over it.
        self.assertEqual((now[SESSION, Q(other)], now[SESSION, Q(LOG)]), (before[1][SESSION, Q(other)], again))
        self.assertEqual(promotion._read(sync.services(), "publications.jsonl"), [again, *first, elsewhere[1]])
        self.assertGreater(again["at"], first[-1]["at"])
        self.assertEqual(promotion.restore_facts(sync.services(), write=True)["lacking"], {"bindings": 0, "publications": 0})  # once
        # A batch that is not a batch of facts is named and passed over, and the command says that it could not read everything.
        junk = Path(self.tmp.name) / "junk.json"
        junk.write_text('{"schema": "something else"}\n')
        archive = artifacts.Archive()
        try:
            archive.capture(junk, "release-facts", "facts/publications/junk.json", source={})
            archive.upload()
        finally:
            archive.close()
        seen = promotion.restore_facts(sync.services(), write=False)
        self.assertEqual((len(seen["unreadable"]), seen["lacking"]), (1, {"bindings": 0, "publications": 0}))
        self.assertIn("not a batch of bindings or of publications", seen["unreadable"][0])
        # A restore is of everything the archive holds, or of nothing: with a batch that could not be read, a record that
        # a log is public could come back without the take-down that followed it.
        shutil.rmtree(promotion.facts_dir(sync.services()))
        seen = promotion.restore_facts(sync.services(), write=True)
        self.assertEqual((seen["whole"], seen["written"], promotion._read(sync.services(), "publications.jsonl")), (False, False, []))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(sync.run("release", ["facts", "--restore"]), 1)
        self.assertIn("a restore adds all of it or nothing", said.getvalue())
        self.assertIn("Nothing was added", said.getvalue())

    @cost("tool")
    def test_what_was_made_of_a_log_is_a_fact_with_its_time_written_again_only_when_it_changes(self):
        import artifacts
        self.traced("A slice", {"lib/b.txt": "two\n"})
        self.assertIsNone(promotion.decision_lag(sync.services()))  # no archive on this machine yet: nothing is sealed
        archive = artifacts.Archive()
        try:
            archive.seal_log(sync.log_path(SESSION, LOG), LOG, f"llm-dlc/traces/{SESSION}/logs/{LOG}.jsonl.gz", session=SESSION)
        finally:
            archive.close()
        self.assertEqual(promotion.decision_lag(sync.services())["now"], {"not judged yet": 1})
        record = lambda state, scanner="rules-1": promotion.record_decisions(sync.services(), {(SESSION, LOG): state}, scanner)
        self.assertEqual((record("needs-a-person"), record("needs-a-person")), (1, 0))  # the same answer is not a new fact
        self.assertEqual((record("eligible"), record("eligible", "rules-2")), (1, 1))   # a decision arrived; the rules changed
        rows = promotion._read(sync.services(), "decisions.jsonl")
        self.assertEqual([(r["state"], r["scanner"], r["digest"]) for r in rows],
                         [("needs-a-person", "rules-1", Q(LOG)), ("eligible", "rules-1", Q(LOG)), ("eligible", "rules-2", Q(LOG))])
        lag = promotion.decision_lag(sync.services())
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
        doc = promotion.inventory(sync.services(), base, head)
        self.assertEqual((doc["expected"]["trailers"], doc["expected"]["legacy_trailers"]), (2, 1))
        self.assertEqual(doc["members"]["legacy_trailers"], [{"kind": "legacy-trailer", "session": SESSION, "commit": head}])
        commits = [{"commit": m["commit"], "jobs": m["jobs"]} for m in doc["members"]["commits"]]
        old = {"schema": promotion_records.INVENTORY_SCHEMA, "promotion": "20261121T000000Z-made-up", "commits": commits,
               "trace_logs": {"public": [f"{SESSION}/{LOG[:12]}"], "withdrawn": [f"{SESSION}/{'0' * 12}"]},
               "originals": {"occurrences": [], "gaps": ["20261121-000000-made-up", "20261120-000000-another"]}}
        shadow = promotion.compare(doc, old)
        self.assertEqual((shadow["commits"], shadow["jobs"]["same"]), ({"same": 2, "only_new": [], "only_old": []}, 1))
        self.assertEqual(shadow["traces"]["ambiguous_prefixes"], [f"{SESSION}/{LOG[:12]}"])  # two full digests begin so: neither is taken
        self.assertEqual(shadow["traces"]["only_old"], [f"{SESSION}/{'0' * 12}"])
        self.assertEqual(sorted(shadow["traces"]["only_new"]), sorted(f"{SESSION}/{Q(sha)}" for sha in (LOG, twin)))
        self.assertEqual((shadow["job_gaps"]["same"], shadow["job_gaps"]["only_old"]), (1, ["20261120-000000-another"]))
        self.assertEqual(shadow["unaccounted"], 5)
        # With whole hashes there is nothing to guess, and the same members are the same.
        exact = {**old, "trace_logs": {"public": [f"{SESSION}/{LOG}", f"{SESSION}/{twin}"], "withdrawn": []},
                 "originals": {"occurrences": [], "gaps": ["20261121-000000-made-up"]}}
        self.assertEqual(promotion.compare(doc, exact)["unaccounted"], 0)
        text = promotion.summary(doc, shadow)
        self.assertIn("5 difference(s) not accounted for", text)
        self.assertIn("1 trace line(s) from before logs were named by their hash", text)


class Writer(Promotion):
    """`sync.py release`: `main` moves forward to the commit itself and a tag carries the record. The remote is a bare
    repository on disk, the CDN a folder, the private store a folder; none of the old writer's steps may run."""

    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name)
        self.cdn, self.puts, self.default_runs = base / "cdn", [], 0
        os.environ["ITL_TRANSFERS_HOME"] = str(base / "transfers")
        artifacts.Archive().close()  # a machine at work has an archive: a promotion is made where its journal is
        never = lambda what: mock.Mock(side_effect=AssertionError(f"the release {what}"))
        mine = [mock.patch.object(sync, "put_log", self.put), mock.patch.object(sync, "served", self.served),
                mock.patch.object(promotion, "run_default", self.fake_run),
                # What the earlier writer did and this one must never do: each would raise here.
                mock.patch.object(sync, "adopt_logs", never("adopted logs into a workspace")),
                mock.patch.object(sync, "save_manifest", never("rewrote a manifest")),
                mock.patch.object(sync, "cmd_sync", never("synced sessions")),
                mock.patch.object(sync, "cmd_upload", never("ran the manifests' upload")),
                mock.patch.object(sync, "cmd_check", never("ran the trace check of a workspace"))]
        for m in mine:
            m.start()
            self.addCleanup(m.stop)

    def checkpointed(self, rev="@-"):
        """A checkpoint, and the archive's uploader after it, as on a machine at work: the checkpoint's receipt is an
        original of the commit, and is verified in the store before anyone asks."""
        head = super().checkpointed(rev)
        archive = artifacts.Archive()
        try:
            archive.upload()
        finally:
            archive.close()
        return head

    # ----- stand-ins for the CDN and the default run

    def put(self, key, path):
        """Create-if-absent, as the bucket does: a name is never written over."""
        self.puts.append(key)
        dest = self.cdn / key
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)

    def served(self, url, sha):
        path = self.cdn / url.removeprefix(sync.CDN_BASE + "/")
        if not path.exists():
            return "absent"
        return "ok" if hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == sha else "mismatch"

    def fake_run(self, s, head, log):
        self.default_runs += 1
        if self.suite_passes:
            self.covered = PASSED
        return 0 if self.suite_passes else 1

    # ----- helpers

    def no_log_is_scanned(self):
        """The redactor, refusing to read a log's content: the receipt in the tag's message is new text and is read."""
        real = redactor.Redactor.raw_hits

        def raw_hits(redact, text):
            if LOG_BYTES.decode().strip() in text:
                raise AssertionError("the release scanned a log")
            return real(redact, text)
        return mock.patch.object(redactor.Redactor, "raw_hits", raw_hits)

    def run_release(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = sync.run("release", list(args))
        return status, out.getvalue(), err.getvalue()

    def git(self, *args, repo=None):
        return subprocess.run(["git", "-C", str(repo or self.root), *args], capture_output=True, text=True).stdout.strip()

    def remote_tag(self, commit):
        """(the commit the remote's release tag points at, its message), or (None, None) when it has none."""
        name = f"refs/tags/{promotion.tag_name(commit)}"
        peeled = self.git("rev-parse", "-q", "--verify", f"{name}^{{commit}}", repo=self.remote)
        return (peeled, self.git("cat-file", "tag", name, repo=self.remote)) if peeled else (None, None)

    def state_of(self, base, head):
        return json.loads(promotion.state_path(sync.services(), base, head).read_text())

    def ready(self, *commits, stored=True):
        """A traced slice and whatever follows, checkpointed, with a passed run on record."""
        self.traced("First slice", {"lib/b.txt": "two\n"}, stored=stored)
        for n, message in enumerate(commits):
            self.commit(message, {f"lib/more-{n}.txt": f"{message}\n"})
        self.covered = PASSED
        return self.checkpointed()

    def sealed(self, drop_spool=False):
        """The log as a commit of a real session leaves it: sealed in the private archive under its digest, and
        verified in the store."""
        archive = artifacts.Archive()
        try:
            archive.seal_log(sync.log_path(SESSION, LOG), LOG, f"llm-dlc/traces/{SESSION}/logs/{LOG}.jsonl.gz", session=SESSION)
            archive.upload()
        finally:
            archive.close()
        if drop_spool:
            (artifacts.home() / "spool" / "ordinary" / LOG[:2] / f"{LOG}.gz").unlink()

    # ----- the promotion itself

    @cost("tool")
    def test_a_log_whose_marker_a_person_approved_is_sealed_again_and_the_receipt_names_what_was_published(self):
        base = self.remote_ref("main")
        value = "203.0." + "113.61"
        fid = sync.finding_id("public-ip", value)
        as_made = lambda text: (json.dumps({"text": f"section {text} of the standard"}, separators=(",", ":")) + "\n").encode()
        sealed, restored = as_made(sync.redaction_rules.marker("public-ip", fid)), as_made(value)
        named, again = hashlib.sha256(sealed).hexdigest(), hashlib.sha256(restored).hexdigest()
        log = sync.log_path(SESSION, named)
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_bytes(gzip.compress(sealed, mtime=0))
        archive = artifacts.Archive()  # sealed when its commit named it, as a real session's log is
        try:
            archive.seal_log(log, named, f"llm-dlc/traces/{SESSION}/logs/{named}.jsonl.gz", session=SESSION)
        finally:
            archive.close()
        # A person approved the value since, at their terminal, and the approval is in the commit to promote.
        entry = {"kind": "public-ip", "status": "approved", "reason": "a section number of a standard", "proposed_by": "agent",
                 "proposed_on": "2026-12-04", "value": value, "authorized_by": "A Person", "approved_on": "2026-12-04"}
        sync.record_decisions(sync.ALLOWLIST.name, {fid: entry})
        manifest = {"schema": sync.SCHEMA, "session_id": SESSION, "logs": {named: {"bytes": len(sealed), "url": None}}}
        self.commit(f"A slice\n\nLLM-Trace: {SESSION} sha256:{named}",
                    {"lib/b.txt": "two\n", f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest),
                     "llm-dlc/allowlist.json": json.dumps({"schema": sync.ALLOWLIST_SCHEMA, "entries": {fid: entry}})})
        self.covered = PASSED
        head = self.checkpointed()
        committed = sync.manifest_path(SESSION).read_bytes()
        status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        # What went out is the log with the value put back, under its own name; the log the commit names went nowhere.
        self.assertEqual(self.puts, [f"raw-traces/{SESSION}/{again}.jsonl.gz"])
        self.assertEqual(gzip.decompress((self.cdn / self.puts[0]).read_bytes()), restored)
        self.assertEqual(sync.manifest_path(SESSION).read_bytes(), committed)  # no workspace's manifest was rewritten
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["resealed"], receipt["held"]["trace_logs"], receipt["withdrawn"]),
                         ([f"{SESSION}/sha256:{named}=sha256:{again}"], {"public": 1}, []))
        self.assertIn("1 of them sealed again before the upload", self.remote_tag(head)[1])
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            self.assertEqual(sync.run("release", ["show", head]), 0)
        self.assertIn(f"sealed again before its upload: {SESSION[:8]}/{named[:12]} is published as {again[:12]}", shown.getvalue())
        facts = promotion.publications(sync.services())
        self.assertEqual((facts[SESSION, Q(named)]["disposition"], facts[SESSION, Q(named)]["as"], facts[SESSION, Q(again)]["disposition"]),
                         ("resealed", Q(again), "public"))
        trace, = promotion.inventory(sync.services(), base, head)["members"]["traces"]
        self.assertEqual((trace["digest"], trace["disposition"], trace["resealed"], trace["url"]), (Q(named), "public", Q(again), sync.log_url(SESSION, again)))
        # Both are in the private archive: the log as the commit named it, and the one it was sealed again as.
        archive = artifacts.Archive()
        try:
            held = {row[0] for row in archive.db.execute("SELECT digest FROM objects WHERE access='ordinary' AND encoding='gzip'")}
        finally:
            archive.close()
        self.assertLessEqual({named, again}, held)
        # A reader of a manifest sees one answer, and so does a clone with nothing but Git: the tag's receipt says it.
        logs = sync.load_manifest(SESSION)["logs"]
        self.assertEqual((logs[named]["resealed"], logs[named].get("url"), logs[again]["url"]), (again, None, sync.log_url(SESSION, again)))
        shutil.rmtree(promotion.facts_dir(sync.services()))
        promotion._PUBLISHED.clear()
        self.assertEqual((promotion.published_urls(sync.services()), promotion.resealed(sync.services())),
                         ({(SESSION, again): sync.log_url(SESSION, again)}, {(SESSION, named): again}))
        trace, = promotion.inventory(sync.services(), base, head)["members"]["traces"]
        self.assertEqual((trace["disposition"], trace["resealed"], trace["evidence"]["kind"]), ("public", Q(again), "release tag"))
        # The same command again has nothing to publish.
        self.assertEqual((self.run_release("--rev", head)[0], len(self.puts)), (0, 1))
        # A withdrawal of the log it was sealed again as stands for the log the commit names: it is not to publish again.
        promotion.record_publication(sync.services(), SESSION, again, "withdrawn", reason="it names a customer", occurrence="made-up")
        promotion._PUBLISHED.clear()
        trace, = promotion.inventory(sync.services(), base, head)["members"]["traces"]
        self.assertEqual((trace["disposition"], trace["evidence"]["reason"]), ("withdrawn", "it names a customer"))
        self.assertIn(Q(again), trace["evidence"]["of"])

    @cost("tool")
    def test_main_becomes_the_commit_itself_and_an_alpha_tag_on_it_carries_the_record(self):
        base = self.remote_ref("main")
        head = self.ready("Second slice")
        (self.root / "lib/a.txt").write_text("someone is half way through this\n")  # the asking workspace is dirty
        manifest = sync.manifest_path(SESSION).read_bytes()
        sync.record_decisions(sync.ALLOWLIST.name, {"abcd1234": {"kind": "long-token", "status": "approved"}})  # a person's, at their terminal
        decided = sync._decided_path().read_bytes()
        status, out, err = self.run_release("--rev", "@-", "--dry-run")
        self.assertEqual(status, 0, err)
        # The record of whose decisions are whose is a person's commands' to write: a dry run only notes, in a file of
        # its own, that the decision files were found in order.
        self.assertEqual((sync._decided_path().read_bytes(), len(sync._in_order())), (decided, 1))
        self.assertIn("dry run: nothing was published, tagged or pushed. 0 thing(s) above would block", out)
        self.assertNotIn("the tools that judge a promotion", out)  # the range changes none of them
        self.assertEqual((self.remote_ref("main"), self.puts, self.remote_tag(head)[0]), (base, [], None))
        # What was last made of a log to publish is said in the view, before anything goes out: a finding nobody decided
        # on (published with a warning, as before) and what the rules would still change (which blocks).
        scans = sync.ScanCache(sync.Redactor(), sync.STATE / sync.SCAN_CACHE.name)
        in_use = scans.store.scanner[:16] if scans.store else scans.fingerprint[:16]
        promotion.record_decisions(sync.services(), {(SESSION, LOG): "needs-a-person"}, in_use)
        out = self.run_release("--rev", "@-", "--dry-run")[1]
        self.assertIn("1 log(s) to publish hold a value of a review kind nobody has decided on, as last read", out)
        self.assertIn("sealed again with a marker in place of the value before it is published", out)
        self.assertIn("0 thing(s) above would block", out)
        promotion.record_decisions(sync.services(), {(SESSION, LOG): "refused"}, in_use)
        out = self.run_release("--rev", "@-", "--dry-run")[1]
        self.assertIn(f"BLOCKS: 1 log(s) to publish hold what the rules in use would still change, as last read: {SESSION}/{LOG[:12]}", out)
        self.assertIn("1 thing(s) above would block", out)
        # What another workspace made of the log under other rules says nothing of the rules in use here, either way: it
        # neither clears what these rules refuse nor blocks what they have not read.
        promotion.record_decisions(sync.services(), {(SESSION, LOG): "eligible"}, "other-rules")
        self.assertIn("1 thing(s) above would block", self.run_release("--rev", "@-", "--dry-run")[1])
        promotion.record_decisions(sync.services(), {(SESSION, LOG): "eligible"}, in_use)
        promotion.record_decisions(sync.services(), {(SESSION, LOG): "refused"}, "other-rules")
        self.assertIn("0 thing(s) above would block", self.run_release("--rev", "@-", "--dry-run")[1])
        status, out, err = self.run_release("--rev", "@-")
        self.assertEqual(status, 0, err + out)
        # `main` is the commit of develop, not a commit on top of it, and develop is where it was.
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop")), (head, head))
        self.assertEqual(self.git("rev-list", "--count", f"{base}..{head}"), "3")
        self.assertEqual((self.root / "lib/a.txt").read_text(), "someone is half way through this\n")
        # The tag is on the commit, says that it is an alpha tag in its name and its message, and carries the receipt.
        commit, message = self.remote_tag(head)
        self.assertEqual(commit, head)
        self.assertTrue(promotion.tag_name(head).startswith("promotion-alpha/"))
        self.assertIn("Alpha promotion of", message)
        self.assertIn("An alpha release tag", message)
        receipt = promotion.read_receipt(message)
        state = self.state_of(base, head)
        self.assertEqual((receipt["schema"], receipt["stage"], receipt["base"], receipt["commit"], receipt["tree"]),
                         ("itl-release-receipt/v1", "alpha", base, head, self.git("rev-parse", f"{head}^{{tree}}")))
        self.assertEqual((receipt["expected"]["commits"], receipt["expected"]["trace_snapshots"], receipt["held"]["trace_logs"], receipt["withdrawn"]),
                         (3, 1, {"public": 1}, []))
        self.assertEqual((receipt["test"]["covering_run"]["tree"], receipt["test"]["skipped"]), (PASSED["tree"], None))
        self.assertEqual(promotion.receipt_problems(sync.services(), receipt, promotion.tag_message(receipt)), [])
        # The whole inventory is in the private archive, verified before `main` moved; a reader with nothing but the
        # store restores it, and its digest is the one the tag names.
        reader = artifacts.Reader(cache=Path(self.tmp.name) / "elsewhere")
        kinds = {d["kind"]: d for d in reader.find(remote_only=True, run=state["id"])}
        self.assertEqual(kinds["release-inventory"]["custody"]["state"], "remote_verified")
        reader.fetch(receipt["inventory"]["occurrence"], Path(self.tmp.name) / "restored")
        restored = json.loads((Path(self.tmp.name) / "restored" / f"releases/{state['id']}/inventory.json").read_text())
        self.assertEqual((restored["digest"], restored["closed"], restored["open"]), (receipt["inventory"]["digest"], True, []))
        # The log went out from the bytes at hand, once, and its publication is a fact. No workspace was changed:
        # the manifest on disk is as it was, and every reader of it now sees the URL on record.
        key = f"raw-traces/{SESSION}/{LOG}.jsonl.gz"
        self.assertEqual((self.puts, state["work"]["published"], state["work"]["from"]), ([key], 1, {"this checkout": 1}))
        self.assertEqual({k: state["work"][k] for k in ("workspace_adoptions", "manifest_rewrites", "return_merges", "commits_made")},
                         {"workspace_adoptions": 0, "manifest_rewrites": 0, "return_merges": 0, "commits_made": 0})
        self.assertEqual(sync.manifest_path(SESSION).read_bytes(), manifest)
        self.assertEqual(sync.load_manifest(SESSION)["logs"][LOG]["url"], sync.log_url(SESSION, LOG))
        self.assertEqual((state["stage"], state["main"]["after"], state["main"]["observed"], self.default_runs), ("promoted", head, head, 0))
        self.assertIn("eligible_cut_to_main", state["timing_seconds"])
        self.assertIn("0 adopted into a workspace, 0 manifest(s) rewritten, 0 commit(s) made, 0 merged back", out)
        self.assertIn("`sync.py release render`", out)  # a log went out: the pages in the tree are from before it, and it says how they catch up
        # Asked again, there is nothing to do, and nothing is pushed.
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed again")):
            status, out, _ = self.run_release("--rev", head)
        self.assertEqual(status, 0)
        self.assertIn("nothing to promote", out)
        self.assertIn(promotion.tag_name(head), out)
        # Whoever asks which promotion made this commit `main` is answered from the tag.
        found = promotion.latest(sync.services(), head)
        self.assertEqual((found["by"], found["record"]["id"]), ("release tag", state["id"]))
        self.assertEqual(promotion.pilot(sync.services())["cuts"]["promoted"], 1)

    @cost("tool")
    def test_a_sessions_subagent_logs_are_published_with_it_though_no_trace_line_names_them(self):
        """Found on 2026-12-02 from a rehearsal that named no log with an undecided finding though `check` warned of
        one: the log was a subagent's. A session's manifest lists its subagents' logs and no trace line names them;
        `sync.py upload`, and so the earlier writer, published them, and this writer's expected set was the trace
        lines alone. Of 63 subagent logs in the tree that day, 58 were public and 5 would have been left out."""
        sub_bytes = b'{"a subagent": "said this, made up"}\n'
        sub = hashlib.sha256(sub_bytes).hexdigest()
        self.traced("First slice", {"lib/b.txt": "two\n"})
        sync.log_path(SESSION, sub).write_bytes(gzip.compress(sub_bytes, mtime=0))
        manifest = {"schema": sync.SCHEMA, "session_id": SESSION, "subagents": [{"log": {"sha256": sub}}],
                    "logs": {LOG: {"bytes": len(LOG_BYTES), "url": None}, sub: {"bytes": len(sub_bytes), "url": None}}}
        self.commit("Its subagent, written down by a later commit", {f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        self.covered = PASSED
        head = self.checkpointed()
        doc = promotion.inventory(sync.services(), self.remote_ref("main"), head)
        self.assertEqual((doc["expected"]["trace_snapshots"], doc["expected"]["subagent_logs"]), (1, 1))
        self.assertIn(f"trace {SESSION}/{sub}: a subagent's log its session's manifest lists, published nowhere on record", doc["open"])
        status, out, err = self.run_release("--rev", head, "--dry-run")
        self.assertIn("1 of the logs are subagents' logs", out)
        self.assertIn("2 to upload", out)
        status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err + out)
        self.assertEqual(sorted(self.puts), sorted(f"raw-traces/{SESSION}/{name}.jsonl.gz" for name in (LOG, sub)))
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["expected"]["trace_snapshots"], receipt["expected"]["subagent_logs"], receipt["subagent_logs"], receipt["held"]["trace_logs"]),
                         (1, 1, [f"{SESSION}/{Q(sub)}"], {"public": 2}))
        self.assertEqual(sync.load_manifest(SESSION)["logs"][sub]["url"], sync.log_url(SESSION, sub))
        # A reader with nothing but Git has it from the tag: the receipt lists the subagents' logs it accounts for.
        (promotion.facts_dir(sync.services()) / "publications.jsonl").unlink()
        promotion._PUBLISHED.clear()
        self.assertEqual(promotion.released(sync.services())[SESSION, sub]["disposition"], "public")
        # One that is nowhere blocks like any log, and is said to be a subagent's.
        other = "cd" * 32
        manifest["subagents"].append({"log": {"sha256": other}})
        manifest["logs"][other] = {"url": None}
        self.commit("Another subagent, whose log is nowhere", {f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        later = self.checkpointed()
        status, out, _ = self.run_release("--rev", later, "--dry-run")
        self.assertIn("1 missing", out)
        self.assertIn("1 thing(s) above would block", out)

    @cost("tool")
    def test_the_logs_a_manifest_lists_are_the_promotions_whoever_committed_and_stay_in_its_record(self):
        """An independent review of the change above (2026-12-02): a session's current log was never published by this
        writer, and a subagent's log of a session with no trace line in the range was published and then left out of
        the sealed inventory and the receipt, since whether it was a member was asked of a fact the promotion wrote."""
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n"})
        # Another session, none of whose commits is in the range: it wrote on and made no commit, and someone else's
        # commit wrote its manifest down, with its current log and its subagent's.
        other = "22222222-3333-4444-8555-666666666666"
        made = {name: data for name, data in (("current", b'{"the other session": "made up"}\n'), ("subagent", b'{"its subagent": "made up"}\n'))}
        cur, sub = (hashlib.sha256(made[name]).hexdigest() for name in ("current", "subagent"))
        for sha, data in ((cur, made["current"]), (sub, made["subagent"])):
            sync.log_path(other, sha).parent.mkdir(parents=True, exist_ok=True)
            sync.log_path(other, sha).write_bytes(gzip.compress(data, mtime=0))
        manifest = {"schema": sync.SCHEMA, "session_id": other, "log": {"sha256": cur}, "subagents": [{"log": {"sha256": sub}}, {"no": "log"}, "not a row"],
                    "logs": {cur: {"bytes": len(made["current"]), "url": None}, sub: {"bytes": len(made["subagent"]), "url": None}}}
        self.commit("Another session, written down", {f"llm-dlc/traces/{other}/manifest.json": json.dumps(manifest)})
        self.covered = PASSED
        head = self.checkpointed()
        before = promotion.inventory(sync.services(), base, head)
        self.assertEqual((before["expected"]["trace_snapshots"], before["expected"]["subagent_logs"], before["expected"]["session_logs"]), (1, 1, 1))
        self.assertIn(f"trace {other}/{cur}: its session's current log, which the manifest names and no trace line does, published nowhere on record",
                      before["open"])
        # A log that only a manifest lists, of a session no commit of the range names, holds up no commit that could be
        # named: no earlier cut is offered for it.
        kept = sync.log_path(other, cur).read_bytes()
        sync.log_path(other, cur).unlink()
        view = self.run_release("--rev", head, "--dry-run")[1]
        self.assertIn(f"MISSING {other}/{cur[:12]}: its session's manifest names it as the session's current log", view)
        self.assertNotIn("An earlier cut is not held up", view)
        sync.log_path(other, cur).write_bytes(kept)
        status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err + out)
        self.assertEqual(sorted(self.puts), sorted(f"raw-traces/{sid}/{sha}.jsonl.gz" for sid, sha in ((SESSION, LOG), (other, cur), (other, sub))))
        # What it published is what its record accounts for.
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["expected"]["subagent_logs"], receipt["expected"]["session_logs"], receipt["held"]["trace_logs"]), (1, 1, {"public": 3}))
        self.assertEqual((receipt["subagent_logs"], receipt["session_logs"]), ([f"{other}/{Q(sub)}"], [f"{other}/{Q(cur)}"]))
        self.assertEqual(promotion.inventory(sync.services(), base, head)["expected"], before["expected"])  # the same set, before and after
        self.assertIn("Logs of the range's sessions", self.remote_tag(head)[1])
        (promotion.facts_dir(sync.services()) / "publications.jsonl").unlink()
        promotion._PUBLISHED.clear()
        tags = promotion.released(sync.services())  # and a reader with nothing but Git has both from the tag
        self.assertEqual((tags[other, cur]["disposition"], tags[other, sub]["disposition"]), ("public", "public"))
        # A manifest that is no JSON object can be on develop: a checkpoint does not parse one. It is named and blocks,
        # where it used to end the command with a traceback, whichever session it was of.
        self.commit("A damaged manifest", {"llm-dlc/traces/33333333-4444-4555-8666-777777777777/manifest.json": "[1, 2"})
        damaged = self.checkpointed()
        status, view, err = self.run_release("--rev", damaged, "--dry-run")
        self.assertEqual(status, 0, err)
        self.assertIn("BLOCKS: manifest 33333333-4444-4555-8666-777777777777: the session's manifest in the tree is not a JSON object", view)
        self.assertIn("1 thing(s) above would block", view)

    @cost("tool")
    def test_a_withdrawal_an_earlier_tag_records_stands_on_a_machine_that_has_lost_the_fact(self):
        sub_bytes = b'{"a subagent": "said what was withheld, made up"}\n'
        sub = hashlib.sha256(sub_bytes).hexdigest()
        self.traced("First slice", {"lib/b.txt": "two\n"})
        sync.log_path(SESSION, sub).write_bytes(gzip.compress(sub_bytes, mtime=0))
        manifest = {"schema": sync.SCHEMA, "session_id": SESSION, "subagents": [{"log": {"sha256": sub}}],
                    "logs": {LOG: {"bytes": len(LOG_BYTES), "url": None}, sub: {"bytes": len(sub_bytes), "url": None}}}
        self.commit("Its subagent", {f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        self.covered = PASSED
        head = self.checkpointed()
        promotion.record_publication(sync.services(), SESSION, sub, "withdrawn", reason="a redaction miss, made up")
        self.assertEqual(self.run_release("--rev", head)[0], 0)
        self.assertEqual(promotion.read_receipt(self.remote_tag(head)[1])["withdrawn"], [f"{SESSION}/{Q(sub)}"])
        # The machine loses its facts (or another takes over), and nobody restores them. A later commit changes the
        # session's manifest, which lists the subagent's log still: the tag of the earlier promotion says it is withdrawn.
        shutil.rmtree(promotion.facts_dir(sync.services()))
        promotion._PUBLISHED.clear()
        manifest["status"] = "ended"
        self.commit("A later slice", {"lib/c.txt": "three\n", f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        later = self.checkpointed()
        row = next(t for t in promotion.inventory(sync.services(), head, later)["members"]["traces"] if t["digest"] == Q(sub))
        self.assertEqual((row["kind"], row["disposition"], row["evidence"]["kind"]), ("subagent-log", "withdrawn", "release tag"))
        self.puts.clear()
        status, out, err = self.run_release("--rev", later)
        self.assertEqual(status, 0, err + out)
        self.assertNotIn(f"raw-traces/{SESSION}/{sub}.jsonl.gz", self.puts)
        self.assertEqual(promotion.read_receipt(self.remote_tag(later)[1])["withdrawn"], [f"{SESSION}/{Q(sub)}"])

    @cost("tool")
    def test_a_warmed_cut_from_a_clean_checkout_uploads_scans_adopts_and_commits_nothing(self):
        base = self.remote_ref("main")
        head = self.ready()
        self.sealed()
        # Everything a promotion needs is on record before anyone promotes: the log is public and its publication
        # a fact (an earlier release that stopped before its push left exactly this), and a run covers the tree.
        self.put(f"raw-traces/{SESSION}/{LOG}.jsonl.gz", sync.log_path(SESSION, LOG))
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=sync.log_url(SESSION, LOG), verified_how="read back through the CDN and hashed")
        self.puts.clear()
        clean = Path(self.tmp.name) / "clean"
        self.jj("workspace", "add", "--name", "clean", "-r", base, str(clean))  # a checkout with none of the range's files
        shutil.rmtree(self.root / "llm-dlc" / "traces")  # and the producer's copies are gone
        with contextlib.ExitStack() as stack:
            for name, value in paths(clean).items():
                stack.enter_context(mock.patch.object(sync, name, value))
            stack.enter_context(self.no_log_is_scanned())
            stack.enter_context(mock.patch.object(promotion_records, "candidate_workspace", side_effect=AssertionError("the release made a workspace")))
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err + out)
        state = self.state_of(base, head)
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop"), self.remote_tag(head)[0]), (head, head, head))
        self.assertEqual((self.puts, state["work"]["to_publish"], state["work"]["published"], state["work"]["scans"]), ([], 0, 0, 0))
        self.assertEqual(promotion.read_receipt(self.remote_tag(head)[1])["held"]["trace_logs"], {"public": 1})
        self.assertEqual(self.git("rev-list", "--count", f"{base}..{self.remote_ref('main')}", repo=self.remote), "2")
        self.assertEqual(self.git("status", "--porcelain", repo=clean), "")  # the checkout it was asked from holds no change

    @cost("tool")
    def test_a_log_whose_workspace_is_gone_is_published_from_the_archive_by_its_digest_with_no_scan(self):
        base = self.remote_ref("main")
        head = self.ready()
        self.sealed(drop_spool=True)
        # `check` read the log when its commit was made, in the workspace that is now gone.
        scans = sync.ScanCache(sync.Redactor(), sync.STATE / sync.SCAN_CACHE.name)
        scans.hits(SESSION, LOG, LOG_BYTES)
        shutil.rmtree(self.root / "llm-dlc" / "traces" / SESSION / "logs")
        with self.no_log_is_scanned():
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err + out)
        state = self.state_of(base, head)
        self.assertEqual((state["work"]["published"], state["work"]["scans"], state["work"]["from"]), (1, 0, {"the private archive": 1}))
        self.assertEqual((self.remote_ref("main"), self.served(sync.log_url(SESSION, LOG), LOG)), (head, "ok"))
        self.assertFalse(sync.log_path(SESSION, LOG).exists())  # found by its digest, and put in no workspace

    @cost("tool")
    def test_a_log_that_is_nowhere_blocks_with_the_item_and_its_owner_named_and_main_stays(self):
        base = self.remote_ref("main")
        head = self.ready(stored=False)
        status, out, _ = self.run_release("--rev", head, "--dry-run")
        self.assertEqual(status, 0)
        self.assertIn(f"MISSING {SESSION}/{LOG[:12]}: commit {head[:12]} names it", out)
        self.assertIn("1 thing(s) above would block", out)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn(f"trace {SESSION}/{LOG}: commit {head[:12]} names it", err)
        self.assertIn(f"Whoever ran session {SESSION[:8]} seals it again", err)
        self.assertIn(f"origin/main is at {base[:12]}", err)
        self.assertEqual((self.remote_ref("main"), self.remote_tag(head)[0], self.puts), (base, None, []))
        self.assertEqual(self.state_of(base, head)["last_failure"]["stage"], "frozen")

    @cost("tool")
    def test_a_log_passed_under_earlier_rules_is_read_again_when_they_change_and_a_leak_is_never_published(self):
        base = self.remote_ref("main")
        head = self.ready()
        scans = sync.ScanCache(sync.Redactor(), sync.STATE / sync.SCAN_CACHE.name)
        self.assertEqual(sync.Redactor().cached_leaks(scans.hits(SESSION, LOG, LOG_BYTES)), [])  # judged eligible, and kept
        scans.save()
        literals = sync.personal_literals()

        class Wider(sync.Redactor):  # this machine's literal set gains a name the log holds, with the upload still to come
            def __init__(self, at=None):
                redactor.Redactor.__init__(self, ([*literals[0], ("made", "host", re.I, "hostname")], literals[1]), {})
        with mock.patch.object(sync, "Redactor", Wider):
            status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("refusing to upload", err)
        self.assertIn("hostname", err)
        self.assertEqual((self.puts, self.remote_ref("main"), self.remote_tag(head)[0]), ([], base, None))
        self.assertEqual(promotion.publications(sync.services()), {})  # nothing is on record as published

    @cost("tool")
    def test_the_decisions_in_force_are_the_promoted_commits_whatever_the_asking_checkout_holds(self):
        base = self.remote_ref("main")
        head = self.ready()
        literals = sync.personal_literals()
        wider = mock.patch.object(sync, "personal_literals", lambda: ([*literals[0], ("made", "host", re.I, "hostname")], literals[1]))
        wider.start()  # the rules in use remove a name the log holds: the log is refused until a person accepts the finding
        self.addCleanup(wider.stop)
        fid = redactor.finding_id("hostname", "made")
        entry = {"kind": "hostname", "reason": "a made-up word, no host", "authorized_by": "a person", "date": "2026-12-02"}
        # A person accepts it in the checkout the promotion is asked from, and commits nothing: the commit asked for
        # holds no such decision, and what `main` would name is published under the commit's alone.
        sync.save_reviewed({fid: entry})
        sync.record_decisions(sync.REVIEWED.name, {fid: entry})
        self.assertEqual(sync.Redactor().leaks(LOG_BYTES.decode()), [])  # waived for a check of this working copy
        view = self.run_release("--rev", head, "--dry-run")[1]
        self.assertIn("Redaction decisions are read from the commit, whichever checkout asks", view)
        self.assertIn("1 decision(s) in this checkout's files are not in the commit and are not in force for this promotion", view)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("refusing to upload", err)
        self.assertEqual((self.puts, self.remote_ref("main"), self.remote_tag(head)[0]), ([], base, None))
        # Committed and checkpointed, the decision is the commit's. The asking checkout then loses it again (a file
        # put back, a stale workspace), and the promotion of that commit publishes under the commit's all the same.
        self.commit("Accept a made-up word", {str(sync.REVIEWED.relative_to(sync.REPO)): sync.REVIEWED.read_text(),
                                              "lib/tools/default_run.py": "# made up: the range changes what records a passed run\n"})
        accepted = self.checkpointed()
        sync.save_reviewed({})
        self.assertEqual(sync.Redactor().leaks(LOG_BYTES.decode()), ["hostname"])  # raised again in this working copy
        view = self.run_release("--rev", accepted, "--dry-run")[1]
        self.assertIn("its reviewed findings hold 1.", view)
        # The range changes a tool that judges a promotion: said to the person deciding, and no bar.
        self.assertIn("This range changes 1 of the tools that judge a promotion (`lib/tools/default_run.py`)", view)
        self.assertIn("1 decision(s) of the commit are not in this checkout's files, and are in force as the commit holds them", view)
        status, out, err = self.run_release("--rev", accepted)
        self.assertEqual(status, 0, err + out)
        self.assertEqual((len(self.puts), self.remote_ref("main"), self.remote_tag(accepted)[0]), (1, accepted, accepted))
        # A commit that cannot be read gives no decisions and no redactor: never "none", which a second reading could contradict.
        with self.assertRaises(RuntimeError):
            sync.Redactor(at="0" * 39 + "1")
        self.assertIn("could not be read", " ".join(sync.decision_problems("0" * 39 + "1")))

    @cost("tool")
    def test_a_withdrawn_log_is_listed_in_the_receipt_and_given_no_address(self):
        base = self.remote_ref("main")
        head = self.ready()
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=sync.log_url(SESSION, LOG), verified_how="read back through the CDN and hashed")
        promotion.record_publication(sync.services(), SESSION, LOG, "withdrawn", reason="a redaction miss", occurrence="20261202T000000Z-made-up")
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["held"]["trace_logs"], receipt["withdrawn"], self.puts), ({"withdrawn": 1}, [f"{SESSION}/sha256:{LOG}"], []))
        self.assertIsNone(sync.load_manifest(SESSION)["logs"][LOG].get("url"))
        # A clone with nothing but Git reads the same from the tag.
        (promotion.facts_dir(sync.services()) / "publications.jsonl").unlink()
        promotion._PUBLISHED.clear()
        self.assertEqual(promotion.released(sync.services())[SESSION, LOG]["disposition"], "withdrawn")
        self.assertIsNone(sync.load_manifest(SESSION)["logs"][LOG].get("url"))

    # ----- the test gate

    @cost("tool")
    def test_the_gate_is_the_tree_main_will_be_run_when_no_run_covers_it_and_a_skip_is_written_into_the_tag(self):
        base = self.remote_ref("main")
        head = self.ready()
        self.covered, self.suite_passes = None, False
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.default_runs, self.remote_ref("main"), self.remote_tag(head)[0]), (1, 1, base, None))
        self.assertIn("the default run did not pass", err)
        self.assertEqual(self.puts, [f"raw-traces/{SESSION}/{LOG}.jsonl.gz"])  # published once: it is a fact, and stands
        self.suite_passes = True
        status, out, err = self.run_release("--rev", head)
        self.assertEqual((status, self.default_runs, self.remote_ref("main")), (0, 2, head), err)
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["test"]["ran_here"], receipt["test"]["skipped"], len(self.puts)), (True, None, 1))
        self.assertEqual((self.state_of(base, head)["work"]["to_publish"], self.state_of(base, head)["work"]["published"]), (1, 1))  # over both tries
        # The user's word that a promotion goes without a run is in the public record, in words.
        self.commit("A later slice", {"lib/d.txt": "four\n"})
        later = self.checkpointed()
        self.covered = None
        status, _, err = self.run_release("--rev", later, "--skip-tests", "the suite ran between cycles")
        self.assertEqual((status, self.remote_ref("main")), (1, head), "an agent has no such word")
        self.assertIn("only a person", err)
        with mock.patch.object(sync, "person_at_terminal", return_value=True):
            status, _, err = self.run_release("--rev", later, "--skip-tests", "the suite ran between cycles")
        self.assertEqual((status, self.default_runs, self.remote_ref("main")), (0, 2, later), err)
        message = self.remote_tag(later)[1]
        self.assertIn("NOT covered by a default run, as asked: the suite ran between cycles", message)
        self.assertEqual(promotion.read_receipt(message)["test"], {"passed": False, "covering_run": None, "ran_here": False, "skipped": "the suite ran between cycles"})  # skipped is not passed
        self.assertEqual(promotion.read_receipt(message)["base"], head)

    # ----- what cannot be overwritten, and what a lost answer leaves

    @cost("tool")
    def test_killed_after_the_remote_took_the_update_the_next_command_finishes_from_the_remote_and_pushes_nothing(self):
        base = self.remote_ref("main")
        head = self.ready()
        real = promotion.push

        def killed(*args, **kwargs):
            done = real(*args, **kwargs)  # the remote took both refs: the process dies before it can say so
            raise KeyboardInterrupt(f"killed after the push ({done})")
        with mock.patch.object(promotion, "push", killed):
            with self.assertRaises(KeyboardInterrupt):
                self.run_release("--rev", head)
        state = self.state_of(base, head)
        self.assertEqual((self.remote_ref("main"), self.remote_tag(head)[0]), (head, head))
        self.assertNotIn("main", state)  # nothing here records that the push went out
        self.assertEqual(state["pushing"]["commit"], head)
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed again")), \
                mock.patch.object(promotion, "make_tag", side_effect=AssertionError("tagged again")):
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        after = self.state_of(base, head)
        self.assertEqual((after["id"], after["stage"], after["main"]["after"], after["main"]["observed"]), (state["id"], "promoted", head, head))
        self.assertIn("ended before it was recorded", after["main"]["pushed"])
        self.assertEqual(after["tag"], state["tag"])

    @cost("tool")
    def test_another_machines_promotion_of_the_same_commit_is_never_taken_for_this_one(self):
        base = self.remote_ref("main")
        head = self.ready()

        def beaten(s, head, base, tag, tag_object, main_too=True):  # another machine's update lands just before this one's
            other = subprocess.run(["git", "-C", str(self.root), "-c", "user.name=o", "-c", "user.email=o@example.com", "mktag"], capture_output=True,
                                   input=f"object {head}\ntype commit\ntag {tag}\ntagger o <o@example.com> 0 +0000\n\nanother machine's record\n".encode())
            theirs = other.stdout.decode().strip()
            subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{head}:refs/heads/main", f"{theirs}:refs/tags/{tag}"], check=True, capture_output=True)
            raise KeyboardInterrupt("killed as its own push was refused")
        with mock.patch.object(promotion, "push", beaten):
            with self.assertRaises(KeyboardInterrupt):
                self.run_release("--rev", head)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("is another promotion's record", err)
        state = self.state_of(base, head)
        self.assertEqual((state["stage"], "main" in state), ("superseded", False))  # and nothing here says its own push went out
        self.assertIn("another machine's record", self.remote_tag(head)[1])  # theirs, untouched
        status, out, _ = self.run_release("--rev", head)
        self.assertEqual(status, 0)
        self.assertIn("nothing to promote", out)

    @cost("tool")
    def test_a_remote_that_took_main_without_the_tag_is_sent_the_tag_alone(self):
        base = self.remote_ref("main")
        head = self.ready()

        def apart(s, head, base, tag, tag_object, main_too=True):  # a remote that does not take the two together
            subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{head}:refs/heads/main"], check=True, capture_output=True)
            there = promotion.observed(s, tag)
            return False, f"the remote's main is at {there['main'][:12]} and it has no tag {tag}: it took the two apart", there
        with mock.patch.object(promotion, "push", apart):
            status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main"), self.remote_tag(head)[0]), (1, head, None))
        self.assertIn("took the two apart", err)
        # A tag alone is an update of one ref: it asks nothing of the remote that such a remote lacks.
        self.git("config", "receive.advertiseAtomic", "false", repo=self.remote)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_tag(head)[0]), (0, head), err)
        self.assertEqual(self.state_of(base, head)["stage"], "promoted")

    @cost("tool")
    def test_a_remote_that_cannot_take_main_and_the_tag_in_one_update_is_refused_before_anything_is_published(self):
        base = self.remote_ref("main")
        head = self.ready()
        self.assertEqual(promotion.one_update(sync.services(), base)[0], "yes")
        self.git("config", "receive.advertiseAtomic", "false", repo=self.remote)
        self.assertEqual(promotion.one_update(sync.services(), base)[0], "no")
        status, out, err = self.run_release("--rev", head, "--dry-run")
        self.assertEqual(status, 0, err)
        self.assertIn("BLOCKS: origin does not take `main` and the tag in one update", out)
        self.assertIn("1 thing(s) above would block", out)
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed")), \
                mock.patch.object(promotion, "make_tag", side_effect=AssertionError("tagged")):
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("does not take `main` and the tag in one update", err)
        self.assertIn("Nothing was published, tagged or pushed", err)
        # Nothing went out and nothing was begun: no log, no fact of a publication, no tag, no record of a promotion.
        self.assertEqual((self.remote_ref("main"), self.remote_tag(head)[0], self.puts), (base, None, []))
        self.assertEqual((promotion.publications(sync.services()), promotion.state_path(sync.services(), base, head).exists(), self.git("for-each-ref", promotion.TAG_KEPT)),
                         ({}, False, ""))
        # A remote that lets this machine prepare no push at all is refused in the same place, with git's own words.
        self.git("config", "--unset", "receive.advertiseAtomic", repo=self.remote)
        self.git("remote", "set-url", "--push", "origin", str(Path(self.tmp.name) / "no-such-remote"))
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.puts, self.remote_ref("main")), (1, [], base))
        self.assertIn("origin let no push be prepared", err)
        self.assertIn("no-such-remote", err)
        self.git("config", "--unset", "remote.origin.pushurl")
        # A transport that shows nothing of what the remote announces blocks nothing: git refuses such a push itself.
        quiet = subprocess.CompletedProcess([], 0, b"", b"")
        with mock.patch.object(promotion.subprocess, "run", return_value=quiet):
            self.assertEqual(promotion.one_update(sync.services(), base)[0], "unknown")
        # Asked of a remote that can, the same command promotes, and the view says what it was told.
        status, out, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main"), self.remote_tag(head)[0]), (0, head, head), err)
        self.assertIn("One update: origin takes `main` and the tag together or neither (it announces `atomic`)", out)

    @cost("tool")
    def test_a_competing_promotion_and_a_newer_develop_commit_overwrite_nothing(self):
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n"})
        first = self.checkpointed()
        self.commit("Second slice", {"lib/c.txt": "three\n"})
        head = self.checkpointed()
        self.commit("Work that goes on", {"lib/d.txt": "four\n"})
        newer = self.checkpointed()  # develop is past the commit being promoted
        self.covered = PASSED
        # Another promotion moves `main` (to an earlier commit of the same line) between this one's reading and its push.
        tag = promotion.tag_name(head)
        state = {"id": "20261202T000000Z-made-up", "base": base, "commit": head, "tree": self.git("rev-parse", f"{head}^{{tree}}")}
        obj = promotion.make_tag(sync.services(), tag, head, "a made-up record\n")
        subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{first}:refs/heads/main"], check=True, capture_output=True)
        done, how, there = promotion.push(sync.services(), head, base, tag, obj)
        self.assertFalse(done)
        self.assertIn("nothing was changed", how)
        self.assertEqual((there["main"], there["tag"]), (first, None))
        self.assertEqual(self.git("tag", "-l", "promotion-alpha/*"), "")  # a tag the remote did not take has no name here
        self.assertEqual((self.remote_ref("main"), self.remote_tag(head)[0], self.remote_ref("develop")), (first, None, newer))  # both or neither
        # The command itself, started before the other promotion and continued after it, says so and changes nothing.
        promotion.save(sync.services(), promotion.state_path(sync.services(), base, head), {"schema": promotion.STATE_SCHEMA, **state, "stage": "frozen", "started": "2026-12-02T00:00:00Z"})
        status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err + out)
        # It worked the range out again from where `main` was, and moved it forward from there: nothing the other
        # promotion did is lost, and develop is where its own checkpoints left it.
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((receipt["base"], receipt["expected"]["commits"]), (first, 1))
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop")), (head, newer))
        self.assertEqual(self.state_of(first, head)["after"], {"release": "20261202T000000Z-made-up", "its_base": base})
        # A commit that is not on develop, and one `main` is not behind, are refused before anything is read.
        self.commit("Not checkpointed", {"lib/e.txt": "five\n"})
        status, _, err = self.run_release("--rev", "@-")
        self.assertEqual(status, 1)
        self.assertIn("is not on origin's develop", err)
        status, out, _ = self.run_release("--rev", first)
        self.assertEqual(status, 0)
        self.assertIn("already holds", out)
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop")), (head, newer))
        # A line that left `main` behind cannot be promoted over it: `main` is never forced.
        self.jj("new", base, "-m", "A line of its own")
        (self.root / "lib/z.txt").write_text("apart\n")
        self.jj("new")
        apart = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        with mock.patch.object(promotion, "observed", lambda s, tag: {"main": head, "develop": apart, "tag": None, "tag_commit": None}):
            status, _, err = self.run_release("--rev", apart)
        self.assertEqual(status, 1)
        self.assertIn("is not an ancestor of", err)

    @cost("tool")
    def test_a_blocked_cut_names_the_newest_earlier_cut_that_owes_nothing_of_what_is_open(self):
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n"})
        first = self.checkpointed()
        gone = hashlib.sha256(b"a log that is nowhere\n").hexdigest()
        self.commit(f"Second slice\n\nLLM-Trace: {SESSION} sha256:{gone}", {"lib/c.txt": "three\n"})
        self.commit("Third slice", {"lib/d.txt": "four\n"})
        head = self.checkpointed()
        self.covered = PASSED
        status, out, err = self.run_release("--rev", head, "--dry-run")
        self.assertEqual(status, 0, err)
        self.assertIn("1 thing(s) above would block", out)
        self.assertIn(f"An earlier cut is not held up by the missing logs and unverified originals above: `{first[:12]}` (First slice), 2 of the 4 commit(s)", out)
        doc = promotion.inventory(sync.services(), base, head)
        self.assertEqual(promotion.unblocked_cut(doc, {(SESSION, Q(gone))}), (first, 2))
        self.assertIsNone(promotion.unblocked_cut(doc, set()))                 # nothing of that kind is open: there is nothing to route round
        self.assertEqual(promotion.unblocked_cut(doc, {(SESSION, Q(LOG))})[1], 1)  # were the first slice's log missing: only the commit before it
        # A line that forked before the base and was merged later is in the range, and cannot be promoted: `main` is
        # not behind its commits. The cut named holds the base.
        row = lambda commit, parents, trailers=(): {"commit": commit, "parents": parents, "jobs": [], "legacy_trailers": [], "trailers": list(trailers)}
        made_up = {"base": "P", "open": [], "members": {"originals": [], "commits": [
            row("I", ["P"]), row("A", ["I"], [["s", "sha256:x"]]), row("X1", ["O"]), row("X2", ["X1"]), row("M", ["A", "X2"])]}}
        self.assertEqual(promotion.unblocked_cut(made_up, {("s", "sha256:x")}), ("I", 1))
        # An open original that no commit of the range accounts for, or one that is open and not a member (its receipt
        # could not be read): it cannot be said which commits it holds up, and nothing is offered.
        orphan = {**made_up, "open": ["original made-up (job-result, pending)"],
                  "members": {**made_up["members"], "originals": [{"bytes": "open", "job": None, "session": "another"}]}}
        self.assertIsNone(promotion.unblocked_cut(orphan, {("s", "sha256:x")}))
        self.assertIsNone(promotion.unblocked_cut({**made_up, "open": ["original unreadable (named by the result of job j): made up"]}, {("s", "sha256:x")}))
        # The cut it names is promotable as it stands, and the rest waits for a later promotion.
        status, _, err = self.run_release("--rev", first)
        self.assertEqual((status, self.remote_ref("main")), (0, first), err)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main")), (1, first))
        self.assertIn("cannot be published", err)

    # ----- what an independent review of the writer found (2026-12-02), each as the case it would have been

    @cost("tool")
    def test_a_log_withheld_in_a_workspace_is_recorded_as_withdrawn_and_never_published(self):
        base = self.remote_ref("main")
        head = self.ready()
        # Withheld after the commit was made: the mark is in this workspace's manifest and in no commit of the range.
        m = json.loads(sync.manifest_path(SESSION).read_text())
        m["logs"][LOG].update(withdrawn="withheld before publication by a person: it may name a customer", withheldOccurrence="20261202T000000Z-made-up")
        sync.manifest_path(SESSION).write_text(json.dumps(m))
        self.assertEqual(promotion.inventory(sync.services(), base, head)["held"]["traces"], {"pending": 1})  # the commit says nothing of it
        status, out, err = self.run_release("--rev", head, "--dry-run")
        self.assertEqual(status, 0, err)
        self.assertIn("marked withdrawn in a session's manifest in a workspace of this machine", out)
        self.assertEqual(promotion.publications(sync.services()), {})  # a dry run records nothing
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        self.assertEqual((self.puts, receipt["withdrawn"], receipt["held"]["trace_logs"]), ([], [f"{SESSION}/sha256:{LOG}"], {"withdrawn": 1}))
        fact = promotion.publications(sync.services())[SESSION, Q(LOG)]
        self.assertEqual((fact["disposition"], fact["basis"], fact["occurrence"]), ("withdrawn", "inferred", "20261202T000000Z-made-up"))
        self.assertNotIn((SESSION, LOG), promotion.published_urls(sync.services()))

    @cost("tool")
    def test_a_withdrawal_in_the_tree_stands_over_this_machines_fact_of_the_upload_and_a_log_taken_down_is_not_read_as_public(self):
        base = self.remote_ref("main")
        url = sync.log_url(SESSION, LOG)
        self.traced("A slice", {"lib/b.txt": "two\n"})
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        # Another machine withdrew it, and that landed: this machine still holds the fact of its own upload.
        manifest = {"schema": sync.SCHEMA, "session_id": SESSION, "logs": {LOG: {"withdrawn": "a redaction miss", "withheldOccurrence": "20261202T000000Z-" + "0" * 16}}}
        self.commit("The withdrawal, as it landed", {f"llm-dlc/traces/{SESSION}/manifest.json": json.dumps(manifest)})
        self.covered = PASSED
        head = self.checkpointed()
        trace = promotion.inventory(sync.services(), base, head)["members"]["traces"][0]
        self.assertEqual((trace["disposition"], trace["bytes"], trace["evidence"]["basis"]), ("withdrawn", "recorded-absent", "inferred"))
        # `unpublish` with no reason: the latest fact stands, so no reader gives the address back and it is to publish again.
        self.jj("new", base)
        self.traced("Another line", {"lib/c.txt": "three\n"})
        other = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        self.assertEqual(promotion.published_urls(sync.services()), {(SESSION, LOG): url})
        promotion.record_publication(sync.services(), SESSION, LOG, "unpublished", url=url)
        self.assertEqual(promotion.published_urls(sync.services()), {})
        self.assertIsNone(sync.load_manifest(SESSION)["logs"][LOG].get("url"))
        doc = promotion.inventory(sync.services(), base, other, archive=False, test=None)
        self.assertEqual((doc["held"]["traces"], len(doc["open"])), ({"pending": 1}, 1))
        self.assertIn("taken off the CDN", doc["open"][0])

    @cost("tool")
    def test_a_tag_is_a_record_here_only_when_the_remote_took_it_and_its_commit_is_on_main(self):
        base = self.remote_ref("main")
        head = self.ready("Second slice")
        tag = promotion.tag_name(head)
        # A push the remote refuses leaves no tag of that name here, and no intent to finish.
        with mock.patch.object(promotion, "git", lambda s, *a, **k: (subprocess.CompletedProcess(a, 1, b"", b"refused (made up)") if a[0] == "push"
                                                                         else promotion.checkpoint.git(s, *a, **k))):
            status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main"), self.remote_tag(head)[0]), (1, base, None))
        self.assertIn("nothing was changed", err)
        state = self.state_of(base, head)
        self.assertEqual((self.git("tag", "-l", "promotion-alpha/*"), "pushing" in state, state["stage"]), ("", False, "tag made"))
        kept = lambda: self.git("for-each-ref", "--format=%(objectname)", "refs/in-the-loop/")
        self.assertEqual(kept(), state["tag"]["object"])  # held for the next try, under no name a reader of tags looks at
        self.assertEqual(sync.promotion_watermark(), [])  # no promotion is on record: a page says nothing of one
        self.assertEqual((promotion.release_tags(sync.services()), promotion.published_urls(sync.services()) == {(SESSION, LOG): sync.log_url(SESSION, LOG)}), ([], True))
        # A tag someone made on a commit that is not `main`, with a receipt that claims a range: it is not a record.
        forged = {**state["receipt"], "id": state["id"]}
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=o", "-c", "user.email=o@example.com", "tag", "-a", "-m",
                        promotion.tag_message(forged), tag, head], check=True, capture_output=True)
        promotion._PUBLISHED.clear()
        self.assertEqual((promotion.release_tags(sync.services()), promotion.latest(sync.services(), head)), ([], None))
        self.git("tag", "-d", tag)
        # The same command then promotes; the name is given here once the remote holds exactly that object.
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        after = self.state_of(base, head)
        self.assertEqual((self.git("rev-parse", f"refs/tags/{tag}"), kept()), (after["tag"]["object"], ""))
        self.assertEqual(self.git("rev-parse", f"refs/tags/{tag}", repo=self.remote), after["tag"]["object"])
        self.assertEqual([row["commit"] for row in promotion.release_tags(sync.services())], [head])
        # A page rendered from here on says which promotion it knew of, so a reader of a later `main` can tell it is behind.
        self.assertEqual(sync.promotion_watermark(), [("Rendered when `main` was", f"`{head[:12]}`, promotion `{after['id']}`")])
        # A receipt whose id is not of the writer's form names no file: it is not read as one.
        self.assertTrue(promotion.ID_RE.fullmatch(after["id"]))
        self.assertIsNone(promotion.ID_RE.fullmatch("../../made-up"))

    @cost("tool")
    def test_an_archive_that_cannot_be_asked_blocks_instead_of_counting_as_nothing_owed(self):
        base = self.remote_ref("main")
        head = self.ready()
        elsewhere = Path(self.tmp.name) / "a-machine-with-no-journal"
        with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(elsewhere)}):
            status, out, err = self.run_release("--rev", head, "--dry-run")
            self.assertIn("BLOCKS: what the private archive holds of this range cannot be established here", out)
            self.assertIn("1 thing(s) above would block", out)
            status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main"), self.remote_tag(head)[0]), (1, base, None))
        self.assertIn("cannot be established here: this machine has no private archive journal", err)
        self.assertFalse((elsewhere / "journal.sqlite").exists())  # and none was started by sealing the inventory first
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main")), (0, head), err)

    @cost("tool")
    def test_a_promotion_that_landed_is_acknowledged_though_main_has_moved_on_and_one_that_did_not_is_never_finished(self):
        base = self.remote_ref("main")
        self.traced("First slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        self.commit("Work that goes on", {"lib/c.txt": "three\n"})
        newer = self.checkpointed()
        self.covered = PASSED
        real = promotion.push

        def killed(*args, **kwargs):
            real(*args, **kwargs)
            raise KeyboardInterrupt("killed after the push")
        with mock.patch.object(promotion, "push", killed), self.assertRaises(KeyboardInterrupt):
            self.run_release("--rev", head)
        # Before the command is asked again, another machine promotes a later commit: `main` is past this one.
        subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{newer}:refs/heads/main"], check=True, capture_output=True)
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed again")):
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        state = self.state_of(base, head)
        self.assertEqual((state["stage"], state["main"]["after"], state["main"]["observed"]), ("promoted", head, newer))
        self.assertIn("has moved on", state["main"]["since"])
        self.assertTrue((promotion.releases(sync.services()) / state["id"] / "receipt.json").exists())
        # The other way round: a push the remote refused, and `main` reaching the commit by another route afterwards.
        # There is no intent left to finish, and no tag of this promotion is sent after the fact.
        self.commit("A third slice", {"lib/d.txt": "four\n"})
        third = self.checkpointed()
        self.covered = PASSED

        def refused(s, *a, **k):
            return subprocess.CompletedProcess(a, 1, b"", b"refused (made up)") if a[0] == "push" else promotion.checkpoint.git(s, *a, **k)
        with mock.patch.object(promotion, "git", refused):
            self.assertEqual(self.run_release("--rev", third)[0], 1)
        self.assertNotIn("pushing", self.state_of(newer, third))
        subprocess.run(["git", "-C", str(self.root), "push", "-q", "origin", f"{third}:refs/heads/main"], check=True, capture_output=True)
        with mock.patch.object(promotion, "push", side_effect=AssertionError("sent a tag after the fact")):
            status, out, _ = self.run_release("--rev", third)
        self.assertEqual(status, 0)
        self.assertIn("nothing to promote", out)
        self.assertEqual(self.remote_tag(third)[0], None)

    @cost("tool")
    def test_a_second_command_never_writes_over_the_record_of_one_at_work_and_a_record_of_another_promotion_is_refused(self):
        import fcntl
        base = self.remote_ref("main")
        head = self.ready()
        path = promotion.state_path(sync.services(), base, head)
        at_work = {"schema": promotion.STATE_SCHEMA, "id": "20261202T000000Z-" + head[:12], "base": base, "commit": head, "stage": "gate passed",
                   "work": {"published": 1}}
        promotion.save(sync.services(), path, at_work)
        with open(promotion.releases(sync.services()) / "lock", "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("another promotion is at work on this machine", err)
        self.assertEqual(json.loads(path.read_text()), at_work)
        # A file under this promotion's name that says it is another's is not continued, and not written over.
        other = {**at_work, "commit": "0" * 40}
        promotion.save(sync.services(), path, other)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.remote_ref("main"), json.loads(path.read_text())), (1, base, other))
        self.assertIn("is not the record of a promotion of", err)
        # `main` only ever moves forward, whoever calls the push: the lease alone would let it go sideways.
        self.jj("new", base, "-m", "A line of its own")
        (self.root / "lib/z.txt").write_text("apart\n")
        self.jj("new")
        apart = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        done, how, there = promotion.push(sync.services(), base, apart, "promotion-alpha/made-up", "0" * 40)
        self.assertEqual((done, there, self.remote_ref("main")), (False, None, base))
        self.assertIn("only ever moves forward", how)

    @cost("tool")
    def test_a_push_that_landed_after_it_was_given_up_is_this_promotions_and_is_acknowledged(self):
        base = self.remote_ref("main")
        head = self.ready()
        real = promotion.push

        def late(s, head, base, tag, tag_object, main_too=True):
            real(s, head, base, tag, tag_object, main_too)  # the remote takes it, after this command has looked and seen nothing
            return False, "git push did not answer in time", {"main": base, "develop": head, "tag": None, "tag_commit": None}
        with mock.patch.object(promotion, "push", late):
            status, _, err = self.run_release("--rev", head)
        state = self.state_of(base, head)
        self.assertEqual((status, "pushing" in state, self.remote_ref("main")), (1, False, head))
        self.git("update-ref", "refs/remotes/origin/main", base)  # and git did not move this repository's view of the remote
        with mock.patch.object(promotion, "push", side_effect=AssertionError("pushed again")):
            status, out, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        after = self.state_of(base, head)
        self.assertEqual((after["id"], after["stage"], after["tag"]), (state["id"], "promoted", state["tag"]))
        self.assertIn("the remote holds this promotion's tag", after["pushing"]["restored"])
        # The tag is a record here at once: this repository's view of the remote's `main` is what was just observed.
        self.assertEqual((self.git("rev-parse", "refs/remotes/origin/main"), [row["commit"] for row in promotion.release_tags(sync.services())]), (head, [head]))

    @cost("tool")
    def test_a_log_a_person_took_off_the_cdn_is_not_put_back_by_a_promotion_and_a_withdrawal_stands_over_what_follows(self):
        base = self.remote_ref("main")
        head = self.ready()
        url = sync.log_url(SESSION, LOG)
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="read back through the CDN and hashed")
        promotion.record_publication(sync.services(), SESSION, LOG, "unpublished", url=url)  # `unpublish`, with no reason
        status, out, _ = self.run_release("--rev", head, "--dry-run")
        self.assertIn("1 thing(s) above would block", out)
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.puts, self.remote_ref("main")), (1, [], base))
        self.assertIn("a promotion does not put back what a person took down", err)
        # A line cut short by a kill does not take the next record with it.
        with open(promotion.facts_dir(sync.services()) / "publications.jsonl", "a") as f:
            f.write('{"schema": "itl-publication/v1", "session": "cut sh')
        promotion.record_publication(sync.services(), SESSION, LOG, "withdrawn", reason="a redaction miss", occurrence="20261202T000000Z-made-up")
        self.assertEqual(promotion.publications(sync.services())[SESSION, Q(LOG)]["disposition"], "withdrawn")
        # Withdrawn, it stays withdrawn whatever is recorded afterwards: an upload that was under way, a take-down with no reason.
        promotion.record_publication(sync.services(), SESSION, LOG, "unpublished", url=url)
        promotion.record_publication(sync.services(), SESSION, LOG, "public", url=url, verified_how="made up")
        self.assertEqual((promotion.publications(sync.services())[SESSION, Q(LOG)]["disposition"], sync.withdrawn_logs(), promotion.published_urls(sync.services())),
                         ("withdrawn", {(SESSION, LOG)}, {}))
        status, _, err = self.run_release("--rev", head)
        self.assertEqual((status, self.puts), (0, []), err)
        self.assertEqual(promotion.read_receipt(self.remote_tag(head)[1])["withdrawn"], [f"{SESSION}/sha256:{LOG}"])

    # ----- the record, and the readers of both writers

    @cost("tool")
    def test_a_receipt_that_holds_a_credential_or_is_too_large_never_becomes_a_tag(self):
        base = self.remote_ref("main")
        head = self.ready()
        token = "gh" + "p_" + "Vn3" * 12
        real = promotion.public_receipt

        def leaking(*args):
            return {**real(*args), "note": f"pushed with {token}"}
        with mock.patch.object(promotion, "public_receipt", leaking):
            status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("the release's receipt is not one that may be published", err)
        self.assertIn("github-token", err)
        self.assertNotIn(token, err)
        self.assertEqual((self.remote_ref("main"), self.remote_tag(head)[0]), (base, None))
        self.assertEqual(self.git("tag", "-l", "promotion-alpha/*"), "")  # not even here
        # What is bounded is the record apart from its withdrawn logs: those are listed one by one, since a clone knows
        # them from nowhere else, and a range with many of them can still be promoted.
        status, _, err = self.run_release("--rev", head)
        self.assertEqual(status, 0, err)
        receipt = promotion.read_receipt(self.remote_tag(head)[1])
        problems = lambda doc: promotion.receipt_problems(sync.services(), doc, promotion.tag_message(doc))
        self.assertEqual(problems({**receipt, "withdrawn": [f"{SESSION}/sha256:{n:064x}" for n in range(2000)]}), [])
        self.assertIn("apart from its withdrawn logs", problems({**receipt, "repository": "x" * promotion.RECEIPT_MAX})[0])
        self.assertIn("a tag may be", problems({**receipt, "withdrawn": ["x" * 1000] * 5000})[0])

    @cost("tool")
    def test_release_show_reads_an_earlier_writers_summary_from_its_record_commit(self):
        summary = {"schema": promotion_records.SUMMARY_SCHEMA, "kind": "promotion", "id": "20261121T000000Z-made-up",
                   "source": {"commits": 1, "frozen": self.remote_ref("main")}, "evidence": {"trace_logs": {}}}
        path = "llm-dlc/artifacts/2026/11/21/promotion-" + summary["id"] + ".json"
        self.commit("Earlier promotion record", {path: json.dumps(summary)})
        commit = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()
        found = promotion.latest(sync.services(), commit)
        self.assertEqual((found["by"], found["where"], found["record"]), ("summary in the tree", path, summary))

    @cost("tool")
    def test_rendering_is_an_ordinary_change_made_from_what_is_on_record(self):
        base = self.remote_ref("main")
        head = self.ready()
        self.assertEqual(self.run_release("--rev", head)[0], 0)
        self.assertIsNone(json.loads(sync.manifest_path(SESSION).read_text())["logs"][LOG]["url"])  # the promotion wrote no page
        saved, synced = [], []
        with mock.patch.object(sync, "save_manifest", lambda sid, m: (saved.append(sid), sync.manifest_path(sid).write_text(json.dumps(m, indent=2) + "\n"))), \
                mock.patch.object(sync, "cmd_sync", lambda args: synced.append(args)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(sync.run("release", ["render"]), 0)
        self.assertEqual((saved, synced), ([SESSION], [[]]))
        self.assertEqual(json.loads(sync.manifest_path(SESSION).read_text())["logs"][LOG]["url"], sync.log_url(SESSION, LOG))
        ident = self.state_of(base, head)["id"]
        summary = json.loads((self.root / f"llm-dlc/artifacts/{ident[:4]}/{ident[4:6]}/{ident[6:8]}/release-{ident}.json").read_text())
        self.assertEqual((summary["kind"], summary["stage"], summary["source"]["frozen"], summary["source"]["tag"]),
                         ("release", "alpha", head, promotion.tag_name(head)))
        self.assertEqual(promotion_records.summary_problems(summary, 1), [])
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop")), (head, head))  # rendering moved nothing


if __name__ == "__main__":
    unittest.main()
