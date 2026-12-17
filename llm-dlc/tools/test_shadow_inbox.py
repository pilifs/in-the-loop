"""Only the immutable SQLite row is a side effect in this rehearsal."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from loop_review import bundle, digest, encode, engine, files, outbox, shadow_inbox as shadow
from test_loop_review import history


def fixture():
    report = outbox._generated()
    bindings = {r["id"]: ("delivery/" + str(i), 1, digest(encode([i]))) for i, r in enumerate(report["rows"])}
    return report, bindings


class ShadowInbox(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "inbox.db"
        self.store = shadow.Inbox.create(self.path)
        self.report, self.bindings = fixture()
        self.original = shadow.bind(self.report, "desk", self.bindings)

    def finish(self, review, generation):
        for _ in range(3 * len(review.rows) + 1):
            if self.store.step(review, generation) == "complete":
                return self.store.inspect(review)
        self.fail("shadow journal made no progress")

    def test_restart_after_visibility_then_revise_and_rebatch(self):
        plan = self.original
        owner = self.store.grant(plan, expected=0)
        self.assertEqual(self.store.step(plan, owner), "issued")
        self.store.step(plan, owner)  # Discard the reply after the write.
        self.store = shadow.Inbox(self.path)
        snapshot = self.store.inspect(plan)
        self.assertEqual((snapshot["acknowledged"], snapshot["visible"], snapshot["missing"]), (0, 16, 0))
        new = self.store.grant(plan, expected=owner)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.store.grant(plan, expected=owner)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.store.step(plan, owner)
        self.assertEqual(self.store.step(plan, new), "acknowledged")
        complete = self.finish(plan, new)
        self.assertEqual(complete["acknowledged"], 81)
        self.assertEqual(complete["rows"][0]["receipt"]["generation"], owner)

        self.report["rows"][-1]["delivery"]["after"] = True
        changed = shadow.bind(self.report, "desk", self.bindings, batch=64)
        proposal = self.store.inspect(changed)
        self.assertEqual(proposal["counts"], {"recorded": 80, "conflict": 1})
        self.assertEqual(proposal["visible"], 0)
        for old, row in zip(complete["rows"], proposal["rows"], strict=True):
            self.assertNotEqual(old["audit"], row["audit"])
            self.assertEqual(old["key"], row["key"])
            self.assertFalse(row["issued"])
        writer = self.store.grant(changed, expected=new)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.store.step(plan, new)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.store.step(changed, writer)
        self.assertEqual(self.store.inspect(changed)["pending"], 0)
        job = self.report["rows"][-1]["id"]
        occurrence, _, notice = self.bindings[job]
        self.bindings[job] = (occurrence, 2, notice)
        revised = shadow.bind(self.report, "desk", self.bindings, batch=64)
        with self.assertRaisesRegex(ValueError, "different plan"):
            self.store.step(revised, writer)
        active = self.store.grant(revised, expected=writer)
        self.assertEqual(self.store.step(revised, active), "issued")
        self.assertEqual(self.store.inspect(revised)["visible"], 64)
        self.assertEqual(self.store.step(revised, active), "acknowledged")
        result = self.finish(revised, active)
        self.assertEqual(result["acknowledged"], 81)
        self.assertEqual([r["receipt"] for r in result["rows"][:80]], [r["receipt"] for r in complete["rows"][:80]])
        self.assertEqual(result["rows"][-1]["receipt"]["generation"], active)
        self.assertEqual(self.store.inspect(shadow.bind(self.report, "another", self.bindings))["counts"], {"absent": 81})
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM actions").fetchone(), (82,))
            db.execute("DELETE FROM actions WHERE effect=?", (result["rows"][0]["key"],))
        with self.assertRaisesRegex(ValueError, "missing"):
            self.store.inspect(revised)

    def test_opened_occurrences_survive_resealing_and_renumbering(self):
        h = history()
        h["jobs"][0]["attempt"] = "one.001.sample"
        inbox = {"one": dict(otherAttention=0, conflicts=0, notificationSha256=digest(b"notice"))}
        def package(alias):
            base = files.review(h, digest(encode(h)), dict(engine.DEFAULT, warning=5))
            signed, private = bundle.seal(h, base, inbox)
            opened = bundle.disclose(signed, private, h, alias)
            pin = digest(bytes.fromhex(signed["body"]["publisher"]))
            return signed, [opened], dict(publisher=pin, destination="desk")
        a, data, options = package("job-000001")
        first = shadow.opened(a, data, **options)
        self.finish(first, self.store.grant(first, expected=0))
        h["jobs"].insert(0, dict(id="earlier", gap="missing receipt"))
        b, openings, other = package("job-000002")
        second = shadow.opened(b, openings, **other)
        self.assertNotEqual(first.pin, second.pin)
        self.assertEqual(self.store.inspect(second)["counts"], {"recorded": 1})
        self.assertEqual(second.excluded, 1)
        base, _ = bundle.inspect(b)
        child = files.review(b["history"], base["historySha256"], dict(base["policy"], keepJobs=["job-000002"]), base)
        proposal = shadow.opened(b, openings, proposal=files.receipt(child), **other)
        self.assertEqual(self.store.inspect(proposal)["counts"], {"conflict": 1})
        key = proposal.rows[0][2].occurrence
        new = shadow.opened(b, openings, proposal=files.receipt(child), versions={key: 2}, **other)
        self.assertEqual(self.store.inspect(new)["counts"], {"absent": 1})
        for bad in ([], data, openings * 2):
            with self.assertRaises(ValueError):
                shadow.opened(b, bad, **other)
        with self.assertRaisesRegex(ValueError, "publisher"):
            shadow.opened(b, openings, **options)
        with self.assertRaisesRegex(ValueError, "unknown occurrence"):
            shadow.opened(b, openings, versions={"job-000002": 2}, **other)
        with self.assertRaisesRegex(ValueError, "publisher"):
            shadow.opened(b, openings, publisher=None, destination="desk")

    def test_stable_keys_refuse_alias_collisions_stale_versions_and_invalid_history(self):
        report = deepcopy(self.report)
        bindings = self.bindings.copy()
        first, second = list(bindings)[:2]
        for fault in ({second: bindings[first]}, {first: ("job", False, "b" * 64)}, {first: ("job", 4, "short")}):
            with self.assertRaises(ValueError):
                shadow.bind(report, "desk", bindings | fault)
        for k, (occurrence, _, notice) in bindings.items():
            bindings[k] = occurrence, 3, notice
        newest = shadow.bind(report, "desk", bindings, batch=64)
        self.finish(newest, self.store.grant(newest, expected=0))
        self.assertEqual(self.store.inspect(self.original)["counts"], {"superseded": 81})
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.store.step(self.original, self.store.grant(self.original, expected=1))
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("DELETE FROM events WHERE position=4")
        with self.assertRaisesRegex(ValueError, "head"):
            self.store.inspect(newest)
        with self.assertRaises(FileExistsError):
            shadow.Inbox.create(self.path)
        with self.assertRaises(sqlite3.OperationalError):
            shadow.Inbox(self.path.with_suffix(".absent")).inspect(newest)


    def test_change_before_the_worker_writes_cannot_repurpose_an_issued_key(self):
        first = self.store.grant(self.original, expected=0)
        self.store.step(self.original, first)
        self.report["rows"][0]["delivery"]["after"] = True
        revision = shadow.bind(self.report, "desk", self.bindings, batch=7)
        before = self.store.inspect(revision)
        self.assertEqual(before["counts"], {"conflict": 1, "reserved": 15, "absent": 65})
        owner = self.store.grant(revision, expected=first)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.store.step(revision, owner)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.store.step(self.original, first)
        self.assertEqual(self.store.inspect(self.original)["visible"], 0)
        self.assertEqual(self.store.inspect(revision)["head"], before["head"])
