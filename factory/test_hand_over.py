"""Handing follow-up work to itl, taking it back, and restoring itl's journal. All of it on a stand-in repository with the real writer, the
real maintenance pass and the real box, and with folders for the private archive and the remote."""
from collections import Counter
import contextlib
from datetime import datetime, timedelta, timezone
import io
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.landing import writer_effects, writer_outputs  # noqa: E402
from factory.landing.commit_writer import LINE, WriterError  # noqa: E402
from factory.older import sync  # noqa: E402
from factory.services import dark_box, dark_run, effects  # noqa: E402
sys.path += [str(ROOT / "engine/python"), str(ROOT / "lib/tools"), str(ROOT / "llm-dlc/tools")]
import artifacts  # noqa: E402
from factory.test_dark_run import able  # noqa: E402
from test_writer_workflows import Outage  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FINDINGS = "verification/findings.md"


@unittest.skipUnless(able(), "needs itl and bwrap")
class Practice(unittest.TestCase):
    def setUp(self):
        self.host = Outage(self, baseline_files={FINDINGS: "# Findings\n\n## VF-001: The first one\n"}, checkpoint_baseline=False)
        self.writer, self.root, self.last = self.host.authority, self.host.root, self.host.base
        # Without a folder of its own this would replace the journal of the real dark run.
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root.parent / "state")}))
        self.enterContext(mock.patch.object(dark_box, "REPO", self.root))
        self.side, self.did = None, Counter()    # which side has really done something, and how often
        self.count(artifacts.Archive, "upload", "uploads", lambda _, only=(), **__: len(only))
        self.count(writer_outputs, "publish", "numbers", lambda *asked, projection, **__: projection == "finding-numbers" and bool(asked[4]))

    def count(self, place, name: str, work: str, counts) -> None:
        real = getattr(place, name)

        def counted(*args, **options):
            if n := int(counts(*args, **options)):
                self.did[work, self.side] += n
            return real(*args, **options)
        self.enterContext(mock.patch.object(place, name, counted))

    def older(self) -> list:
        """One pass of the maintenance service, also for what it would only try again later. What it still waits for afterwards."""
        self.side = "older"
        with self.writer.ledger() as ledger:
            ledger.db.execute("UPDATE deliveries SET due = 0 WHERE state = 'retry'")
        writer_effects.maintenance(sync.services(), self.writer)
        with self.writer.ledger() as ledger:
            return [row[0] for row in ledger.db.execute("SELECT consumer FROM deliveries WHERE state = 'retry'")]

    def itl(self) -> dict:
        """One pass of the dark run. For each kind of work whether itl does it, and how much is open."""
        self.side = "itl"
        with mock.patch("sys.stderr"):
            dark_run.main()
        status = dark_run.known()
        self.assertEqual((status.get("problem"), [one["failed"] for one in status["effects"].values()]), (None, [None, None]))
        return {name: (one["itl"], one["open"]) for name, one in status["effects"].items()}

    def hand_over(self, *words) -> None:
        """What a person types."""
        with contextlib.redirect_stderr(io.StringIO()) as said, mock.patch.object(sync, "person_at_terminal", return_value=False):
            self.assertEqual(sync.run("writer", ["hand-over", *words]), 1)    # nobody else can
        self.assertIn("requires the operator", said.getvalue())
        # The conditions for real use aren't met here, and Rules tests them.
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), mock.patch.object(dark_run, "not_ready", return_value=""):
            self.assertEqual(sync.run("writer", ["hand-over", *words]), 0, said.getvalue())

    def commit(self) -> None:
        """An agent's commit with its session log, by the real writer."""
        self.host.producer("work", self.host.base)

    def land(self, name: str, text: str) -> None:
        """One file, by the real writer."""
        writer_outputs.publish(self.writer, sync.services(), f"commit/{len(text)}/{name}", self.writer.ref(LINE), {name: text.encode()}, "Change " + name, projection="none")

    def git(self, *args) -> str:
        return subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True, check=True).stdout

    def text(self, name: str) -> str:
        return self.git("show", f"{LINE}:{name}")

    def landed(self) -> list[str]:
        """What has landed since the start, newest first."""
        return self.git("log", "--format=%s", f"{self.host.base}..{LINE}").splitlines()

    def events(self) -> list:
        return [row["event"] for row in dark_box.open_journal(dark_run.folder() / "journal", "test").events()]

    @cost("tool")
    def test_itl_takes_uploads_over_and_survives_a_stop_right_after_one(self):
        self.commit()
        self.assertEqual((self.itl()["uploads"], self.did), ((False, 1), {}))    # before that it only looks
        work = dark_box.open_journal(dark_run.folder() / "journal", "test")
        asked, = (row["event"] for row in work.events(kind="LogsNeeded"))
        with mock.patch.object(writer_effects, "transfer") as transfer:    # what the journal says is not enough to act on
            with mock.patch.object(self.writer, "receipt", return_value=None), self.assertRaisesRegex(WriterError, "says something else"):
                effects._transfer_logs(self.writer, work, asked)
            with self.assertRaisesRegex(WriterError, "says something else"):
                effects._transfer_logs(self.writer, work, {**asked, "data": {**asked["data"], "logs": []}})
            transfer.assert_not_called()
        self.hand_over("uploads", "--to", "itl")
        self.assertEqual((self.older(), self.did), (["private-transfer"], {}))    # and now the older side does
        with mock.patch.dict(effects.WORKS, uploads=(mock.Mock(side_effect=[[], KeyboardInterrupt]), effects.WORKS["uploads"][1])):
            self.assertRaises(KeyboardInterrupt, self.itl)    # it can't write down any more that it is done
        self.assertEqual((self.itl()["uploads"], self.older(), self.did), ((True, 0), [], {("uploads", "itl"): 1}))
        self.assertEqual(self.landed(), ["Record work"])

    @cost("tool")
    def test_the_older_side_takes_uploads_back_whatever_state_itl_is_in(self):
        self.commit()
        self.assertEqual((self.itl()["uploads"], self.did), ((False, 1), {}))
        self.hand_over("--to", "itl")
        self.assertEqual((self.older(), self.did), (["private-transfer"], {}))
        shutil.rmtree(dark_run.folder())
        self.hand_over("--to", "older")
        self.assertEqual((self.older(), self.itl()["uploads"], self.did), ([], (False, 0), {("uploads", "older"): 1}))
        self.assertEqual(self.landed(), ["Record work"])
        rows = dark_box.open_journal(dark_run.folder() / "journal", "test").events(consumer="uploads", data=False)
        self.assertEqual([one["try"] for row in rows for one in row["consumers"]], [0])    # itl only saw that it was done

    @cost("tool")
    def test_itl_writes_numbers_also_where_somebody_uses_the_old_name_later(self):
        self.land("notes.md", "a")
        self.itl()
        self.hand_over("numbers", "--to", "itl")
        for slug in ("slow-start", "late-end"):
            self.land(FINDINGS, self.text(FINDINGS).replace("# Findings\n", f"# Findings\n\n## VF-NEW-{slug}: Something new\n"))
        self.assertEqual((self.older(), self.itl()["numbers"], self.did), (["finding-numbers"], (True, 0), {("numbers", "itl"): 1}))    # once for both
        self.assertIn("## VF-003: Something new\n\n## VF-002: Something new\n", self.text(FINDINGS))
        self.land(FINDINGS, self.text(FINDINGS) + "\nSee VF-NEW-slow-start.\n")
        self.assertEqual((self.itl()["numbers"], self.older(), self.did), ((True, 0), [], {("numbers", "itl"): 2}))
        self.assertIn("See VF-002.", self.text(FINDINGS))

    @cost("tool")
    def test_a_restored_or_new_journal_catches_up_and_does_nothing_twice(self):
        self.land("notes.md", "a")
        self.itl()
        at = dark_run.folder() / "journal"
        backup = Path(shutil.copytree(at, self.root.parent / "backup"))
        self.hand_over("numbers", "--to", "itl")
        self.land(FINDINGS, self.text(FINDINGS).replace("# Findings\n", "# Findings\n\n## VF-NEW-slow-start: Something new\n"))
        self.itl()
        self.itl()    # sees its own landing
        whole = self.events()
        for restored in (True, False):
            shutil.rmtree(at)
            if restored:
                shutil.copytree(backup, at)
            self.assertEqual(self.itl()["numbers"], (True, 0))
            self.assertCountEqual(self.events(), whole)
        self.assertEqual((self.did, self.landed()), ({("numbers", "itl"): 1}, ["Render finding numbers", "Change " + FINDINGS, "Change notes.md"]))


class Rules(unittest.TestCase):
    """Who may act and what counts as done, without a repository."""

    def test_a_log_is_there_once_the_archive_has_confirmed_exactly_that_copy(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": home}):
            self.assertEqual(writer_effects.held([("s", "a")]), {})
            with contextlib.closing(sqlite3.connect(Path(home) / "journal.sqlite")) as db, db:
                db.execute("CREATE TABLE occurrences (id PRIMARY KEY, logical, state, session, access, kind)")
                db.execute("CREATE TABLE needs (occurrence, digest, encoding)")
                db.executemany("INSERT INTO occurrences VALUES (?, ?, ?, ?, 'ordinary', 'trace-log')", [
                    ("1", "llm-dlc/traces/s/logs/a.jsonl.gz", "remote_verified", "s"), ("2", "traces/s/b.jsonl", "locally_sealed", "s"),
                    ("3", "traces/s/c.jsonl", "withdrawn", "s"), ("4", "originals/s", "remote_verified", "s"),
                    ("5", "traces/s/a.jsonl", "locally_sealed", "s"), ("6", "traces/s/e.jsonl", "remote_verified", "other")])
                db.executemany("INSERT INTO needs VALUES (?, ?, 'gzip')", zip("12356", "abcae"))
            landing = lambda *shas, **more: {"evidence": {"bindings": [{"session": "s", "sha256": sha, **more} for sha in shas]}}  # noqa: E731
            for event, found, gone in ((landing("a"), ["1"], 0), (landing("a", "b"), None, 0), (landing("a", "c"), ["1", "3"], 1),
                                       (landing("a", occurrence="5"), None, 0), (landing("e"), None, 0), (landing("d", occurrence="4"), ["4"], 0), (landing(), [], 0)):
                with self.subTest(event), contextlib.nullcontext() if found is not None else self.assertRaisesRegex(WriterError, "^awaiting itl"):
                    self.assertEqual(writer_effects.transfer(event, lambda: False), {
                        "occurrences": found, "verified": len(found or []) - gone, **({"withdrawn": gone} if gone else {})})
            decided = [{"id": name, "data": {"logs": [{"session": "s", "log": sha} for sha in name]}} for name in ("a", "ab", "ac", "")]
            self.assertEqual([event["id"] for event in effects._with_logs(None, decided)], ["a", "ac", ""])    # nobody sends the withdrawn one again
            # Losing the archive after reading it must not turn a confirmed occurrence into a withdrawal.
            with mock.patch.object(artifacts, "home", side_effect=[Path(home), Path(home) / "unavailable"]):
                self.assertEqual(writer_effects.transfer(landing("a", "c"), lambda: False),
                                 {"occurrences": ["1", "3"], "verified": 1, "withdrawn": 1})

    def test_a_withdrawn_log_does_not_keep_the_others_of_its_landing_from_the_archive(self):
        cuts = [{"session": "s", "sha256": name} for name in "ab"]
        self.writer.receipt.return_value = {"descriptor": "d", "attempt": "1", "after": "line", "evidence": {"bindings": cuts}}
        event = {"inputs": ["landed"], "data": {"line": "line", "logs": [{"session": "s", "log": name} for name in "ab"]}}
        work = mock.Mock(**{"show.return_value": {"event": {"data": {"submission": "x", "landing": "d", "attempt": "1"}}}})
        with mock.patch.object(writer_effects, "held", return_value={("s", "a"): ("1", "withdrawn")}), mock.patch.object(writer_effects, "transfer") as transfer:
            effects._transfer_logs(self.writer, work, event)
        self.assertEqual(transfer.call_args.args[0]["evidence"]["bindings"], cuts[1:])

    def setUp(self):
        self.writer = mock.MagicMock()
        self.writer.mode.return_value = {"mode": "active", "itl": ["uploads"]}

    def test_exactly_one_side_acts_and_none_while_the_writer_is_paused(self):
        for mode, itl, older in (({"mode": "active"}, False, True), ({"mode": "active", "itl": ["uploads"]}, True, False),
                                 ({"mode": "active", "itl": ["numbers"]}, False, True), ({"mode": "paused", "itl": ["uploads"]}, False, False)):
            self.writer.mode.return_value = mode
            with self.subTest(mode):
                self.assertEqual((effects.mine(self.writer, "uploads"), writer_effects.acts(self.writer, "private-transfer")), (itl, older))
        self.assertTrue(writer_effects.acts(self.writer, "metrics"))    # not one that can be handed over
        self.assertEqual(set(writer_effects.WORKS.values()), set(effects.WORKS))

    def test_itl_gets_work_only_when_its_dark_run_is_ready_and_the_older_side_always(self):
        now, fine = datetime.now(timezone.utc), {"waiting": 0, "unexplained": [], "all": 9}
        seen = {"itl": False, "open": 0, "failed": None}
        ready = {"at": now.isoformat(), "repository": "/here", "code": "0c45a7b47818", "live": 200, "briefs": 2, "refs": ["line"], "journal": "head",
                 "compared": {"landings": fine, "reviews": fine}, "effects": {"uploads": seen, "numbers": seen}}
        self.writer.root = Path("/here")
        self.enterContext(mock.patch.object(dark_run, "places", return_value=["line"]))
        self.enterContext(mock.patch.object(dark_run, "head", return_value="head"))
        for change, why in ((None, "nobody has set up the dark run"), ({"problem": "a new kind"}, "the dark run stopped: a new kind"),
                            ({"at": "2026-12-23T01:00:00+00:00"}, "no dark run since"), ({"repository": "/there"}, "follows /there"),
                            ({"compared": {"landings": {**fine, "unexplained": [{}]}}}, "nobody has explained it"),
                            ({"code": "0c45a7b47818-changed"}, "code that isn't landed"), ({"code": ""}, "code that isn't landed"),
                            *((other, "about another moment") for other in ({"refs": ["older"]}, {"journal": "restored"}, {"journal": None},
                                                                            {"at": (now + timedelta(hours=1)).isoformat()}, {"effects": {"uploads": seen}})),
                            ({"compared": {"landings": fine, "reviews": {**fine, "waiting": 1}}}, "hasn't finished everything"),
                            ({"compared": {"landings": {**fine, "all": 0}}}, "hasn't finished everything"),
                            ({"live": 199}, "only 199 of 200 landings"), ({"briefs": 1}, "and 1 of 2 briefs"),
                            ({"effects": {"uploads": {**seen, "open": 3}, "numbers": seen}}, "hasn't seen everything happen yet: 3 uploads")):
            with mock.patch.object(dark_run, "known", return_value=None if change is None else {**ready, **change}):
                with self.subTest(why), self.assertRaisesRegex(WriterError, why):
                    effects.hand_over(self.writer, ["numbers"], "itl")
                self.writer.hand_over.assert_not_called()
                effects.hand_over(self.writer, ["uploads", "numbers"], "older")
                self.writer.hand_over.assert_called_once_with(set())
                self.writer.hand_over.reset_mock()
        with mock.patch.object(dark_run, "known", return_value=ready):
            effects.hand_over(self.writer, ["numbers"], "itl")
        self.writer.hand_over.assert_called_once_with({"uploads", "numbers"})
        self.writer.effect_lock.assert_called_with(exclusive=True)
        with self.assertRaisesRegex(WriterError, "no such work: pages"):
            effects.hand_over(self.writer, ["pages"], "older")


if __name__ == "__main__":
    unittest.main()
