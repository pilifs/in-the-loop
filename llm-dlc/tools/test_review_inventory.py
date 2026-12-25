"""Only synthetic policy inputs and disposable checkouts. No provider or archive is involved."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from factory import run
from factory.commands import redaction
from factory.older import sync
from factory.older.sync_commands import inventory
import held_results
import promotion
import redaction_rules as rules
import redactor
import review_index as index


KIND = "public-ip"
VALUE = "203.0." + "113." + "77"
KEY = hashlib.sha256(b"made up per-test material").digest()


def text(word):
    return (json.dumps({"text": word}) + "\n").encode()


class Inventory(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root, self.state = temp / "work", temp / "state/llm-traces"
        self.root.mkdir()
        self.state.mkdir(parents=True)
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state.parent)}))
        self.path = index.file(self.root, self.state)
        self.fid = rules.finding_id(KIND, VALUE, KEY)
        self.mark = rules.marker(KIND, self.fid)
        self.sid = "same-prefix-12345-session-a"
        self.peer = self.sid[:-1] + "b"
        self.known = {self.fid: {"kind": KIND, "value": VALUE}}
        self.docs, self.logs, self.receipts, self.served, self.cold = {}, {}, {}, ({}, {}), []
        self.policy = self.rules()
        self.metadata = lambda sid: self.root / (sid + ".md")
        self.enterContext(mock.patch.object(redaction, "ROOT", self.root))
        self.enterContext(mock.patch.object(promotion, "publications", return_value=self.receipts))
        self.enterContext(mock.patch.multiple(sync, REPO=self.root, STATE=self.state, TRACES=self.root / "traces",
            FINDINGS_CACHE=self.state / "synthetic", Redactor=lambda: self.policy, finding_key=lambda: KEY,
            finding_key_kept=lambda: True, load_findings_cache=lambda: self.known, session_transcripts=lambda: [],
            all_manifests=lambda: self.docs, older_than_stamp=lambda p: False, summary_path=self.metadata,
            publication_maps=lambda: self.served, preview_caches=self.caches, person_at_terminal=lambda: True,
            load_log=lambda sid, sha: self.logs[sid, sha], full_audit=lambda a: False))

    def rules(self, approved=(), key=KEY):
        return redactor.Redactor(([], "fixture"), {}, (key.hex(), list(approved), []))

    def caches(self, policy, full):
        self.cold.append(full)
        checks = mock.Mock()
        checks.snapshot.side_effect = lambda path: (sync.sha256(b := path.read_bytes()), len(b), b, None)
        return redactor.ScanCache(policy, None), checks, None

    def log(self, sid, data, **fields):
        sha = sync.sha256(data)
        self.logs[sid, sha] = data
        path = sync.log_path(sid, sha)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.docs.setdefault(sid, {"logs": {}})["logs"][sha] = fields
        return sha

    def command(self, *args, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            result = sync.cmd_review(list(args))
        self.assertEqual(result, code, output.getvalue())
        return output.getvalue()

    def factory(self, *args, code=0):
        out = []
        result = run.run(["redaction", *args, "--json"], out=out.append, err=out.append)
        self.assertEqual(result, code, out)
        self.assertNotIn(VALUE, str(out))
        self.assertNotIn(self.sid, str(out))
        return json.loads(out[-1])

    def test_scanner_parity_repeated_snapshots_rewrite_and_masked_context(self):
        a = text("one " + self.mark)
        first = self.log(self.sid, a)
        self.log(self.sid, a + text(self.mark))
        self.log(self.peer, text("rewrite " + self.mark))
        self.metadata(self.peer).write_bytes(text(VALUE))
        targets = list(sync.scan_targets(self.policy, False, None, self.caches(self.policy, False)[1]))
        self.command("refresh", "--full")
        self.assertTrue(self.cold[-1])
        data = self.factory("list", "--all", "--state", "masked")["review"]
        self.assertEqual((data["coverage"]["targets"], data["count"]), (len(targets), 1))
        item, = data["items"]
        self.assertEqual((item["sessions"], item["snapshots"], item["targets"]), (2, 3, 4))
        self.assertEqual(item["observed"], ["masked", "warning"])
        self.assertEqual(self.factory("show", self.fid[:16])["items"], [item])
        with mock.patch("builtins.input", return_value=self.sid):
            self.assertIn(item["id"], self.command("inspect", "--session", "--digest", first))
        view = self.command("inspect", item["id"], "--contexts", "3")
        self.assertIn("rewrite", view)
        self.assertNotIn(VALUE, view)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        for part in (VALUE, redactor._mask(VALUE), "rewrite", "one "):
            self.assertNotIn(part.encode(), self.path.read_bytes())
        self.command("refresh")
        self.assertEqual(self.factory("show", item["id"])["items"][0]["first"], item["first"])
        self.assertEqual(self.factory("list", "--due", "--limit", "1")["review"]["count"], 1)
        self.assertEqual(self.factory("list", "--all", "--kind", "email")["review"]["count"], 0)

    def test_policy_delivery_missing_sources_and_new_key_do_not_relabel_an_old_copy(self):
        named = self.log(self.sid, text(self.mark))
        self.command("refresh")
        self.policy = self.rules([(KIND, VALUE)])
        self.command("refresh")
        self.assertIn("restoration eligible", self.factory("show", "R1")["items"][0]["policy"])
        self.docs[self.sid]["logs"][named]["url"] = "historical"
        other = "b" * 64
        self.served = ({(self.sid, other): "receipt"}, {(self.sid, named): other})
        self.command("refresh")
        old = self.factory("show", "R1")["items"][0]
        self.assertTrue(old["historical"])
        self.assertEqual(old["delivery"], ["resealed"])
        with index.connect(self.path) as db:
            saved, = index.references(db, 1)
            self.assertEqual((saved["digest"], saved["served"]), (named, other))
        self.receipts[self.sid, "sha256:" + named] = dict(disposition="withdrawn")
        self.known.clear()
        self.policy = self.rules(key=hashlib.sha256(b"second").digest())
        self.log(self.peer, text(self.mark))
        with mock.patch.object(sync, "finding_key_id", return_value="another"):
            self.command("refresh")
        self.assertEqual(self.factory("show", "R1")["items"][0]["delivery"], ["withdrawn"])
        self.assertEqual(self.factory("show", "R2")["items"][0]["policy"], ["unresolved"])
        self.factory("show", self.fid[:16], code=1)

    def test_ambiguity_stays_unresolved_even_for_an_approved_prefix_and_errors_use_opaque_names(self):
        address = "someone" + "@" + "corp.test"
        self.log(self.sid, text(self.mark) + text(address))
        self.policy = self.rules([(KIND, VALUE)])
        second = self.fid[:16] + "0" * 16
        with mock.patch.object(sync, "review_names", return_value=[(KIND, second)]):
            self.command("refresh")
        self.assertEqual(self.factory("show", self.fid[:16])["items"][0]["policy"], ["unresolved"])
        errors = self.factory("list", "--state", "error")["review"]
        self.assertEqual(errors["count"], 1)
        raw = self.path.read_bytes()
        self.assertNotIn(rules.unkeyed_id("email", address).encode(), raw)
        self.assertNotIn(address.encode(), raw)

    def test_refresh_is_atomic_and_a_broken_store_does_not_hide_holds(self):
        self.log(self.sid, text(self.mark))
        self.command("refresh")
        old = self.factory("show", "R1")
        self.log(self.peer, text("later " + self.mark))
        with mock.patch.object(index, "_summary", side_effect=RuntimeError("interrupted")):
            self.command("refresh", code=1)
        self.assertEqual(self.factory("show", "R1"), old)
        (self.root / "made/up").mkdir(parents=True)
        held_results.add(self.root, "made/up", "private reason", by="fixture", sessions=[self.sid])
        self.command("refresh")
        self.assertNotIn(self.sid.encode(), self.path.read_bytes())
        with mock.patch("builtins.input", return_value=self.sid):
            self.assertIn("H1", self.command("inspect", "--session"))
        for content in (b"broken", None):
            if content:
                self.path.write_bytes(content)
            else:
                self.path.unlink()
            data = self.factory("list")
            self.assertEqual(data["holds"][0]["id"], "H1")
            self.assertIn("problem", data["review"])
        self.assertFalse(self.path.exists())

    def test_ten_lookups_in_a_thousand_targets_do_not_walk_or_open_unrelated_evidence(self):
        targets = []
        self.known.clear()
        for i in range(1000):
            fid, sid = f"{i:08x}" + "a" * 24, str(i)
            data = text(rules.marker(KIND, fid))
            sha = sync.sha256(data)
            self.logs[sid, sha] = data
            targets.append((sid, sid, sha, data, len(data), "log"))
        with mock.patch.object(sync, "scan_targets", return_value=iter(targets)) as walk, \
                mock.patch.object(sync, "review_names", return_value=[(KIND, f"{i:08x}" + "a" * 24) for i in range(999)]):
            self.command("refresh")
            walk.assert_called_once()
        with mock.patch.object(sync, "scan_targets", side_effect=AssertionError) as walk, \
                mock.patch.object(sync, "load_log", wraps=sync.load_log) as opened, \
                mock.patch.object(sync, "load_findings_cache", side_effect=AssertionError) as cache:
            for i in range(10):
                item, = self.factory("show", f"{i:08x}" + "a" * 8)["items"]
                self.assertEqual(item["id"], f"R{i + 1}")
            opened.assert_not_called()
            for i in range(10):
                self.assertNotIn("unavailable", self.command("inspect", f"R{i + 1}"))
            self.assertEqual([call.args[0] for call in opened.call_args_list], [str(i) for i in range(10)])
            walk.assert_not_called()
            cache.assert_not_called()

    def test_context_rejects_changed_bytes_and_non_terminal_inspection(self):
        sha = self.log(self.sid, text(self.mark))
        self.command("refresh")
        self.logs[self.sid, sha] = text("changed " + self.mark)
        self.assertIn("unavailable", self.command("inspect", "R1"))
        with mock.patch.object(sync, "person_at_terminal", return_value=False), mock.patch("builtins.input") as ask:
            self.command("inspect", "--session", code=1)
            ask.assert_not_called()

    def test_newest_scope_drives_attention_and_damaged_evidence_does_not_hide_a_healthy_target(self):
        first = self.log(self.sid, text(self.mark))
        self.command("refresh")
        peer = self.root.parent / "other"
        (peer / ".jj").mkdir(parents=True)
        (peer / ".jj/repo").write_text(str(self.root / ".jj/repo"))
        self.assertEqual(index.file(peer, self.state), self.path)
        sync.log_path(self.sid, first).write_bytes(b"damaged")
        self.log(self.sid, text("later " + self.mark))
        with mock.patch.object(redaction, "ROOT", peer), mock.patch.object(sync, "REPO", peer):
            self.assertTrue(self.factory("show", "R1")["coverage"]["stale"])
            self.command("refresh")
            updated = self.factory("show", self.fid[:16])
            self.assertEqual(updated["coverage"]["omissions"], {"damaged": 1})
            self.assertEqual(updated["items"][0]["id"], "R1")
            self.assertFalse(updated["items"][0]["due"])
        self.docs[self.sid]["logs"][first].update(withdrawn=True, withheldOccurrence="synthetic")
        with mock.patch.object(sync, "older_than_stamp", return_value=True):
            self.command("refresh", "--full")
        data = self.factory("show", "R1")
        self.assertEqual(data["coverage"]["workspaces"], 2)
        self.assertEqual(data["coverage"]["omissions"], {"withheld": 1, "older": 1})
        self.assertIn("withheld", data["items"][0]["delivery"])
        self.assertFalse(data["items"][0]["due"])
        (self.state / "facts").mkdir()
        (self.state / "facts/publications.jsonl").write_bytes(b"")
        self.assertTrue(self.factory("show", "R1")["coverage"]["stale"])

    def test_another_workspaces_older_warning_stays_findable_without_changing_the_due_count(self):
        peer = self.root.parent / "second"
        (peer / ".jj").mkdir(parents=True)
        (peer / ".jj/repo").write_text(str(self.root / ".jj/repo"))
        self.log(self.sid, text(VALUE))
        self.command("refresh")
        self.docs.clear()
        with mock.patch.object(sync, "REPO", peer):
            self.command("refresh")
        self.assertEqual(self.factory("list", "--due")["review"]["count"], 0)
        self.assertEqual(self.factory("list")["review"]["earlier"], 1)
        saved, = self.factory("list", "--all", "--state", "check")["review"]["items"]
        self.assertTrue(saved["earlierCheck"])
        self.factory("list", "--state", "invalid", code=2)

    def test_hold_and_withdrawal_after_refresh_prevent_a_context_read(self):
        sha = self.log(self.sid, text(self.mark))
        self.command("refresh")
        with mock.patch.object(sync, "load_log", side_effect=AssertionError) as opened:
            self.receipts[self.sid, "sha256:" + sha] = dict(disposition="withdrawn")
            self.assertIn("unavailable", self.command("inspect", "R1"))
            self.receipts.clear()
            (self.root / "made/up").mkdir(parents=True)
            held_results.add(self.root, "made/up", "private reason", by="fixture", sessions=[self.sid])
            self.assertIn("unavailable", self.command("inspect", "R1"))
            opened.assert_not_called()

    def test_withheld_copy_limit_and_future_database_version(self):
        sha = self.log(self.sid, text(self.mark) + text("someone" + "@" + "corp.test"))
        self.command("refresh")
        view = self.factory("list", "--all", "--limit", "1")["review"]
        self.assertEqual((len(view["items"]), view["count"]), (1, 2))
        self.docs[self.sid]["logs"][sha].update(withdrawn=True, withheldOccurrence="synthetic")
        self.command("refresh")
        with mock.patch.object(sync, "load_log", side_effect=AssertionError) as opened:
            self.assertIn("unavailable", self.command("inspect", "R1"))
            opened.assert_not_called()
        with contextlib.closing(sqlite3.connect(self.path)) as db:
            db.execute("PRAGMA user_version=500")
        before = self.path.read_bytes()
        self.command("refresh", code=1)
        self.assertEqual(self.path.read_bytes(), before)
