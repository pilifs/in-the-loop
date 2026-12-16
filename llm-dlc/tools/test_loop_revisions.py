"""Transfer only a change in evidence. Both readers still check the entire target."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import loop
from loop_review import digest, encode, engine, files, native, recheck


def cohort():
    source = dict(id="a", purpose="test", estimate=100, explicit=None, ceiling=500, timeout=400, ratio=1.5,
                  status="passed", warning=False, wall=360, contextSha256=digest(b"fixture"),
                  steps=[dict(index=1, explicit=None, timeout=400, wall=360)])
    rows = [dict(deepcopy(source), id=k) for k in "abcdfg"] + [dict(id="h", gap="missing receipt")]
    original = dict(schema=files.HISTORY, revision="a" * 40, sourceGaps=0, jobs=rows)
    target = deepcopy(original)
    a, b, c, d, f, g, h = target["jobs"]
    b.update(lineage={"phase": "domain"}, sources=[])
    c["contextSha256"] = digest(b"replacement")
    d["steps"][0]["wall"] = 360.0
    g["sources"] = None
    h["lineage"] = {"phase": "review"}
    target.update(jobs=[a, b, c, d, dict(f, id="e"), g, h], revision="b" * 40, sourceGaps=1)
    return original, target


class Revisions(TestCase):
    def setUp(self):
        self.before, self.after = cohort()
        self.base, self.pin = [digest(encode(doc)) for doc in (self.before, self.after)]
        self.operations = recheck.changes(self.before["jobs"], self.after["jobs"])
        self.packet = recheck.update(self.base, self.after, self.pin, self.operations)

    def test_positions_types_and_context_survive_reconstruction(self):
        self.assertEqual(self.operations, dict(a="identical", b="references", c="replaced", d="revised",
                                               e="added", f="absent", g="references", h="revised"))
        restored, sha = recheck.restore(self.before, self.base, self.packet, self.pin)
        self.assertEqual(encode(restored), encode(self.after))
        self.assertEqual(sha, self.pin)
        self.assertEqual(digest(encode(self.before)), self.base)
        self.assertEqual([r["id"] for r in self.packet["rows"]], list("cdeh"))
        self.assertEqual(self.packet["references"]["g"], {"sources": None})
        self.assertIs(restored["jobs"][0], self.before["jobs"][0])
        for doc in (self.after, restored):
            self.assertEqual(recheck.changes(self.before["jobs"], doc["jobs"]), self.operations)
            with mock.patch.object(native, "library", return_value=None):
                self.assertEqual(recheck.changes(self.before["jobs"], doc["jobs"]), self.operations)
        policy = dict(engine.DEFAULT, keepJobs=["b"], multiplier=1)
        parent = files.review(self.before, self.base, policy)
        report, delta = recheck.compare(parent, restored, sha)
        self.assertEqual(encode(report), encode(files.review(self.after, self.pin, policy)))
        self.assertEqual(delta["changedDecisions"], ["d"])
        self.assertEqual(delta["newPassingCrossings"], ["c", "e"])
        for key in "cdfh":
            prior = files.review(self.before, self.base, dict(policy, keepJobs=[key]))
            with self.assertRaisesRegex(ValueError, "named exception"):
                recheck.compare(prior, restored, sha)

    def test_wrong_parent_wrong_target_and_ambiguous_or_malformed_edits_fail(self):
        for base, pin in [(self.pin, self.pin), (self.base, None), (self.base, self.base)]:
            with self.assertRaises(ValueError):
                recheck.restore(self.before, base, self.packet, pin)
        for change in (
                lambda p: p["rows"].reverse(), lambda p: p["rows"].pop(),
                lambda p: p["rows"].append(p["rows"][-1]),
                lambda p: p["references"]["b"].update(extra=True),
                lambda p: p["references"].update(e={}), lambda p: p["absent"].append("f"),
                lambda p: p["header"].update(sourceGaps=True)):
            packet = deepcopy(self.packet)
            change(packet)
            with self.assertRaises(ValueError):
                recheck.restore(self.before, self.base, packet, self.pin)
        for bad in [[dict(id="a")] * 2, [dict(id="a", contextSha256=True)]]:
            with self.assertRaises(ValueError):
                recheck.changes(bad, [])

    def test_a_target_pin_cannot_authorize_an_edit_to_an_unchanged_row(self):
        # A redundant operation would reproduce the target bytes. The
        # reader also requires the exact canonical classification.
        with TemporaryDirectory() as folder:
            paths = [Path(folder) / name for name in ("before", "policy", "update", "new")]
            files.save(paths[0], self.before)
            prior = files.review(self.before, self.base, engine.DEFAULT)
            paths[1].write_bytes(encode(files.receipt(prior)))
            self.packet["rows"].insert(0, self.after["jobs"][0])
            files.save(paths[2], self.packet)
            args = loop.parser().parse_args(["recheck", *map(str, paths[:3]), "--from-update", "--expect", self.pin,
                                             "--restore", str(paths[3])])
            with self.assertRaisesRegex(ValueError, "canonical changes"):
                recheck.run(args, None)
            self.assertFalse(paths[3].exists())
