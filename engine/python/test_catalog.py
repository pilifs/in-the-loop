"""Worktree declarations and private questions. All tests use disposable roots."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import itl_catalog as cli
from itl_inference import Ledger, encode, pin
from itl_workspace import Workspace

COUNT = dict(schema="itl-question/v1", title="Count", operation="overview")
TRACE = dict(COUNT, title="Where?", operation="trace")
PAIRS = dict(schema="itl-inference-study/v1", title="Change?", operation="patterns",
             question=dict(kind="vote", by=["user"], arm="phase", arms=["z", "a"], measure="answer"),
             compare=[["z", "a"]], measures=["answer", "seen"], examples=["B"])


class Catalog(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, XDG_DATA_HOME=str(tmp / "data")))
        self.ws = Workspace(tmp / "root", tmp / "state/itl/unique")
        self.root = self.ws.itl
        self.root.mkdir(parents=True)
        self.manifest = self.root / "project.toml"
        self.h = Ledger()
        self.h.add("item", "input", "test")
        for phase, answer in (("z", "no"), ("a", "yes")):
            self.h.add(phase, "vote", "test", facts=dict(user="B", phase=phase, answer=answer, seen=True),
                       links=[("from", "item", "data")])
        self.config = 'schema = "itl-project/v1"\n'
        for name in ("two", "one"):
            self.config += f'[projects.{name}]\nfixture="data.jsonl"\nsha256="{self.h.revision}"\n'
            self.put(f"projects/{name}/fixtures/data.jsonl", self.h.export())
            self.put(f"projects/{name}/questions/review.json", encode(PAIRS))
        self.manifest.write_text(self.config)
        self.put("questions/count.json", encode(COUNT))
        self.put("questions/trace.json", encode(TRACE))

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def ask(self, *args):
        return cli.run(self.ws, cli.parser().parse_args(args), {"reader": "installed"})

    def test_inert_listing_keeps_valid_entries_and_diagnoses_invalid_neighbors(self):
        self.put("projects/one/python/check.py", b"raise AssertionError()")
        self.put("projects/three/questions/hidden.json", b'{}')
        self.put("questions/review.json", encode(TRACE))
        self.put("questions/UP.json", encode(COUNT))
        self.put("questions/double.json", b'{"title":"first","title":"last"}')
        self.put("questions/version.json", encode(dict(TRACE, schema="future")))
        (self.root / "questions/out.json").symlink_to(self.manifest)
        with patch.object(cli, "inventory", side_effect=AssertionError):
            report = self.ask("questions", "list", "--project", "one")
        self.assertEqual([r["id"] for r in report["catalog"]],
                         ["global/count", "global/review", "global/trace", "one/review"])
        self.assertEqual(len(report["errors"]), 4)
        for name in ("UP", "double", "version", "out"):
            self.assertTrue(any(f".itl/questions/{name}.json" in line for line in report["errors"]))
        with self.assertRaisesRegex(ValueError, "global/review, one/review, two/review"):
            self.ask("ask", "review")

    def test_invalid_manifest_and_redirection_are_refused_before_writes(self):
        for raw in ('[projects.global]', '[projects.Bad]', 'other = true', 'schema="again"'):
            self.manifest.write_text('schema="itl-project/v1"\n' + raw)
            with self.assertRaises(ValueError):
                self.ask("init")
            self.assertFalse((self.root / "README.md").exists())
        self.root.rename(self.root.parent / "outside")
        self.root.symlink_to("outside", target_is_directory=True)
        with self.assertRaises(ValueError):
            self.ask("init")

    def test_failed_target_never_pools_or_discards_other_answers(self):
        cmd = ("ask", "global/count", "--all")
        a, b = self.ask(*cmd)["results"]
        self.assertEqual([a["project"], b["project"]], ["one", "two"])
        self.assertEqual(a["records"], len(self.h))
        for invalid in ("two.jsonl", "../escape.jsonl"):
            self.manifest.write_text(self.config.replace("data.jsonl", invalid, 1))
            good, bad = self.ask(*cmd)["results"]
            self.assertEqual(good, a)
            self.assertEqual(bad["status"], "error")
        self.manifest.write_text(self.config)
        fixture = self.root / "projects/two/fixtures/data.jsonl"
        fixture.write_bytes(b"changed")
        self.assertEqual(self.ask(*cmd)["results"][1]["status"], "error")
        fixture.unlink()
        fixture.symlink_to(self.root / "projects/one/fixtures/data.jsonl")
        self.assertEqual(self.ask(*cmd)["results"][1]["status"], "error")
        for flags in (["global/count"], ["global/trace", "--all", "--id", "a"], ["two/review", "--all"],
                      ["one/review", "--project", "two"], ["one/review", "--id", "x"]):
            with self.assertRaises(ValueError):
                self.ask("ask", *flags)

    def test_trace_does_not_require_a_comparison_or_private_state(self):
        for path in self.root.glob("projects/*/questions/review.json"):
            path.unlink()
        self.ws.journal = None
        row, = self.ask("ask", "global/trace", "--project", "one", "--id", "a", "--against", "z")["results"]
        self.assertEqual(row["path"], ["item", "a"])
        self.assertEqual(row["added_links"], [])
        self.assertEqual(row["origins"]["id"], "invocation")

    def test_private_binding_is_explicit_and_checks_pin_and_worktree(self):
        self.manifest.write_text(f'schema="itl-project/v1"\n[projects.one]\nsource="sample"\nsha256="{self.h.revision}"')
        cmd = ("ask", "global/count", "--project", "one")
        self.assertEqual(self.ask("questions", "inspect")["inputs"]["one"]["binding"], "unbound")
        self.assertIn("no private binding", self.ask(*cmd)["results"][0]["error"])
        path = self.ws.root.parent / "confidential.jsonl"
        path.write_bytes(self.h.export())
        with redirect_stdout(StringIO()):
            self.ask("questions", "bind", "one", str(path))
        self.assertNotIn(str(path), json.dumps(self.ask("questions", "inspect")))
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement = path.with_name("new.jsonl")
        replacement.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            self.ask("questions", "bind", "one", str(replacement), "--replace")
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement.write_bytes(path.read_bytes())
        with self.assertRaises(FileExistsError):
            self.ask("questions", "bind", "one", str(replacement))
        with redirect_stdout(StringIO()):
            self.ask("questions", "bind", "one", str(replacement), "--replace")
        path.unlink()
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "ok")
        replacement.write_bytes(b"changed")
        self.assertEqual(self.ask(*cmd)["results"][0]["status"], "error")
        self.ws.journal = self.ws.journal.with_name("other")
        self.assertIn("no private binding", self.ask(*cmd)["results"][0]["error"])

    def test_private_edit_portable_replay_and_proposed_diff(self):
        cmd = ("ask", "one/review")
        baseline = self.ask(*cmd)
        with redirect_stdout(StringIO()) as output:
            self.ask("questions", "copy", "one/review", "mine")
        draft = Path(output.getvalue().strip())
        self.assertFalse(draft.is_relative_to(self.ws.root))
        self.assertEqual(draft.stat().st_mode & 0o077, 0)
        private = json.loads(draft.read_bytes())
        private["question"]["measure"] = "seen"
        draft.write_bytes(encode(private) + b"\n")
        with redirect_stdout(StringIO()) as output:
            self.ask("questions", "diff", "one/review", "mine", "--as", "proposal")
        self.assertIn("+++ b/.itl/projects/one/questions/proposal.json", output.getvalue())
        self.assertFalse((self.root / "projects/one/questions/proposal.json").exists())
        report = self.ask(*cmd, "--draft", "mine", "--save", "first")
        self.assertEqual(report["results"][0]["origins"], {"measure": "draft"})
        self.assertEqual(report["results"][0]["pairs"][0]["same_ids"], ["B"])
        self.assertEqual(self.ask(*cmd), baseline)
        draft.unlink()
        self.assertEqual(self.ask("questions", "verify", "first")["checks"]["calculation"], "replayed")
        with self.assertRaises(FileExistsError):
            self.ask(*cmd, "--save", "first")
        answer = self.ws.answer("first")
        self.manifest.unlink()
        flags = ("questions", "verify", "--file", str(answer), "--inventory",
                 str(self.root / "projects/one/fixtures/data.jsonl"), "--pin")
        self.assertTrue(self.ask(*flags, report["saved"]["sha256"])["pinned"])
        packet = json.loads(answer.read_bytes())
        packet["report"]["results"][0]["pairs"][0]["same"] = 12
        answer.write_bytes(encode(packet) + b"\n")
        for expected in (report["saved"]["sha256"], pin(answer.read_bytes())):
            with self.assertRaises(ValueError):
                self.ask(*flags, expected)

    def test_precedence_and_order_change_identity_without_changing_evidence(self):
        cmd = ("ask", "one/review")
        self.manifest.write_text(self.config + '[defaults]\nmeasure="seen"\n[projects.one.defaults]\nmeasure="answer"')
        self.assertEqual(self.ask(*cmd)["results"][0]["origins"]["measure"], "definition")
        question = dict(PAIRS["question"])
        del question["measure"]
        self.put("projects/one/questions/review.json", encode(dict(PAIRS, question=question)))
        a, = self.ask(*cmd)["results"]
        self.assertEqual(a["origins"]["measure"], "project")
        b, = self.ask(*cmd, "--measure", "seen")["results"]
        self.assertEqual(b["origins"]["measure"], "invocation")
        self.assertNotEqual(a["question_sha256"], b["question_sha256"])
        self.assertEqual(a["revision"], b["revision"])
        question["arms"].reverse()
        self.put("projects/one/questions/review.json", encode(dict(PAIRS, question=question)))
        c, = self.ask(*cmd)["results"]
        self.assertNotEqual(a["question_sha256"], c["question_sha256"])


if __name__ == "__main__":
    unittest.main()
