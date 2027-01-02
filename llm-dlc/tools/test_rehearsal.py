#!/usr/bin/env python3
"""Tests for rehearsal.py and the folder that stands in for the CDN: a promotion rehearsed on a made-up repository,
with a stand-in for everything the writer writes to, and nothing written to the repository that asked. No test
reaches a network: one that tried would fail. Every value is made up.
Run: ITL_ORIGINALS_OFF=1 python3 llm-dlc/tools/test_rehearsal.py"""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

import artifacts
import promotion
from factory.landing import rehearsal
from factory import borders
from factory.older import sync
from test_checkpoint import write_files
from test_promotion_records import LOG, LOG_BYTES, SESSION, Promotion, paths

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

NO_NETWORK = mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("a request went to the network"))


def rehearsal_job():
    location = Path(__file__).resolve().parents[2] / "verification/experiments/event-driven-commits/rehearse.py"
    spec = importlib.util.spec_from_file_location("rehearse_job", location)
    job = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(job)
    return job


def start_runner(test, job, tiny):
    """Start the rehearsal's own runner without access to modules from the surrounding checkout."""
    write_files(tiny, job.suite())
    preview = subprocess.run([sys.executable, "-EB", "lib/tools/test_costs.py", "run", "--dry-run"],
                             cwd=tiny, capture_output=True, text=True, timeout=10)
    test.assertEqual(preview.returncode, 0, preview.stderr)
    test.assertIn("test_slice", preview.stdout)
    # The preview only loads the runner. A file that a function imports later is missed by the run alone, which has its own state and its one made-up test.
    (tiny / "first.txt").write_text("first\n")
    with tempfile.TemporaryDirectory() as state:
        env = {"PATH": os.environ["PATH"], "HOME": state, "TMPDIR": state, "XDG_CACHE_HOME": state + "/cache", "ITL_TEST_RUNS": state + "/runs"}
        ran = subprocess.run([sys.executable, "-EB", "lib/tools/test_costs.py", "run", "--whole", "--only", "python"],
                             cwd=tiny, env=env, capture_output=True, text=True, timeout=30)
    test.assertEqual(ran.returncode, 0, ran.stderr)
    test.assertIn("1 of 1 passed", ran.stdout)
    guards = next(path for path in ("build/checks/test_guards", "lib/tools/test_guards") if (job.ROOT / path).is_dir())  # a guard that can't be started would let a test through to a live client
    test.assertEqual({guard.name for guard in (job.ROOT / guards).iterdir() if not shutil.which(guard.name, path=str(tiny / guards))}, set())


class StandInCdn(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.ident = "20261202T000000Z-" + "0" * 12
        self.root = self.base / self.ident  # as a rehearsal makes it: its stand-ins and its state folder in one folder, marked
        self.repo = self.base / "repo"
        self.repo.mkdir()
        for p in (mock.patch.object(sync, "REPO", self.repo), mock.patch.object(sync, "STATE", self.root / "state" / "llm-traces"),
                  NO_NETWORK, mock.patch.dict(os.environ, {"ITL_TRANSFERS_HOME": str(self.base / "transfers")})):
            p.start()
            self.addCleanup(p.stop)
        self.log = self.base / "log.jsonl.gz"
        self.log.write_bytes(gzip.compress(LOG_BYTES, mtime=0))
        self.key, self.url = f"raw-traces/{SESSION}/{LOG}.jsonl.gz", sync.log_url(SESSION, LOG)

    def stood_in(self, where=None, named=True, marked=True):
        self.root.mkdir(exist_ok=True)
        mark = self.root / sync.REHEARSAL_MARK
        mark.write_text(self.ident + "\n") if marked else mark.unlink(missing_ok=True)
        return mock.patch.dict(os.environ, {"LLM_TRACES_CDN": where or f"dir:{self.root / 'cdn'}", **({"ITL_REHEARSAL": self.ident} if named else {})})

    def test_a_folder_takes_every_put_and_read_and_nothing_reaches_the_real_cdn(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("LLM_TRACES_CDN", None)
            self.assertIsNone(sync.cdn_folder())
        with self.stood_in():
            self.assertEqual((sync.cdn_folder(), sync.served(self.url, LOG)), (self.root / "cdn", "absent"))
            sync.put_log(self.key, self.log)
            self.assertEqual((sync.served(self.url, LOG), sync.served(self.url, "0" * 64)), ("ok", "mismatch"))
            # As the bucket does: an object is created where there is none, and one that is there is never written over.
            other = self.base / "other.gz"
            other.write_bytes(gzip.compress(b"other bytes\n", mtime=0))
            sync.put_log(self.key, other)
            self.assertEqual(sync.served(self.url, LOG), "ok")
            self.assertEqual([p.name for p in (self.root / "cdn" / "raw-traces" / SESSION).iterdir()], [f"{LOG}.jsonl.gz"])
            # The real CDN, its bucket and its provider are refused by name, before any request is made.
            client = sync.R2Client("0" * 32, "made-up-id", "made-up-" + "value")
            for reach in (lambda: client.put(sync.CDN_BUCKET, self.key, self.log), lambda: client.delete(sync.CDN_BUCKET, self.key),
                          lambda: sync.wrangler_put(self.key, self.log), lambda: sync.cloudflare("GET", "/zones", "made-up")):
                with self.assertRaisesRegex(RuntimeError, "a folder stands in for the CDN"):
                    reach()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(sync.cmd_unpublish([SESSION, LOG]), 1)
            self.assertIn("a folder stands in for the CDN", err.getvalue())

    def test_a_stand_in_beside_the_machines_own_state_is_refused_and_never_passed_over(self):
        machine = Path.home() / ".local" / "state" / "llm-traces"
        with self.stood_in(), mock.patch.object(sync, "STATE", machine):
            with self.assertRaisesRegex(RuntimeError, "this machine's own"):
                sync.cdn_folder()
            with self.assertRaisesRegex(RuntimeError, "nothing was sent anywhere"):
                sync.put_log(self.key, self.log)  # whoever set it meant that nothing be published: it is not sent to R2 instead
            with self.assertRaisesRegex(RuntimeError, "this machine's own"):
                sync.served(self.url, LOG)  # nor is the real CDN asked in its place
        with self.stood_in("somewhere"), self.assertRaisesRegex(RuntimeError, "must be dir:PATH"):
            sync.put_log(self.key, self.log)
        # What an independent review found (2026-12-02): any state folder but the machine's default was enough, with no
        # rehearsal named, so the variables of a kept rehearsal left in a shell made a real upload "publish" to a folder
        # and record the log as public. The folder is taken only as its rehearsal sets it, all of it.
        elsewhere = mock.patch.object(sync, "STATE", self.base / "another-state" / "llm-traces")
        for wrong in (self.stood_in(named=False), self.stood_in(marked=False), contextlib.ExitStack()):
            with wrong:
                if isinstance(wrong, contextlib.ExitStack):
                    wrong.enter_context(self.stood_in())
                    wrong.enter_context(elsewhere)
                with self.assertRaisesRegex(RuntimeError, "not the rehearsal it belongs to"):
                    sync.put_log(self.key, self.log)
                with self.assertRaisesRegex(RuntimeError, "Nothing was sent anywhere"):
                    sync.served(self.url, LOG)
        # Only a rehearsal's writer publishes to the stand-in: an upload there would write URLs into the manifests.
        err = io.StringIO()
        with self.stood_in(), contextlib.redirect_stderr(err), mock.patch.object(sync, "Redactor", side_effect=AssertionError("it went on")):
            self.assertEqual(sync.cmd_upload(), 1)
        self.assertIn("a folder stands in for the CDN", err.getvalue())

    def test_no_command_runs_in_a_rehearsals_kept_checkout_outside_that_rehearsal(self):
        """A kept rehearsal's clean clone has a stand-in for its remote alone: the CDN, the state folder and the archive
        are stand-ins only in the environment its rehearsal gave the writer. Entered from an ordinary shell, `sync.py
        release` there reached the real CDN and wrote this machine's state folder."""
        clone = self.root / "checkout"
        (clone / ".git").mkdir(parents=True)
        (clone / ".git" / sync.REHEARSAL_CHECKOUT).write_text(self.ident + "\n")
        ran = []
        with mock.patch.object(sync, "REPO", clone), mock.patch.object(sync, "run", lambda cmd, args: ran.append(cmd) or 0), \
                mock.patch.object(sync, "save_perf", lambda cmd: None):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual([sync.main([cmd]) for cmd in ("release", "checkpoint", "upload", "commit", "check")], [2] * 5)
            self.assertIn(f"the clean clone of the rehearsal {self.ident}", err.getvalue())
            with mock.patch.dict(os.environ, {"ITL_REHEARSAL": "another-rehearsal"}), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(sync.main(["release"]), 2)
            self.assertEqual(ran, [])
            with mock.patch.dict(os.environ, {"ITL_REHEARSAL": self.ident}):  # the writer its rehearsal started
                self.assertEqual(sync.main(["perf"]), 0)
            self.assertEqual(ran, ["perf"])
        self.assertFalse((self.root / "cdn").exists())

        # The proof host's producers use linked jj workspaces. A matching environment is
        # usable there only while the shared repository identifies the actual member.
        shared = clone / ".git"
        worktree = shared / "worktrees" / "producer"
        worktree.mkdir(parents=True)
        linked = self.root / "producer"
        linked.mkdir()
        (linked / ".git").write_text("gitdir: ../checkout/.git/worktrees/producer\n")
        (worktree / "commondir").write_text("../..\n")
        (worktree / "gitdir").write_text(os.path.relpath(linked / ".git", worktree) + "\n")
        with self.stood_in(), mock.patch.object(sync, "REPO", linked):
            self.assertIsNone(sync.rehearsal_problem())
            with mock.patch.dict(os.environ, {"ITL_REHEARSAL": "another-scope"}):
                self.assertIsNotNone(sync.rehearsal_problem())
            (worktree / "gitdir").write_text("../elsewhere/.git\n")
            self.assertIsNotNone(sync.rehearsal_problem())

        sparse = self.root / "sparse"
        (sparse / ".jj").mkdir(parents=True)
        (sparse / ".jj/repo").write_text("../../checkout/.jj/repo\n")
        store = clone / ".jj/repo/store"
        store.mkdir(parents=True)
        (store / "git_target").write_text("../../../.git\n")
        (shared / "objects").mkdir()
        with self.stood_in(), mock.patch.object(sync, "REPO", sparse), \
                mock.patch("run_common.workspaces", return_value={"member": sparse}) as members:
            self.assertIsNone(sync.rehearsal_problem())
            members.return_value = {"member": linked}
            self.assertIsNotNone(sync.rehearsal_problem())


class Rehearsal(Promotion):
    """`sync.py release rehearse`: the writer in a clean clone, on stand-ins the rehearsal makes. The writer runs in this
    process, pointed at the clone and in the environment the rehearsal gives it, as the clone's own sync.py would."""

    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name)
        self.outputs = []
        mine = [NO_NETWORK, mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(base / "cache-home"), "ITL_TRANSFERS_HOME": str(base / "transfers")}),
                mock.patch.object(rehearsal, "ROOM", 0), mock.patch.object(rehearsal, "run_writer", self.writer)]
        for m in mine:
            m.start()
            self.addCleanup(m.stop)
        artifacts.Archive().close()  # a machine at work has an archive: a promotion, and so its rehearsal, is made where its journal is

    def checkpointed(self, rev="@-"):
        """A checkpoint, and the archive's uploader after it: the checkpoint's receipt is verified before anyone asks."""
        head = super().checkpointed(rev)
        archive = artifacts.Archive()
        try:
            archive.upload()
        finally:
            archive.close()
        return head

    def writer(self, s, checkout, head, env, log):
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
            for name, value in {**paths(checkout), "STATE": Path(env["XDG_STATE_HOME"]) / "llm-traces"}.items():
                stack.enter_context(mock.patch.object(sync, name, value))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            status = sync.run("release", ["--rev", head, "--skip-tests", rehearsal.SKIPPED])
        log.write_text(out.getvalue())
        self.outputs.append(out.getvalue())
        return status

    def rehearse(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = sync.run("release", ["rehearse", *args])
        return status, out.getvalue(), err.getvalue()

    def record(self):
        files = sorted(rehearsal.records(sync.services()).glob("*.json"))
        return json.loads(files[-1].read_text())

    def git(self, *args, repo=None):
        return subprocess.run(["git", "-C", str(repo or self.root), *args], capture_output=True, text=True).stdout.strip()

    def tools(self):
        """The commit a checkout that can rehearse is on: one that holds the rehearsal."""
        return self.commit("The tools", {"llm-dlc/tools/rehearsal.py": "# made up: these tests run the tools under test\n"})

    def untouched(self, base, develop, head):
        """Nothing of a rehearsal is in the repository that asked, on its remote or in its state folder."""
        self.assertEqual((self.remote_ref("main"), self.remote_ref("develop")), (base, develop))
        tag = f"refs/tags/{promotion.tag_name(head)}"
        self.assertEqual((self.git("rev-parse", "-q", "--verify", tag), self.git("rev-parse", "-q", "--verify", tag, repo=self.remote)), ("", ""))
        self.assertFalse(promotion.releases(sync.services()).exists())
        self.assertEqual(promotion._read(sync.services(), "publications.jsonl"), [])

    @cost("tool")
    def test_initialized_writer_rehearses_private_sample_delivery_and_acknowledgment(self):
        from factory.landing.commit_writer import Authority
        base = self.remote_ref("main")
        self.traced("Writer rehearsal", {"lib/b.txt": "two\n"})
        with contextlib.closing(artifacts.Archive()) as archive:
            archive.seal_log(sync.log_path(SESSION, LOG), LOG, "traces/rehearsal/log", session=SESSION)
        head = self.checkpointed()
        sync.log_path(SESSION, LOG).unlink()  # force recovery through the fixture archive
        Authority(self.root).initialize(self.tools(), "fixture")
        status, out, err = self.rehearse("--rev", head, "--keep")
        self.assertEqual(status, 0, err + out + "".join(self.outputs))
        record = self.record()
        self.assertTrue(record["stand_ins"]["initialized_writer"])
        self.assertEqual(record["work"]["published"], 1)
        self.assertTrue(all(record["checks"].values()))
        self.assertEqual(len(record["checks"]), 6)
        root = Path(record["kept"])
        self.assertFalse(list((root / "seed").rglob("*.gz")))
        self.assertEqual(record["seeded"]["logs"], {"the private archive": 1})
        self.assertIn("rehearsal progress seeding 1/1", out)
        self.assertIn("rehearsal progress verifying 1/1", out)
        self.assertEqual(subprocess.check_output(["git", "--git-dir", str(root / "remote.git"), "rev-parse", "main"],
                                                  text=True).strip(), head)
        self.untouched(base, head, head)

    @cost("tool")
    def test_initialized_rehearsal_can_publish_a_corrected_capture_without_importing_host_streams(self):
        from capture_store import CaptureStore
        from factory.landing.commit_writer import Authority

        base = self.remote_ref("main")
        value = "198.51." + "100.46"
        source = self.root.parent / "made-up.jsonl"
        source.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": value}}) + "\n")

        def initial_policy():
            decisions = {sync.ALLOWLIST.name: {"fixture": {"kind": "public-ip", "value": value}}}
            with mock.patch.object(sync, "decisions_at", return_value=decisions):
                return sync.Redactor(at=base)

        original = CaptureStore(self.root.parent / "fixture-cuts").capture(source, SESSION, SESSION, initial_policy())[2]
        named = hashlib.sha256(original).hexdigest()
        self.assertIn(value.encode(), original)
        with mock.patch.multiple("test_promotion_records", LOG=named, LOG_BYTES=original):
            self.traced("A policy change", {"lib/b.txt": "two\n"})
        with contextlib.closing(artifacts.Archive()) as archive:
            archive.seal_log(sync.log_path(SESSION, named), named, "traces/rehearsal/log", session=SESSION)
        head = self.checkpointed()
        Authority(self.root).initialize(self.tools(), "fixture")
        corrected = {}

        def synthetic_stream(s, checkout, target, env, log):
            cuts = CaptureStore(Path(env["ITL_ORIGINALS_HOME"]) / "trace-cuts")
            with mock.patch.object(sync, "STATE", Path(env["XDG_STATE_HOME"]) / "llm-traces"):
                cuts.capture(source, SESSION, SESSION, initial_policy())
                current = sync.Redactor(at=head)
                corrected["bytes"] = cuts.capture(source, SESSION, SESSION, current)[2]
                corrected["cut"] = cuts.rendition(SESSION, named, current)["cutId"]
            return self.writer(s, checkout, target, env, log)

        with mock.patch.object(rehearsal, "run_writer", synthetic_stream):
            status, out, err = self.rehearse("--rev", head, "--keep")
        self.assertEqual(status, 0, err + out + "".join(self.outputs))
        record = self.record()
        self.assertTrue(all(record["checks"].values()))
        root = Path(record["kept"])
        with Authority(root / "checkout").ledger() as ledger:
            row, = ledger.db.execute("SELECT payload FROM events WHERE kind='TracePublished'")
            self.assertEqual(json.loads(row[0])["cutId"], corrected["cut"])
        cdn = root / "cdn" / "raw-traces" / SESSION
        self.assertFalse((cdn / f"{named}.jsonl.gz").exists())
        served, = cdn.glob("*.jsonl.gz")
        self.assertEqual(gzip.decompress(served.read_bytes()), corrected["bytes"])
        self.assertNotIn(value.encode(), corrected["bytes"])
        self.untouched(base, head, head)

    # guards: esc-07436b597316482289c1fb65fe541b34
    @cost("tool")
    def test_rehearsal_job_checks_tools_before_launch_and_afterward_and_forwards_progress(self):
        job = rehearsal_job()
        start_runner(self, job, self.root.parent / "tiny")
        job.ROOT = self.root.parent / "export"
        old = {f"llm-dlc/tools/{name.replace('.', '/')}.py" for name in borders.moved()}
        self.assertEqual([path for path in job.WRITER_TOOLS if path in old or not (Path(__file__).resolve().parents[2] / path).is_file()], [],
                         "it compares the code itself, not a short file under an old name")
        implementation = "factory/older/sync.py"
        self.assertIn(implementation, job.WRITER_TOOLS)
        job.WRITER_TOOLS = (implementation,)
        result = sync.STATE / "rehearsals" / "receipt.json"
        result.parent.mkdir(parents=True)
        rel = "llm-dlc/tools/sync.py"
        script = (
            "from pathlib import Path\nimport os\n"
            "Path('started').write_text(os.environ['LLM_TRACES_PROCESSES'])\n"
            "print('rehearsal progress seeding 1/1')\n"
            "print('  | a long review ' + 'x' * 50000)\n"
            "print('  | {\"verified\":1,\"total\":2,\"expandedBytes\":3,\"remainingBytes\":2,"
            "\"retries\":0,\"expandedBytesPerSecond\":1,\"etaSeconds\":2}')\n"
            f"print('  record: ' + {str(result)!r})\n"
        )
        (job.ROOT / rel).parent.mkdir(parents=True)
        (job.ROOT / rel).write_text(script)
        older = self.commit("Earlier writer", {rel: "raise SystemExit(1)\n", implementation: "# same code\n"})
        current = self.commit("Matching tools", {rel: script})
        log, started = io.StringIO(), self.root / "started"
        receipt = {"stand_ins": {"initialized_writer": True, "tools": current, "commit_is_on_the_remote_develop": True},
                   "base": "base", "commit": "head", "result": rehearsal.REHEARSED, "checks": {"readback": True},
                   "work": {"to_publish": 2}, "seeded": {"pending": 2}}
        with mock.patch.dict(os.environ, VERIFY_RUNNER_ROOT=str(self.root), VERIFY_CPUS="6"), contextlib.redirect_stderr(log):
            os.environ["VERIFY_SOURCE_COMMIT"] = older
            with self.assertRaisesRegex(RuntimeError, "writer differs"):
                job.stock("base", "head", initialized=True)
            self.assertFalse(started.exists())
            os.environ["VERIFY_SOURCE_COMMIT"] = current
            for path in (self.root / rel, self.root / implementation):
                clean = path.read_text()
                path.write_text(clean + "print('dirty')\n")
                with self.assertRaisesRegex(RuntimeError, "writer differs"):
                    job.stock("base", "head", initialized=True)
                self.assertFalse(started.exists())
                path.write_text(clean)
            result.write_text(json.dumps(receipt))
            self.assertEqual(job.stock("base", "head", initialized=True)["tools"], current)
            self.assertEqual(started.read_text(), "6")
            self.assertIn("seeding 1/1", log.getvalue())
            self.assertIn('"etaSeconds": 2', log.getvalue())
            self.assertNotIn("a long review", log.getvalue())
            del os.environ["VERIFY_CPUS"]
            receipt["stand_ins"]["tools"] = older
            result.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(RuntimeError, "writer differs"):
                job.stock("base", "head", initialized=True)
            self.assertEqual(started.read_text(), "2")

    @cost("tool")
    def test_a_rehearsal_promotes_on_stand_ins_from_a_clean_clone_and_leaves_the_repository_as_it_was(self):
        base = self.remote_ref("main")
        # A redaction decision a person took at this machine's terminal, in a commit that is on develop only: the
        # promotion goes by this machine's record of it, and so must the rehearsal's own state folder.
        entry = {"kind": "long-token", "status": "approved", "value": "made-up-value", "reason": "a made-up decision of a person"}
        sync.record_decisions(sync.ALLOWLIST.name, {"abcd1234": entry})
        self.traced("First slice", {"lib/b.txt": "two\n", "llm-dlc/allowlist.json": json.dumps({"schema": sync.ALLOWLIST_SCHEMA, "entries": {"abcd1234": entry}})})
        head = self.checkpointed()
        tools = self.tools()  # not checkpointed: the tools need not be on develop, and the commit promoted is not theirs
        manifest = sync.manifest_path(SESSION).read_bytes()
        status, out, err = self.rehearse("--rev", head, "--keep")
        self.assertEqual(status, 0, err + out + "".join(self.outputs))
        record = self.record()
        self.assertEqual((record["result"], record["base"], record["commit"], record["stand_ins"]["tools"]), (rehearsal.REHEARSED, base, head, tools))
        self.assertEqual((all(record["checks"].values()), len(record["checks"])), (True, 5))
        self.assertEqual((record["seeded"]["pending"], record["seeded"]["logs"], record["seeded"]["missing"]), (1, {"this checkout": 1}, []))
        self.assertEqual((record["seeded"]["decided"], record["seeded"]["facts"]), (1, 1))  # the person's record; the checkpoint's bindings
        self.assertEqual((record["seeded"]["journal"], record["receipt"]["held"]["originals"]), (True, {"verified": 1}))  # the checkpoint's receipt, from the copy of the journal
        # The clean clone had no log: the writer took it from the stand-in archive by its digest, and published it once.
        work = record["work"]
        self.assertEqual((work["published"], work["from"], work["workspace_adoptions"], work["manifest_rewrites"], work["commits_made"]),
                         (1, {"the private archive": 1}, 0, 0, 0))
        self.assertIn("eligible_cut_to_main", record["timing_seconds"])
        self.assertEqual((record["receipt"]["commit"], record["receipt"]["test"]["skipped"]), (head, rehearsal.SKIPPED))
        root = Path(record["kept"])
        stand_in = root / "remote.git"
        self.assertEqual((self.git("rev-parse", "refs/heads/main", repo=stand_in), self.git("rev-parse", "refs/heads/develop", repo=stand_in)), (head, head))
        self.assertEqual(self.git("rev-parse", f"refs/tags/{promotion.tag_name(head)}^{{commit}}", repo=stand_in), head)
        served = root / "cdn" / "raw-traces" / SESSION / f"{LOG}.jsonl.gz"
        self.assertEqual(hashlib.sha256(gzip.decompress(served.read_bytes())).hexdigest(), LOG)
        self.assertFalse((root / "checkout" / "llm-dlc" / "traces" / SESSION / "logs").exists())
        # And here: the remote, the tags, the facts, the manifest and the log are as they were.
        self.untouched(base, head, head)
        self.assertEqual(sync.manifest_path(SESSION).read_bytes(), manifest)
        self.assertIn("rehearsed: the stand-in's main went", out)
        self.assertIn("nothing here writes to origin", out)
        self.assertEqual([r["id"] for r in promotion.pilot(sync.services())["rehearsals"]], [record["id"]])
        # The real promotion afterwards starts from nothing the rehearsal left: the log is still to publish.
        self.assertEqual(promotion.inventory(sync.services(), base, head, archive=False, test=None)["held"]["traces"], {"pending": 1})

    @cost("tool")
    def test_a_log_withheld_in_a_workspace_here_is_not_published_by_the_rehearsal_either(self):
        base = self.remote_ref("main")
        self.traced("A slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        self.tools()
        m = json.loads(sync.manifest_path(SESSION).read_text())  # withheld since, in this workspace's manifest and no commit
        m["logs"][LOG].update(withdrawn="withheld before publication by a person: it may name a customer", withheldOccurrence="20261202T000000Z-" + "0" * 16)
        sync.manifest_path(SESSION).write_text(json.dumps(m))
        status, out, err = self.rehearse("--rev", head)
        self.assertEqual(status, 0, err + out + "".join(self.outputs))
        record = self.record()
        self.assertEqual((record["seeded"]["withheld"], record["seeded"]["pending"], record["work"]["published"]), (1, 0, 0))
        self.assertEqual((record["receipt"]["withdrawn"], record["receipt"]["held"]["trace_logs"]), ([f"{SESSION}/sha256:{LOG}"], {"withdrawn": 1}))
        self.untouched(base, head, head)  # the mark became a fact of the rehearsal, not of this machine

    @cost("tool")
    def test_a_rehearsal_that_is_blocked_says_why_and_its_folder_is_removed(self):
        base = self.remote_ref("main")
        self.traced("A slice whose log is nowhere", {"lib/b.txt": "two\n"}, stored=False)
        head = self.checkpointed()
        self.tools()
        status, out, err = self.rehearse("--rev", head)
        self.assertEqual(status, 1, out)
        record = self.record()
        self.assertEqual((record["result"], record["seeded"]["missing"], record["kept"]), ("blocked", [f"{SESSION}/{LOG}"], None))
        self.assertIn("cannot be published", record["reason"])
        self.assertIn("rehearsal blocked", err)
        self.assertFalse(record["checks"]["the stand-in's main is the commit itself"])
        self.assertEqual(list(rehearsal.home().iterdir()), [])  # the stand-ins are gone; the record is in the state folder
        self.untouched(base, head, head)

    @cost("tool")
    def test_what_a_killed_rehearsal_left_is_swept_and_a_kept_or_running_one_is_not(self):
        where = rehearsal.home()
        gone = subprocess.Popen([sys.executable, "-c", "pass"])
        gone.wait()

        def left(name, owner, marked=True):
            root = where / name
            (root / "checkout").mkdir(parents=True)
            (root / "checkout" / "file").write_text("made up\n")
            if marked:
                (root / sync.REHEARSAL_MARK).write_text(name + "\n")
            if owner is not None:
                (root / rehearsal.OWNER).write_text(json.dumps(owner))
            return root
        killed = left("killed", {"pid": gone.pid, "start": "1", "keep": False})
        kept = left("kept", {"pid": gone.pid, "start": "1", "keep": True})
        at_work = left("at-work", {"pid": os.getpid(), "start": rehearsal.process_start(os.getpid()), "keep": False})
        reused = left("number-given-again", {"pid": os.getpid(), "start": "1", "keep": False})  # this process has the number, and is not it
        unknown = left("no-record", None)
        other = left("not-a-rehearsal", {"pid": gone.pid, "start": "1", "keep": False}, marked=False)
        self.assertEqual(rehearsal.sweep(sync.services(), where), ["killed", "number-given-again"])
        self.assertEqual([p.exists() for p in (killed, reused, kept, at_work, unknown, other)], [False, False, True, True, True, True])
        # A rehearsal says who runs it, sweeps as it starts, and leaves nothing of its own.
        self.traced("A slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        self.tools()
        status, out, err = self.rehearse("--rev", head)
        self.assertEqual(status, 0, err + out)
        self.assertEqual(sorted(p.name for p in where.iterdir()), ["at-work", "kept", "no-record", "not-a-rehearsal"])

    @cost("tool")
    def test_what_cannot_be_rehearsed_is_refused_before_anything_is_made(self):
        base = self.remote_ref("main")
        self.traced("A slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        status, _, err = self.rehearse("--rev", head)
        self.assertEqual(status, 1)
        self.assertIn("has no rehearsal", err)  # the commit this checkout is on does not hold the tools a clean clone would run
        self.tools()
        for args, why in ((("--rev", base), "there is nothing between them"), (("--rev", head, "--base", head), "there is nothing between them"),
                          (("--rev", "no-such-revision"), "must name exactly one revision")):
            status, _, err = self.rehearse(*args)
            self.assertEqual(status, 1, args)
            self.assertIn(why, err)
        self.assertEqual(self.rehearse("--rev")[0], 2)
        self.assertFalse(rehearsal.home().exists() and any(rehearsal.home().iterdir()))
        self.assertFalse(rehearsal.records(sync.services()).exists())

    @cost("tool")
    def test_a_commit_that_is_not_on_develop_is_rehearsed_and_said_not_to_be_promotable_yet(self):
        self.traced("A slice", {"lib/b.txt": "two\n"})
        self.checkpointed()
        self.tools()  # a commit that is not checkpointed: it is what is rehearsed here
        status, out, err = self.rehearse("--rev", "@-")
        self.assertEqual(status, 0, err + out)
        # With the result, not only among the stand-ins: the promotion itself refuses this commit until it is on develop.
        self.assertIn("not promotable yet", out)
        self.assertFalse(self.record()["stand_ins"]["commit_is_on_the_remote_develop"])

    @cost("tool")
    def test_a_writer_started_as_a_rehearsal_refuses_a_remote_that_is_not_a_folder_or_storage_that_is_real(self):
        base = self.remote_ref("main")
        self.traced("A slice", {"lib/b.txt": "two\n"})
        head = self.checkpointed()
        # As a rehearsal sets them: it names itself, and one folder it made and marked holds its CDN, its state and its clone.
        made = Path(self.tmp.name)
        (made / sync.REHEARSAL_MARK).write_text(made.name + "\n")
        stand_ins = {"ITL_REHEARSAL": made.name, "LLM_TRACES_CDN": f"dir:{made / 'cdn'}"}
        clone_mark = self.root / ".git" / sync.REHEARSAL_CHECKOUT
        clone_mark.write_text(made.name + "\n")

        def release():
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                return sync.run("release", ["--rev", head, "--skip-tests", rehearsal.SKIPPED]), err.getvalue()
        with mock.patch.dict(os.environ, stand_ins), mock.patch.object(promotion, "push", side_effect=AssertionError("pushed")):
            self.assertIsNone(promotion.promotion_records.out_of_bounds(sync.services()))  # this fixture's remote is a folder and its store a folder
            self.git("remote", "set-url", "origin", "https://example.invalid/made-up.git")
            self.assertEqual(release(), (1, "not promoted: a rehearsal's origin is a folder on this machine, and this checkout's is not: nothing was done\n"))
            self.git("remote", "set-url", "origin", str(self.remote))
            with mock.patch.dict(os.environ, {"LLM_TRACES_CDN": ""}):
                self.assertIn("a rehearsal has a folder for its CDN", release()[1])
            with mock.patch.dict(os.environ, {"ITL_ORIGINALS_STORE": ""}):
                self.assertIn("a rehearsal has a private archive of its own", release()[1])
            # The variables of a rehearsal set where they do not belong (a kept one's, left in a shell): this checkout is
            # not that rehearsal's clone, and is not promoted to its own remote with its logs in a folder.
            other = made / "20261202T000000Z-000000000000"
            (other / "state").mkdir(parents=True)
            (other / sync.REHEARSAL_MARK).write_text(other.name + "\n")
            with mock.patch.dict(os.environ, {"ITL_REHEARSAL": other.name, "LLM_TRACES_CDN": f"dir:{other / 'cdn'}"}), \
                    mock.patch.object(sync, "STATE", other / "state" / "llm-traces"):
                self.assertIn("this checkout is not that clone", release()[1])
            # One rehearsal, all of it: with the name and the stand-ins of this one and a checkout that is not marked
            # as its clone, or a state folder that is not its own, the writer does nothing.
            clone_mark.unlink()
            self.assertIn("runs in its clean clone (this is not one)", release()[1])
            clone_mark.write_text(made.name + "\n")
            with mock.patch.object(sync, "STATE", other / "state" / "llm-traces"):
                self.assertIn(f"keeps its state in that rehearsal's folder (it is {other.name})", release()[1])
        clone_mark.unlink()
        # A kept rehearsal's state folder left set alone (XDG_STATE_HOME), with no rehearsal named and no stand-in for the
        # CDN: it records as public what the rehearsal put in a folder, and a real promotion that read it found nothing
        # to publish and moved `main` with those logs nowhere (an independent review, 2026-12-02). Refused, by the writer
        # and by every other command of this checkout.
        with mock.patch.object(sync, "STATE", other / "state" / "llm-traces"), mock.patch.object(promotion, "push", side_effect=AssertionError("pushed")):
            status, err = release()
            self.assertEqual((status, self.remote_ref("main")), (1, base))
            self.assertIn("not promoted: a rehearsal has a folder for its CDN", err)
            self.assertEqual(sync.rehearsal_state(), other.name)
            self.assertIn(f"this command's state folder is the rehearsal {other.name}'s", sync.rehearsal_problem())
            said = io.StringIO()
            with contextlib.redirect_stderr(said):
                self.assertEqual((sync.main(["adopt-logs"]), sync.main(["hook"])), (2, 0))  # a hook does nothing, quietly
            self.assertIn("Nothing was done; unset it", said.getvalue())
        # And the stand-in for the CDN alone, with no rehearsal named, is the writer's to refuse before anything else.
        with mock.patch.dict(os.environ, {"LLM_TRACES_CDN": stand_ins["LLM_TRACES_CDN"]}), mock.patch.object(promotion, "push", side_effect=AssertionError("pushed")):
            os.environ.pop("ITL_REHEARSAL", None)
            self.assertIn("not the rehearsal it belongs to", release()[1])
        self.assertEqual((self.remote_ref("main"), self.puts if hasattr(self, "puts") else []), (base, []))


class Runner(unittest.TestCase):
    # guards: esc-18c9cfa3ebc1485f8602cc84b09d4a57
    def test_the_check_of_the_writer_reads_the_code_behind_an_old_name(self):
        job, root = rehearsal_job(), Path(__file__).resolve().parents[2]
        source, tested = "a" * 40, "b" * 40
        planted = None

        def show(command, cwd):
            revision, path = command[2].split(":", 1)
            return (root / path).read_bytes() + (b"# planted\n" if (revision, path) == (tested, planted) else b"")

        with (mock.patch.dict(os.environ, VERIFY_SOURCE_COMMIT=source), mock.patch.object(job.subprocess, "check_output", show)):
            job.check_writer(root, tested)
            for planted in (*(f"build/landing/{name}.py" for name in ("writer_publication", "rehearsal", "writer_effects", "writer_ledger")),
                            *(f"build/publication/archive/{name}.py" for name in (
                                "served_logs", "trace_store", "trace_uploader", "artifacts", "capture_store", "transfer_budget"))):
                with self.subTest(planted), self.assertRaisesRegex(RuntimeError, "writer differs from job source in " + planted):
                    job.check_writer(root, tested)

    # guards: esc-467860701f054355a096b8432e744fa8 esc-07436b597316482289c1fb65fe541b34
    @cost("tool")
    def test_the_rehearsals_own_test_runner_starts_without_this_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            start_runner(self, rehearsal_job(), Path(folder))


if __name__ == "__main__":
    unittest.main()
