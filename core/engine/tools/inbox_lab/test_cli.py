"""Opt-in CLI integration tests. Set ITL_LAB_BIN to a Linux inbox-lab build.

Run python3 -B -m unittest discover -s engine/tools/inbox_lab. All Git, hook
and recorder state lives in temporary directories. No hooks are installed.
"""

from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
import os
import select
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import unittest

import projection
CHECKOUT = Path(__file__).resolve().parents[3]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402


def snapshot(root):
    """Include directory metadata to catch transient creations. Ignore atime."""
    result = {}
    for path in (root, *root.rglob("*")):
        info = path.lstat()
        result[path.relative_to(root)] = (info.st_ino, info.st_mode, info.st_ctime_ns,
                                          info.st_mtime_ns, path.read_bytes() if path.is_file() else None)
    return result


def tool(event="PreToolUse", key="canary-call"):
    return json.dumps(dict(
        hook_event_name=event, session_id="canary-session", prompt_id="canary-prompt",
        tool_name="Bash", tool_use_id=key, tool_input={"command": "canary-command"},
        tool_response={"stdout": "canary-output"}, cwd="/canary-path", prompt="canary-text",
    )).encode()


@unittest.skipUnless(os.environ.get("ITL_LAB_BIN"), "set ITL_LAB_BIN for Linux inbox-lab CLI tests")
class InboxCLI(unittest.TestCase):
    def setUp(self):
        self.cli = [Path(os.environ["ITL_LAB_BIN"]).resolve(strict=True), "inbox-lab"]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.state = self.base / "state"
        home = self.base / "home"
        agents = self.state / "itl/agents"
        for path in (home, self.state, agents.parent, agents):
            path.mkdir(mode=0o700)
        self.env = dict(PATH=os.defpath, HOME=str(home), XDG_STATE_HOME=str(self.state),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, TMPDIR=str(self.base))
        self.project("worktree")
        self.invoke("init")
        self.assertEqual(sorted(p.name for p in self.lanes.glob("*.lane")),
                         [f"{i:02d}.lane" for i in range(32)])

    def project(self, name):
        self.tree = self.base / name
        self.tree.mkdir(mode=0o700)
        self.lanes = self.tree / ".itl/runtime/inbox-v1"
        self.env["CLAUDE_PROJECT_DIR"] = str(self.tree)
        subprocess.run(["git", "init", "--quiet", "--template="], check=True,
                       cwd=self.tree, env=self.env, timeout=10)
        (self.tree / ".gitignore").write_text("/.itl/runtime/inbox-v1/\n")
        git = self.tree / ".git"
        info = git.stat()
        # agents::Switch::name for this one disposable Git directory.
        agents = self.state / "itl/agents"
        self.switch = agents / sha256(os.fsencode(git) + struct.pack("<QQ", info.st_dev, info.st_ino)).hexdigest()
        self.switch.touch(mode=0o600)
        self.switch.write_bytes(os.fsencode(git))

    def invoke(self, *args, data=b"", env=None, fail=False):
        proc = subprocess.run([*self.cli, *args], input=data, cwd=self.tree,
                              env={**self.env, **(env or {})}, capture_output=True, timeout=12)
        if fail:
            self.assertGreater(proc.returncode, 0, proc)
        else:
            self.assertEqual(proc.returncode, 0, proc)
        self.assertNotIn(b"canary-", proc.stdout + proc.stderr)
        return proc.stdout

    def capture(self, data, *args, env=None):
        return json.loads(self.invoke("capture", "claude", *args, data=data, env=env))["status"]

    def export(self):
        raw = self.invoke("export")
        header, *items = map(json.loads, raw.splitlines())
        self.assertEqual(header["format"], "itl-shadow/v1")
        self.assertEqual(header["next"], len(items))
        return raw, items

    def active_lane(self):
        before = {path: path.stat().st_size for path in self.lanes.glob("*.lane")}
        self.assertEqual(self.capture(tool()), "Staged")
        changed = [path for path, size in before.items() if path.stat().st_size > size]
        self.assertEqual(len(changed), 1)
        return changed[0]

    @cost("tool")
    def test_ignore_rules_must_cover_each_lane_in_the_actual_worktree(self):
        self.project("another")
        initial = snapshot(self.state)
        ignore = self.tree / ".gitignore"
        ignore.write_text("/.itl/runtime/inbox-v1/*\n!/.itl/runtime/inbox-v1/12.lane\n")
        self.invoke("init", fail=True)
        self.assertFalse(self.lanes.exists())
        self.assertEqual(snapshot(self.state), initial)
        ignore.write_text("/.itl/runtime/inbox-v1/\n")
        self.lanes.mkdir(parents=True, mode=0o700)
        self.lanes.parent.chmod(0o700)
        tracked = self.lanes / "12.lane"
        tracked.touch()
        subprocess.run(["git", "add", "-f", "--", tracked], cwd=self.tree, env=self.env,
                       check=True, timeout=10)
        tracked.unlink()
        self.lanes.rmdir()
        self.invoke("init", fail=True, env={"GIT_INDEX_FILE": str(self.base / "empty-index")})
        self.assertFalse(self.lanes.exists())
        self.assertEqual(snapshot(self.state), initial)

    @cost("tool")
    def test_help_is_available_without_enrollment(self):
        self.project("unenrolled")
        self.switch.unlink()
        initial = snapshot(self.state)
        help_text = self.invoke("--help")
        self.assertIn(b"capture CLIENT [--strict]", help_text)
        self.assertIn(b"disposable worktrees", help_text)
        self.assertFalse(self.lanes.exists())
        self.assertEqual(snapshot(self.state), initial)

    @cost("tool")
    def test_unkeyed_identical_calls_are_distinct(self):
        ids = [json.loads(self.invoke("capture", "claude", data=tool(key=None)))["id"]
               for _ in range(2)]
        self.assertNotEqual(*ids)
        self.invoke("drain")
        self.assertEqual([row["id"] for row in self.export()[1]], ids)

    @cost("tool")
    def test_new_boot_fences_capture_but_allows_reconciliation(self):
        lane = self.active_lane()
        self.invoke("drain")
        original = self.export()[0]
        lane.write_bytes(b"")
        registration, = self.state.rglob("registration")
        fields = json.loads(registration.read_bytes()[32:])
        fields["boot"][0] ^= 1
        body = json.dumps(fields, separators=(",", ":")).encode()
        registration.write_bytes(sha256(body).digest() + body)
        self.invoke("capture", "claude", "--strict", data=tool(key="new"), fail=True)
        self.assertEqual(self.invoke("hook", "claude", data=tool()), b"")
        self.assertEqual(lane.read_bytes(), b"")
        self.invoke("drain", fail=True)
        self.assertEqual(self.export()[0], original)

    @cost("tool")
    def test_capture_is_project_only_and_retries_do_not_duplicate(self):
        private = snapshot(self.state)
        self.assertEqual(self.capture(tool()), "Staged")  # no live recorder
        self.assertEqual(self.capture(tool(), "--strict"), "Staged")
        self.assertEqual(self.invoke("hook", "claude", data=tool("PostToolUse")), b"")
        self.assertEqual(snapshot(self.state), private)
        self.invoke("drain")
        raw, rows = self.export()
        self.assertEqual([row["kind"] for row in rows], ["ToolStarted", "ToolFinished"])
        self.assertEqual(rows[0]["session"], rows[1]["session"])
        self.assertNotEqual(rows[0]["id"], rows[1]["id"])
        for root in (self.lanes, self.state):
            for path in root.rglob("*"):
                if path.is_file():
                    self.assertNotIn(b"canary-", path.read_bytes(), path)
        self.assertEqual(self.capture(tool()), "Staged")
        self.invoke("drain")
        self.invoke("drain")
        self.assertEqual(self.export()[0], raw)

        cache = self.base / "lookup"
        cache.mkdir(mode=0o700)
        for _ in range(2):
            path, head = projection.rebuild(cache, BytesIO(self.invoke("export")))
            with projection.open_index(path, head) as db:
                stored = list(projection.ordered(db))
                self.assertEqual(stored, [(i, bytes.fromhex(row["id"]), bytes.fromhex(row["session"]))
                                          for i, row in enumerate(rows)])
            path.unlink()
        self.assertEqual(self.export()[0], raw)

    @cost("tool")
    def test_private_state_can_be_read_only_during_capture(self):
        paths = [self.state, *self.state.rglob("*")]
        modes = [(path, path.stat().st_mode & 0o777) for path in paths]
        try:
            for path in paths:
                path.chmod(0o500 if path.is_dir() else 0o400)
            if os.access(self.switch, os.W_OK):
                self.skipTest("test requires an unprivileged account")
            with self.assertRaises(PermissionError):
                self.switch.open("ab").close()
            self.assertEqual(self.capture(tool()), "Staged")
            self.assertEqual(json.loads(self.invoke("capture", "codex", data=tool()))["status"], "Staged")
        finally:
            for path, mode in modes:
                path.chmod(mode)
        self.invoke("drain")
        self.assertEqual({row["client"] for row in self.export()[1]}, {"codex", "claude"})

    @cost("tool")
    def test_agy_subagent_and_failure_kinds(self):
        for hook, reason in [("SessionStart", ""), ("Stop", "ERROR"), ("Stop", "USER_CANCELED")]:
            data = json.dumps(dict(hookEventName=hook, cwd=str(self.tree),
                                   rootConversationId="canary-parent", conversationId="canary-child",
                                   terminationReason=reason)).encode()
            self.assertEqual(json.loads(self.invoke("capture", "agy", data=data))["status"], "Staged")
        self.invoke("drain")
        self.assertEqual([row["kind"] for row in self.export()[1]],
                         ["SubagentStarted", "TurnFailed", "TurnInterrupted"])

    @cost("tool")
    def test_opt_out_and_managed_capture_suppression(self):
        original = snapshot(self.lanes)
        for env in ({"ITL_HOOKS": "off"}, {"ITL_EVENT_NATIVE": "1"}, {"ITL_EVENT_INPUT": "1"}):
            self.assertEqual(self.capture(tool(), env=env), "Ignored")
            self.assertEqual(self.invoke("hook", "claude", data=tool(), env=env), b"")
        self.switch.unlink()
        self.assertEqual(self.capture(tool()), "Ignored")
        self.assertEqual(snapshot(self.lanes), original)

    @contextmanager
    def warm_recorder(self):
        live, = self.state.rglob("live")
        prior = live.stat().st_mtime_ns
        with subprocess.Popen([*self.cli, "record"], cwd=self.tree, env=self.env,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            try:
                deadline = time.monotonic() + 4
                while live.stat().st_mtime_ns == prior:
                    if proc.poll() is not None or time.monotonic() > deadline:
                        self.fail("recorder did not become healthy")
                    time.sleep(0.01)
                yield proc, live
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()

    @cost("tool")
    def test_warm_recorder_and_explicit_strict(self):
        with self.warm_recorder() as (proc, _):
            self.assertEqual(self.capture(tool()), "Queued")
            self.assertEqual(self.capture(tool("PostToolUse"), "--strict"), "Staged")
            out, err = proc.communicate(timeout=12)
            self.assertEqual(proc.returncode, 0, (out, err))
        self.assertEqual([row["kind"] for row in self.export()[1]], ["ToolStarted", "ToolFinished"])

    @cost("tool")
    def test_warm_recorder_reports_renamed_lanes_and_inbox(self):
        lane = self.active_lane()
        with self.warm_recorder() as (proc, _):
            other = next(p for p in self.lanes.glob("*.lane") if p != lane)
            other.rename(self.base / "moved")
            other.touch(mode=0o600)
            out, err = proc.communicate(timeout=4)
            self.assertGreater(proc.returncode, 0)
            self.assertEqual(out, b"")
            self.assertIn(f"lane {int(other.stem)} moved or replaced".encode(), err)
            self.assertEqual(self.capture(tool()), "Staged")
        self.assertEqual(len(self.export()[1]), 1)

        other.unlink()
        (self.base / "moved").rename(other)
        with self.warm_recorder() as (proc, _):
            self.lanes.rename(self.base / "moved-inbox")
            out, err = proc.communicate(timeout=4)
            self.assertGreater(proc.returncode, 0)
            self.assertEqual(out, b"")
        self.assertEqual(len(self.export()[1]), 1)

    @cost("tool")
    def test_stale_health_cannot_downgrade_strict_staging(self):
        import fcntl
        health, = self.state.rglob("live")
        with health.open("r+b") as owner:
            fcntl.flock(owner, fcntl.LOCK_EX)
            os.utime(health, None)
            self.assertEqual(self.capture(tool()), "Queued")
            self.assertEqual(self.capture(tool(), "--strict"), "Staged")
            self.assertEqual(self.capture(tool("Stop")), "Staged")
            for delta in (-60, 60):
                when = time.time() + delta
                os.utime(health, (when, when))
                self.assertEqual(self.capture(tool()), "Staged")
            os.utime(health, None)
        self.assertEqual(self.capture(tool()), "Staged")  # recent but abandoned

    def check_link(self, *, symbolic):
        lane = self.active_lane()
        target = self.base / "other"
        if symbolic:
            lane.rename(target)
            lane.symlink_to(target)
        else:
            os.link(lane, target)
        original = target.read_bytes()
        self.invoke("capture", "claude", data=tool("PostToolUse"), fail=True)
        self.assertEqual(self.invoke("hook", "claude", data=tool("PostToolUse")), b"")
        self.invoke("drain", fail=True)
        self.assertEqual(target.read_bytes(), original)

    @cost("tool")
    def test_refuse_symlink(self):
        self.check_link(symbolic=True)

    @cost("tool")
    def test_refuse_hardlink(self):
        self.check_link(symbolic=False)

    @cost("tool")
    def test_refuse_replacement_even_with_identical_bytes(self):
        lane = self.active_lane()
        old = self.base / "old"
        lane.rename(old)
        lane.touch(mode=0o600)
        lane.write_bytes(old.read_bytes())
        self.invoke("capture", "claude", data=tool("PostToolUse"), fail=True)
        self.invoke("drain", fail=True)
        self.assertEqual(lane.read_bytes(), old.read_bytes())
        self.assertEqual(self.export()[1], [])

    @cost("tool")
    def test_torn_frame(self):
        lane = self.active_lane()
        torn = lane.read_bytes()[:-1]
        lane.write_bytes(torn)
        self.invoke("capture", "claude", data=tool("PostToolUse"), fail=True)
        self.invoke("drain", fail=True)
        self.assertEqual(lane.read_bytes(), torn)
        self.assertEqual(self.export()[1], [])

    @cost("tool")
    def test_reused_lane_offset_never_skips_a_new_frame(self):
        lane = self.active_lane()
        self.invoke("drain")
        original = self.export()[0]
        old_size = lane.stat().st_size
        # A private receipt can outlive buffered bytes after a host failure.
        lane.write_bytes(b"")
        self.assertEqual(self.capture(tool(key="canary-new")), "Staged")
        self.assertEqual(lane.stat().st_size, old_size)
        self.invoke("drain", fail=True)
        self.assertEqual(self.export()[0], original)

    @cost("tool")
    def test_restart_checks_the_consumed_prefix_before_skipping_it(self):
        lane = self.active_lane()
        self.capture(tool("PostToolUse"))
        self.invoke("drain")
        original, rows = self.export()
        self.assertEqual(len(rows), 2)
        # Replace the first frame with another valid frame of the same size.
        # The last consumed frame still agrees with the witness in isolation.
        data = bytearray(lane.read_bytes())
        end = 8 + struct.unpack_from("<I", data, 4)[0]
        data[:end] = data[:end].replace(rows[0]["id"].encode(), b"a" * 64)
        data[end:end + 32] = sha256(data[:end]).digest()
        lane.write_bytes(data)
        self.invoke("drain", fail=True)
        self.assertEqual(lane.read_bytes(), data)
        self.assertEqual(self.export()[0], original)

    @cost("tool")
    def test_damaged_lane_is_isolated(self):
        first = self.active_lane()
        for i in range(100):
            data = json.loads(tool(key=f"canary-{i}"))
            data["session_id"] = f"canary-other-{i}"
            self.capture(json.dumps(data).encode())
            other = [p for p in self.lanes.glob("*.lane") if p != first and p.stat().st_size]
            if other:
                break
        self.assertTrue(other)
        damaged = bytearray(first.read_bytes())
        damaged[16] ^= 1
        first.write_bytes(damaged)
        self.invoke("drain", fail=True)
        self.assertEqual(len(self.export()[1]), 1)
        self.assertEqual(first.read_bytes(), damaged)

    @cost("tool")
    def test_truncated_private_body_cannot_roll_back_a_committed_head(self):
        self.active_lane()
        self.invoke("drain")
        self.assertEqual(len(self.export()[1]), 1)
        body, = self.state.rglob("observations-v1")
        saved = body.read_bytes()
        body.write_bytes(saved[:-1])
        self.assertEqual(self.invoke("export", fail=True), b"")
        self.invoke("drain", fail=True)
        self.assertEqual(body.read_bytes(), saved[:-1])

    @cost("tool")
    def test_corrupt_witness_prevents_export_and_append(self):
        self.active_lane()
        self.invoke("drain")
        self.assertEqual(len(self.export()[1]), 1)
        witness, = self.state.rglob("witness-v1")
        content = bytearray(witness.read_bytes())
        content[-1] ^= 1
        witness.write_bytes(content)
        self.assertEqual(self.invoke("export", fail=True), b"")
        self.invoke("drain", fail=True)
        self.assertEqual(witness.read_bytes(), content)

    @cost("tool")
    def test_warm_bulk_retries_require_intact_private_boundaries(self):
        row = dict(id="1"*64, session="a"*32, client="claude", at_ms=1, kind="ToolStarted")
        payload = json.dumps([row]).encode() + b"\n"
        for name in ("witness-v1", "observations-v1"):
            path, = self.state.rglob(name)
            with subprocess.Popen([*self.cli, "bulk"], cwd=self.tree, env=self.env,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE) as proc:
                try:
                    proc.stdin.write(payload)
                    proc.stdin.flush()
                    self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
                    self.assertEqual(json.loads(proc.stdout.readline())["next"], 1)
                    self.invoke("drain", fail=True)  # competing owner
                    saved = path.read_bytes()
                    path.write_bytes(saved[:-1])
                    out, _ = proc.communicate(payload, timeout=5)
                    self.assertEqual(out, b"")
                    self.assertGreater(proc.returncode, 0)
                    self.assertEqual(path.read_bytes(), saved[:-1])
                    path.write_bytes(saved)
                finally:
                    if proc.poll() is None:
                        proc.kill()

    @cost("tool")
    def test_projection_pages_cover_only_verified_successors(self):
        cache = self.base / "cache"
        cache.mkdir(mode=0o700)
        path, initial = projection.rebuild(cache, BytesIO(self.invoke("export")))
        for count, digest in (("0", "a"*64), ("1", initial.sha256)):
            self.assertEqual(self.invoke("export", "--after", count, digest, fail=True), b"")
        # Cross a page boundary inside a physical batch and retry its last ID.
        rows = [dict(id=f"{i:064x}", session="a"*32, client="claude", at_ms=i,
                     kind="ToolStarted") for i in range(4097)]
        batches = [rows[i:i+1000] for i in range(0, len(rows), 1000)]
        batches.append(rows[-1:])
        replies = list(map(json.loads, self.invoke("bulk", data=b"".join(
            json.dumps(batch).encode()+b"\n" for batch in batches)).splitlines()))
        self.assertEqual(replies[-1], replies[-2])
        with projection.open_index(path, initial) as db:
            head = initial
            for count in (4096, 4097, 4097):
                page = self.invoke("export", "--after", str(head.next), head.sha256)
                head = projection.catch_up(db, head, BytesIO(page))
                self.assertEqual(head.next, count)
            self.assertEqual(head, projection.Head(initial.stream, **replies[-1]))
            self.assertEqual(list(projection.ordered(db)), [
                (i, bytes.fromhex(r["id"]), bytes.fromhex(r["session"])) for i, r in enumerate(rows)])
        self.assertEqual(self.invoke("export", "--after", "4096", head.sha256, fail=True), b"")

    @cost("tool")
    def test_failed_enroll_on_existing_inbox_leaves_no_private_dir(self):
        self.project("existing-inbox")
        self.lanes.mkdir(parents=True, mode=0o700)
        self.lanes.parent.chmod(0o700)
        before = {p.relative_to(self.state) for p in self.state.rglob("inbox-shadow-v1")}
        self.invoke("init", fail=True)
        after = {p.relative_to(self.state) for p in self.state.rglob("inbox-shadow-v1")}
        self.assertEqual(after, before)
        self.lanes.rmdir()
        self.invoke("init")
        self.assertEqual(self.capture(tool()), "Staged")

    @cost("tool")
    def test_warm_recorder_drains_lane_busy_at_idle_boundary(self):
        import fcntl
        # Leave a real frame pending until the recorder withdraws health.
        # Releasing this lock inside the grace period must drain that frame.
        with self.active_lane().open("rb") as busy:
            fcntl.flock(busy, fcntl.LOCK_EX)
            with self.warm_recorder() as (proc, live), live.open("rb") as lease:
                deadline = time.monotonic() + 7
                while True:
                    try:
                        fcntl.flock(lease, fcntl.LOCK_SH | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            self.fail("recorder did not withdraw health")
                        time.sleep(0.01)
                self.assertIsNone(proc.poll(), "recorder exited with a locked lane")
                fcntl.flock(busy, fcntl.LOCK_UN)
                out, err = proc.communicate(timeout=3)
                self.assertEqual(proc.returncode, 0, (out, err))
                self.assertEqual(json.loads(out)["next"], 1)
        self.assertEqual([row["kind"] for row in self.export()[1]], ["ToolStarted"])

    @cost("tool")
    def test_strict_lane_timeout_is_distinct_and_writes_nothing(self):
        import fcntl
        lane = self.active_lane()
        before = lane.read_bytes()
        with lane.open("rb") as busy:
            fcntl.flock(busy, fcntl.LOCK_EX)
            proc = subprocess.run([*self.cli, "capture", "claude", "--strict"], cwd=self.tree,
                                  env=self.env, input=tool("PostToolUse"), capture_output=True, timeout=3)
        self.assertGreater(proc.returncode, 0)
        self.assertEqual(proc.stdout, b"")
        self.assertEqual(proc.stderr.strip(), b"itl: inbox lane lock timed out")
        self.assertEqual(lane.read_bytes(), before)

    @cost("tool")
    def test_bulk_stream_bypasses_inbox(self):
        before = snapshot(self.lanes)
        rows = [dict(id=f"{i:064x}", session="a"*32, client="claude", at_ms=i,
                     kind="ToolStarted") for i in range(1, 5)]
        batches = b"".join(json.dumps(batch).encode() + b"\n" for batch in (rows[:1], rows[1:]))
        self.invoke("bulk", data=batches)
        raw, items = self.export()
        self.assertEqual(items, rows)
        self.invoke("bulk", data=batches)
        self.assertEqual(self.export()[0], raw)
        # The first, otherwise valid addition in a rejected request must not escape.
        conflict = [dict(rows[0], id="b" * 64), dict(rows[0], kind="ToolFinished")]
        self.invoke("bulk", data=json.dumps(conflict).encode() + b"\n", fail=True)
        self.assertEqual(self.export()[0], raw)
        self.assertEqual(snapshot(self.lanes), before)


if __name__ == "__main__":
    unittest.main()
