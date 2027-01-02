"""Guards for the private single-stream exercise. No existing backup or source is opened."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from threading import RLock
from unittest.mock import patch
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import encoded, key
from factory.services import session_capture as capture, session_owner as owners, session_stream_repair as repair
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Recovery(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(capture.TABLES + owners.OWNER)
        self.db.execute("INSERT INTO owner VALUES(1,'repo','fixture',1,1,0,NULL,'{}')")
        self.db.commit()

    def test_external_pin_changes_with_every_authority_and_range_fact(self):
        e = repair.Evidence("repo", "stream", 1, "before", "cut", 10, 17, "full", "native",
                            dict(seq=7, digest="prefix"), "policy", "custody")
        pin = e.pin("snapshot")
        self.assertNotEqual(e.pin("other"), pin)
        for name, value in vars(e).items():
            different = value + 1 if isinstance(value, int) else "other"
            with self.subTest(field=name):
                self.assertNotEqual(replace(e, **{name:different}).pin("snapshot"), pin)
        self.assertEqual(e.summary(), dict(firstEvent=6, lastEvent=7, start=10, end=17, missingBytes=7, generation=1))

    def test_reconstruct_prior_chain_by_exact_name_digest_length_and_order(self):
        digest = lambda raw: sha256(raw).hexdigest()
        first = self.db.execute("INSERT INTO originals VALUES('alpha',1,?,NULL,?)", (digest(b"a"),b"a")).lastrowid
        second = self.db.execute("INSERT INTO originals VALUES('alpha',2,?,?,?)",
                                 (digest(b"ab"), first, b"b")).lastrowid
        read = lambda: repair._original(self.db, "alpha", digest(b"ab"), 2)
        self.assertEqual(read(), (second,b"ab"))
        self.db.commit()
        for query in ("UPDATE originals SET name='beta' WHERE rowid=1",
                      "UPDATE originals SET suffix=x'62' WHERE rowid=1",
                      "UPDATE originals SET size=2 WHERE rowid=1",
                      "UPDATE originals SET prior=2 WHERE rowid=2"):
            with self.subTest(fault=query), self.assertRaises(owners.Refused):
                with self.db:
                    self.db.execute(query)
                    read()
            self.assertEqual(read(), (second,b"ab"))

    def test_fingerprint_preserves_open_work_and_excludes_only_lease_turnover(self):
        initial = repair._rows(self.db)
        self.db.execute("UPDATE owner SET generation=generation+1, until=10")
        self.assertEqual(repair._rows(self.db), initial)
        self.db.commit()
        for query in ("INSERT INTO owed VALUES('alpha',2,'missing')",
                      "INSERT INTO outbox VALUES('event','{}',0)",
                      "INSERT INTO active VALUES('alpha',1)",
                      "UPDATE owner SET seq=seq+1"):
            self.db.execute(query)
            self.assertNotEqual(repair._rows(self.db), initial)
            self.db.rollback()
        self.assertEqual(repair._rows(self.db), initial)

    def test_interruption_rolls_back_every_row_and_a_replay_never_replaces_a_cut(self):
        raw, suffix = b"old", b"-next"
        old, after = sha256(raw).hexdigest(), sha256(raw + suffix).hexdigest()
        db = self.db
        with db:
            first = db.execute("INSERT INTO originals VALUES('alpha',3,?,NULL,?)", (old, raw)).lastrowid
            db.execute("INSERT INTO inputs VALUES('alpha','main','main',3,?,'prior')", (old,))
            db.execute("INSERT INTO owed VALUES('other',4,'pending')")
            db.execute("INSERT INTO outbox VALUES('initial','{}',1)")
        previous = dict(name="alpha", session="main", scanner="scanner", generation=1)
        owner = SimpleNamespace(db=db, generation=1)
        events = [dict(id="observation"), dict(id="cut")]
        evidence = repair.Evidence("repo", "stream", 1, "prior", "cut", 3, 8, after, "descriptor",
                                   dict(seq=3, digest="position"), "policy", "custody")
        seal = repair.Seal("repo", "main", "stream", 1, "source", 8, "prior", "observation", "cut",
                           "normalizer", "redaction", "decisions", 8, after)
        def write():
            repair._store(owner, previous, seal, events, first, suffix, evidence)
        initial = repair._rows(db)
        with self.assertRaises(InterruptedError), db:
            write()
            raise InterruptedError
        self.assertEqual(repair._rows(db), initial)
        with db:
            write()
        self.assertEqual(repair._original(db, "alpha", after, 8)[1], raw + suffix)
        self.assertEqual(repair._original(db, "alpha", old, 3)[1], raw)
        self.assertEqual(list(map(tuple, db.execute("SELECT * FROM owed"))), [("other",4,"pending")])
        self.assertEqual(list(map(tuple, db.execute("SELECT id,sent FROM outbox ORDER BY rowid"))),
                         [("initial",1), ("observation",1), ("cut",1)])
        committed = repair._rows(db)
        with self.assertRaises(sqlite3.IntegrityError), db:
            write()
        self.assertEqual(repair._rows(db), committed)

    def test_sql_generation_fence_is_not_an_incomplete_evidence_error(self):
        owner = object.__new__(owners.Owner)
        owner.db, owner.generation, owner._fenced = self.db, 1, set()
        owner._fence()
        with self.db:
            self.db.execute("UPDATE owner SET generation=2")
        def stale(*args):
            with self.db:
                self.db.execute("INSERT INTO owed VALUES('hidden',1,'missing')")
        with patch.object(repair, "_recover", stale), self.assertRaises(owners.Fenced):
            repair._checked(owner, None, None, None, None)
        self.assertFalse(self.db.execute("SELECT 1 FROM owed").fetchone())
        with patch.object(repair, "_recover", side_effect=sqlite3.OperationalError()):
            with self.assertRaisesRegex(owners.Refused, "incomplete-evidence"):
                repair._checked(owner, None, None, None, None)

    def test_transaction_checks_policy_editions_missing_from_local_custody(self):
        view = SimpleNamespace(events={"row":{"kind":"CutSealed","data":{"decisions":"earlier"}}})
        prefix = SimpleNamespace(view=view)
        owner = SimpleNamespace(db=self.db, policies=["current"], journal=SimpleNamespace(read=lambda:prefix),
                                current=lambda:SimpleNamespace(policy=SimpleNamespace(edition="current")))
        with self.assertRaisesRegex(owners.Refused, "policy-history"):
            repair._prefix(owner)
        owner.policies = ["earlier", "current"]
        self.assertIs(repair._prefix(owner), prefix)

    def test_snapshot_path_and_producer_types_fail_closed(self):
        with tempfile.TemporaryDirectory() as top:
            folder = Path(top).resolve()
            owner = SimpleNamespace(top=folder / "machine", lock=RLock(), guard=lambda:None, _ahead={"cut"})
            name = key("manifest")
            self.assertEqual(repair._snapshot(owner, [str(folder / "keeper"), name]), (folder / "keeper", name))
            for invalid in (None, "xx", (None, name), (top, name), [folder / "keeper", None]):
                with self.assertRaisesRegex(owners.Refused, "wrong-snapshot"):
                    repair._snapshot(owner, invalid)
            for invalid in (None, [], 1, ["main"], ""):
                with self.assertRaisesRegex(owners.Refused, "requires-independent-producer"):
                    owners.Owner.capture_independent(owner, invalid)

    def test_missing_child_and_unknown_alias_cannot_make_a_joint_group_independent(self):
        self.db.execute("INSERT INTO names VALUES(?,?)", (encoded(("stream","child")), "opaque"))
        self.db.execute("INSERT INTO inputs VALUES('child','parent','child',1,'digest','cut')")
        fake = SimpleNamespace(db=self.db, _ahead={"opaque"})
        guard = lambda sessions, names: owners.Owner._check_members(fake, sessions, names)
        guard({"other"}, {"other"})
        for sessions, names in [({"parent","other"},{"other"}), ({"other"},{"child","other"})]:
            with self.assertRaisesRegex(owners.Refused, "stream-ahead"):
                guard(sessions, names)
        fake._ahead.add("unknown")
        with self.assertRaisesRegex(owners.Refused, "unknown-stream"):
            guard({"other"}, {"other"})


@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "requires local fixture programs")
class Siblings(unittest.TestCase):
    @cost("tool")
    def test_surviving_stream_progresses_without_losing_the_refusal_on_reopen(self):
        # The child creates, restores and reopens a real disposable owner. Allow
        # twice the 9.5 s observed under load, rounded up, for the whole exercise.
        done = subprocess.run([sys.executable, "-B", "-m", "factory.session_stream_repair_example", "siblings"],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True, timeout=20, check=True)
        result = json.loads(done.stdout)
        self.assertEqual((result["healthy"], result["incomplete"], result["unsent"]), (1,1,0))
        self.assertEqual((result["joint"],result["missingMember"]), ("blocked","blocked"))
        self.assertEqual(result["initial"], result["reopened"])
        self.assertEqual(result["reopened"], "journal-ahead")
        self.assertFalse(result["authorized"])
