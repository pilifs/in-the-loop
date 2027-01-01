"""Two linked worktrees share consent and retain independent shadow histories.

The reduced facts can prove delivery and session order. They cannot identify
the original launch. The older view here is a detached verified export.
"""

from concurrent.futures import ThreadPoolExecutor
import fcntl
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import projection
import test_cli
import test_sync

CHECKOUT = Path(__file__).resolve().parents[3]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402


@unittest.skipUnless(os.environ.get("ITL_LAB_BIN"), "set ITL_LAB_BIN for Linux inbox-lab CLI tests")
class Worktrees(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(test_sync.InboxSync.doClassCleanups)
        test_sync.InboxSync.setUpClass()

    def setUp(self):
        self.sync = test_sync.InboxSync()
        self.addCleanup(self.sync.doCleanups)
        self.sync.setUp()
        self.first = first = self.sync.lab
        self.second = second = test_cli.InboxCLI()
        second.cli = first.cli
        second.tree = first.base / "linked"
        second.env = dict(first.env, CLAUDE_PROJECT_DIR=str(second.tree))
        # Give the linked tree an anchor even on Git without worktree add --orphan.
        subprocess.run(["git", "fast-import", "--quiet"], cwd=first.tree, env=first.env,
                       input=b"commit refs/heads/anchor\ncommitter A <a@example.invalid> 1 +0000\n"
                             b"data 4\nbase\n\ndone\n", check=True, timeout=10)
        subprocess.run(["git", "worktree", "add", "--quiet", "--detach", second.tree, "anchor"],
                       cwd=first.tree, env=first.env, check=True, timeout=10)
        (second.tree / ".gitignore").write_bytes((first.tree / ".gitignore").read_bytes())
        second.invoke("init")  # Only the original Git directory has a consent switch.
        self.cache = first.base / "cache"
        self.cache.mkdir(mode=0o700)

    def capture(self, lab, hook, status="Staged", source=None):
        message = json.loads(test_cli.tool(hook))
        if source:
            message["source"] = source
        reply = json.loads(lab.invoke("capture", "claude", data=json.dumps(message).encode()))
        self.assertEqual(reply["status"], status)
        return reply["id"]

    def drain_both(self, expected, **fault):
        with ThreadPoolExecutor(max_workers=1) as pool:
            other = pool.submit(self.second.invoke, "drain")
            _, ops = self.sync.trace("drain", **fault)
            self.assertEqual(json.loads(other.result())["next"], expected)
        return ops

    def exercise(self, *, lose_suffix):
        first, second = self.first, self.second
        started = self.capture(first, "SessionStart", source="startup")
        tool = self.capture(first, "PreToolUse")
        # The same call key in a second worktree must reach both streams.
        self.assertEqual(self.capture(second, "PreToolUse"), tool)
        ops = self.drain_both(1)
        pin = self.sync.pin
        # Use the final sync on the witness, after any cold-open refresh.
        step = len(ops) - ops[::-1].index(("sync", str(pin.stat().st_ino)))

        prior, prefix = first.export()
        path, head = projection.rebuild(self.cache, BytesIO(prior))
        with projection.open_index(path, head) as old:
            pinned = list(projection.ordered(old))
            self.assertEqual(head.next, 2)
            # The first recorder exited. The conversation resumes before
            # the earlier tool reports its finish. Simulate fresh health.
            resumed = self.capture(first, "SessionStart", source="resume")
            lane, = (p for p in first.lanes.glob("*.lane") if p.stat().st_size)
            through = lane.stat().st_size
            live = pin.parent / "live"
            with live.open("r+b") as lease:
                fcntl.flock(lease, fcntl.LOCK_EX)
                os.utime(live)
                finish = self.capture(first, "PostToolUse", "Queued")
            self.assertEqual(self.capture(second, "PostToolUse"), finish)
            killed = self.drain_both(2, fault="KILL", step=step)
            self.assertEqual(killed[-2:], [("write", str(pin.stat().st_ino)),
                                           ("sync", str(pin.stat().st_ino))])
            self.assertEqual(list(projection.ordered(old)), pinned)
        path.unlink()

        if lose_suffix:
            # Model loss of the buffered finish despite a durable private receipt.
            with lane.open("r+b") as stream:
                stream.truncate(through)
            result = subprocess.run([*first.cli, "drain"], cwd=first.tree, env=first.env,
                                    capture_output=True, timeout=10)
            self.assertGreater(result.returncode, 0)
            self.assertIn(f"lane {int(lane.stem)}".encode(), result.stderr)
            self.assertEqual(lane.stat().st_size, through)
        else:
            self.assertEqual(self.capture(first, "PostToolUse"), finish)
            first.invoke("drain")
        raw, rows = first.export()
        self.assertEqual(rows[:2], prefix)
        self.assertEqual([(r["id"], r["kind"]) for r in rows],
                         [(started, "SessionStarted"), (tool, "ToolStarted"),
                          (resumed, "SessionStarted"), (finish, "ToolFinished")])
        self.assertEqual(len({r["session"] for r in rows}), 1)
        fresh, recovered = projection.rebuild(self.cache, BytesIO(raw))
        self.assertEqual((recovered.stream, recovered.next), (head.stream, 4))
        with projection.open_index(fresh, recovered) as db:
            self.assertEqual(list(projection.ordered(db)), [
                (i, bytes.fromhex(row["id"]), bytes.fromhex(row["session"]))
                for i, row in enumerate(rows)])

        ended = self.capture(second, "SessionEnd")
        second.invoke("drain")
        other, items = second.export()
        self.assertNotEqual(json.loads(other.splitlines()[0])["stream"], head.stream)
        self.assertEqual([r["id"] for r in items], [tool, finish, ended])
        self.assertEqual(first.export()[0], raw)

    @cost("tool")
    def test_resume_kill_and_rebuild(self):
        self.exercise(lose_suffix=False)

    @cost("tool")
    def test_lost_buffered_suffix_blocks_only_its_lane(self):
        self.exercise(lose_suffix=True)
