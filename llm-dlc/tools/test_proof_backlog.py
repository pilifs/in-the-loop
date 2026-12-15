"""Safety of cross-record reconciliation and stable, read-only reports."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import backlog_links
import backlog_targets
import proof_backlog


class Backlog(unittest.TestCase):
    def test_ordinary_decision_requires_completion_and_independent_replay(self):
        r = dict(taskInputsCurrent=True, execution="completed", vacuous=False, conclusion="refuted",
                 replay={"by": "jvm", "reproduced": True})
        self.assertTrue(backlog_targets.qualified(r))
        for change in (dict(vacuous=True), dict(taskInputsCurrent=False), dict(execution="failed"),
                       dict(replay=None), dict(replay={"by": "interpreter", "reproduced": True})):
            self.assertFalse(backlog_targets.qualified({**r, **change}))

    def test_distinguish_qualified_conditional_and_finite_answers(self):
        row = dict(expected="established", route="unresolved", blocker=None, results=[])
        row["results"].append(dict(scope="finite", status="established"))
        self.assertEqual(backlog_targets.classify(row)[0], "strengthen")
        row["results"].append(dict(scope="conditional", status="established"))
        self.assertEqual(backlog_targets.classify(row)[0], "conditional")
        self.assertEqual(row["formal"], "open")
        row["results"].append(dict(scope="original", status="refuted"))
        self.assertEqual(backlog_targets.classify(row)[0], "reconcile")
        self.assertEqual(row["formal"], "disputed")
        row["results"][-1].update(method="original JVM startup witness", vmOptions=["-Dline.separator=|"])
        self.assertEqual(backlog_targets.classify(row)[0], "decided")
        self.assertEqual(row["formal"], "refuted")
        self.assertEqual(row["finite"], "established")

    def test_refusal_has_to_match_the_registration(self):
        row = dict(expected="unresolved", route="unresolved", expectedRefusalMatched=False, results=[])
        self.assertEqual(backlog_targets.classify(row)[0], "reconcile")
        row["expectedRefusalMatched"] = True
        self.assertEqual(backlog_targets.classify(row)[0], "control")
        row["results"] = [dict(scope="original", status="established")]
        self.assertEqual(backlog_targets.classify(row)[0], "reconcile")

    def test_crosswalk_keeps_the_old_row_and_applies_holds_only_to_their_scope(self):
        common = dict(url="https://github.com/team/demo/pull/1", revisions={"parent": "x", "fix": "y"})
        project = dict(**common, source="pair/review.json", disposition="strengthen", claim="history", reason="test")
        successor = dict(project, source="pair/assessments/later/review.json")
        observation = dict(common, source="example/comparison.json")
        other = dict(observation, revisions={"parent": "x", "fix": "z"})
        with tempfile.TemporaryDirectory() as tmp, patch.object(backlog_links, "holds", return_value=[
            {"scope": "assessment", "folder": "pair"}]):
            backlog_links.reconcile(Path(tmp), [], [project, successor], [observation, other], [])
        self.assertEqual(project["disposition"], "protected")
        self.assertEqual(successor["disposition"], "strengthen")
        self.assertEqual(len(observation["relatedReviews"]), 2)
        self.assertEqual(other["relatedReviews"], [])
        # A mixed otherOwners entry protects only the matching PR, not a numbered example listed beside it.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            roster = root / "llm-dlc/loops/proof-backlog-sweep-2-roster.json"
            roster.parent.mkdir(parents=True)
            md_review = root / "later/review.md"
            md_review.parent.mkdir(parents=True)
            md_review.write_text("# review\n")
            (root / "later/review.json").write_text("{}")
            import hashlib
            md_sha = hashlib.sha256(md_review.read_bytes()).hexdigest()
            roster.write_text(json.dumps({
                "roster": [{"type": "PR", "url": "https://github.com/team/demo/pull/1",
                            "revisions": {"parent": "x", "fix": "y"}, "assessment": "a2",
                            "grade": "ok", "nextOwner": "owner", "resumeWhen": "later",
                            "review": {"path": "later/review.md", "sha256": md_sha}}],
                "otherOwners": [{"items": ["341", "Jackson #1825"], "owner": "shared", "disposition": "deferred",
                                 "condition": "Keep separately.", "evidence": "doc.md"}],
            }))
            target = dict(example="341", open=True, disposition="capability", reason="gap", evidence=[])
            pr = dict(url="https://github.com/fasterxml/jackson-core/pull/1825",
                      revisions={"parent": "a", "fix": "b"}, source="p/review.json",
                      open=True, general=False, disposition="capability", reason="gap", evidence=[])
            swept = dict(url="https://github.com/team/demo/pull/1",
                         revisions={"parent": "x", "fix": "y"}, source="orig/review.json",
                         open=True, general=False, disposition="capability", reason="gap", evidence=[])
            backlog_links._sweeps(root, [swept])
            backlog_links._owners(root, [target], [pr])
            self.assertEqual(target["disposition"], "capability")
            self.assertEqual(target["priorOwner"]["owner"], "shared")
            self.assertEqual(pr["disposition"], "protected")
            self.assertTrue(swept["sweep"]["matchesRecordedDigest"])
            self.assertEqual(swept["sweep"]["review"], "later/review.json")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = "verification/projects/team/demo/1/pair"
            assembly = root / folder / "assembly/one"
            assembly.mkdir(parents=True)
            (root / folder / "comparison.json").write_text(json.dumps(
                dict(kind="landed", url=common["url"], before="x", after="y")))
            event = dict(case=folder, generation="one", stage="queued", blocker={"kind": "person"})
            held = dict(event, action="dead-letter", held={"since": "2026-12-08T11:00:00Z"})
            (assembly / "b.json").write_text(json.dumps(held))
            release = dict(event, action="released", operation="2026-12-08T11:01:00Z")
            for change in (dict(generation="two"), dict(blocker={"kind": "other"}),
                           dict(operation="2026-12-08T11:30:00+01:00"), dict(operation="unknown")):
                (assembly / "a.json").write_text(json.dumps(release | change))
                self.assertEqual(len(backlog_links.holds(root)), 1)
            (assembly / "a.json").write_text(json.dumps(release))
            self.assertEqual(backlog_links.holds(root), [])
            (assembly / "c.json").write_text(json.dumps(dict(held, held={"since": "2026-12-08T11:02:00Z"})))
            self.assertEqual(backlog_links.holds(root)[0]["source"], folder + "/assembly/one/c.json")

    def test_caller_match_requires_guard_and_independent_controls(self):
        row = dict(source="pair/review.json", revisions={"parent": "a", "fix": "b"}, entry="read",
                   formal={"assert": "result", "assume": "x"}, setup={"jdk": {"path": "jdk"}},
                   sides={s: {"receipt": s} for s in ("parent", "fix")})
        spec = dict(entry="read", revisions=row["revisions"], jdk="jdk", assume="x", caller={"caller": "hash"},
                    array=8, unwind=16, inputs=[["1"]],
                    sides={s: dict(jars=[{"sha256": "jar"}], expected=[True]) for s in row["sides"]})
        args = ["checker", "prove", "read", "--engine", "native", "--gaps", "strict", "--assert", "result",
                "--unwind", "16", "--max-array-length", "8", "--assume", "x"]
        receipt = dict(argv=args, callerClassSha256=spec["caller"], classpath=[{"sha256": "jar"}],
                       jvmReadbacks=[{"args": ["1"], "value": True}])
        proof = dict(verdict="verified", complete=True, vacuity="non-vacuous", assume="x", assertion="result")
        negative = dict(verdict="violation", assume="x == 1", assertion="false",
                        jvmReplay={"reproduced": True, "args": ["1"], "result": True})
        side = dict(positive=dict(proof, assume="x == 1"), negative=negative, claim=proof,
                    controlsPassed=True, qualified=True, jvm=[True])
        record = dict(case="example", job="job", sides={"parent": side, "fix": side})
        with patch.object(backlog_links, "_read", return_value=receipt):
            def check():
                return backlog_links._check_gate(Path.cwd(), row, spec, record)
            self.assertTrue(check()["sameArchiveBytes"])
            for invalid in (dict(qualified="false"), dict(controlsPassed=1),
                            dict(positive=dict(proof, assume="x == 2")),
                            dict(negative=dict(negative, assertion="result")),
                            dict(negative=dict(negative, jvmReplay=dict(negative["jvmReplay"], args=["2"])))):
                with patch.dict(side, invalid), self.assertRaises(ValueError):
                    check()
            receipt["classpath"][0]["sha256"] = "other"
            self.assertFalse(check()["sameArchiveBytes"])
            negative["jvmReplay"]["reproduced"] = False
            with self.assertRaisesRegex(ValueError, "negative"):
                check()
            negative["jvmReplay"]["reproduced"] = True
            side["positive"]["complete"] = 1
            with self.assertRaisesRegex(ValueError, "positive"):
                check()
            side["positive"]["complete"] = True
            args.extend(["--assume", "true"])
            with self.assertRaisesRegex(ValueError, "guard"):
                check()
            del args[-2:]
            args.pop()
            with self.assertRaisesRegex(ValueError, "guard"):
                check()
            args.append("other")
            with self.assertRaisesRegex(ValueError, "guard"):
                check()

    def test_filters_preserve_denominator_and_diagnostics(self):
        rows = [dict(collection="targets", example="012", claim="reader", open=True,
                     disposition="decided", id="t", source="examples/012/target.json", statement="old", reason="later",
                     url=None, blocker=None, candidates=[{"id": "RC-1234567890", "state": "to-classify"}]),
                dict(collection="targets", example="013", claim="reader", open=False)]
        doc = dict(rows=rows, summary={"targets": {"rows": 2}}, issues=["unreadable evidence"])
        out = io.StringIO()
        with patch.object(proof_backlog, "inventory", return_value=doc), contextlib.redirect_stdout(out):
            status = proof_backlog.main(["--example", "12", "--open", "--search", "LATER", "--json"])
        self.assertEqual(status, 1)
        result = json.loads(out.getvalue())
        self.assertEqual(result["rows"], [rows[0]])
        self.assertEqual(result["summary"]["targets"]["rows"], 2)
        for query, expected in (("none", []), ("state", []), ("RC-1234567890", [rows[0]])):
            out = io.StringIO()
            with patch.object(proof_backlog, "inventory", return_value=dict(doc)), contextlib.redirect_stdout(out):
                proof_backlog.main(["--search", query, "--json"])
            self.assertEqual(json.loads(out.getvalue())["rows"], expected)
        class ClosedPipe:
            def write(self, _):
                raise BrokenPipeError()
        for argv in (["--example", "12", "--list"], ["--example", "12", "--json"]):
            with patch.object(proof_backlog, "inventory", return_value=dict(doc)), contextlib.redirect_stdout(ClosedPipe()):
                self.assertEqual(proof_backlog.main(argv), 0)


if __name__ == "__main__":
    unittest.main()
