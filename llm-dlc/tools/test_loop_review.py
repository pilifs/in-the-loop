"""A job's complete observed path, a changed request and a bad disclosure."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from loop_review import capture, digest, encode, engine, files, rules
from test_viewer_snapshot_jobs import fixture


def history():
    spec = dict(run="unpublished command")
    progress = rules.StepProgress(400, 900, 30)
    progress.stop(405, lambda: (4, 100))
    tree = fixture(spec={"submitted": {"run": "single-experiment"}, "steps": [spec]},
                   receipt=dict(estimate={"durationSeconds": 100}, limits={"timeoutSeconds": 400},
                                runner={"maxTimeoutSeconds": 900, "stallWindowSeconds": 30},
                                steps=[dict(spec, index=1, timeoutSeconds=400, wallSeconds=410,
                                            timeoutJournal=progress.journal(), overranTimeout=True,
                                            stoppedFor=None, status="passed")],
                                usage={"durationOfEstimate": 4.1}, attention=["took 410s, 4.1× the estimate"]))
    tree.sha = "a" * 40
    for i, event in enumerate([dict(action="add"), dict(action="start", run="experiment"),
                               dict(action="set", definitionSha256="f" * 64)]):
        data = encode(dict(event, name="sample", time=f"2026-12-10T01:02:0{i}Z"))
        tree[f"llm-dlc/loops/queue-journal/2026-12-10/20261210T01020{i}.000000Z-{digest(data)[:12]}.json"] = data
    return capture.capture(tree)


class Review(unittest.TestCase):
    def test_same_request_supports_a_warning_edit_only(self):
        h = history()
        self.assertNotIn(b"unpublished command", encode(h))
        job, = h["jobs"]
        self.assertEqual([e["action"] for e in job["lineage"]["events"]], ["add", "start"])
        sha = digest(encode(h))
        with mock.patch("subprocess.Popen", side_effect=AssertionError), mock.patch("socket.socket", side_effect=AssertionError):
            changed = engine.review(h, sha, dict(engine.DEFAULT, multiplier=1))
            warned = engine.review(h, sha, dict(engine.DEFAULT, warning=5, allow=["legacy"]))
        row, = changed["rows"]
        self.assertEqual((row["checkedJournals"], row["outcome"], row["after"]),
                         (1, "unexpected", {"timeout": 300, "warning": None}))
        self.assertNotEqual(row["recordedRequest"], row["candidateRequest"])
        self.assertFalse(row["steps"][0]["crossed"])  # already over the old threshold
        other, = warned["rows"]
        self.assertEqual(other["recordedRequest"], other["candidateRequest"])
        self.assertEqual((other["outcome"], other["after"]["warning"]), ("intended", False))

    def test_divergent_baseline_and_gaps_are_never_preserved(self):
        h = history()
        good, = h["jobs"]
        h["jobs"] += [dict(good, id="two", timeout=399), dict(id="unknown", gap="missing receipt")]
        s = engine.review(h, digest(encode(h)), engine.DEFAULT)["summary"]
        self.assertEqual((s["violations"], s["unknown"], s["preserved"]), (1, 2, 1))

    def test_share_a_fork_and_detect_edits(self):
        h = history()
        step, = h["jobs"][0]["steps"]
        step.update(wall=400, journal=None)
        with tempfile.TemporaryDirectory() as folder:
            source, saved = Path(folder) / "history", Path(folder) / "receipt"
            sha = files.save(source, h)
            parent = engine.review(h, sha, dict(engine.DEFAULT, multiplier=2))
            child = engine.fork(engine.review(h, sha, dict(parent["policy"], keepJobs=["one"])), parent)
            self.assertEqual(child["fork"]["coveredPasses"], 1)
            files.put(saved, encode(files.receipt(child)))
            self.assertEqual(files.verify(saved, *files.load(source, sha)), child)
            saved.write_bytes(saved.read_bytes().replace(b'"coveredPasses":1', b'"coveredPasses":0'))
            with self.assertRaisesRegex(ValueError, "differs from replay"):
                files.verify(saved, *files.load(source))
            source.write_bytes(source.read_bytes().replace(b'"passed"', b'"failed"'))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                files.load(source)


if __name__ == "__main__":
    unittest.main()
