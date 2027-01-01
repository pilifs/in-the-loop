"""A move changes the destination of future records, never an earlier path or digest."""
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import brief_paths  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.briefs import brief_artifacts, brief_authoring, durable_brief as db  # noqa: E402
from factory.landing import change_log, writer_workspace  # noqa: E402
from factory.older import doc_links  # noqa: E402
from cost_tier import cost  # noqa: E402


class Paths(unittest.TestCase):
    def test_authoring_preserves_body_without_a_queue_or_inbox(self):
        body, settings = brief_authoring.parse("---\r\nqueue.cycles: 2\r\ntitle: Sample\r\n---\r\nDo it.\r\n")
        self.assertEqual((body, settings), ("---\ntitle: Sample\n---\nDo it.\n", {"cycles": "2"}))
        with self.assertRaisesRegex(Problem, "duplicate"):
            brief_authoring.parse("---\nqueue.cycles: 2\nqueue.cycles: 3\n---\nDo it.\n")

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Trial", "-c", "user.email=trial@example.invalid",
                                        *args], cwd=self.root, stderr=subprocess.PIPE)

    def save(self, *parents):
        self.git("add", "-A")
        tree = self.git("write-tree").decode().strip()
        commit = self.git("commit-tree", tree, "-m", "trial", *parents).decode().strip()
        self.git("update-ref", "HEAD", commit)
        return commit

    @cost("tool")
    def test_reads_by_name_and_exact_pins_follow_the_selected_tree(self):
        self.git("init", "-q")
        old, new = brief_paths.copies("sample")
        original = db.build(brief_id="sample", body="## Goal\nFirst.", flat_settings={}, origins={}, embed_templates=False)
        raw = db.render_definition_only(original)
        retained = "run-inputs/" + db.sha256_bytes(raw.encode())
        self.put(retained, raw)
        report = "llm-dlc/loops/sample-results.md"
        text = self.put(report, "## Summary\nObservation.").read_bytes()
        self.put(new, original["raw"])
        note = change_log.describe("capability", "trial", "Try", "Experiment", {report: text}, brief="sample")
        path, contents = change_log.render(note, "2027/01")
        self.put(path, contents.decode())
        revision = self.save()
        self.assertIn("First.", doc_links.read_guide(self.root, new + "#goal"))
        self.assertNotIn("durable-brief:", doc_links.read_guide(self.root, new))
        self.assertIn(revision, doc_links.read_result(self.root, path))
        with self.assertRaisesRegex(ValueError, "missing accepted"):
            doc_links.read_guide(self.root, old, at=revision)
        # A note that cites the brief pins its bytes and one place.
        for cited, refusal in (({new: b"other"}, "evidence digest"), ({new: b"", old: b""}, "competing accepted")):
            note = change_log.describe("capability", "pinned", "Pin", "Experiment", {report: text, **cited}, brief="sample")
            path, contents = change_log.render(note, "2027/01")
            self.put(path, contents.decode())
            self.save("-p", revision)
            with self.subTest(refusal), self.assertRaisesRegex(ValueError, refusal):
                doc_links.read_result(self.root, path)
            (self.root / path).unlink()
        self.put(old, original["raw"])
        both = self.save("-p", revision)
        for at in (None, both):
            with self.assertRaisesRegex(ValueError, "both accepted"):
                doc_links.read_result(self.root, retained, at=at)
        (self.root / new).unlink()
        with self.assertRaisesRegex(ValueError, "missing accepted"):
            doc_links.read_guide(self.root, new)
        self.assertIn("First.", doc_links.read_guide(self.root, retained + "#goal", at=revision))
        self.assertIn("First.", doc_links.read_guide(self.root, new + "#goal", at=revision))

    @cost("tool")
    def test_a_namesake_cannot_replace_a_pinned_attachment(self):
        self.git("init", "-q")
        self.put("input.artifacts/README.md", "Same bytes.")
        meta = brief_artifacts.plan(self.root / "input.md", "trial", True, base="planning/artifacts")
        self.put("briefs/artifacts/trial/README.md", "Same bytes.")
        missing = self.save()
        self.put(meta["router"], "Same bytes.")
        present = self.save("-p", missing)
        brief_artifacts.check(self.root, meta, revision=present)
        (self.root / meta["router"]).unlink()
        for revision in (missing, None):
            with self.assertRaises(Problem):
                brief_artifacts.check(self.root, meta, revision=revision)

    @cost("tool")
    def test_writer_routes_same_path_edits_and_refuses_split_edits(self):
        self.git("init", "-q")
        authority = SimpleNamespace(call=self.git)
        old, new = brief_paths.copies("trial")
        self.put("README.md", "base")
        base = self.save()
        self.put(new, "first")
        first = self.save("-p", base)
        self.put(new, "second")
        second = self.save("-p", base)
        (self.root / new).unlink()
        self.put(old, "second")
        other = self.save("-p", base)
        shared = writer_workspace._shared_briefs
        self.assertEqual(shared(authority, base, first, second), {new})
        for a, b in ((first, other), (other, first)):
            with self.assertRaisesRegex(writer_workspace.WriterError, "competing edits across"):
                shared(authority, base, a, b)
