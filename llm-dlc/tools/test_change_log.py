"""Public change notes keep the original producer, evidence and approval boundary."""
from functools import cache
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from factory.landing import change_log as notes
from factory.landing.commit_writer import Authority, WriterError
from factory.landing import finding_numbers
from factory.landing import review_history
from factory.older import sync
from test_checkpoint import Sandbox
from factory.landing import writer_commit

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401

PINS = {"parent": "a" * 40, "fix": "b" * 40}
CASE = "verification/projects/sample/library/8/" + "-".join(PINS.values())
REVIEW = CASE + "/review.json"


def report(grade="open"):
    return {"schema": "project-pr-review/v1", "url": "https://github.com/sample/library/pull/8",
            "revisions": PINS, "state": "reported", "primaryOutcome": grade}


def authored(text):
    return notes.describe("capability", "read-loops", "Read loops", "Tracks concrete initializers.",
                          {"lib/a.txt": text.encode()})


class ChangeNotes(unittest.TestCase):
    def test_grade_is_distinct_from_an_attempt_and_a_pending_review(self):
        for state in ("waiting for jobs", "awaiting verification job"):
            raw = json.dumps(dict(report(), state=state)).encode()
            self.assertIsNone(notes.review_doc(REVIEW, raw, None))
        before = dict(report(), attempts=[{"state": "recorded-elsewhere", "status": "failed"}])
        after = dict(report(), attempts=[{"state": "collected", "status": "failed"}])
        self.assertIsNone(notes.review_doc(REVIEW, json.dumps(after).encode(), json.dumps(before).encode()))
        for field in ("limitation", "claims", "qualifiedQuestions"):
            modified = dict(after, **{field: [] if field != "limitation" else "Single order"})
            self.assertTrue(notes.review_doc(REVIEW, json.dumps(modified).encode(), json.dumps(before).encode()))
        self.assertIn("remains open", review_history.subject(after, None))
        with self.assertRaisesRegex(ValueError, "pins"):
            notes.review_doc(REVIEW, json.dumps(dict(after, revisions={})).encode(), None)
        with self.assertRaisesRegex(ValueError, "release"):
            notes.review_doc(REVIEW.replace("/8/", "/releases/"), json.dumps(report()).encode(), None)
        with self.assertRaisesRegex(ValueError, "variant"):
            notes.review_doc(REVIEW.replace("/review.json", "-landed/review.json"), json.dumps(report()).encode(), None)
        control = dict(report("covered"), pairedProductProofs=1,
                       qualifiedQuestions=[{"role": "Control", "verdict": "established", "pairedFormal": True}])
        self.assertNotIn("proof", review_history.outcome(control))
        control["qualifiedQuestions"][0]["role"] = "Intent"
        self.assertIn("bounds", review_history.outcome(control))
        for bad in (None, {"role": 1}, {"role": []}):
            incomplete = dict(control, qualifiedQuestions=[*control["qualifiedQuestions"], bad])
            self.assertEqual(review_history.outcome(incomplete), "Assessment reported")
            doc = notes.review_doc(REVIEW, json.dumps(incomplete).encode(), None)
            self.assertNotIn("Intent", doc["scope"])
        for side in (None, {}, {"kind": []}):
            sides = {"parent": {"kind": "finite original JVM"}, "fix": side}
            legacy = dict(report(), primaryOutcome=None, claims=[{"role": "Intent", "sides": sides}])
            self.assertEqual(review_history.outcome(legacy), "Assessment reported")

    def test_canonical_link_digest_and_note_identity_are_checked(self):
        doc = authored("row")
        path, raw = notes.render(doc, "2026/12")
        self.assertEqual(notes.parse(path, raw), doc)
        self.assertIn(b"../../../../lib/a.txt", raw)
        self.assertTrue(finding_numbers.kept(path))
        later, again = notes.render(doc, "2027/01")
        self.assertEqual((Path(later).name, again), (Path(path).name, raw))
        with self.assertRaises(ValueError):
            notes.parse(path, raw.replace(b"../../../../", b"./"))
        for outside in ("../a", "/etc/a", "a/../../b", "a\\b", "a?x", "itl/changes/x"):
            with self.assertRaises(ValueError):
                notes.render(dict(doc, evidence={outside: "d" * 64}), "2026/12")


class OlderBranch(unittest.TestCase):
    @cost("tool")
    def test_an_older_branch_that_takes_the_line_and_adds_a_note_reads_the_accepted_one_again(self):
        """So the exception stays until no unlanded work starts before the landing of proof-03, a9502fa5cfe7."""
        root = self.enterContext(tempfile.TemporaryDirectory())
        subprocess.run(["git", "init", "-q", root], check=True)
        call = cache(Authority(root).call)  # the same history is read four times
        accepted, own = (notes.render(doc, "2026/12") for doc in (
            authored("earlier"), notes.describe("capability", "mine", "Mine", "Made up.", {"mine.txt": b"two"})))

        # Four commits, each with its parents by number: the base, an older branch, the line, and the branch once it took the line.
        page, stream = ("lib/a.txt", b"current"), []
        for i, (parents, files) in enumerate((((), [("lib/a.txt", b"one")]), ((1,), [("mine.txt", b"one")]), ((1,), [page, accepted]),
                                              ((2, 3), [page, accepted, ("mine.txt", b"two"), own])), 1):
            stream += ["commit refs/heads/made-up", f"mark :{i}", "committer A <a@example.invalid> 0 +0000", "data 1", "x"]
            stream += [f"{word} :{parent}" for word, parent in zip(("from", "merge"), parents)]
            for path, raw in files:
                stream += [f"M 100644 inline {path}", f"data {len(raw)}", raw.decode()]
            stream.append(f"get-mark :{i}")
        base, older, line, merge = call("-c", "core.fsync=none", "fast-import", "--quiet", "--force", data="\n".join([*stream, ""]).encode()).decode().split()
        pins = (line, accepted[0], "lib/a.txt", notes.digest(b"earlier"), notes.digest(b"current"))
        with mock.patch.object(notes, "_PROOF_03_EVIDENCE", pins):
            self.assertEqual(notes.validate(call, older, merge), {accepted[0], own[0]}, "sync.py commit asks from the first parent")
        with mock.patch.object(notes, "_PROOF_03_EVIDENCE", None):
            for start, end in ((older, merge), (base, line)):
                with self.assertRaisesRegex(ValueError, "evidence differs at lib/a.txt"):
                    notes.validate(call, start, end)
            self.assertEqual(notes.validate(call, line, merge), {own[0]}, "its landing asks from the line")


class History(Sandbox):
    @cost("tool")
    def test_one_stale_citation_requires_all_five_pins(self):
        authority = Authority(self.root)
        git = cache(authority.call)
        base = authority.ref("HEAD")
        doc = authored("earlier")
        name, raw = notes.render(doc, "2026/12")
        path = "lib/a.txt"
        rev = self.commit("Cite an earlier page", {path: "current", name: raw})
        pins = (rev, name, path, notes.digest(b"earlier"), notes.digest(b"current"))
        with self.assertRaisesRegex(ValueError, "evidence differs at lib/a.txt"):
            notes.validate(git, base, rev)
        with mock.patch.object(notes, "_PROOF_03_EVIDENCE", pins):
            self.assertEqual(notes.validate(git, base, rev), {name})

        # Vary the exception so the commit and the canonical note stay identical.
        alternatives = (base, notes.render(doc, "2027/01")[0], "lib/b.txt",
                        notes.digest(b"another citation"), notes.digest(b"another page"))
        for i, alternative in enumerate(alternatives):
            changed = pins[:i] + (alternative,) + pins[i + 1:]
            with self.subTest(pin=i), mock.patch.object(notes, "_PROOF_03_EVIDENCE", changed):
                with self.assertRaisesRegex(ValueError, "evidence differs at lib/a.txt"):
                    notes.validate(git, base, rev)

        self.jj("new", base)
        unchanged = self.commit("Only the note changed", {name: raw})
        pins = (unchanged, name, path, notes.digest(b"earlier"), notes.digest(notes.blob(git, base, path)))
        with mock.patch.object(notes, "_PROOF_03_EVIDENCE", pins):
            with self.assertRaisesRegex(ValueError, "no supporting change"):
                notes.validate(git, base, unchanged)

        self.jj("new", base)
        doc["evidence"]["lib/b.txt"] = notes.digest(b"other")
        name, raw = notes.render(doc, "2026/12")
        missing = self.commit("Omit the second page", {path: "current", name: raw})
        pins = (missing, name, path, notes.digest(b"earlier"), notes.digest(b"current"))
        with mock.patch.object(notes, "_PROOF_03_EVIDENCE", pins):
            with self.assertRaisesRegex(ValueError, "evidence differs at lib/b.txt"):
                notes.validate(git, base, missing)

    @cost("tool")
    def test_a_side_branch_introduction_is_readable_in_a_clean_clone(self):
        authority = Authority(self.root)
        base = authority.ref("HEAD")
        left = self.commit("Unrelated", {"left.txt": "left"})
        self.jj("new", base)
        name, raw = notes.render(authored("two"), "2026/12")
        original = self.commit("Change", {"lib/a.txt": "two", name: raw})
        self.jj("new", left, original)
        merged = self.commit("Integrate")
        notes.validate(authority.call, left, merged)
        clone = self.root.parent / "reader"
        subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--no-local", str(self.root), str(clone)], check=True)
        read = Authority(clone).call
        self.assertFalse((clone / ".jj").exists())
        self.assertEqual(list(notes.origins(read, merged, name)), [original])
        self.assertEqual(read("log", "--format=%H", merged, "--", notes.ROOT).decode().strip(), original)
        self.assertEqual(notes.blob(read, original, "lib/a.txt"), b"two")
        shallow = self.root.parent / "shallow"
        subprocess.run(["git", "-c", "advice.detachedHead=false", "clone", "-q", "--depth=1",
                        "--no-local", str(self.root), str(shallow)], check=True)
        with self.assertRaisesRegex(ValueError, "complete history"):
            list(notes.origins(Authority(shallow).call, merged, name))
        worker = self.root.parent / "private"
        self.jj("workspace", "add", "--no-colocate", "-r", original, str(worker))
        omitted = self.commit("Drop the evidence", delete=[name])
        self.assertFalse((worker / ".git").exists())
        origin = subprocess.check_output([sys.executable, Path(__file__).with_name("change_log.py"), "origin", name], cwd=worker, text=True)
        self.assertEqual(origin.strip(), original)
        with self.assertRaisesRegex(ValueError, "removed"):
            notes.validate(authority.call, base, omitted)
        self.jj("new", left, original)
        discarded = self.commit("Keep the first parent's note tree", delete=[name])
        with self.assertRaisesRegex(ValueError, "removed"):
            notes.validate(authority.call, left, discarded)

    @cost("tool")
    def test_concurrent_entries_and_identical_introductions_are_distinguished(self):
        authority = Authority(self.root)
        base = authority.ref("HEAD")
        name, raw = notes.render(authored("two"), "2026/12")
        first = self.commit("One", {"lib/a.txt": "two", name: raw})
        self.jj("new", base)
        other = self.commit("Two", {"lib/a.txt": "two", name: raw})
        self.jj("new", first, other)
        both = self.commit("Merge identical evidence")
        notes.validate(authority.call, base, both)
        self.assertEqual(set(notes.origins(authority.call, both, name)), {first, other})
        self.jj("new", base)
        another, data = notes.render(dict(authored("two"), title="Alternate"), "2026/12")
        changed = self.commit("Different", {"lib/a.txt": "two", another: data})
        self.jj("new", first, changed)
        competing = self.commit("Two versions")
        with self.assertRaisesRegex(ValueError, "competing"):
            notes.validate(authority.call, base, competing)
        # A merge cannot fabricate a note for evidence carried unchanged from a side branch.
        self.jj("new", base)
        side_only = self.commit("Side edit without note", {"lib/side.txt": "side"})
        self.jj("new", base)
        main_only = self.commit("Main edit", {"lib/main.txt": "main"})
        self.jj("new", main_only, side_only)
        side_note, side_raw = notes.render(
            notes.describe("capability", "side-only", "Side only", "Carried unchanged.", {"lib/side.txt": b"side"}),
            "2026/12",
        )
        fabricated = self.commit("Merge with fabricated note", {side_note: side_raw})
        with self.assertRaisesRegex(ValueError, "no supporting change"):
            notes.validate(authority.call, main_only, fabricated)

    @cost("tool")
    def test_retries_keep_one_note_and_a_return_to_the_old_grade_gets_a_successor(self):
        authority = Authority(self.root)
        base = parent = authority.ref("HEAD")
        for i, grade in enumerate(("open", "refuted", "open")):
            files = {REVIEW: json.dumps(report(grade)).encode()}
            if parent == base:
                files[CASE + "/comparison.json"] = json.dumps({"entry": "sample", "before": PINS["parent"], "after": PINS["fix"]})
            generated = notes.reviews(authority.call, parent, parent, files)
            self.assertEqual(len(generated), 1)
            parent = self.commit("Review", {**files, **generated})
            if i == 0:
                first = parent
            self.assertEqual(notes.reviews(authority.call, parent, parent, files), {})
        notes.validate(authority.call, base, parent)
        self.assertEqual(len(notes.tree(authority.call, parent)), 3)
        self.assertNotIn(REVIEW, authority.changes(first, parent))
        name, data = notes.render(authored("wrong"), "2027/01")
        bad = self.commit("Wrong evidence", {"lib/a.txt": "new", name: data})
        with self.assertRaisesRegex(ValueError, "evidence differs"):
            notes.validate(authority.call, parent, bad)

    @cost("tool")
    def test_a_private_candidate_contains_only_the_selected_reviews_and_owns_its_own_note(self):
        authority = Authority(self.root)
        base = authority.ref("HEAD")
        pair = {"before": PINS["parent"], "after": PINS["fix"], "entry": "sample"}
        comparison = CASE + "/comparison.json"
        raw = json.dumps(report()).encode()
        doc = authored("two")
        doc["evidence"]["other"] = notes.digest(b"untouched")
        note, body = notes.render(doc, "2026/12")
        source = self.commit("Prepared", {REVIEW: raw, comparison: json.dumps(pair), "other": "untouched",
                                          "lib/a.txt": "two", note: body})
        with mock.patch.object(writer_commit, "manifests", return_value=("Report", [])):
            partial = ["lib/a.txt", note]
            with self.assertRaisesRegex(WriterError, "evidence differs at other"):
                writer_commit.prepare(sync.services(), authority, source, [base], partial, "Partial", only=partial)
            candidate, _, added = writer_commit.prepare(sync.services(), authority, source, [base],
                                                       [REVIEW, comparison], "Report")
        self.assertEqual(len(added), 1)
        self.assertEqual(set(authority.changes(base, candidate)), {REVIEW, comparison, added[0]})
        notes.validate(authority.call, base, candidate)
        self.assertEqual(writer_commit.companions(authority, source, [base], [REVIEW], None, [REVIEW]), [])
        bad_note = "itl/changes/2026/12/bad-note-0000000000000000.md"
        bad_snap = self.commit("Bad note", {bad_note: b"not valid markdown"})
        with self.assertRaisesRegex(WriterError, "invalid change record"):
            writer_commit.companions(authority, bad_snap, [source], [bad_note], None, None)


if __name__ == "__main__":
    unittest.main()
