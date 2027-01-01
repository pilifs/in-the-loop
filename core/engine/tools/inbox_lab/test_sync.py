"""Linux syscall checks on disposable streams. SIGKILL retains the page cache.

The injector can report EIO at sync or ENOSPC at write. The Disk model also
reconstructs possible post-cut files from the observed writes and barriers.
"""

import json
import os
from pathlib import Path
import random
import signal
import struct
import subprocess
import sys
import tempfile
import unittest

import test_cli

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from power_cut import changes, Disk, lay
CHECKOUT = Path(__file__).resolve().parents[3]
if CHECKOUT.name == "core" and not (CHECKOUT / "lib/tools").is_dir():
    CHECKOUT = CHECKOUT.parent  # the engine's planned place is core/engine
sys.path.append(str(CHECKOUT / "lib/tools"))
from cost_tier import cost  # noqa: E402


@unittest.skipUnless(os.environ.get("ITL_LAB_BIN"), "set ITL_LAB_BIN for Linux inbox-lab CLI tests")
class InboxSync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.injector = Path(tmp.name).resolve() / "power_cut.so"
        subprocess.run(["cc", "-O1", "-shared", "-fPIC", "-o", cls.injector,
                        TOOLS / "power_cut.c", "-ldl"], check=True, timeout=30)

    def setUp(self):
        self.lab = test_cli.InboxCLI()
        self.addCleanup(self.lab.doCleanups)
        self.lab.setUp()
        self.body, = self.lab.state.rglob("observations-v1")
        self.pin, = self.lab.state.rglob("witness-v1")
        self.slot = self.pin.parent / "proposal-v1"

    def trace(self, *args, data=b"", fault=None, step=None):
        log = self.lab.base / "changes"
        log.unlink(missing_ok=True)
        env = dict(self.lab.env, LD_PRELOAD=str(self.injector), POWERCUT_ROOT=str(self.lab.base),
                   POWERCUT_LOG=str(log))
        if fault:
            env["POWERCUT_" + fault] = str(step)
        proc = subprocess.run([*self.lab.cli, *args], input=data, env=env, cwd=self.lab.tree,
                              capture_output=True, timeout=12)
        ops = [(kind, detail.split()[0]) for kind, detail, _ in changes(log)]
        if fault:
            self.assertEqual(proc.stdout, b"", "receipt escaped a failed or interrupted call")
            if fault in ("FAIL", "FAIL_DIR", "FULL"):
                self.assertGreater(proc.returncode, 0)
                self.assertEqual(ops[step - 1][0], "full" if fault == "FULL" else "fail")
            else:
                self.assertEqual(proc.returncode, -signal.SIGKILL)
                self.assertEqual(len(ops), step)
                self.assertEqual(ops[-1][0], "sync")
        else:
            self.assertEqual(proc.returncode, 0, proc)
        return proc.stdout, ops

    @cost("tool")
    def test_buffered_and_strict_lane_barriers(self):
        import fcntl
        live, = self.lab.state.rglob("live")
        with live.open("r+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            os.utime(live)
            args = ("capture", "claude")
            out, ops = self.trace(*args, data=test_cli.tool())
            self.assertEqual(json.loads(out)["status"], "Queued")
            lane, = [str(p.stat().st_ino) for p in self.lab.lanes.glob("*.lane") if p.stat().st_size]
            self.assertEqual(ops, [("write", lane)])
            out, ops = self.trace(*args, "--strict", data=test_cli.tool())
            self.assertEqual(json.loads(out)["status"], "Staged")
            self.assertEqual(ops, [("write", lane), ("sync", lane)])
            _, failed = self.trace(*args, "--strict", data=test_cli.tool(),
                                   fault="FAIL", step=ops.index(("sync", lane)) + 1)
            self.assertEqual(failed[-1], ("fail", lane))

    def interrupt(self, target, fault):
        # Discover the two commit barriers after cold-open work, including
        # any initial journal sync or witness replacement. Each drain has
        # two logical groups and one physical append to each file.
        for key in ("a", "b"):
            self.lab.capture(test_cli.tool(key=key))
        out, ops = self.trace("drain")
        self.assertEqual(json.loads(out)["next"], 2)
        body, pin = str(self.body.stat().st_ino), str(self.pin.stat().st_ino)
        start = ops.index(("write", body))
        self.assertEqual(ops[start:], [("write", body), ("sync", body), ("write", pin), ("sync", pin)])
        step = ops.index(("sync", body if target == "body" else pin), start) + 1
        previous = self.pin.read_bytes()
        for key in ("c", "d"):
            self.lab.capture(test_cli.tool(key=key))
        _, interrupted = self.trace("drain", fault=fault, step=step)
        file = self.body if target == "body" else self.pin
        self.assertEqual(interrupted[step - 1][1], str(file.stat().st_ino))
        if target == "body":
            self.assertEqual(self.pin.read_bytes(), previous)
            # The exact proposed successor is readable but unconfirmed.
            # A second failure must not publish or just resync cached data.
            contents, pin = self.body.read_bytes(), str(self.pin.stat().st_ino)
            _, failed = self.trace("export", fault="FAIL", step=2)
            self.assertEqual(failed, [("write", body), ("fail", body)])
            self.assertEqual(self.pin.read_bytes(), previous)
            out, recovery = self.trace("export")
            self.assertEqual(recovery[:4], [("write", body), ("sync", body), ("write", pin), ("sync", pin)])
            self.assertEqual(self.body.read_bytes(), contents)
            self.assertEqual(self.pin.read_bytes(), previous + self.slot.read_bytes())
            self.assertEqual(json.loads(out.splitlines()[0])["next"], 4)
            before = self.pin.read_bytes()
            self.lab.invoke("drain")
            self.assertEqual(self.pin.read_bytes(), before)
            self.assertEqual(self.lab.export()[0], out)
        elif fault == "FAIL":
            # A complete witness delta can remain visible in page cache
            # after EIO. Export must fail if refreshing it fails too.
            old = self.pin.stat().st_ino
            refresh = ops.index(("sync", pin)) + 1
            self.assertLess(refresh, start)
            self.trace("export", fault="FAIL", step=refresh)
            self.assertEqual(self.pin.stat().st_ino, old)
            self.assertEqual(list(self.pin.parent.glob("repin-*")), [])
            out, recovery = self.trace("export")
            fresh = self.pin.stat().st_ino
            self.assertNotEqual(fresh, old)
            self.assertIn(("sync", str(fresh)), recovery)
            self.assertIn(("sync", str(self.pin.parent.stat().st_ino)), recovery)
            header, *rows = map(json.loads, out.splitlines())
            self.assertEqual((header["next"], len(rows)), (4, 4))
            self.lab.invoke("drain")
            self.assertEqual(self.lab.export()[0], out)
        else:
            # Lost reply after the final sync. An identical delivery moves
            # the cursor only. The next empty drain has nothing left to do.
            raw, rows = self.lab.export()
            self.assertEqual(len({row["id"] for row in rows}), 4)
            self.lab.capture(test_cli.tool(key="d"))
            before = self.pin.read_bytes()
            self.lab.invoke("drain")
            after = self.pin.read_bytes()
            self.assertGreater(len(after), len(before))
            self.lab.invoke("drain")
            self.assertEqual(self.pin.read_bytes(), after)
            self.assertEqual(self.lab.export()[0], raw)

    @cost("tool")
    def test_body_sync_error(self):
        self.interrupt("body", "FAIL")

    @cost("tool")
    def test_witness_sync_error(self):
        self.interrupt("witness", "FAIL")

    @cost("tool")
    def test_kill_after_body(self):
        self.interrupt("body", "KILL")

    @cost("tool")
    def test_kill_after_witness(self):
        self.interrupt("witness", "KILL")

    @staticmethod
    def batch(start):
        rows = [dict(id=f"{i:064x}", session="a"*32, client="codex",
                     kind="ToolStarted", at_ms=i) for i in (start, start+1)]
        return json.dumps(rows).encode() + b"\n"

    @cost("tool")
    def test_partial_stale_and_unexplained_successors_are_preserved(self):
        _, ops = self.trace("bulk", data=self.batch(1))
        old = self.body.read_bytes()
        pin, previous_slot = self.pin.read_bytes(), self.slot.read_bytes()
        start = ops.index(("write", str(self.body.stat().st_ino)))
        self.trace("bulk", data=self.batch(3), fault="KILL", step=start + 2)
        body, proposal = self.body.read_bytes(), self.slot.read_bytes()
        boundary = len(old) + 4 + struct.unpack_from("<I", body, len(old))[0] + 64
        self.assertLess(boundary, len(body))
        for data, slot in ((body, b""), (body, previous_slot), (body, proposal[:-1]),
                           (body, proposal+b"x"), (body[:boundary], proposal),
                           (body[:-1], proposal), (body+b"x", proposal),
                           (body[:-1]+bytes([body[-1] ^ 1]), proposal),
                           (b"\0"+body[1:], proposal)):
            self.body.write_bytes(data)
            self.slot.write_bytes(slot)
            self.assertEqual(self.lab.invoke("export", fail=True), b"")
            self.assertEqual((self.body.read_bytes(), self.pin.read_bytes(), self.slot.read_bytes()),
                             (data, pin, slot))
        self.body.write_bytes(body)
        self.slot.write_bytes(proposal)
        # Bulk has no project copy. Recovery must use the private proposal.
        raw, rows = self.lab.export()
        self.assertEqual(rows, json.loads(self.batch(1)) + json.loads(self.batch(3)))
        self.lab.invoke("bulk", data=self.batch(3))
        self.assertEqual(self.lab.export()[0], raw)

    @cost("tool")
    def test_directory_sync_failure_and_full_disk_withhold_replies(self):
        out, ops = self.trace("bulk", data=self.batch(1))
        directory = ops.index(("sync", str(self.pin.parent.stat().st_ino))) + 1
        self.trace("bulk", data=self.batch(3), fault="FAIL_DIR", step=directory)
        old = self.lab.export()[0]
        self.assertEqual(json.loads(old.splitlines()[0])["sha256"], json.loads(out)["sha256"])
        for path in (self.slot, self.body, self.pin):
            # Discover each write from the original run. Cold open replaces
            # the witness, so use the final append for that file.
            step = len(ops)-1 if path == self.pin else ops.index(("write", str(path.stat().st_ino)))+1
            disk = Disk([self.pin.parent])
            self.trace("bulk", data=self.batch(3), fault="FULL", step=step)
            for i, change in enumerate(changes(self.lab.base / "changes")):
                disk.apply(i, *change)
            self.assertEqual(disk.tree(), Disk([self.pin.parent]).tree())
            if path != self.pin:
                self.assertEqual(self.lab.export()[0], old)
        self.assertEqual(self.lab.export()[1], json.loads(self.batch(1)) + json.loads(self.batch(3)))

    @cost("tool")
    def test_power_cut_at_each_batch_write_and_sync(self):
        self.lab.invoke("bulk", data=self.batch(1))
        before = self.lab.export()[0]
        folder = self.pin.parent
        disk = Disk([folder])
        reply, ops = self.trace("bulk", data=self.batch(3))
        recorded = list(changes(self.lab.base / "changes"))
        after = self.lab.export()[0]
        self.assertEqual(json.loads(after.splitlines()[0])["sha256"], json.loads(reply)["sha256"])
        start = ops.index(("write", str(self.slot.stat().st_ino)))
        self.assertEqual([kind for kind, _ in ops[start:]], ["write", "cut", "write", "sync", "write", "sync"])
        rand = random.Random(420)
        outcomes = set()
        for i, change in enumerate(recorded):
            disk.apply(i, *change)
            if i < start:
                continue
            for mode in ("none", "all", "ordered", "zeros", "gap"):
                files = disk.after_cut(rand, mode)[str(folder)]
                lay(files, folder)
                proc = subprocess.run([*self.lab.cli, "export"], env=self.lab.env, cwd=self.lab.tree,
                                      capture_output=True, timeout=10)
                if i == len(recorded)-1:
                    self.assertEqual((proc.returncode, proc.stdout), (0, after))
                elif proc.returncode:
                    self.assertGreater(proc.returncode, 0)
                    self.assertEqual(proc.stdout, b"")
                    self.assertEqual(Disk([folder]).tree()[str(folder)], files)
                    outcomes.add("stopped")
                else:
                    self.assertIn(proc.stdout, (before, after))
                    outcomes.add("prior" if proc.stdout == before else "complete")
                    # No successful pre-cut answer may change on restart.
                    self.assertEqual(self.lab.export()[0], proc.stdout)
        self.assertEqual(outcomes, {"prior", "complete", "stopped"})
