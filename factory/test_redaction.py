"""Offline comparisons from a disposable Git history and made-up holds."""
import contextlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import run  # noqa: E402
from factory.base.refs import LINE  # noqa: E402
from factory.commands import redaction  # noqa: E402
from cost_tier import cost  # noqa: E402
import held_results as held  # noqa: E402
import hold_impact  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


@cost("tool")
class Comparison(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = temp / "work"
        self.root.mkdir()
        self.enterContext(mock.patch.dict(os.environ, dict(HOME=str(temp), XDG_STATE_HOME=str(temp / "state"),
                                                         XDG_CACHE_HOME=str(temp / "cache"), GIT_CONFIG_NOSYSTEM="1",
                                                         GIT_CONFIG_GLOBAL=os.devnull, PATH=os.environ["PATH"],
                                                         TMPDIR=str(temp)), clear=True))
        self.enterContext(mock.patch.object(redaction, "ROOT", self.root))
        self.git("init", "-q")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.base = self.commit({"old": "same"})
        for ref in ("refs/remotes/origin/develop", "refs/remotes/origin/main", LINE):
            self.git("update-ref", ref, self.base)
        self.paths = {f"H{i}": f"synthetic/folder-{i}" for i in range(1, 5)}
        self.log = "verification/results/undated/synthetic-job/result.json"
        self.private = ["synthetic", "fixture", "synthetic-participant", "folder-", "private reason", self.base[:12], str(temp)]

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.root, *args], stderr=subprocess.PIPE).decode().strip()

    def commit(self, files, *parents):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if text is None:
                path.unlink()
            else:
                path.write_text(text)
        self.git("add", "-A")
        return self.git("commit-tree", self.git("write-tree"), *(word for parent in parents for word in ("-p", parent)), "-m", "fixture")

    def hold(self, number, state, sessions, allowed=()):
        path = self.root / self.paths[number]
        path.mkdir(parents=True, exist_ok=True)
        row = held.add(self.root, self.paths[number], "private reason", by="fixture", sessions=sessions)
        self.assertEqual(row["id"], number)
        if state != held.WAITS:
            with mock.patch.object(held.person, "at_terminal", return_value=True):
                held.decide(self.root, number, state, "private reason", may_go=allowed)

    def ask(self, *words, code=0):
        lines = []
        with mock.patch.object(held, "holds", wraps=held.holds) as reads:
            result = run.run(["redaction", *words], out=lines.append, err=lines.append)
            self.assertLessEqual(reads.call_count, 1)
        text = "\n".join(lines)
        self.assertFalse(any(part in text for part in self.private), "private text in the routine answer")
        self.assertEqual(result, code, text)
        return json.loads(text) if "--json" in words else text

    @cost("tool")
    def test_a_merge_brings_a_reused_blob_and_a_mixed_record_even_when_both_are_gone(self):
        a, b, c, d = self.paths.values()
        first = self.commit({"unrelated": "1"}, self.base)
        record = json.dumps({"id": "synthetic-job", "outputs": [{"path": f"{p}/a"} for p in (a, b, c)]}).replace("/", "\\/")
        one = self.commit({a + "/a": "same", self.log: record, a + "/comparison.json": "pinned",
                           b + "/allowed/sub": "named", c + "/a": "cleared"}, self.base)
        two = self.commit({a + "/a": "edited"}, one)
        tip = self.commit({a + "/a": None, self.log: None}, first, two)
        self.git("update-ref", LINE, tip)
        self.private += [rev[:12] for rev in (first, one, two, tip)]
        self.hold("H1", held.KEPT, ["synthetic-participant"])
        self.hold("H2", held.KEPT, ["synthetic-participant"], ["allowed"])
        self.hold("H3", held.CLEARED, ["synthetic-participant"])
        self.hold("H4", held.KEPT, [])
        self.assertIn("not checked", self.ask("list"))
        refs = self.git("show-ref")
        data = self.ask("impact", "--json", code=1)
        report = data["checkpoint"]
        self.assertEqual((report["commits"], report["earlier"], report["candidate"]), (4, 1, True))
        self.assertEqual(report["total"], dict(paths=1, versions=2, atTip=0, records=1, recordVersions=1, landing=1, sessions=1))
        self.assertEqual([report["byHold"][key]["records"] for key in self.paths], [1, 1, 0, 0])
        self.assertEqual(data["uploads"], "unknown")
        self.assertEqual(data["holds"][2]["covered"], 1)
        self.assertIsNone(data["holds"][3]["registered"])
        self.assertEqual(self.ask("list", "--json")["checkpoint"], report)
        self.assertIn("H2", self.ask("show", "H2", "--full"))
        self.assertIn("H3", self.ask("list", "--all", "--full"))
        self.assertIn("H4", self.ask("--full"))
        summary = self.ask("impact", "--full", code=1)
        self.assertEqual(summary.splitlines()[0], "Checkpoint    blocked by H1, H2")
        self.assertIn("Step 1 is a candidate for a full check", summary)
        visible = self.ask("list")
        self.assertEqual([line.split()[0] for line in visible.splitlines() if line.startswith("H")], ["H1", "H2", "H4"])
        self.assertEqual(refs, self.git("show-ref"))
        cache, = (held.home().parent / "hold-impact").glob("*.json")
        self.assertFalse(any(part in cache.read_text() for part in self.private))
        self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
        self.assertFalse((Path(os.environ["XDG_CACHE_HOME"]) / "in-the-loop/factory").exists())
        original = cache.read_bytes()
        corrupt = json.loads(original)
        corrupt["counts"]["byHold"]["H1"]["records"] = "private reason"
        cache.write_text(json.dumps(corrupt))
        self.assertIn("stale", self.ask("list", "--json")["checkpoint"]["state"])
        cache.write_bytes(original)
        self.git("update-ref", "refs/remotes/origin/main", first)
        self.assertIn("stale", self.ask("list"))
        self.git("update-ref", "refs/remotes/origin/main", self.base)
        with mock.patch.object(held.person, "at_terminal", return_value=True):
            held.decide(self.root, "H1", held.CLEARED, "private reason")
        self.assertIn("stale", self.ask("list"))
        self.assertEqual(self.ask("show", "H1", "--json")["holds"][0]["covered"], 1)

    @cost("tool")
    def test_private_details_need_a_terminal_and_the_reason_needs_another_answer(self):
        name = self.paths["H1"]
        tip = self.commit({name + "/a": "same", name + "/allowed": "fine", self.log: json.dumps({"id": "job", "case": name})}, self.base)
        self.git("update-ref", LINE, tip)
        self.hold("H1", held.KEPT, ["synthetic-participant"], ["allowed"])
        with mock.patch.object(held, "ROOT", self.root):
            for person, answers in ((False, []), (True, ["stop"]), (True, ["", "stop"]), (True, ["", ""])):
                out = io.StringIO()
                with mock.patch.object(held.person, "at_terminal", return_value=person), contextlib.redirect_stdout(out), \
                        contextlib.redirect_stderr(out), mock.patch("builtins.input", side_effect=answers):
                    self.assertEqual(held.main(["show", "H1", "--impact"]), 0 if answers == ["", ""] else 1)
                for part in (name + "/a", name + "/allowed", self.log, "synthetic-participant", "watchers"):
                    self.assertEqual(part in out.getvalue(), len(answers) == 2)
                self.assertEqual("private reason" in out.getvalue(), answers == ["", ""])

    @cost("tool")
    def test_missing_bases_changed_selection_and_incomplete_reads_cannot_give_a_verdict(self):
        self.hold("H1", held.WAITS, [])
        tip = self.commit({self.paths["H1"] + "/a": "held"}, self.base)
        self.git("update-ref", LINE, tip)
        self.assertEqual(self.ask("list", "--json")["uploads"], "all")
        self.assertEqual(self.ask("impact", "--rev", self.base, "--json")["checkpoint"]["state"], "covered")
        self.ask("impact", "--rev", "synthetic", "--json", code=3)
        self.ask("show", "synthetic", "--json", code=2)
        self.ask("show", "H9", "--json", code=1)
        unrelated = self.commit({"other": "other"})
        self.assertIn("does not descend", self.ask("impact", "--rev", unrelated, code=3))
        for name in ("shallow", "info/grafts"):
            marker = self.root / ".git" / name
            marker.write_text(tip + "\n")
            self.assertIn("incomplete or altered", self.ask("impact", code=3))
            marker.unlink()
        with mock.patch.object(hold_impact.checkpoint, "placements", side_effect=RuntimeError("private reason")):
            self.ask("impact", "--json", code=3)
        read = hold_impact._selection(self.root, None)
        with mock.patch.object(hold_impact, "_selection", side_effect=[read, ("moved", *read[1:])]):
            self.assertIn("changed", self.ask("impact", code=3))
        with mock.patch.object(hold_impact, "_stamp", side_effect=[(), (1,)]):
            self.assertIn("changed", self.ask("impact", code=3))
        # Removing a blob in this throwaway repo leaves its path in the raw diff.
        oid = self.git("rev-parse", tip + ":" + self.paths["H1"] + "/a")
        (self.root / ".git/objects" / oid[:2] / oid[2:]).unlink()
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as command:
            self.ask("impact", "--json", code=3)
        calls = [call.args[0] for call in command.call_args_list if call.args[0][0] == "git"]
        self.assertTrue(any("cat-file" in args for args in calls))
        self.assertTrue(all("--no-lazy-fetch" in args for args in calls))
        self.assertNotIn("--no-lazy-fetch", hold_impact.git_objects.git_command(self.root))
        self.git("update-ref", "-d", "refs/remotes/origin/develop")
        self.ask("impact", "--full", code=3)
        (held.home() / "H1/hold.json").write_text("damaged")
        self.ask("list", "--json", code=3)

    @cost("tool")
    def test_a_later_receipt_covers_a_retry_but_an_unrelated_receipt_does_not(self):
        self.hold("H1", held.KEPT, ["synthetic-participant"])
        target = self.commit({self.paths["H1"] + "/a": "same"}, self.base)
        self.git("update-ref", LINE, target)
        ledger = self.root / ".git/itl-writer-v1/events.sqlite"
        ledger.parent.mkdir()
        with contextlib.closing(sqlite3.connect(ledger)) as db:
            db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, kind TEXT, payload TEXT)")
            for parent, code in ((self.base, 1), (target, 0)):
                later = self.commit({"other": "summary"}, parent)
                db.execute("INSERT INTO events(kind,payload) VALUES (?,?)", ("DevelopCheckpointPublished", json.dumps({"after": later})))
                db.commit()
                self.ask("impact", code=code)
        self.assertEqual(self.ask("list", "--json")["checkpoint"]["state"], "covered")

    @cost("tool")
    def test_a_person_sees_pending_uploads_and_only_fully_released_job_records(self):
        from held_policy import choose, preview

        item = self.paths["H1"]
        tip = self.commit({self.log: json.dumps({"id": "synthetic-job", "outputs": [{"path": item + "/a"}]})}, self.base)
        self.git("update-ref", LINE, tip)
        self.hold("H1", held.KEPT, ["participant"])
        ledger = self.root / ".git/itl-writer-v1/events.sqlite"
        ledger.parent.mkdir()
        with contextlib.closing(sqlite3.connect(ledger)) as db:
            db.executescript("""
                CREATE TABLE events(seq INTEGER PRIMARY KEY, id TEXT, kind TEXT, payload TEXT);
                CREATE TABLE deliveries(event TEXT, consumer TEXT, state TEXT);
                INSERT INTO deliveries VALUES('X','public-transfer','pending'),('Y','public-transfer','done');
            """)
            db.executemany("INSERT INTO events(id,kind,payload) VALUES (?,?,?)",
                           [(i, "PublicTransferRequested", json.dumps({"session": "participant"})) for i in "XY"])
            db.commit()
        with mock.patch.object(held.person, "at_terminal", return_value=True):
            row = held._find(self.root, "H1")
            proposed, _ = choose(row, held.CLEARED)
            with contextlib.redirect_stdout(out := io.StringIO()):
                preview(self.root, row, proposed)
            self.assertIn("Newly permitted by holds  1", out.getvalue())
            self.assertIn(self.log, out.getvalue())
            self.hold("H2", held.KEPT, ["participant"])
            with contextlib.redirect_stdout(out := io.StringIO()):
                preview(self.root, row, proposed)
            self.assertIn("Newly permitted by holds  0", out.getvalue())
        self.assertEqual(held._find(self.root, "H1"), row)
