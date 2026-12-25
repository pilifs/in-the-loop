"""Person decisions use throwaway settings, repositories and a stand-in commit writer only."""
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline
import source_grants as grants
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


FIRST = "https://repo.example.org/packages/"
SECOND = "http://mirror.example.org/lib/"


class Sources(unittest.TestCase):
    def setUp(self):
        scope = contextlib.ExitStack()
        self.addCleanup(scope.close)
        folder = Path(scope.enter_context(tempfile.TemporaryDirectory()))
        self.root = folder / "integration"
        (self.root / ".jj").mkdir(parents=True)
        self.producer = folder / "producer"
        self.producer.mkdir()
        self.machine = folder / "settings/pipeline.local.toml"
        self.file = self.machine.with_name(pipeline.GRANTS)
        scope.enter_context(patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": str(self.machine), "VERIFY_CONFIG": "",
                                                    "VERIFY_READINESS_DIR": str(folder / "readiness"),
                                                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}))
        scope.enter_context(patch.object(pipeline, "ROOT", self.producer))
        scope.enter_context(patch.object(grants.git_objects, "git", return_value=subprocess.CompletedProcess([], 1, b"")))
        self.person = scope.enter_context(patch.object(pipeline, "person_at_terminal", return_value=True))
        self.ask = scope.enter_context(patch("builtins.input", return_value="y"))
        self.default = scope.enter_context(patch.object(grants, "watcher_root", return_value=self.root))
        self.parents = scope.enter_context(patch.object(grants.run_common, "working_parents", return_value=["parent"]))
        self.line = {}
        self.parent = {}
        self.turn = threading.Lock()
        self.writes = []
        self.lookup = scope.enter_context(patch.object(grants, "on_line", side_effect=self.contains))
        self.writer = scope.enter_context(patch.object(grants, "commit", side_effect=self.admit))
        self.out = io.StringIO()
        scope.enter_context(contextlib.redirect_stdout(self.out))
        scope.enter_context(contextlib.redirect_stderr(self.out))

    def contains(self, root, rev, rel, data):
        self.assertEqual(root, self.root)
        return (self.line if rev == grants.LINE else self.parent).get(rel) == data

    def admit(self, root, rel):
        self.assertEqual(root, self.root)
        with self.turn:
            if rel in self.line:
                return 1   # the other writer already took the same bytes
            self.line[rel] = (root / rel).read_bytes()
            self.writes.append(json.loads(self.line[rel]))
            return 0

    def unlocked(self):
        with (self.file.parent / (self.file.name + ".lock") / "publication.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def answer(self, *words):
        action, *urls = words
        reason = urls.pop() if "--reason" in urls else None
        return pipeline.cmd_sources(SimpleNamespace(action=None if action == "--json" else action,
                                    json=action == "--json", urls=[s for s in urls if not s.startswith("--")],
                                    reason=reason, record_only="--record-only" in urls))

    def test_refused_before_reading_or_writing_any_state(self):
        self.person.return_value = False
        for words in (("allow", FIRST), ("replace", FIRST, SECOND), ("allow", "--record-only")):
            self.assertEqual(self.answer(*words), 1)
        self.assertFalse(self.file.parent.exists())
        self.writer.assert_not_called()
        self.ask.assert_not_called()

    def test_one_confirmed_batch_and_one_replacement_with_its_outside_permission(self):
        other = self.root / "somebody-elses-file"
        other.write_bytes(b"unfinished")
        def checking(root, rel):
            self.unlocked()
            self.assertEqual(len(grants.read(self.file)["history"]["pending"]), 1)
            return self.admit(root, rel)
        self.writer.side_effect = checking
        self.assertEqual(self.answer("allow", FIRST[:-1], FIRST, "--reason", "build dependencies"), 0)
        self.assertEqual(self.answer("allow", FIRST), 0)
        self.assertEqual(self.answer("replace", FIRST, SECOND, "--reason", "repository moved"), 0)
        self.assertIn("resolve KEY --again", self.out.getvalue())
        self.assertIn(f"{SECOND} in place of {FIRST}", self.out.getvalue())
        self.default.assert_called_with(self.producer)
        self.assertEqual([e["sequence"] for e in self.writes], [1, 2])
        allow, pair = [e["decisions"] for e in self.writes]
        self.assertEqual(allow, [dict(action="allow", url=FIRST, at=pipeline.fetch_grants()[0]["at"], reason="build dependencies")])
        self.assertEqual(pair[0], dict(action="replace", dead=FIRST, standIn=SECOND, at=pair[1]["at"], reason="repository moved"))
        self.assertEqual((pair[1]["action"], pair[1]["url"]), ("allow", SECOND))
        runner = pipeline.load_config()["runner"]
        self.assertIn(SECOND, runner["fetch_allow"])
        self.assertEqual(runner["fetch_replace"], {FIRST: SECOND})
        self.assertEqual(grants.outstanding(self.file), [])
        self.assertEqual({p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*.json")}, self.line)
        self.assertEqual(other.read_bytes(), b"unfinished")
        with patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": ""}), patch.object(pipeline, "ROOT", self.root):
            runner = pipeline.load_config()["runner"]
            self.assertNotIn(SECOND, runner["fetch_allow"])
            self.assertEqual(runner["fetch_replace"], {})

    def test_legacy_import_optional_even_when_a_previous_stand_in_is_replaced(self):
        pipeline.grant_source(self.file, FIRST, "private old reason", pipeline.now())
        pipeline.replace_source(self.file, FIRST, "file:///home/someone/repo/", "private old reason", pipeline.now())
        def confirm(prompt):
            self.unlocked()
            return "n" if "earlier" in prompt else "y"
        self.ask.side_effect = confirm
        self.assertEqual(self.answer("replace", FIRST, SECOND), 0)
        self.assertEqual(len(self.writes[0]["decisions"]), 2)
        self.assertEqual(pipeline.fetch_replacements()[0]["standIn"], SECOND)
        self.assertIn("earlier", grants.outstanding(self.file)[0]["record"])
        self.ask.side_effect = None
        self.assertEqual(self.answer("allow", "--record-only"), 0)
        self.assertEqual(self.answer("allow", FIRST), 0)
        self.assertEqual(len(self.writes), 2)
        first, old = self.writes[1]["decisions"]
        self.assertEqual((first["url"], old["standIn"]), (FIRST, grants.MASK))
        self.assertEqual(first["at"], pipeline.fetch_grants()[0]["at"])
        self.assertEqual(pipeline.fetch_grants()[0]["reason"], "private old reason")
        self.assertNotIn("private old reason", json.dumps(self.writes))
        self.assertNotIn("someone", json.dumps(self.writes))

    def test_invalid_batch_cancel_and_damaged_file_never_overwrite_settings(self):
        with self.assertRaises(SystemExit):
            self.answer("allow", FIRST, "ftp://invalid.example.org")
        self.ask.side_effect = KeyboardInterrupt
        self.assertEqual(self.answer("allow", FIRST), 1)
        self.assertFalse(self.file.exists())
        self.file.parent.mkdir(exist_ok=True)
        for broken in (b"{", b'{"schema":"itl-fetch-sources/v1","allowed":[{}]}', b'{"allowed":[]}'):
            self.file.write_bytes(broken)
            self.assertEqual(self.answer("allow", FIRST), 1)
            self.assertEqual(self.file.read_bytes(), broken)
        self.assertEqual(self.ask.call_count, 1)
        self.writer.assert_not_called()

    def test_private_fields_never_go_to_the_line(self):
        with (patch.object(grants.socket, "gethostname", return_value="local-node"),
              patch.object(grants.getpass, "getuser", return_value="local-login"),
              patch.object(grants.git_objects, "git", return_value=subprocess.CompletedProcess([], 0, b"Example Maintainer\n"))):
            for reason in ("local-node", "by Local-Login", "/home/elsewhere/path", "Example Maintainer",
                           "http://box.lan/", "the mirror at 10.0.0.5", "fetch from nexus.corp"):
                self.assertEqual(self.answer("allow", FIRST, "--reason", reason), 1)
            self.assertFalse(self.file.exists())
            private = ["file:///home/name/", "http://127.0.0.1/", "http://192.168.1.1/", "http://other.lan/",
                       "https://other/", "https://local-node.example.org/", "https://repo.example.org/%2Fhome%2Fname/"]
            self.assertEqual(self.answer("allow", *private), 0)
        self.assertEqual([g["url"] for g in pipeline.fetch_grants()], private)
        self.assertEqual([r["url"] for r in self.writes[0]["decisions"]], [grants.MASK] * len(private))

    def test_a_citation_can_include_a_query_and_fragment_and_the_mixed_batch_names_both_outcomes(self):
        reason = "see https://issues.example.org/view?id=7#solution"
        self.assertEqual(self.answer("allow", FIRST), 0)
        self.assertEqual(self.answer("allow", FIRST, SECOND, "--reason", reason), 0)
        self.assertIn(f"{FIRST} is allowed already", self.out.getvalue())
        self.assertIn(f"allowed {SECOND}", self.out.getvalue())
        added, = self.writes[-1]["decisions"]
        self.assertEqual((added["url"], added["reason"]), (SECOND, reason))
        with self.assertRaises(SystemExit):
            self.answer("allow", "https://issues.example.org/view?id=7#solution")

    def test_prepared_is_not_admitted_and_only_a_person_can_retry_even_on_duplicate_allow(self):
        self.writer.side_effect = None
        self.writer.return_value = 0
        self.assertEqual(self.answer("allow", FIRST), 1)
        self.assertIn("local decision stands", self.out.getvalue())
        self.assertIn(FIRST, pipeline.load_config()["runner"]["fetch_allow"])
        self.assertFalse(list(self.root.rglob("*.json")))
        self.out.truncate(0)
        self.out.seek(0)
        with patch.object(pipeline, "view_of", return_value={"sources": {"asked": []}}), patch.object(pipeline, "proposed_sources", return_value=[]):
            self.assertEqual(self.answer("--json"), 0)
        pending = json.loads(self.out.getvalue())["pending"]
        self.assertIn(grants.RETRY, pending[0]["next"])
        self.assertEqual(self.writer.call_count, 1)
        self.writer.side_effect = self.admit
        self.assertEqual(self.answer("allow", FIRST), 0)
        self.assertEqual(list(self.line), [pending[0]["record"]])
        self.assertEqual(self.ask.call_count, 1)

    def test_interruption_before_and_after_admission_keeps_one_original_record(self):
        with patch.object(grants, "record", side_effect=KeyboardInterrupt):
            self.assertEqual(self.answer("replace", FIRST, SECOND), 1)
        original, = grants.read(self.file)["history"]["pending"]
        def interrupted(root, rel):
            self.admit(root, rel)
            raise KeyboardInterrupt
        self.writer.side_effect = interrupted
        self.assertEqual(self.answer("replace", FIRST, SECOND), 1)
        self.assertEqual(self.writes, [original])
        self.assertTrue((self.root / grants.relative(original)).is_file())
        self.assertEqual(self.answer("allow", "--record-only"), 0)
        self.assertEqual(self.writer.call_count, 1)
        self.assertFalse(grants.outstanding(self.file))

    def test_missing_writer_and_altered_pending_bytes_are_never_mistaken_for_history(self):
        self.default.return_value = self.producer
        self.assertEqual(self.answer("allow", FIRST), 1)
        self.assertIn("no jj workspace", self.out.getvalue())
        doc = grants.read(self.file)
        self.assertEqual(doc["allowed"][0]["url"], FIRST)
        doc["history"]["pending"][0]["decisions"][0]["reason"] = "unreviewed text"
        self.file.write_text(json.dumps(doc))
        self.default.return_value = self.root
        self.assertEqual(self.answer("allow", "--record-only"), 1)
        self.writer.assert_not_called()
        self.assertEqual(json.loads(self.file.read_text()), doc)
        self.assertEqual(self.answer("allow", SECOND), 1)
        self.assertEqual([e["sequence"] for e in self.writes], [2])
        self.assertEqual(grants.read(self.file)["history"]["pending"], doc["history"]["pending"])

    def test_a_refused_record_does_not_stop_the_next_record_and_both_keep_their_order(self):
        self.writer.side_effect = lambda root, rel: 1 if self.writer.call_count <= 2 else self.admit(root, rel)
        self.assertEqual(self.answer("allow", FIRST), 1)
        old, = grants.read(self.file)["history"]["pending"]
        self.assertEqual(self.answer("allow", SECOND), 1)
        self.assertIn(grants.relative(old), self.out.getvalue())
        self.assertEqual(grants.read(self.file)["history"]["pending"], [old])
        self.assertEqual([e["sequence"] for e in self.writes], [2])
        self.assertEqual(self.answer("allow", "--record-only"), 0)
        self.assertEqual([e["sequence"] for e in self.writes], [2, 1])
        self.assertEqual(self.writes[-1], old)
        self.assertFalse(grants.outstanding(self.file))

    def test_writer_failure_keeps_a_parent_file_and_an_unrelated_edit(self):
        def changed(root, rel):
            self.parent[rel] = (root / rel).read_bytes()
            return 1
        self.writer.side_effect = changed
        self.assertEqual(self.answer("allow", FIRST), 1)
        path = self.root / next(iter(self.parent))
        self.assertTrue(path.exists())
        path.write_bytes(b"somebody else's edit")
        self.assertEqual(self.answer("allow", FIRST), 1)
        self.assertEqual(path.read_bytes(), b"somebody else's edit")
        self.assertEqual(self.writer.call_count, 1)

    def test_concurrent_grants_reread_after_confirm_and_acknowledge_only_their_own_record(self):
        arrived = threading.Barrier(2)
        def first_confirmation(prompt):
            if self.ask.call_count <= 2:
                arrived.wait(timeout=2)
            return "yes"
        self.ask.side_effect = first_confirmation
        results = []
        def allow(url):
            results.append(self.answer("allow", url))
        workers = [threading.Thread(target=allow, args=(url,)) for url in (FIRST, SECOND)]
        for thread in workers:
            thread.start()
        for thread in workers:
            thread.join(timeout=3)
        self.assertEqual(results, [0, 0])
        self.assertCountEqual([g["url"] for g in pipeline.fetch_grants()], [FIRST, SECOND])
        self.assertEqual([event["sequence"] for event in self.writes], [1, 2])
        self.assertFalse(grants.outstanding(self.file))


class Integration(unittest.TestCase):
    @cost("tool")
    def test_the_writer_takes_one_file_and_leaves_others_dirty(self):
        with contextlib.ExitStack() as scope:
            base = Path(scope.enter_context(tempfile.TemporaryDirectory()))
            root, machine = base / "repo", base / "machine/runner.toml"
            (root / ".jj").mkdir(parents=True)
            scope.enter_context(patch.dict(os.environ, {"VERIFY_MACHINE_CONFIG": str(machine), "VERIFY_CONFIG": "",
                                                        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}))
            scope.enter_context(patch.object(pipeline, "ROOT", root))
            scope.enter_context(patch.object(grants, "watcher_root", return_value=root))
            scope.enter_context(patch.object(pipeline, "person_at_terminal", return_value=True))
            scope.enter_context(patch("builtins.input", return_value="yes"))
            scope.enter_context(contextlib.redirect_stdout(io.StringIO()))
            def git(*args):
                return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
            git("init", "-q")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "t@example.invalid")
            script = root / "llm-dlc/tools/sync.py"
            script.parent.mkdir(parents=True)
            script.write_text("""
import subprocess, sys
def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()
command, only, path, flag, title, body_flag, body = sys.argv[1:]
assert (command, only, flag, body_flag) == ("commit", "--only", "-m", "-m")
assert path.startswith("verification/source-grants/")
git("add", "--", path)
old = git("rev-parse", "HEAD")
new = git("commit-tree", git("write-tree"), "-p", old, "-m", title)
git("update-ref", "HEAD", new, old)
""")
            (root / "in-progress").write_text("committed")
            git("add", "in-progress", "llm-dlc")
            git("symbolic-ref", "HEAD", grants.LINE)
            git("update-ref", "HEAD", git("commit-tree", "-m", "fixture", git("write-tree")))
            (root / "in-progress").write_text("pending")
            (root / "new").write_text("another author's draft")
            dirty = git("status", "--porcelain")
            self.assertEqual(pipeline.main(["sources", "allow", FIRST, "--reason", "project build"]), 0)
            self.assertEqual(git("status", "--porcelain"), dirty)
            self.assertEqual((root / "in-progress").read_text(), "pending")
            self.assertEqual((root / "new").read_text(), "another author's draft")
            rel, = git("diff", "--name-only", "HEAD^", "HEAD").splitlines()
            event = json.loads(git("show", f"{grants.LINE}:{rel}"))
            self.assertEqual(event["decisions"][0]["reason"], "project build")
            self.assertEqual(rel, grants.relative(event))
            self.assertFalse(grants.outstanding(pipeline.fetch_grants_file()))


if __name__ == "__main__":
    unittest.main()
