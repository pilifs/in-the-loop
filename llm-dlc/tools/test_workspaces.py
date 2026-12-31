#!/usr/bin/env python3
"""sync.py across jj workspaces: what one workspace's `check` makes of commits only another holds, and
`sync.py regenerate` settling the conflicts that two lines' generated trace files make when merged.

Each test builds a real colocated jj repository in a temporary folder, with made-up sessions: the
behaviour under test is jj's (which commits a revset reaches, what a merge leaves in conflict)."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import decisions
import metrics
from factory.older import sync
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PRICING = sync.PRICING  # the real price list, read only
README = f"# Made-up repo\n\nIntro line.\n\n{sync.INDEX_BEGIN}\n{sync.INDEX_END}\n\nClosing line.\n"


class ManifestUnion(unittest.TestCase):
    """trace_publication.union: two snapshots of one session's manifest as one, or a refusal."""

    def manifest(self, log, ended, commits=(), logs=None, **more):
        entry = lambda sha: {"bytes": 10, "lines": 1, "gzip_bytes": 5, "url": None}
        return {"schema": sync.SCHEMA, "session_id": "s", "status": "open", "title": f"as of {ended}", "ended": ended,
                "log": {"sha256": log}, "subagents": [],
                "commits": [{"change_id": change, "commit_id": None, "immutable": False, "summary": change, "body": "", "log_sha256": sha}
                            for change, sha in commits],
                "logs": {sha: entry(sha) for sha in {log, *(sha for _, sha in commits)}} | (logs or {}),
                "redaction_policy": 9, **more}

    def test_the_later_snapshot_stands_with_both_sides_commits_and_only_the_logs_still_referred_to(self):
        import trace_publication
        a, b, c, d = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)
        earlier = self.manifest(b, "2026-01-01T02:00:00Z", [("k1", a), ("k2", b)], status="ended")
        later = self.manifest(d, "2026-01-01T03:00:00Z", [("k1", a), ("k3", c)], redaction_policy=8,
                              subagents=[{"agent": "x", "log": {"sha256": "e" * 64}}], logs={"e" * 64: {"bytes": 1}})
        for left, right in ((earlier, later), (later, earlier)):  # whichever side the merge calls the first
            m = trace_publication.union(left, right)
            self.assertEqual((m["log"]["sha256"], m["title"], m["status"]), (d, "as of 2026-01-01T03:00:00Z", "open"))
            self.assertEqual([c_["change_id"] for c_ in m["commits"]], ["k1", "k2", "k3"])
            self.assertEqual(sorted(m["logs"]), [a, b, c, d, "e" * 64])
            self.assertEqual(m["redaction_policy"], 9)
        # The earlier side's current log, which no commit names, is not listed: nothing here stores it.
        loose = self.manifest(b, "2026-01-01T02:00:00Z", [("k1", a)])
        self.assertEqual(sorted(trace_publication.union(loose, later)["logs"]), [a, c, d, "e" * 64])
        # The writer must also keep an admitted, unaddressed snapshot even when no live commit names it.
        from factory.landing import writer_commit
        historical = "f" * 64
        loose["logs"][historical] = {"bytes": 10, "lines": 1, "gzip_bytes": 5, "url": None}
        later["logs"][c].update(cutId="one", stream="s", generation=2)
        host, checker = mock.Mock(), mock.Mock()
        host.call.side_effect = [b"base\n", b"llm-dlc/traces/s/manifest.json\0", b"llm-dlc/traces/s/manifest.json\0"]
        host.ref.return_value = "line"
        checker.manifest.side_effect = lambda revision, _: {"line": later, "private": loose}[revision]
        merged = writer_commit.merge_inputs(host, checker, ["line", "private"], {})["s"]
        self.assertEqual(checker.manifest.call_count, 2)
        self.assertEqual(merged["logs"].keys(), loose["logs"].keys() | later["logs"].keys())
        self.assertEqual(merged["logs"][historical], loose["logs"][historical])
        self.assertEqual(merged["logs"][c], later["logs"][c])
        # A producer that brings the line in names its own commit first. The line's cut stands all the same.
        loose["logs"][c] = {**later["logs"][c], "cutId": "two"}
        checker.manifest.reset_mock()
        host.call.side_effect = [b"base\n", b"llm-dlc/traces/s/manifest.json\0", b"llm-dlc/traces/s/manifest.json\0"]
        merged = writer_commit.merge_inputs(host, checker, ["private", "line"], {}, line="line")["s"]
        host.ref.assert_called_once()
        self.assertEqual(checker.manifest.call_count, 2)
        self.assertEqual(merged["logs"][c], later["logs"][c])
        del loose["logs"][c]
        # A change one side saw published is the published entry; a withdrawal on either side stands.
        published = json.loads(json.dumps(earlier))
        published["commits"][0].update(immutable=True, commit_id="f" * 40)
        published["logs"][a] = {"bytes": 10, "lines": 1, "gzip_bytes": 5, "url": None, "withdrawn": "a made-up reason"}
        addressed = json.loads(json.dumps(later))
        addressed["logs"][a]["url"] = "https://cdn.example.invalid/a"
        m = trace_publication.union(addressed, published)
        self.assertEqual((m["commits"][0]["commit_id"], m["logs"][a].get("withdrawn"), m["logs"][a]["url"]), ("f" * 40, "a made-up reason", None))
        # One side knows a log's address and the other does not yet: the address is kept.
        self.assertEqual(trace_publication.union(addressed, earlier)["logs"][a]["url"], "https://cdn.example.invalid/a")
        # A snapshot one side published and no commit names is kept, with its address: it is still served there.
        served = json.loads(json.dumps(loose))
        served["logs"][b]["url"] = "https://cdn.example.invalid/b"
        m = trace_publication.union(served, later)
        self.assertEqual(sorted(m["logs"]), [a, b, c, d, "e" * 64])
        self.assertEqual(m["logs"][b]["url"], "https://cdn.example.invalid/b")

    def test_a_frozen_publication_keeps_its_verified_links_and_the_growing_session(self):
        import trace_publication
        a, b = "a" * 64, "b" * 64
        base = {"session_id": "session", "status": "open", "logs": {a: {"bytes": 6, "url": None}}}
        active = {**base, "status": "continued", "logs": {b: {"bytes": 9, "url": None}}}
        url = lambda sid, sha: f"https://example.test/{sid}/{sha}"
        frozen = {**base, "logs": {a: {"bytes": 6, "url": url("session", a)}}}
        for one, other in ((frozen, active), (active, frozen)):
            merged = trace_publication.reconcile(base, one, other, url)
            self.assertEqual((merged["status"], set(merged["logs"]), merged["logs"][a]), ("continued", {a, b}, frozen["logs"][a]))
        frozen["logs"][a]["bytes"] = 4
        self.assertIsNone(trace_publication.reconcile(base, active, frozen, url))

    def test_a_real_disagreement_is_refused(self):
        import trace_publication
        a, b = "a" * 64, "b" * 64
        one = self.manifest(b, "2026-01-01T02:00:00Z", [("k1", a)])
        resized = json.loads(json.dumps(one))
        resized.update(log={"sha256": "c" * 64}, ended="2026-01-01T03:00:00Z")
        resized["logs"]["c" * 64] = resized["logs"][b]
        resized["logs"][a] = {**resized["logs"][a], "bytes": 11}
        self.assertIsNone(trace_publication.union(one, resized), "one log, two sizes")
        self.assertIsNone(trace_publication.union(one, {**one, "title": "told another way"}), "one current log, two descriptions")
        self.assertIsNone(trace_publication.union(one, {**one, "session_id": "another"}))
        other_log = json.loads(json.dumps(one))
        other_log["log"] = {"sha256": "c" * 64}
        other_log["logs"]["c" * 64] = other_log["logs"].pop(b)
        self.assertIsNone(trace_publication.union(one, other_log), "two current logs of the same moment")
        self.assertIsNone(trace_publication.union(one, {"session_id": "s", "schema": sync.SCHEMA, "log": "not a manifest"}))
        self.assertEqual(trace_publication.union(one, json.loads(json.dumps(one))), one)


@unittest.skipUnless(shutil.which("jj"), "needs jj")
class Workspaces(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com",
                                                "JJ_CONFIG": str(self.base_dir / "jj-config.toml"),
                                                # no test here reads or writes this machine's private archive
                                                "ITL_ORIGINALS_OFF": "1", "ITL_ORIGINALS_HOME": str(self.base_dir / "originals"),
                                                "ITL_ORIGINALS_STORE": f"dir:{self.base_dir / 'store'}",
                                                "ITL_ORIGINALS_CACHE": str(self.base_dir / "originals-cache"),
                                                "ITL_ORIGINALS_RESERVE": "0", "ITL_ORIGINALS_UPLOAD": "manual"})
        self.env.start()
        (self.base_dir / "jj-config.toml").write_text('[ui]\nconflict-marker-style = "diff"\n')
        self.a = self.base_dir / "a"
        self.a.mkdir()
        with self.at(self.a):
            self.run_jj("git", "init", "--colocate")
            sync.CHANGES_README.parent.mkdir(parents=True)
            sync.CHANGES_README.write_text(README)
            sync.TRACES.mkdir(parents=True)
            sync.write_index()
            self.base = self.commit("base")

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    @contextlib.contextmanager
    def at(self, root: Path):
        """sync.py's paths pointed at one workspace, as when its own copy of sync.py runs there."""
        llm = root / "llm-dlc"
        values = {"REPO": root, "CHANGES": llm, "TRACES": llm / "traces", "INDEX": llm / "index.json",
                  "CHANGES_README": llm / "README.md", "TRACES_README": llm / "traces" / "README.md",
                  "METRICS_ROLLUP": llm / "traces" / "metrics.json", "SESSION_NOTES": llm / "session-notes",
                  "DECISIONS": llm / "decisions", "PRICING": PRICING, "STATE": self.base_dir / "state"}
        with contextlib.ExitStack() as stack:
            for name, value in values.items():
                stack.enter_context(mock.patch.object(sync, name, value))
            yield

    def run_jj(self, *args: str) -> str:
        r = sync.jj(*args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def commit(self, message: str) -> str:
        """Commit @ with `message` and return its change id."""
        self.run_jj("commit", "-m", message)
        return self.run_jj("log", "--no-graph", "-r", "@-", "-T", "change_id").strip()

    def add_session(self, sid: str, sha: str, title: str):
        """A made-up session: its manifest and metrics.json, then the generated files, as `sync` leaves them."""
        m = {"schema": sync.SCHEMA, "session_id": sid, "title": title, "status": "done",
             "started": "2026-01-01T00:00:00Z", "ended": "2026-01-01T01:00:00Z", "duration_seconds": 3600,
             "models": ["made-up-model"], "tools": {}, "commits": [],
             "log": {"sha256": sha}, "logs": {sha: {"bytes": 1, "lines": 1, "gzip_bytes": 1, "url": None}},
             "stats": {"turns": 1, "api_calls": 1, "tool_calls": 0, "tool_errors": 0, "compactions": 0,
                       "peak_context_tokens": 1,
                       "usage": {"input_tokens": 1, "output_tokens": 1, "cache_read_input_tokens": 0,
                                 "cache_creation_input_tokens": 0}}}
        sync.session_dir(sid).mkdir(parents=True, exist_ok=True)
        sync.manifest_path(sid).write_text(json.dumps(m, indent=2) + "\n")
        sync.summary_path(sid).write_text(f"# {title}\n")
        doc = metrics.session(m, [], [], json.loads(PRICING.read_text()), lambda s: s)
        sync.metrics_path(sid).write_text(metrics.dumps(metrics.bounded(doc)))
        sync.write_index()

    def traced(self, message: str, sid: str, sha: str) -> str:
        return self.commit(f"{message}\n\n{sync.TRAILER}: {sid} sha256:{sha}\n")

    def two_lines(self) -> Path:
        """Session A committed in workspace a, session B in workspace b, both from the base commit."""
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            self.line_a = self.traced("A's change", "session-a", "a" * 64)
        b = self.base_dir / "b"
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(b))
        with self.at(b):
            self.add_session("session-b", "b" * 64, "Made-up B")
            self.line_b = self.traced("B's change", "session-b", "b" * 64)
        return b

    def regenerate(self) -> tuple[int, str, str]:
        with mock.patch("sys.stdout", io.StringIO()) as out, mock.patch("sys.stderr", io.StringIO()) as err:
            code = sync.cmd_regenerate([])
        return code, out.getvalue(), err.getvalue()

    # check: only the history of @

    def test_another_workspaces_commits_are_not_this_ones_to_check(self):
        b = self.two_lines()
        with self.at(self.a):
            errors, _ = sync.check_trailers(sync.all_manifests())
            self.assertEqual(errors, [])  # session-b's manifest is only in b's tree
        with self.at(b):
            errors, _ = sync.check_trailers(sync.all_manifests())
            self.assertEqual(errors, [])

    def test_a_commit_a_session_is_on_record_as_making_warns_while_it_carries_no_line_of_it(self):
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            bare = self.commit("Made by a session whose transcript nothing found")
            sync.note_commit_made(bare, "session-elsewhere")
            traced = self.traced("A's change", "session-a", "a" * 64)
            sync.note_commit_made(traced, "session-a")
            sync.note_commit_made(traced, None)  # a person at a terminal: nothing to bind
            warnings, notes = sync.unbound_commits()
            self.assertEqual(len(warnings), 1, warnings)
            self.assertIn(f"change {bare[:12]} (Made by a session whose transcript nothing found): made by session "
                          "session-elsewhere and carries no trace line of it", warnings[0])
            self.assertIn("sync.py sync session-elsewhere", warnings[0])
            self.assertEqual(notes, [])
            self.run_jj("config", "set", "--repo", 'revset-aliases."immutable_heads()"', traced)
            warnings, notes = sync.unbound_commits()  # published by a checkpoint: it can only be said
            self.assertEqual((warnings, len(notes)), ([], 1))
            self.assertIn("published without a trace line of it", notes[0])
            self.run_jj("bookmark", "create", "main", "-r", traced)  # on main: a promotion's record covers it
            self.run_jj("config", "set", "--repo", 'revset-aliases."trunk()"', "main")
            self.assertEqual(sync.unbound_commits(), ([], []))
            rows = [json.loads(line) for line in (sync.STATE / sync.COMMITS_MADE).read_text().splitlines()]
            self.assertEqual([(r["change"], r["session"], r["workspace"]) for r in rows],
                             [(bare, "session-elsewhere", "a"), (traced, "session-a", "a")])

    def test_a_trailer_in_this_history_is_still_checked(self):
        self.two_lines()
        with self.at(self.a):
            change = self.traced("A trailer naming no session here", "no-such-session", "c" * 64)
            errors, _ = sync.check_trailers(sync.all_manifests())
        self.assertEqual(errors, [f"change {change[:12]}: session no-such-session has no manifest"])

    def test_a_published_commit_is_read_once_and_still_checked_against_the_manifests_as_they_are_now(self):
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            published = self.traced("A's change", "session-a", "a" * 64)
            self.run_jj("config", "set", "--repo", 'revset-aliases."immutable_heads()"', published)
            mutable = self.traced("Not published yet", "session-a", "a" * 64)
            counts = lambda: (sync.perf.counters["traced commits read"], sync.perf.counters["traced commits known from the cursor"])
            before = counts()
            self.assertEqual(sync.check_trailers(sync.all_manifests()), ([], []))
            self.assertEqual(tuple(b - a for a, b in zip(before, counts())), (2, 0))  # both read; the published one kept
            before = counts()
            self.assertEqual(sync.check_trailers(sync.all_manifests()), ([], []))
            self.assertEqual(tuple(b - a for a, b in zip(before, counts())), (1, 1))  # only the mutable one read again
            # A change to the tools does not make the published commits unread: until 2026-12-03 the record was kept
            # by the tools' digest, and each commit that changed sync.py read the whole traced history again.
            with mock.patch.object(sync, "_tools_digest", "another version of the tools"):
                before = counts()
                self.assertEqual(sync.check_trailers(sync.all_manifests()), ([], []))
                self.assertEqual(tuple(b - a for a, b in zip(before, counts())), (1, 1))
            # The manifests change under a commit that is not read again: it is judged against them as they are now.
            m = sync.load_manifest("session-a")
            sync.manifest_path("session-a").write_text(json.dumps({**m, "logs": {}}))
            errors, _ = sync.check_trailers(sync.all_manifests())
            self.assertEqual(sorted(errors), sorted(f"change {c[:12]}: points at log {'a' * 12} that the manifest does not list" for c in (published, mutable)))
            sync.manifest_path("session-a").write_text(json.dumps(m))
            # The commit stops being published (the bookmark that made it so is gone): nothing kept is trusted.
            self.run_jj("config", "set", "--repo", 'revset-aliases."immutable_heads()"', "none()")
            before = counts()
            self.assertEqual(sync.check_trailers(sync.all_manifests()), ([], []))
            self.assertEqual(tuple(b - a for a, b in zip(before, counts())), (2, 0))
            with mock.patch.dict(os.environ, {"LLM_TRACES_FULL": "1"}):  # a full audit reads every commit
                self.run_jj("config", "set", "--repo", 'revset-aliases."immutable_heads()"', published)
                sync.check_trailers(sync.all_manifests())
                before = counts()
                sync.check_trailers(sync.all_manifests())
                self.assertEqual(tuple(b - a for a, b in zip(before, counts())), (2, 0))

    def test_merge_regeneration_leaves_unneeded_logs_to_explicit_adoption(self):
        import gzip
        import hashlib
        good, bad = b'{"made": "up"}\n', b'{"made": "up, but other"}\n'
        sha_good, sha_bad = hashlib.sha256(good).hexdigest(), hashlib.sha256(bad).hexdigest()
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            self.line_a = self.traced("A's change", "session-a", "a" * 64)
        b = self.base_dir / "b"
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(b))
        with self.at(b):
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")  # as the repository's: a log is stored, not committed
            self.add_session("session-b", sha_good, "Made-up B")
            self.add_session("session-c", sha_bad, "Made-up C")
            for sid, sha, data in (("session-b", sha_good, good), ("session-c", sha_bad, good)):  # c's copy is not its log
                sync.log_path(sid, sha).parent.mkdir(parents=True, exist_ok=True)
                sync.log_path(sid, sha).write_bytes(gzip.compress(data))
            self.line_b = self.traced("B's change", "session-b", sha_good)
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            code, out, _ = self.regenerate()
            self.assertEqual(code, 0)
            self.assertFalse(sync.log_path("session-b", sha_good).exists())
            self.assertFalse(sync.log_path("session-c", sha_bad).exists())
        with self.at(b):  # an uploaded log is still an input of its session's metrics: b takes a's too
            sync.log_path("session-a", "a" * 64).parent.mkdir(parents=True, exist_ok=True)
        with self.at(self.a):
            m = sync.load_manifest("session-b")
            m["logs"][sha_good]["url"] = sync.log_url("session-b", sha_good)
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
            self.assertEqual(sync.adopt_logs(), [f"session-b: log {sha_good[:12]}, from {b}"])

    def stored_log(self, sid: str, data: bytes, title: str = "Made-up") -> str:
        """A session whose manifest names the log of `data`, which is stored in the workspace sync.py points at."""
        import gzip
        import hashlib
        sha = hashlib.sha256(data).hexdigest()
        self.add_session(sid, sha, title)
        sync.log_path(sid, sha).parent.mkdir(parents=True, exist_ok=True)
        sync.log_path(sid, sha).write_bytes(gzip.compress(data, mtime=0))
        return sha

    def adopt(self, *args: str) -> tuple[int, dict, str]:
        with mock.patch("sys.stdout", io.StringIO()) as out, mock.patch("sys.stderr", io.StringIO()) as err:
            code = sync.cmd_adopt_logs(["--json", *args])
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_a_log_the_rules_refuse_is_not_sealed_for_any_agent_to_read_and_one_bad_log_stops_no_other(self):
        """What an independent review found (2026-12-02): a log was sealed into the ordinary class, and uploaded, before
        it was judged; and one log that could not be sealed ended the sealing of every log after it, at each commit."""
        import artifacts
        import gzip
        import hashlib
        import promotion
        token = "gh" + "p_" + "Qr7" * 12
        sound, leaking = b'{"made": "up"}\n' * 50, b'{"made": "up"}\n{"env": "GH_TOKEN=' + token.encode() + b'"}\n'
        with self.at(self.a), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            first = self.stored_log("session-b", b'{"an older": "snapshot"}\n')
            sync.log_path("session-b", first).write_bytes(gzip.compress(b"damaged on disk: not the log of its name\n"))
            m = sync.load_manifest("session-b")
            for data in (leaking, sound):
                sha = hashlib.sha256(data).hexdigest()
                m["logs"][sha] = {"url": None}
                sync.log_path("session-b", sha).write_bytes(gzip.compress(data, mtime=0))
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"
            redact = sync.Redactor()
            self.assertEqual(sync.seal_logs("session-b", m, own, redact), 1)
            archive = artifacts.Archive()
            try:
                held = [(r["kind"], r["access"], r["logical"].rsplit("/", 1)[-1].split(".")[0]) for r in archive.rows() if r["kind"] == "trace-log"]
            finally:
                archive.close()
            self.assertEqual(held, [("trace-log", "ordinary", hashlib.sha256(sound).hexdigest())])
            made = {r["digest"].split(":")[1]: r["state"] for r in promotion._read(sync.services(), "decisions.jsonl")}
            self.assertEqual(made, {hashlib.sha256(leaking).hexdigest(): "refused", hashlib.sha256(sound).hexdigest(): "eligible"})
            self.assertEqual(sync.seal_logs("session-b", m, own, redact), 0)  # and nothing is sealed of them at the next commit either
            # A log that was not judged (it could not be read at that moment) is not sealed either: only what the rules
            # were seen to pass goes where any agent reads.
            later = b'{"a later": "snapshot, sound and not read just then"}\n'
            m["logs"][hashlib.sha256(later).hexdigest()] = {"url": None}
            sync.log_path("session-b", hashlib.sha256(later).hexdigest()).write_bytes(gzip.compress(later, mtime=0))
            with mock.patch.object(sync, "judge_sealed", lambda sid, logs, redact: {}):
                self.assertEqual(sync.seal_logs("session-b", m, own, redact), 0)
            self.assertEqual(sync.seal_logs("session-b", m, own, redact), 1)  # judged, at the next commit

    def test_a_sealed_log_the_rules_later_refuse_or_a_person_withdraws_is_no_longer_handed_out(self):
        """VF-101 item 10: a log sealed in the ordinary class stayed readable there, by any agent and by every
        adoption, when a later check's rules refused it or it was withdrawn from publication."""
        import artifacts
        import promotion
        data = b'{"made": "up", "and": "sound when it was sealed"}\n' * 30
        with self.at(self.a), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            sha = self.stored_log("session-b", data)
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"
            self.assertEqual(sync.seal_logs("session-b", sync.load_manifest("session-b"), own, sync.Redactor()), 1)
            take = lambda name: artifacts.log_from_archive(sha, self.base_dir / "taken" / name, remote=False)
            self.assertEqual(take("a.gz"), "spool")
            # A later check reads it under rules that would still change it, and records that.
            promotion.record_decisions(sync.services(), {("session-b", sha): "refused"}, "made-up-later-rules")
            self.assertEqual(take("b.gz"), None)
            sources = sync.LogSources(remote=False)
            sync.log_path("session-b", sha).unlink()
            self.assertIsNone(sources.take(sha, sync.log_path("session-b", sha)))  # an adoption finds nothing to take
            # The rules pass it again (a person's decision arrived): it is there as before.
            promotion.record_decisions(sync.services(), {("session-b", sha): "eligible"}, "made-up-later-rules")
            self.assertEqual(take("c.gz"), "spool")
            # Withdrawn from publication: closed for good.
            promotion.record_publication(sync.services(), "session-b", sha, "withdrawn", reason="made up: a person withdrew it")
            promotion.record_decisions(sync.services(), {("session-b", sha): "refused"}, "made-up-third-rules")
            promotion.record_decisions(sync.services(), {("session-b", sha): "eligible"}, "made-up-third-rules")
            self.assertEqual(take("d.gz"), None)

    def test_a_log_is_named_from_its_file_a_piece_at_a_time_and_never_whole_in_memory(self):
        """VF-101 item 8: an adoption's look at a log, a log taken from another workspace and a log judged as it is
        sealed each decompressed the whole log to name it, hundreds of megabytes for a long session's. The name is now
        worked out a piece at a time, and a log is whole in memory only when it is scanned."""
        import gzip
        import hashlib
        import redactor
        data = b'{"made": "up", "and": "long enough to be read in more than one piece"}\n' * 40000  # 2.8 MB
        whole = mock.Mock(side_effect=AssertionError("a log was decompressed whole"))
        with self.at(self.a):
            sha = self.stored_log("session-b", data)
            path = sync.log_path("session-b", sha)
            redact = sync.Redactor()
            first = sync.judge_sealed("session-b", [(sha, path)], redact)  # scanned once, for which it is read
            self.assertEqual(first, {("session-b", sha): "eligible"})
            elsewhere = self.base_dir / "elsewhere"
            copy = elsewhere / path.relative_to(sync.REPO)
            copy.parent.mkdir(parents=True)
            copy.write_bytes(path.read_bytes())
            wrong = self.base_dir / "wrong" / path.relative_to(sync.REPO)
            wrong.parent.mkdir(parents=True)
            wrong.write_bytes(gzip.compress(b"not the log of this name\n"))
            with mock.patch.object(gzip, "decompress", whole), mock.patch.object(sync, "decompress", whole), \
                    mock.patch.object(redactor, "decompress", whole):
                self.assertEqual(redactor.gz_digest(path), (sha, len(data)))
                checks = sync.CheckCache(redact, path=None)
                self.assertEqual(sync.stored_digest(checks, path), sha)
                self.assertEqual(sync.stored_digest(checks, path), sha)  # and by its stat the second time
                self.assertEqual(sync.stored_digest(checks, wrong), hashlib.sha256(b"not the log of this name\n").hexdigest())
                self.assertIsNone(sync.stored_digest(checks, path.with_name("no-such-log.jsonl.gz")))
                path.unlink()
                self.assertEqual(sync._from_workspace([self.base_dir / "wrong", elsewhere], path, sha), str(elsewhere))
                self.assertEqual((redactor.gz_digest(path)[0], [p.name for p in path.parent.iterdir()]), (sha, [path.name]))
                # Judged again (the next commit, a check): the scan is found by the digest, and the log is not read whole.
                self.assertEqual(sync.judge_sealed("session-b", [(sha, path)], redact), first)
            broken = path.with_name("broken.jsonl.gz")
            broken.write_bytes(path.read_bytes()[:200])
            self.assertEqual(sync.stored_digest(sync.CheckCache(redact, path=None), broken), "unreadable")

    def test_a_manifest_key_that_is_no_digest_touches_no_file_and_a_log_that_cannot_be_read_is_left_where_it_is(self):
        with self.at(self.a):
            (self.a / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            kept = self.stored_log("session-x", b'{"a sound": "log"}\n')
            other = self.stored_log("session-y", b'{"another": "log"}\n')
            m = sync.load_manifest("session-y")
            m["logs"][f"../../session-x/logs/{kept}"] = {"url": None}  # as a manifest merged from another line could hold
            sync.manifest_path("session-y").write_text(json.dumps(m, indent=2) + "\n")
            code, result, err = self.adopt("--local")
            self.assertEqual(code, 1)
            self.assertTrue(sync.log_path("session-x", kept).exists())  # until 2026-12-02: set aside as `.damaged`
            self.assertEqual((result["counts"]["damaged"], result["counts"]["present"]), (0, 2))
            self.assertIn("which is not a SHA-256", " ".join(result["problems"]))
            del m["logs"][f"../../session-x/logs/{kept}"]
            sync.manifest_path("session-y").write_text(json.dumps(m, indent=2) + "\n")
            # A deflate stream that breaks off is a damaged file like any other (it used to stop the command, and a
            # landing with it); a file that is there and cannot be read just now is left as it is.
            path = sync.log_path("session-y", other)
            sound = path.read_bytes()
            path.write_bytes(sound[:12] + b"\xff" * 30)
            code, result, _ = self.adopt("--local")
            self.assertEqual((code, result["counts"]["damaged"], path.exists()), (1, 1, False))
            path.with_name(path.name + ".damaged").unlink()
            path.write_bytes(sound)
            real = sync.CheckCache.digest

            def denied(checks, p, *args, **kwargs):
                if p == path:
                    raise PermissionError(13, "made up: not just now")
                return real(checks, p, *args, **kwargs)
            with mock.patch.object(sync.CheckCache, "digest", denied):
                code, result, _ = self.adopt("--local")
            self.assertEqual((code, result["counts"]["damaged"], path.read_bytes()), (1, 0, sound))
            self.assertIn("could not be read: it was left as it is", " ".join(result["problems"]))
            # No answer from jj about the commits is said, and is not "every trace line is bound".
            real_jj = sync.jj

            def no_answer(*args):
                if "log" in args and any(sync.TRAILER in a for a in args):
                    return subprocess.CompletedProcess(args, 1, "", "Error: made up")
                return real_jj(*args)
            with mock.patch.object(sync, "jj", no_answer):
                code, result, _ = self.adopt("--local")
            self.assertEqual(code, 1)
            self.assertIn("could not be listed", result["unknown"])

    def test_a_log_sealed_at_its_commit_is_found_by_its_digest_after_its_workspace_is_deleted(self):
        import artifacts
        import gzip
        data = b'{"made": "up"}\n' * 2000
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            self.line_a = self.traced("A's change", "session-a", "a" * 64)
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(self.base_dir / "b"))
        b = self.base_dir / "b"
        with self.at(b), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha = self.stored_log("session-b", data)
            public = self.stored_log("session-p", b'{"published": "before"}\n')
            m = sync.load_manifest("session-p")
            m["logs"][public]["url"] = sync.log_url("session-p", public)
            sync.manifest_path("session-p").write_text(json.dumps(m, indent=2) + "\n")
            # Where a client keeps a session's transcript, by its path alone: nothing is read or written there.
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"
            self.assertEqual(sync.seal_logs("session-p", m, own), 0)  # a published log is served from its URL: no second copy
            mine = sync.load_manifest("session-b")
            self.assertEqual(sync.seal_logs("session-b", mine, b / "a-test's-transcript.jsonl"), 0)  # not a client's session: none of the archive's
            redact = sync.Redactor()
            self.assertEqual(sync.seal_logs("session-b", mine, own, redact), 1)  # as its commit does
            self.assertEqual(sync.seal_logs("session-b", mine, own, redact), 0)  # once
            # A migrated snapshot may have two independent read-only archive inodes.
            # Queue commits seal against the spool, then check against the retained copy.
            spool, retained = artifacts.ordinary_log_paths(sha)
            receipt = artifacts.home() / "trace-verification" / sha[:2] / (sha + ".json")
            receipt.with_suffix(".identities.json").unlink()
            legacy = {"identity": artifacts.trace_identity(spool.stat()), "sha256": sha, "bytes": len(data)}
            receipt.write_text(json.dumps(legacy))
            artifacts.retain_log(spool, retained, sha)
            # An old process still writes its own receipt while the queue runs.
            receipt.write_text(json.dumps({**legacy, "identity": artifacts.trace_identity(retained.stat())}))
            reader = sync.TraceReader()
            with mock.patch.object(artifacts.Archive, "_decode_hash", wraps=artifacts.Archive._decode_hash) as decode:
                for _ in range(10):
                    self.assertEqual(sync.seal_logs("session-b", mine, own, redact), 0)
                    self.assertEqual(reader.resolve("session-b", sha, mine["logs"], "trace check"), retained)
                decode.assert_not_called()
            with mock.patch.object(artifacts.Archive, "_decode_hash", wraps=artifacts.Archive._decode_hash) as decode:
                self.assertEqual(artifacts.verified_trace(spool, sha, trust=False), len(data))
                decode.assert_called_once()
            # Judged as it was sealed: what the rules make of it is on record at once, and the check that follows
            # (and any later reader on this machine) finds the scan and makes none.
            import promotion
            judged = [(r["session"], r["digest"], r["state"]) for r in promotion._read(sync.services(), "decisions.jsonl")]
            self.assertEqual(judged, [("session-b", f"sha256:{sha}", "eligible")])
            self.assertEqual(promotion.decision_lag(sync.services())["within_a_minute"], 1.0)
            self.assertEqual(promotion.decision_lag(sync.services())["now"], {"eligible": 1})
            as_it_was = sync.manifest_path("session-b").read_text()
            sync.manifest_path("session-b").write_text(json.dumps({**mine, "logs": {sha: {"url": sync.log_url("session-b", sha)}}}, indent=2) + "\n")
            self.assertEqual(promotion.decision_lag(sync.services())["now"], {})  # published since: nothing of it waits (it stayed in the tally)
            sync.manifest_path("session-b").write_text(as_it_was)
            later = sync.Redactor()
            with mock.patch.object(later, "raw_hits", side_effect=AssertionError("scanned again")):
                sync.ScanCache(later, sync.STATE / sync.SCAN_CACHE.name).hits("session-b", sha, data)
            self.line_b = self.traced("B's change", "session-b", sha)
        with self.at(self.a):
            self.run_jj("workspace", "forget", "b")
        shutil.rmtree(b)  # the producer's workspace is gone, with the only copy a workspace held
        with self.at(self.a), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            self.run_jj("new", self.line_a, self.line_b)
            # Bulk adopt-logs verifies host archive custody without copying logs into the workspace.
            code, result, err = self.adopt()
            self.assertEqual((code, result["counts"]["archived"], result["counts"]["adopted"], result["counts"]["missing"]),
                             (1, 1, 0, 1), err)  # session-a's made-up log is nowhere
            self.assertFalse(sync.log_path("session-b", sha).exists())
            # --session SID materializes only the requested session locally.
            code, result, err = self.adopt("--session", "session-b")
            self.assertEqual((code, result["counts"]["adopted"], result["counts"]["missing"]), (0, 1, 0), err)
            self.assertEqual([(r["session"], r["sha256"], r.get("from")) for r in result["logs"] if r["state"] == "adopted"],
                             [("session-b", sha, "the private archive on this machine")])
            self.assertEqual(gzip.decompress(sync.log_path("session-b", sha).read_bytes()), data)  # the same identity
            with mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(sync.cmd_adopt_logs(["--session", "no-such-session"]), 2)
            self.assertEqual((sync.adoption()["counts"]["present"], sync.adoption()["counts"]["public"]), (1, 1))  # not taken twice
            # Another machine, with nothing but the store: default adopt-logs recovers into shared host custody
            # without writing into the checkout, and --materialize writes locally when explicitly asked.
            archive = artifacts.Archive()
            self.assertEqual(archive.upload()["objects"], {"remote_verified": 2})
            archive.close()
            sync.log_path("session-b", sha).unlink()
            listed = mock.patch.object(artifacts.DirStore, "list", side_effect=AssertionError("the store was listed"))
            with mock.patch.dict(os.environ, {"ITL_ORIGINALS_HOME": str(self.base_dir / "another-machine")}), listed:
                code, result, _ = self.adopt()
                self.assertEqual([r["from"] for r in result["logs"] if r["state"] == "archived"], ["the private archive's store"])
                self.assertFalse(sync.log_path("session-b", sha).exists())
                code, result, _ = self.adopt("--materialize")
            self.assertEqual([r["from"] for r in result["logs"] if r["state"] == "adopted"], ["the private archive on this machine"])
            self.assertEqual(gzip.decompress(sync.log_path("session-b", sha).read_bytes()), data)

    def test_check_takes_a_log_another_line_sealed_from_the_archive_before_calling_it_missing(self):
        # 2026-12-02: the check after a landing listed 5 logs as "neither stored locally nor uploaded" until
        # someone ran adopt-logs, which found each in the private archive on the same machine.
        data = b'{"made": "up"}\n' * 50
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(self.base_dir / "b"))
        b = self.base_dir / "b"
        with self.at(b), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha = self.stored_log("session-b", data)
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"  # by its path alone
            self.assertEqual(sync.seal_logs("session-b", sync.load_manifest("session-b"), own, sync.Redactor()), 1)
            line_b = self.traced("B's change", "session-b", sha)
            sync.log_path("session-b", sha).unlink()  # its workspace keeps no copy (it was cleaned, or is gone)
        with self.at(self.a), mock.patch.dict(os.environ):
            self.run_jj("new", self.base, line_b)
            self.assertFalse(sync.log_path("session-b", sha).exists())  # the line brought the manifest, not the bytes
            redact = sync.Redactor()

            def checked():  # what the check says of logs (the fixture's jj user makes the manifest's "made-up-model" a finding)
                errors, _, notes, _ = sync.check_sessions(sync.all_manifests(), redact, False, rendered=False)
                return [e for e in errors if " log " in e], notes
            errors, notes = checked()
            self.assertEqual(errors, [f"session-b: trace check requires log {sha}, which has no verified copy"])  # no archive to ask
            os.environ.pop("ITL_ORIGINALS_OFF")
            errors, notes = checked()
            self.assertEqual(errors, [])
            self.assertFalse(sync.log_path("session-b", sha).exists())
            self.assertEqual(checked()[0], [])
            # A still-running old checkout links the spool after a new worker
            # checked it. Only the first encounter migrates the shared inode.
            import artifacts
            spool, retained = artifacts.ordinary_log_paths(sha)
            # A legacy spool with one link today can gain links tomorrow.
            (artifacts.home() / "trace-owners" / sha[:2] / (sha + ".json")).unlink()
            self.assertEqual(checked()[0], [])
            self.assertTrue(retained.is_file())
            os.link(spool, self.base_dir / "old-worker")
            self.assertEqual(checked()[0], [])
            self.assertFalse(retained.samefile(spool))
            os.link(spool, self.base_dir / "next-old-worker")
            with mock.patch.object(artifacts, "retain_log", side_effect=AssertionError("copied again")), \
                    mock.patch.object(artifacts.Archive, "_decode_hash", side_effect=AssertionError("inflated again")):
                self.assertEqual(checked()[0], [])

    @cost("tool")
    def test_ten_workers_inherit_a_checked_base_without_reading_its_log(self):
        import artifacts
        from factory.briefs import brief_queue
        from factory.briefs import single_run
        import time
        from types import SimpleNamespace
        import redactor

        os.environ.pop("ITL_ORIGINALS_OFF")
        policy = redactor.Redactor(([], "fixture"), {})
        cache = self.base_dir / "state/check.json"
        run = SimpleNamespace(root=self.a)

        def checked(full=False):
            checks = sync.CheckCache(policy, cache, trusted=not full)
            found = sync.check_sessions(sync.all_manifests(), policy, False, checks=checks, rendered=False)
            checks.save()
            self.assertEqual(found[0], [])
            self.assertEqual(sync.check_trailers(sync.all_manifests(), full=full)[0], [])
            return found

        with self.at(self.a):
            (self.a / ".gitignore").write_text("llm-dlc/traces/*/logs/\nllm-dlc/loop-summaries/\n")
            sha = self.stored_log("history", b'{"note":"a historical log"}\n')
            base = self.traced("The checked base", "history", sha)
            local = sync.log_path("history", sha)
            _, retained = artifacts.ordinary_log_paths(sha)
            artifacts.retain_log(local, retained, sha)
            self.assertEqual(checked(True), checked())
            cache.unlink()  # an older writer saves its digest cache without the new verdicts

        real_read = Path.read_bytes
        real_retain, real_decode = artifacts.retain_log, artifacts.Archive._decode_hash
        def forbid_history(path):
            if path == retained or path.name == sha + ".jsonl.gz":
                self.fail("a worker opened the historical payload")
            return real_read(path)

        measurements = []
        with mock.patch.object(Path, "read_bytes", forbid_history), \
                mock.patch.object(artifacts.Archive, "_decode_hash", side_effect=AssertionError("inflated history")), \
                mock.patch.object(artifacts, "log_from_archive", side_effect=AssertionError("fetched history")), \
                mock.patch.object(artifacts, "retain_log", side_effect=AssertionError("copied history")):
            for i in range(10):
                before = time.monotonic()
                with brief_queue.handover_lock(self.a):
                    locked = time.monotonic()
                    folder, made = single_run.workspace_folder(run, f"fresh-{i}")
                ready = time.monotonic()
                self.assertTrue(made)
                parent = subprocess.run(["jj", "log", "--no-graph", "-r", "@-", "-T", "change_id"],
                                        cwd=folder, check=True, capture_output=True, text=True)
                self.assertEqual(parent.stdout, base)
                self.assertFalse(list(folder.glob("llm-dlc/traces/*/logs/*.gz")))
                with self.at(folder):
                    with mock.patch.object(sync, "_check_session", side_effect=AssertionError("rechecked history")):
                        checked()
                measurements.append([locked - before, ready - locked, time.monotonic() - ready])
            with self.at(folder):
                new = self.stored_log("worker", b'{"note":"the worker session"}\n')
                line = self.traced("One new snapshot", "worker", new)
                # The checker can retain and verify the new object. The historical
                # snapshot still has the guard on every compressed payload read.
                with mock.patch.object(artifacts, "retain_log", real_retain), \
                        mock.patch.object(artifacts.Archive, "_decode_hash", staticmethod(real_decode)), \
                        mock.patch.object(sync, "_check_session", wraps=sync._check_session) as examined:
                    checked()
                    self.assertEqual([c.args[0] for c in examined.call_args_list], ["worker"])
            with self.at(self.base_dir / "a-fresh-0"):
                checked()
            with self.at(self.a):
                self.run_jj("new", line)
        with self.at(self.a):
            with mock.patch.object(sync, "_check_session", wraps=sync._check_session) as examined:
                checked()
                self.assertEqual([c.args[0] for c in examined.call_args_list], ["worker"])
            self.assertFalse(sync.log_path("worker", new).exists())
            self.assertEqual(checked(), checked(True))
            with mock.patch.object(policy, "reviewed", {"synthetic-id": {"kind": "synthetic"}}), \
                    mock.patch.object(sync, "_check_session", wraps=sync._check_session) as examined:
                self.assertEqual(checked(), checked(True))
                self.assertEqual(examined.call_count, 4)  # both sessions under the changed decisions
            # A collector's uncommitted change cannot supply or break a landed binding.
            sync.manifest_path("worker").write_text("{}")
            with mock.patch.object(sync, "CHECK_CACHE", cache), mock.patch.object(sync, "SCAN_CACHE", cache.with_name("scan.json")), \
                    mock.patch("sys.stdout", io.StringIO()) as out:
                with mock.patch.object(sync, "Redactor", return_value=policy):
                    self.assertEqual(sync.run("check", ["--trace-inputs", "--json"]), 0, out.getvalue())
                self.assertEqual(json.loads(out.getvalue())["problems"], [])
        if os.environ.get("ITL_TRACE_REPLAY_TIMING"):
            print("ten starts [wait, handover, trace check] seconds:", json.dumps(measurements))

    @cost("tool")
    def test_metrics_recover_all_twenty_two_cut_points_including_published_inputs(self):
        import artifacts
        import redactor

        os.environ.pop("ITL_ORIGINALS_OFF")
        policy = redactor.Redactor(([], "fixture"), {})
        sid = "history"
        with self.at(self.a):
            (self.a / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            rows = [{"type": "user", "timestamp": f"2026-01-01T00:00:{i:02}Z",
                     "message": {"content": f"turn {i}"}} for i in range(22)]
            data = b""
            logs, commits = {}, []
            for i, row in enumerate(rows):
                data += json.dumps(row).encode() + b"\n"
                info = sync.store_log(sid, data)
                sha = info["sha256"]
                logs[sha] = {**info, "url": sync.log_url(sid, sha) if i < 21 else None}
                commits.append({"change_id": str(i), "log_sha256": sha})
            m = {"session_id": sid, "logs": logs, "log": info, "commits": commits}
            expected = sync.session_metrics(sid, m, rows, policy)
            self.commit("The historical cut points")
            folder = self.base_dir / "reader"
            subprocess.run(["jj", "workspace", "add", "-r", "@-", str(folder)], cwd=self.a, check=True, capture_output=True)
        with self.at(folder):
            sync.store_log(sid, data)
            sparse = {**m, "logs": {s: {"url": v["url"]} for s, v in logs.items()}}
            first = next(iter(logs))
            audit = sync.TraceReader(sync.CheckCache(policy, path=None))
            with mock.patch.object(audit, "admit_peer", side_effect=sync.IngressRefused("refused")), \
                    mock.patch.object(artifacts, "retain_log", side_effect=AssertionError("retained a refused log")):
                self.assertEqual(audit.resolve(sid, first, logs, "trace check"),
                                 self.a / sync.log_path(sid, first).relative_to(folder))
                self.assertFalse(artifacts.ordinary_log_paths(first)[1].exists())
                self.assertTrue(audit.peer_evidence_available(sid, audit.audit_peers[sid]))
                with mock.patch.object(audit, "roots", []):
                    self.assertFalse(audit.peer_evidence_available(sid, audit.audit_peers[sid]))
            self.assertEqual(sync.session_metrics(sid, sparse, rows, policy), expected)
            self.assertEqual(len(list(sync.log_path(sid, sha).parent.glob("*.gz"))), 1)
            first = next(iter(logs))
            retained = artifacts.ordinary_log_paths(first)[1]
            reader = sync.TraceReader()
            self.assertEqual(reader.read(sid, first, logs, "metrics")[0], (json.dumps(rows[0]) + "\n").encode())
            peer = self.a / sync.log_path(sid, first).relative_to(folder)
            peer.unlink()
            held = retained.stat()
            retained.chmod(0o600)
            retained.write_bytes(b"x" * held.st_size)
            retained.chmod(0o400)
            os.utime(retained, ns=(held.st_atime_ns, held.st_mtime_ns))
            with mock.patch.object(artifacts, "log_from_archive", return_value=None), \
                    mock.patch.object(sync.served_logs, "fetch_gzip", side_effect=FileNotFoundError):
                with self.assertRaisesRegex(sync.TraceInputError, first):
                    reader.read(sid, first, logs, "metrics")
                retained.unlink()
                with self.assertRaisesRegex(sync.TraceInputError, first):
                    reader.read(sid, first, logs, "metrics")

    def test_a_damaged_file_here_is_set_aside_and_the_log_taken_again_or_said_to_be_missing(self):
        import gzip
        data = b'{"made": "up"}\n'
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(self.base_dir / "b"))
        b = self.base_dir / "b"
        with self.at(b):
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha = self.stored_log("session-b", data)
            self.line_b = self.traced("B's change", "session-b", sha)
        with self.at(self.a):
            self.run_jj("new", self.line_b)
            here = sync.log_path("session-b", sha)
            here.parent.mkdir(parents=True, exist_ok=True)
            here.write_bytes(gzip.compress(b"not that log\n"))  # a destination that exists, and is not the log
            code, result, err = self.adopt()
            self.assertEqual((code, result["counts"]["adopted"], result["counts"]["damaged"]), (0, 1, 1), err)
            self.assertEqual(gzip.decompress(here.read_bytes()), data)
            self.assertEqual(gzip.decompress(here.with_name(here.name + ".damaged").read_bytes()), b"not that log\n")  # kept, apart
            self.assertEqual(self.adopt()[1]["counts"], {"present": 1, "archived": 0, "adopted": 0, "public": 0, "resealed": 0, "withdrawn": 0, "missing": 0, "damaged": 0})
            # Nothing holds the log any more: the answer names the digest in full, and the command fails.
            here.write_bytes(b"cut short")
            (b / here.relative_to(self.a)).unlink()
            code, result, err = self.adopt()
            self.assertEqual((code, [(r["state"], r["sha256"]) for r in result["logs"]]), (1, [("missing", sha)]))
            self.assertIn(f"session-b: log {sha} has no verified copy", result["problems"][0])
            self.assertFalse(here.exists())

    def test_a_missing_binding_is_told_from_missing_bytes_and_names_who_holds_each(self):
        # The three references of the promotion dry run of 2026-12-01 (VF-095), from a fresh workspace: bytes in one
        # workspace and the manifest that lists them in another; a folded commit whose second log no manifest lists
        # (VF-096); and a log nothing holds.
        import hashlib
        first, second = b'{"turn": 1}\n', b'{"turn": 1}\n{"turn": 2}\n'
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(self.base_dir / "b"))
            self.run_jj("workspace", "add", "--name", "fresh", "-r", self.base, str(self.base_dir / "fresh"))
        b, fresh = self.base_dir / "b", self.base_dir / "fresh"
        with self.at(b):
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha1 = self.stored_log("session-b", first)
            sha2 = hashlib.sha256(second).hexdigest()
            folded = self.commit(f"A folded change\n\n{sync.TRAILER}: session-b sha256:{sha1}\n{sync.TRAILER}: session-b sha256:{sha2}\n"
                                 f"{sync.TRAILER}: session-b sha256:{'c' * 64}\n")
            m = sync.load_manifest("session-b")  # after the commit, this workspace's manifest lists the second log too
            m["logs"][sha2] = {"bytes": len(second), "url": None}
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
        with self.at(self.a):  # the bytes of the second log are in a third workspace, which lists nothing
            import gzip
            sync.log_path("session-b", sha2).parent.mkdir(parents=True, exist_ok=True)
            sync.log_path("session-b", sha2).write_bytes(gzip.compress(second))
        with self.at(fresh):
            self.run_jj("new", folded)
            code, result, err = self.adopt()
            self.assertEqual(code, 1)
            self.assertEqual([(r["state"], r["from"]) for r in result["logs"]], [("adopted", str(b))])  # the log the manifest lists
            unbound = {u["sha256"]: u for u in result["unbound"]}
            self.assertEqual(set(unbound), {sha2, "c" * 64})
            self.assertEqual((unbound[sha2]["listed_in"], unbound[sha2]["verified_copies"], unbound[sha2]["why"]),
                             ([str(b)], [str(self.a)], "its session's manifest in this tree does not list it"))
            self.assertEqual((unbound["c" * 64]["listed_in"], unbound["c" * 64]["verified_copies"]), ([], []))
            text = "\n".join(result["problems"])
            self.assertIn(f"names log {sha2} of session-b", text)
            self.assertIn(f"the binding is missing, the bytes are in {self.a}; the manifest in {b} lists it: land that line", text)
            self.assertIn(f"names log {'c' * 64} of session-b", text)
            self.assertIn("the binding is missing, and so are the bytes; no workspace's manifest lists it", text)
            self.assertFalse(sync.log_path("session-b", sha2).exists())  # finding it is not adopting it: nothing lists it here

    def test_after_the_merge_both_lines_are_checked(self):
        self.two_lines()
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            self.assertEqual(self.regenerate()[0], 0)
            errors, _ = sync.check_trailers(sync.all_manifests())
            self.assertEqual(errors, [])
            shutil.rmtree(sync.session_dir("session-b"))  # a merge that lost B's manifest
            errors, _ = sync.check_trailers(sync.all_manifests())
        self.assertEqual(len(errors), 1)
        self.assertIn("session session-b has no manifest", errors[0])

    def restamped_under_b(self, listed_in_a: bool, *, strict_elsewhere: bool = True) -> tuple[list, list]:
        """A's change, shared by b's line, stamped again in a with a newer log of session-a (as a session
        still at work there does), with a's manifest listing that log or not: what b's check makes of it."""
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            self.line_a = self.traced("A's change", "session-a", "a" * 64)
        b = self.base_dir / "b"
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.line_a, str(b))
            if listed_in_a:
                m = sync.load_manifest("session-a")
                m["logs"]["e" * 64] = {"bytes": 1, "lines": 1, "gzip_bytes": 1, "url": None}
                sync.manifest_path("session-a").write_text(json.dumps(m, indent=2) + "\n")
            self.run_jj("describe", "-r", self.line_a, "-m", f"A's change\n\n{sync.TRAILER}: session-a sha256:{'e' * 64}\n")
        with self.at(b):
            self.run_jj("workspace", "update-stale")
            return sync.check_trailers(sync.all_manifests(), strict_elsewhere=strict_elsewhere)

    def test_a_sibling_can_diagnose_but_cannot_supply_a_missing_binding(self):
        errors, notes = self.restamped_under_b(listed_in_a=True)
        self.assertEqual(len(errors), 1)
        self.assertEqual(len([n for n in errors if "workspace default's copy of it lists the log" in n]), 1, notes)

    def test_side_workspace_check_downgrades_sibling_manifest_lag_to_a_note(self):
        errors, notes = self.restamped_under_b(listed_in_a=True, strict_elsewhere=False)
        self.assertEqual(errors, [])
        self.assertEqual(len([n for n in notes if "workspace default's copy of it lists the log" in n and "do not run adopt-logs" in n]), 1, notes)

    def test_side_workspace_check_still_errors_when_no_workspace_lists_log(self):
        errors, _ = self.restamped_under_b(listed_in_a=False, strict_elsewhere=False)
        self.assertEqual(len(errors), 1)
        self.assertIn("points at log eeeeeeeeeeee that the manifest does not list", errors[0])

    def test_a_shared_change_stamped_with_a_log_no_manifest_lists_is_still_an_error(self):
        errors, _ = self.restamped_under_b(listed_in_a=False)
        self.assertEqual(len(errors), 1)
        self.assertIn("points at log eeeeeeeeeeee that the manifest does not list", errors[0])

    def stamped_by_another_session_under_b(self, listed_in_a: bool) -> tuple[list, list]:
        """A's change, shared by b's line, stamped in a by session-c, which b's tree has no manifest of (as a
        session that merged b's change into its own line and stamped it there does): what b's check makes of it."""
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            self.line_a = self.traced("A's change", "session-a", "a" * 64)
        b = self.base_dir / "b"
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.line_a, str(b))
            self.add_session("session-c", "c" * 64 if listed_in_a else "d" * 64, "Made-up C")
            self.run_jj("describe", "-r", self.line_a, "-m", f"A's change\n\n{sync.TRAILER}: session-a sha256:{'a' * 64}\n"
                                                          f"{sync.TRAILER}: session-c sha256:{'c' * 64}\n")
        with self.at(b):
            self.run_jj("workspace", "update-stale")
            return sync.check_trailers(sync.all_manifests())

    def test_a_sibling_cannot_supply_a_missing_session_manifest(self):
        errors, notes = self.stamped_by_another_session_under_b(listed_in_a=True)
        self.assertEqual(len(errors), 1)
        self.assertEqual(len([n for n in errors if "this tree has no manifest of: workspace default's copy" in n]), 1, notes)

    def test_a_shared_change_stamped_by_a_session_no_workspace_has_a_manifest_listing_the_log_of_is_still_an_error(self):
        errors, _ = self.stamped_by_another_session_under_b(listed_in_a=False)
        self.assertEqual(len(errors), 1)
        self.assertIn("session session-c has no manifest", errors[0])

    def test_side_commit_leaves_shared_ancestor_unchanged_and_binds_own_trailer(self):
        # Acceptance 1: legacy link_commits binds trailer and manifest on the change the session produced,
        # never rewriting a shared mutable ancestor merely because its author date falls in the session span.
        with self.at(self.a):
            (self.a / "shared.txt").write_text("shared\n")
            shared = self.commit("Shared ancestor")
            b = self.base_dir / "b"
            self.run_jj("workspace", "add", "--name", "b", "-r", shared, str(b))
        sha_b = "b" * 64
        with self.at(b):
            (b / "side.txt").write_text("side\n")
            self.run_jj("describe", "-m", "Side work")
            self.add_session("session-b", sha_b, "Made-up B")
            m = sync.load_manifest("session-b")
            m["started"], m["ended"] = "2000-01-01T00:00:00Z", "2100-01-01T00:00:00Z"
            sync.link_commits("session-b", m, current=True)
            side_change = self.run_jj("log", "-r", "@", "--no-graph", "-T", "change_id").strip()
            self.run_jj("new")
            self.assertEqual(self.run_jj("log", "-r", shared, "--no-graph", "-T", "description"), "Shared ancestor\n")
            self.assertIn(f"{sync.TRAILER}: session-b sha256:{sha_b}",
                          self.run_jj("log", "-r", side_change, "--no-graph", "-T", "description"))
            self.assertEqual([c["change_id"] for c in m["commits"]], [side_change])
            self.assertIn(sha_b, sync.load_manifest("session-b")["logs"])
            self.assertEqual(sync.check_trailers(sync.all_manifests())[0], [])
            # Explicit producer evidence in commits-made.jsonl allows stamping an earlier unstamped change of the session.
            (b / "earlier.txt").write_text("earlier\n")
            earlier = self.commit("Earlier unstamped side work")
            sync.note_commit_made(earlier, "session-b")
            sync.link_commits("session-b", m, current=False)
            self.assertIn(f"{sync.TRAILER}: session-b sha256:{sha_b}",
                          self.run_jj("log", "-r", earlier, "--no-graph", "-T", "description"))
            self.assertEqual(self.run_jj("log", "-r", shared, "--no-graph", "-T", "description"), "Shared ancestor\n")
        with self.at(self.a):
            self.assertEqual(sync.check_trailers(sync.all_manifests())[0], [])

    def test_inherited_lag_names_producer_while_strict_check_dropped_digest_and_local_trailer_stay_errors(self):
        # Acceptance 2: inherited lag names affected change, producer workspace, producer rev, and remedy;
        # strict checks still fail (no advisory cache leak); local unbound trailers, ambiguous producers, and
        # removing a single digest from an intact manifest all remain errors.
        sha1, sha2 = "a" * 64, "e" * 64
        with self.at(self.a):
            self.add_session("session-a", sha1, "Made-up A")
            line_a = self.traced("A's change", "session-a", sha1)
            b = self.base_dir / "b"
            self.run_jj("workspace", "add", "--name", "b", "-r", line_a, str(b))
            m = sync.load_manifest("session-a")
            m["logs"][sha2] = {"bytes": 1, "lines": 1, "gzip_bytes": 1, "url": None}
            sync.manifest_path("session-a").write_text(json.dumps(m, indent=2) + "\n")
            self.run_jj("describe", "-r", line_a, "-m", f"A's change\n\n{sync.TRAILER}: session-a sha256:{sha2}\n")
            producer_rev = self.run_jj("log", "-r", "@", "--no-graph", "-T", "commit_id").strip()
        with self.at(b):
            self.run_jj("workspace", "update-stale")
            # Advisory check downgrades inherited lag to a precise note naming change, producer workspace, rev, and remedy.
            errors, notes = sync.check_trailers(sync.all_manifests(), strict_elsewhere=False)
            self.assertEqual(errors, [])
            lag = [n for n in notes if line_a[:12] in n and "workspace default's copy of it lists the log" in n]
            self.assertEqual(len(lag), 1, notes)
            self.assertIn(producer_rev[:12], lag[0])
            self.assertIn("land default's manifest and recheck (do not run adopt-logs)", lag[0])
            # Immediately following strict check MUST still fail: advisory result never satisfies strict admission.
            strict_errors, _ = sync.check_trailers(sync.all_manifests(), strict_elsewhere=True)
            self.assertEqual(len(strict_errors), 1)
            self.assertIn(producer_rev[:12], strict_errors[0])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = sync.cmd_check(["--trace-inputs", "--json", "--at", "@"])
            self.assertEqual(code, 1)
            payload = json.loads(out.getvalue())
            self.assertTrue(any(producer_rev[:12] in p and "workspace default's copy" in p for p in payload["problems"]), payload)
            # A local unshared commit introducing an unbound trailer stays an ERROR even under strict_elsewhere=False.
            (b / "local.txt").write_text("local\n")
            local_c = self.commit(f"Local unbound\n\n{sync.TRAILER}: session-a sha256:{sha2}\n")
            errors, notes = sync.check_trailers(sync.all_manifests(), strict_elsewhere=False)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn(local_c[:12], errors[0])
            self.assertIn("introduces unbound trailer", errors[0])
            self.run_jj("abandon", local_c)
            # Removing one digest from an otherwise intact manifest stays an ERROR even if default still lists it.
            # First commit a second bound digest in default and bring both into b, then drop only sha1 in b.
        with self.at(self.a):
            (self.a / "a2.txt").write_text("a2\n")
            m = sync.load_manifest("session-a")
            m["log"]["sha256"] = sha2
            sync.manifest_path("session-a").write_text(json.dumps(m, indent=2) + "\n")
            self.run_jj("describe", "-r", line_a, "-m", f"A's change\n\n{sync.TRAILER}: session-a sha256:{sha1}\n")
            line_a2 = self.commit(f"A's second change\n\n{sync.TRAILER}: session-a sha256:{sha2}\n")
        with self.at(b):
            self.run_jj("new", line_a2)
            # Landed producer clears both advisory and strict checks.
            self.assertEqual(sync.check_trailers(sync.all_manifests(), strict_elsewhere=False)[0], [])
            self.assertEqual(sync.check_trailers(sync.all_manifests(), strict_elsewhere=True)[0], [])
            # Now remove ONLY sha1 while keeping session-a's manifest intact with sha2.
            m = sync.load_manifest("session-a")
            del m["logs"][sha1]
            sync.manifest_path("session-a").write_text(json.dumps(m, indent=2) + "\n")
            for strict in (False, True):
                errors, _ = sync.check_trailers(sync.all_manifests(), strict_elsewhere=strict)
                self.assertEqual(len(errors), 1, (strict, errors))
                self.assertIn(f"points at log {sha1[:12]} that the manifest does not list", errors[0])
        # Ambiguous producer origin across two divergent non-default workspaces stays an ERROR.
        sha_amb = "f" * 64
        with self.at(self.a):
            (self.a / "amb.txt").write_text("amb\n")
            shared_amb = self.commit("Shared amb")
            w1, w2, reader_ws = self.base_dir / "w1", self.base_dir / "w2", self.base_dir / "reader"
            for name, path in (("w1", w1), ("w2", w2), ("reader", reader_ws)):
                self.run_jj("workspace", "add", "--name", name, "-r", shared_amb, str(path))
        for w, tag in ((w1, "one"), (w2, "two")):
            with self.at(w):
                (w / f"{tag}.txt").write_text(tag)
                self.add_session("session-amb", sha_amb, f"Amb {tag}")
                self.run_jj("status")
        with self.at(self.a):
            self.run_jj("describe", "-r", shared_amb, "-m", f"Shared amb\n\n{sync.TRAILER}: session-amb sha256:{sha_amb}\n")
        with self.at(reader_ws):
            self.run_jj("workspace", "update-stale")
            errors, _ = sync.check_trailers(sync.all_manifests(), strict_elsewhere=False)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("producer origin is ambiguous", errors[0])

    def test_resolving_one_host_object_writes_zero_workspace_files_and_skips_unrelated_object(self):
        # Acceptance 3: resolving one verified host object creates zero workspace payload files
        # and does not touch or read the unrelated host object.
        import artifacts
        import gzip
        data1, data2 = b'{"obj": 1}\n', b'{"obj": 2}\n'
        with self.at(self.a):
            b = self.base_dir / "b"
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(b))
        with self.at(b), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha1 = self.stored_log("session-b", data1)
            sha2 = sync.sha256(data2)
            sync.log_path("session-b", sha2).write_bytes(gzip.compress(data2))
            m = sync.load_manifest("session-b")
            m["logs"][sha2] = {"bytes": len(data2), "lines": 1, "gzip_bytes": sync.log_path("session-b", sha2).stat().st_size, "url": None}
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"
            self.assertEqual(sync.seal_logs("session-b", sync.load_manifest("session-b"), own, sync.Redactor()), 2)
            line_b = self.traced("B two objects", "session-b", sha1)
            sync.log_path("session-b", sha1).unlink()
            sync.log_path("session-b", sha2).unlink()
        with self.at(self.a), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            self.run_jj("new", self.base, line_b)
            logs_dir = sync.session_dir("session-b") / "logs"
            self.assertFalse(logs_dir.exists())
            m = sync.load_manifest("session-b")
            reader = sync.TraceReader()
            with mock.patch.object(artifacts, "ordinary_log_paths", wraps=artifacts.ordinary_log_paths) as paths_fn, \
                    mock.patch.object(artifacts, "verified_trace", wraps=artifacts.verified_trace) as verify_fn:
                resolved = reader.resolve("session-b", sha1, m["logs"], "trace check")
            self.assertTrue(str(resolved).startswith(str(artifacts.home())))
            self.assertEqual(gzip.decompress(resolved.read_bytes()), data1)
            self.assertEqual(list(logs_dir.glob("*")) if logs_dir.exists() else [], [])
            self.assertEqual({call.args[0] for call in paths_fn.call_args_list}, {sha1})
            self.assertEqual({call.args[1] for call in verify_fn.call_args_list}, {sha1})

    def test_single_digest_materialization_and_corrupt_evicted_withdrawn_resealed_handling(self):
        # Acceptance 4: explicit single-digest materialization creates exactly one verified file,
        # and corrupt, evicted, withdrawn, or resealed inputs receive the appropriate recovery or refusal.
        import artifacts
        import gzip
        data1, data2, data3 = b'{"n": 1}\n', b'{"n": 2}\n', b'{"n": 3}\n'
        with self.at(self.a):
            b = self.base_dir / "b"
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(b))
        with self.at(b), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            (b / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")
            sha1 = self.stored_log("session-b", data1)
            sha2, sha3 = sync.sha256(data2), sync.sha256(data3)
            m = sync.load_manifest("session-b")
            for sha, raw in ((sha2, data2), (sha3, data3)):
                p = sync.log_path("session-b", sha)
                p.write_bytes(gzip.compress(raw))
                m["logs"][sha] = {"bytes": len(raw), "lines": 1, "gzip_bytes": p.stat().st_size, "url": None}
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
            own = Path.home() / ".claude" / "projects" / "made-up-project" / "session.jsonl"
            self.assertEqual(sync.seal_logs("session-b", sync.load_manifest("session-b"), own, sync.Redactor()), 3)
            archive = artifacts.Archive()
            self.assertEqual(archive.upload()["objects"]["remote_verified"], 6)
            archive.close()
            line_b = self.traced("B three objects", "session-b", sha1)
            for sha in (sha1, sha2, sha3):
                sync.log_path("session-b", sha).unlink()
        with self.at(self.a), mock.patch.dict(os.environ):
            os.environ.pop("ITL_ORIGINALS_OFF")
            self.run_jj("new", self.base, line_b)
            logs_dir = sync.session_dir("session-b") / "logs"
            # 1. Single-digest materialization creates exactly one verified file (leaving sha2 and sha3 untouched).
            code, result, err = self.adopt("--session", "session-b", "--digest", sha1)
            self.assertEqual((code, result["counts"]["adopted"], result["digests"]), (0, 1, [sha1]), err)
            self.assertEqual([p.name for p in logs_dir.iterdir()], [f"{sha1}.jsonl.gz"])
            self.assertEqual(gzip.decompress(sync.log_path("session-b", sha1).read_bytes()), data1)
            # 2. Corrupt local file is set aside as .damaged and recovered from verified host custody.
            dest1 = sync.log_path("session-b", sha1)
            dest1.unlink()  # materialized files are read-only (0o444)
            dest1.write_bytes(gzip.compress(b"corrupt\n"))
            code, result, err = self.adopt("--session", "session-b", "--digest", sha1)
            self.assertEqual((code, result["counts"]["damaged"], result["counts"]["adopted"]), (0, 1, 1), err)
            self.assertEqual(gzip.decompress(dest1.read_bytes()), data1)
            self.assertEqual(gzip.decompress(dest1.with_name(dest1.name + ".damaged").read_bytes()), b"corrupt\n")
            dest1.with_name(dest1.name + ".damaged").unlink()
            # 3. Evicted input: missing from workspace and host spool/retained -> --local fails, remote recovers from store.
            dest1.unlink()
            for p in artifacts.ordinary_log_paths(sha1):
                p.unlink(missing_ok=True)
            code, result, _ = self.adopt("--local", "--session", "session-b", "--digest", sha1)
            self.assertEqual((code, result["counts"]["missing"]), (1, 1))
            self.assertFalse(dest1.exists())
            code, result, err = self.adopt("--session", "session-b", "--digest", sha1)
            self.assertEqual((code, result["counts"]["adopted"]), (0, 1), err)
            self.assertEqual(result["logs"][0]["from"], "the private archive's store")
            self.assertEqual(gzip.decompress(dest1.read_bytes()), data1)
            # 4. Withdrawn input: refused for explicit single-digest materialization, zero files created.
            m = sync.load_manifest("session-b")
            m["logs"][sha2]["withdrawn"] = "made-up withdrawal"
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
            code, result, _ = self.adopt("--session", "session-b", "--digest", sha2)
            self.assertEqual((code, result["counts"]["withdrawn"]), (1, 1))
            self.assertEqual(result["logs"][0].get("refused"), "withdrawn")
            self.assertIn("is withdrawn and cannot be materialized", "\n".join(result["problems"]))
            self.assertFalse(sync.log_path("session-b", sha2).exists())
            # 5. Resealed input: refused even while spool bytes still exist; successor digest materializes cleanly.
            m["logs"][sha2].pop("withdrawn")
            m["logs"][sha2]["resealed"] = sha3
            sync.manifest_path("session-b").write_text(json.dumps(m, indent=2) + "\n")
            code, bulk, err = self.adopt()
            self.assertEqual((code, bulk["counts"]["resealed"]), (0, 1), err)
            self.assertFalse(sync.log_path("session-b", sha2).exists())
            code, result, _ = self.adopt("--session", "session-b", "--digest", sha2)
            self.assertEqual((code, result["counts"]["resealed"]), (1, 1))
            self.assertEqual((result["logs"][0].get("refused"), result["logs"][0].get("resealed")), ("resealed", sha3))
            self.assertIn(f"was resealed as {sha3} and cannot be materialized", "\n".join(result["problems"]))
            self.assertFalse(sync.log_path("session-b", sha2).exists())
            code, result, err = self.adopt("--session", "session-b", "--digest", sha3)
            self.assertEqual((code, result["counts"]["adopted"]), (0, 1), err)
            self.assertEqual(gzip.decompress(sync.log_path("session-b", sha3).read_bytes()), data3)
            # 6. Unbound digest is refused at CLI with exit code 2.
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(sync.cmd_adopt_logs(["--session", "session-b", "--digest", "9" * 64]), 2)
            self.assertIn("adopt-logs cannot add a manifest binding", stderr.getvalue())

    # regenerate: the generated files after a merge

    def test_the_four_generated_files_conflict_and_regenerating_settles_them(self):
        self.two_lines()
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            conflicted = set(sync.conflicted_paths())
            # traces/metrics.json may merge cleanly as text, and regenerating rewrites it either way
            self.assertLessEqual({"llm-dlc/README.md", "llm-dlc/index.json", "llm-dlc/traces/README.md"}, conflicted)
            self.assertLessEqual(conflicted, {"llm-dlc/README.md", "llm-dlc/index.json", "llm-dlc/traces/README.md",
                                              "llm-dlc/traces/metrics.json"})
            code, out, err = self.regenerate()
            self.assertEqual((code, err), (0, ""))
            self.assertEqual({line.removeprefix("regenerated: ") for line in out.splitlines()
                              if line.startswith("regenerated: ")}, conflicted)
            self.assertEqual(sync.conflicted_paths(), [])
            index = json.loads(sync.INDEX.read_text())
            self.assertEqual([r["session_id"] for r in index["sessions"]], ["session-a", "session-b"])
            readme = sync.CHANGES_README.read_text()
            self.assertIn("Made-up A", readme)
            self.assertIn("Made-up B", readme)
            self.assertTrue(readme.startswith("# Made-up repo\n\nIntro line.\n") and readme.endswith("Closing line.\n"))
            manifests = sync.all_manifests()  # what `check` compares them with
            self.assertEqual(sync.TRACES_README.read_text(), sync.render_traces_readme(manifests))
            self.assertEqual(sync.METRICS_ROLLUP.read_text(), sync.render_rollup(manifests))

    def test_a_readme_conflict_outside_the_index_table_is_left_and_reported(self):
        b = self.two_lines()
        for root, intro in ((self.a, "A's intro."), (b, "B's intro.")):
            with self.at(root):
                sync.CHANGES_README.write_text(sync.CHANGES_README.read_text().replace("Intro line.", intro))
                setattr(self, "line_a" if root == self.a else "line_b", self.commit("intro"))
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            code, _, err = self.regenerate()
            self.assertEqual(code, 1)
            self.assertIn("llm-dlc/README.md", err)
            self.assertEqual(sync.conflicted_paths(), ["llm-dlc/README.md"])  # the other three are settled

    def test_a_frozen_url_and_a_continuing_session_survive_the_actual_merge_writer(self):
        sid = "00000000-0000-4000-8000-000000000123"
        original, current = "a" * 64, "b" * 64
        with self.at(self.a):
            self.add_session(sid, original, "Fixture")
            before = self.commit("Freeze the fixture")
            path = sync.manifest_path(sid)
            frozen = json.loads(path.read_bytes())
            frozen["logs"][original]["url"] = sync.log_url(sid, original)
            path.write_text(json.dumps(frozen, indent=2))
            published = self.commit("Record publication of the frozen log")
            self.run_jj("new", before)
            active = json.loads(path.read_bytes())
            active["status"] = "open"
            active["log"] = {"sha256": current}
            active["logs"] = {current: active["logs"][original]}
            path.write_text(json.dumps(active, indent=2))
            continued = self.commit("Continue with another log")
            self.run_jj("new", continued, published)
            code, _, err = self.regenerate()
            self.assertEqual(code, 0, err)
            manifest = json.loads(path.read_bytes())
            self.assertEqual((manifest["status"], manifest["log"]["sha256"]), ("open", current))
            self.assertEqual(manifest["logs"][original]["url"], sync.log_url(sid, original))
            self.assertIsNone(manifest["logs"][current]["url"])

    @cost("tool")
    def test_one_session_synced_from_two_workspaces_is_merged_as_a_union_at_the_landing(self):
        # 2026-12-02: the advisor's commits in its own workspace and the watcher's in the default checkout each
        # added logs to the advisor session's manifest, and every landing left it in conflict.
        sid, first, ours, theirs, shared = "writer_456", "1" * 64, "2" * 64, "3" * 64, "9" * 64
        size = lambda n: {"bytes": n, "lines": n, "gzip_bytes": n, "url": None}
        with self.at(self.a):
            self.add_session(sid, first, "A standing session")
            self.base = self.traced("Its first commit", sid, first)
            m = sync.load_manifest(sid)
            first_commit = {"change_id": self.base, "commit_id": None, "immutable": False, "summary": "Its first commit", "body": "", "log_sha256": first}
            sync.manifest_path(sid).write_text(json.dumps({**m, "commits": [first_commit]}, indent=2) + "\n")
            self.base = self.commit("The manifest lists its commit")
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(self.base_dir / "b"))
        b = self.base_dir / "b"

        def grow(root, log, ended, turns, change_summary):
            with self.at(root):
                m = sync.load_manifest(sid)
                change = self.run_jj("log", "--no-graph", "-r", "@", "-T", "change_id").strip()
                m.update(log={"sha256": log}, ended=ended, stats={**m["stats"], "turns": turns},
                         commits=m["commits"] + [{"change_id": change, "commit_id": None, "immutable": False,
                                                   "summary": change_summary, "body": "", "log_sha256": log}],
                         logs={**m["logs"], log: size(turns), str(turns+3) * 64: {**size(turns), "cutId": str(turns)},
                               shared: {**size(9), "cutId": f"cut {turns}", "stream": sid, "generation": 1}})
                sync.manifest_path(sid).write_text(json.dumps(m, indent=2) + "\n")
                return self.traced(change_summary, sid, log)
        line_a = grow(self.a, ours, "2026-01-01T02:00:00Z", 2, "The watcher's commit beside it")
        line_b = grow(b, theirs, "2026-01-01T03:00:00Z", 3, "The session's own commit")
        with self.at(self.a):
            self.run_jj("new", line_a, line_b)
            self.assertIn("manifest.json", self.run_jj("resolve", "--list"))  # the conflict as it was met
            # Both sides sealed one log, each as another cut. Only a writer's line can say which stands.
            self.assertEqual(self.regenerate()[0], 1)
            on_line = self.run_jj("log", "--no-graph", "-r", line_a, "-T", "commit_id").strip()
            subprocess.run(["git", "update-ref", "refs/itl/writer/v1/line", on_line], cwd=self.a, check=True)
            code, out, err = self.regenerate()
            self.assertEqual(code, 0, err)
            m = json.loads(sync.manifest_path(sid).read_text())
            self.assertEqual((m["log"]["sha256"], m["ended"], m["stats"]["turns"]), (theirs, "2026-01-01T03:00:00Z", 3))  # the later snapshot
            self.assertEqual([c["log_sha256"] for c in m["commits"]], [first, ours, theirs])  # both lines' commits
            self.assertEqual(sorted(m["logs"]), [first, ours, theirs, "5"*64, "6"*64, shared])                # and every log they name
            self.assertEqual(m["logs"][shared]["cutId"], "cut 2")
            self.assertEqual(m["logs"][ours], size(2))
            self.assertEqual(sync.check_trailers(sync.all_manifests())[0], [])

    def test_a_session_both_lines_rendered_is_rendered_again_from_the_united_manifest(self):
        # 2026-12-03, the replay of a landing: a session made its first commit in a second workspace while the default
        # checkout committed for it too. Each wrote its summary.md and metrics.json, as a commit does for a session
        # that has none, and the landing was taken back for those two though the manifest had been united.
        sid, b = "00000000-0000-4000-8000-000000000789", self.base_dir / "b"
        earlier, later = b'{"made": "up"}\n', b'{"made": "up"}\n{"and": "more"}\n'
        with self.at(self.a):
            self.run_jj("workspace", "add", "--name", "b", "-r", self.base, str(b))
        lines = []
        for root, data, ended, title in ((self.a, earlier, "2026-01-01T02:00:00Z", "As the default checkout met it"),
                                         (b, later, "2026-01-01T03:00:00Z", "As its own workspace left it")):
            with self.at(root):
                (root / ".gitignore").write_text("llm-dlc/traces/*/logs/\n")  # as the repository's: a log is stored, not committed
                sha = self.stored_log(sid, data, title)
                m = sync.load_manifest(sid)  # with what a summary is written from, as a sync records it
                m.update(ended=ended, client={"tool": "made-up-client", "version": "1"}, log={"sha256": sha, "gzip_bytes": 1})
                sync.manifest_path(sid).write_text(json.dumps(m, indent=2) + "\n")
                lines.append(self.traced(title, sid, sha))
        with self.at(b):
            theirs = sync.log_path(sid, sha)
        with self.at(self.a):
            self.run_jj("new", *lines)
            met = self.run_jj("resolve", "--list")
            self.assertIn(f"{sid}/summary.md", met)  # the conflict as it was met
            self.assertIn(f"{sid}/manifest.json", met)
            # The later snapshot's log has no copy anywhere: its summary is not written from some other log.
            theirs.rename(theirs.with_name("set-aside"))
            code, _, err = self.regenerate()
            self.assertEqual(code, 1)
            self.assertIn(f"{sid}/summary.md", err)
            self.assertIn(f"merge rendering requires log {sha}, which has no verified copy", err)
            self.assertIn("<<<<<<<", sync.summary_path(sid).read_text())
            theirs.with_name("set-aside").rename(theirs)
            code, out, err = self.regenerate()
            self.assertEqual(code, 0, err)
            self.assertFalse(sync.log_path(sid, sha).exists())
            self.assertEqual(sync.conflicted_paths(), [])
            m = sync.load_manifest(sid)
            self.assertEqual((m["log"]["sha256"], m["title"]), (sha, "As its own workspace left it"))
            summary = sync.summary_path(sid).read_text()
            self.assertIn("As its own workspace left it", summary)
            self.assertNotIn("<<<<<<<", summary)
            entries = sync.log_entries(later)
            self.assertEqual(sync.metrics_path(sid).read_text(), sync.session_metrics(sid, m, entries, sync.Redactor()))

    def test_a_conflicting_session_file_stops_it_before_anything_is_written(self):
        b = self.two_lines()
        for root, title in ((self.a, "A's title"), (b, "B's title")):
            with self.at(root):
                self.add_session("session-shared", "d" * 64, title)
                setattr(self, "line_a" if root == self.a else "line_b", self.commit("shared"))
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            before = sync.INDEX.read_text()
            code, _, err = self.regenerate()
            self.assertEqual(code, 1)
            self.assertIn("llm-dlc/traces/session-shared/manifest.json", err)
            self.assertEqual(sync.INDEX.read_text(), before)

    def record_decision(self, question: str):
        """A made-up decision in the record made-up, written as the conductor writes it."""
        data = {"asked": {"by": "runtime", "question": question}, "state": "decided",
                "options": [{"id": "a", "summary": "This way", "consequences": "None."}],
                "decision": {"option": "a", "by": "conductor", "rationale": "The only option.",
                             "confidence": {"level": "high", "basis": "the brief"},
                             "recovery": {"class": "cheap", "undo": "Revert it."}}}
        with mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(decisions.main(["record", "made-up"], root=sync.DECISIONS,
                                            stdin=io.StringIO(json.dumps(data))), 0)

    def test_a_decision_record_in_conflict_is_listed_and_the_trace_files_still_settled(self):
        b = self.two_lines()
        for root, question in ((self.a, "A's question?"), (b, "B's question?")):
            with self.at(root):
                self.record_decision(question)
                setattr(self, "line_a" if root == self.a else "line_b", self.commit("decision"))
        with self.at(self.a):
            self.run_jj("new", self.line_a, self.line_b)
            code, out, err = self.regenerate()
            self.assertEqual(code, 1)
            self.assertIn("regenerated: llm-dlc/index.json", out)
            self.assertEqual(sorted(sync.conflicted_paths()),
                             ["llm-dlc/decisions/made-up.jsonl", "llm-dlc/decisions/made-up.md"])
            self.assertIn("llm-dlc/decisions/made-up.jsonl", err)

    def test_the_decision_views_are_written_with_the_other_generated_files(self):
        with self.at(self.a):
            self.record_decision("A question?")
            view = sync.DECISIONS / "made-up.md"
            view.unlink()
            sync.write_index()
            self.assertIn("### made-up-D001: A question?", view.read_text())
            self.assertEqual(decisions.problems(sync.DECISIONS), [])

    def test_without_a_conflict_it_rewrites_stale_files(self):
        with self.at(self.a):
            self.add_session("session-a", "a" * 64, "Made-up A")
            sync.INDEX.write_text("{}\n")  # stale, as a clean textual merge of two lines' rows can leave it
            code, out, _ = self.regenerate()
            self.assertEqual(code, 0)
            self.assertIn("there was no conflict", out)
            self.assertEqual([r["session_id"] for r in json.loads(sync.INDEX.read_text())["sessions"]], ["session-a"])


if __name__ == "__main__":
    unittest.main()
