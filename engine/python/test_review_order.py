"""Evidence controls for the public review projection, using small local records."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_order import _boundary, capture, compare, digest, micros, revision
from itl import History


class ReviewOrder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.directory = self.root / "verification/projects/project/library/2/base"
        self.directory.mkdir(parents=True)
        self.reports = dict(schema="project-pr-review/v1", attempts=[], claims=[], qualifiedQuestions=[],
                            metrics={"timeToFirstUsefulSeconds": 2}, url="project", revisions=["a", "b"])
        self.write(self.directory / "comparison.json", {"submittedAt": self.at(0)})

    @staticmethod
    def at(second):
        return f"2026-12-11T10:30:0{second}+00:00"

    def write(self, file, value):
        raw = json.dumps(value).encode()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
        return digest(raw)

    def attempt(self, n, kind):
        job = "20261211-draft-" + str(n)
        finished = self.at(3 - n)
        record = dict(id=job, status="passed", finishedAt=finished, collected=dict(at=self.at(4)),
                      fulfillment=dict(state="fulfilled"), outputs=[])
        if kind:
            path = self.directory / "runs" / job / "execution.json"
            pin = self.write(path, dict(job=job, url="project", revisions=["a", "b"], rows=[dict(kind=kind)]))
            record["outputs"].append(dict(path=path.relative_to(self.root).as_posix(), sha256=pin))
        pin = self.write(self.root / "verification/results/2026/12/11" / job / "result.json", record)
        self.reports["attempts"].append(dict(job=job, finishedAt=finished, status="passed", receiptSha256=pin))
        return job

    def read(self):
        self.write(self.directory / "review.json", self.reports)
        return capture(self.root)

    def test_only_qualified_refutations_follow_their_own_controls_and_target_receipts(self):
        first = self.attempt(1, "finite")
        second = self.attempt(2, "target")
        target = self.attempt(3, "caller-target")

        def claim(key, job):
            return dict(id=key, sides={k: dict(receipt=f"runs/{job}/execution.json",
                                                conclusion="refuted by original JVM") for k in ("parent", "fix")})

        direct = claim("condition", second)
        direct["sides"]["parent"]["targetQualification"] = dict(receipt=f"runs/{target}/execution.json")
        self.reports.update(claims=[direct, claim("control", first), claim("unqualified", second)],
                            qualifiedQuestions=[dict(direct, verdict="refuted", control="control"),
                                                dict(claim("unqualified", second), verdict="open")])
        h, evidence = self.read()
        choice, = h.choices.values()
        self.assertEqual(choice.candidates, ((first, micros(self.at(2))), (second, micros(self.at(1))),
                                             (target, "rejected")))
        self.assertEqual(len(set(evidence["collected"][choice.id].values())), 1)
        self.assertEqual(evidence["outside"], 0)
        citation, = evidence["links"]
        self.assertTrue(citation.endswith("#condition"))
        self.assertEqual(h.required([citation]), {citation, first, second, target})
        self.assertNotIn(choice.id, h.required([citation]))
        (self.directory / "runs" / target / "execution.json").unlink()
        h, _ = self.read()
        self.assertEqual(h.nodes[citation].gap, "unbound citation")
        self.write(self.directory / "comparison.json", {"submittedAt": self.at(3)})
        self.write(self.root / "verification/projects/other/review.json",
                   {"schema": "project-pr-review/v1", "attempts": []})
        h, evidence = self.read()
        self.assertEqual((evidence["outside"], len(h.claims), h.omitted), (1, 2, 0))
        self.assertTrue(evidence["facts"][first]["beforeSubmission"])
        self.assertIsNone(evidence["facts"][first]["seconds"])
        self.reports["metrics"]["timeToFirstUsefulSeconds"] = True
        with self.assertRaisesRegex(ValueError, "reported seconds"):
            self.read()

    def test_waiting_requires_an_ordered_start_and_counts_the_entire_first_group(self):
        a = self.attempt(1, "finite")
        b = self.attempt(2, "open")
        c = self.attempt(3, "finite")
        h, source = self.read()
        choice, = h.choices.values()
        facts = source["facts"]
        def boundary(clock="finished"):
            return _boundary(choice, facts, set(), clock)
        self.assertEqual(boundary()[1], "missing start")
        for job, record in facts.items():
            record["started"] = self.at(0)
        self.assertEqual(boundary()[1], "start tied with the boundary")
        (cut, rows), gap = boundary("collected")
        self.assertIsNone(gap)
        self.assertEqual(cut, micros(self.at(4)))
        self.assertEqual([k for k, (_, end, _) in rows.items() if end == cut], [a, b, c])
        facts[c]["started"] = self.at(2)
        self.assertEqual(boundary()[1], "inconsistent clocks")
        facts[c]["started"] = self.at(0)
        facts[c]["finished"] = self.at(1)
        with self.assertRaisesRegex(ValueError, "rank"):
            boundary()


    def test_full_list_requires_consistent_clocks_at_capture_and_replay(self):
        a = self.attempt(1, "finite")
        self.attempt(2, "finite")
        path = self.root / "verification/results/2026/12/11" / a / "result.json"
        raw = json.loads(path.read_bytes())
        for change in (dict(startedAt=self.at(3)), dict(collected=dict(at=self.at(1)))):
            self.reports["attempts"][0]["receiptSha256"] = self.write(path, dict(raw, **change))
            with self.assertRaisesRegex(ValueError, "inconsistent clocks"):
                self.read()
        self.reports["attempts"][0]["receiptSha256"] = self.write(path, dict(
            raw, startedAt=self.at(2), collected=dict(at=self.at(2))))
        history, source = self.read()
        key, = history.choices
        for field in ("finished", "collected", "started", "ranks"):
            _, data = self.read()
            if field == "ranks":
                data["collected"][key][a] += 1
            else:
                data["facts"][a][field] = self.at(3 if field != "collected" else 1)
            h = History([n for n in history.nodes.values() if n.id != key], history.claims.values(),
                        choices=history.choices.values(), revision=revision(data))
            with self.assertRaisesRegex(ValueError, "inconsistent clocks|ranks differ"):
                compare(h, data)

    def test_a_missing_output_is_a_gap_and_a_substituted_output_stops_import(self):
        first = self.attempt(1, "open")
        second = self.attempt(2, None)
        h, _ = self.read()
        choice, = h.choices.values()
        self.assertEqual(choice.candidates, ((first, "rejected"), (second, "missing")))
        self.assertEqual(h.nodes[second].gap, "missing execution")
        with self.assertRaisesRegex(ValueError, "UTC offset"):
            micros("2026-12-11T10:30:03")
        self.write(self.directory / "runs" / first / "execution.json", {"rows": [{"kind": "target"}]})
        with self.assertRaisesRegex(ValueError, "unbound output"):
            self.read()
        self.reports["attempts"][0]["receiptSha256"] = digest(b"unexpected receipt")
        with self.assertRaisesRegex(ValueError, "unbound receipt"):
            self.read()


if __name__ == "__main__":
    unittest.main()
