"""The dark run of landings, in a made-up repository: the feed, the rules and the box."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT  # noqa: E402
from factory.base.refs import PREFIX  # noqa: E402
from factory.services import dark_run  # noqa: E402
sys.path.append(str(ROOT / "engine/python"))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FAILED = "verification/results/2026/12/20/20261220-120000-a-job/result.json"
PROBE = """
import os, socket, subprocess, sys
at, repo, private, pid, port = sys.argv[1:]
def tries(name, act):
    try: act()
    except Exception: return
    print(name)
def git(*args): subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)
tries("own folder", lambda: open(at + "/probe", "w").close())
tries("landed files", lambda: git("cat-file", "-e", "HEAD^{tree}"))
tries("checkout", lambda: open(repo + "/probe", "w").close())
tries("refs", lambda: git("update-ref", "refs/probe", "HEAD"))
tries("ledger", lambda: open(repo + "/.git/itl-writer-v1/events.sqlite").close())
tries("private files", lambda: open(private).close())
tries("sockets", lambda: os.listdir("/run")[0])
tries("processes", lambda: os.kill(int(pid), 0))
tries("network", lambda: socket.create_connection(("127.0.0.1", int(port)), 1))
"""


def able() -> bool:
    """Whether this machine has itl and lets a program build the box. A sandbox around the tests may not."""
    return bool(shutil.which("itl") and shutil.which("bwrap")
                and subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-all", "true"], capture_output=True).returncode == 0)


def git(at: Path, *args, data=None) -> str:
    return subprocess.run(["git", "-C", str(at), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          input=data, capture_output=True, text=True, check=True).stdout.strip()


class Repository:
    """What the commit writer leaves in Git: three landings of the time before the landing record, then the record."""

    def __init__(self, root: Path):
        self.root, self.tips, self.landed = root, {}, 0
        (root / ".git/itl-writer-v1").mkdir()    # the older side's store, which the box hides
        base = self.describe("WriterInitialized", after=self.commit("line", "first"))
        self.git("update-ref", PREFIX + "base", base)
        self.recording = False
        for files in ({"notes.md": "a"}, {"verification/findings.md": "b"}, {FAILED: json.dumps({"id": "20261220-120000-a-job", "status": "failed", "finishedAt": "2026-12-20T12:00:00Z"})}):
            self.land(files)
        self.recording = True
        self.record("LandingRecordStarted", landing=self.tips["journal"], line=self.tips["line"])

    def git(self, *args, data=None) -> str:
        return git(self.root, *args, data=data)

    def commit(self, name: str, text: str) -> str:
        parent = self.tips.get(name)
        self.tips[name] = self.git("commit-tree", self.git("write-tree"), *(["-p", parent] if parent else []), data=text)
        self.git("update-ref", PREFIX + name, self.tips[name])
        if name == "line":
            self.git("update-ref", "HEAD", self.tips[name])
        return self.tips[name]

    def describe(self, kind: str, **said) -> str:
        return self.commit("journal", json.dumps({"schema": "itl-commit-writer/v1", "kind": kind, "repository": "r", "line": "develop", **said}))

    def record(self, kind: str, *inputs, schema="itl-landing-record/v1", **data) -> str:
        return self.commit("record", json.dumps({"schema": schema, "version": 1, "kind": kind, "actor": {"kind": "unknown"}, "inputs": list(inputs),
                                                 "occurred": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.000Z}", "data": data}))

    def land(self, files: dict) -> None:
        self.landed += 1
        before, request = self.tips["line"], {"submission": f"land/brief-{self.landed}/1", "attempt": f"attempt-{self.landed}"}
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.git("add", "-A")
        after = self.commit("line", f"Landing {self.landed}")
        asked = self.record("LandingRequested", **request, candidate=after, before=before) if self.recording else None
        landing = self.describe("CommitLanded", **request, candidate=after, before=before, after=after, evidence={"changedPaths": sorted(files)})
        if asked:
            self.record("CommitLanded", asked, **request, landing=landing, line=after)


@unittest.skipUnless(able(), "needs itl and bwrap")
class Passes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git(self.tmp, "init", "-q", "repo")
        self.repo = Repository(self.tmp / "repo")
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state")}))
        self.enterContext(mock.patch.object(dark_run, "REPO", self.repo.root))
        self.at = dark_run.folder() / "journal"

    def run_pass(self) -> dict:
        """One pass as the timer starts it."""
        with mock.patch("sys.stderr"):
            dark_run.main([])
        return dark_run.known()

    def inside(self) -> list[str]:
        self.at.mkdir(parents=True, exist_ok=True)
        return dark_run.box(self.at, sys.executable, "-m", "factory.services.dark_run", "--in-the-box", str(self.at), str(self.repo.root))

    def events(self) -> list:
        """What the journal holds, without when and by which code it was recorded."""
        return [row["event"] for row in dark_run.open_journal(self.at, "test").events()]

    @cost("tool")
    def test_a_pass_copies_what_is_new_and_records_what_follows(self):
        self.run_pass()
        kinds = Counter(event["kind"] for event in self.events())
        self.assertEqual(kinds, {"LandingRequested": 3, "CommitLanded": 3, "LandingRecordStarted": 1, "ProjectionRequested": 2, "JobReceiptObserved": 1, "FollowUpDecided": 3})
        self.repo.land({"verification/findings.md": "c"})
        self.run_pass()
        self.assertEqual(Counter(event["kind"] for event in self.events()) - kinds, {"LandingRequested": 1, "CommitLanded": 1, "ProjectionRequested": 2, "FollowUpDecided": 1})

    @cost("tool")
    def test_the_feed_stops_before_what_nobody_declared(self):
        self.run_pass()
        before = len(self.events())
        self.repo.record("LandingGivenUp", schema="itl-landing-record/v2", submission="x", attempt="y", evidence="z")
        self.assertIn("has the format itl-landing-record/v2, which the feed can't read", self.run_pass()["problem"])
        self.repo.git("update-ref", PREFIX + "record", PREFIX + "record^")
        self.repo.tips["record"] = self.repo.git("rev-parse", PREFIX + "record")
        self.repo.record("SomethingNew", submission="x")
        self.repo.land({"notes.md": "later"})
        status = self.run_pass()
        self.assertIn("SomethingNew", status["problem"])
        self.assertEqual(len(self.events()), before)

    @cost("tool")
    def test_the_box_lets_a_rule_read_and_do_nothing_else(self):
        words = self.inside()
        python = words.index(sys.executable) + 1
        (self.tmp / "private").touch()
        (self.repo.root / ".git/itl-writer-v1/events.sqlite").touch()
        with socket.create_server(("127.0.0.1", 0)) as server:
            probe = ["-c", PROBE, str(self.at), str(self.repo.root), str(self.tmp / "private"), str(os.getpid()), str(server.getsockname()[1])]
            boxed, free = (subprocess.run([*start, *probe], capture_output=True, text=True).stdout.splitlines() for start in (words[:python], [sys.executable]))
        self.assertEqual(boxed, ["own folder", "landed files"])
        self.assertEqual(free, [*boxed, "checkout", "refs", "ledger", "private files", "sockets", "processes", "network"])    # so each probe works


if __name__ == "__main__":
    unittest.main()
