#!/usr/bin/env python3
"""Finding ids that cannot collide (finding_numbers.py): an entry is written under a provisional id, and the line
gives the numbers, once, in the page's order.

On 2026-12-04 a run's agent and the watcher each took the next VF number, and the watcher renumbered by hand when
the run landed. Everything here is made up, in temporary folders; the last test reads this repository's own page.
Run: python3 llm-dlc/tools/test_finding_numbers.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from factory.landing import finding_numbers as numbers
import run_common

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# Built from pieces: a provisional id written out here would be one this checkout cites.
RUN, WATCHER, LATER = (numbers.PREFIX + slug for slug in ("made-up-run-slots", "made-up-watcher-lock", "made-up-run-slots-freed"))
PAGE = "# Findings\n\n## Open\n\n{new}### VF-115: the newest numbered entry\n\n- **Status**: open\n\n### VF-114: another\n\nSee VF-115.\n"


def entry(provisional: str, words: str = "found") -> str:
    return f"### {provisional}: {words}\n\n- **Status**: open. Cited as {provisional} below.\n\n"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.write(numbers.PAGE, PAGE.format(new=""))

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def read(self, path: str) -> str:
        return (self.root / path).read_text()

    def tracked(self) -> None:
        """Git's index over the made-up checkout, as a colocated checkout has: citations are found by its search."""
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        if not (self.root / ".git").exists():
            subprocess.run(["git", "init", "-q", str(self.root)], check=True, env=env)
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True, env=env)

    def tool(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = numbers.main(["--root", str(self.root), *args])
        return status, out.getvalue(), err.getvalue()


class Numbering(Fixture):
    # guards: esc-834000acff8e4e12b544fe39a61f7410
    def test_two_sessions_findings_meet_on_the_line_and_get_one_number_each(self):
        """The collision of 2026-12-04, as it goes now: the run and the watcher each wrote an entry where they
        stood, neither typed a number, and the merged page is numbered once."""
        cross = f"[{RUN}](#{RUN.lower()}) and [watcher](#{WATCHER.lower()}-after-{RUN.lower()})"
        self.write(numbers.PAGE, PAGE.format(new=entry(WATCHER, f"after {RUN}") + entry(RUN, "the run's")) + cross)
        out = numbers.number(self.root)
        self.assertEqual(out["numbered"], {RUN: "VF-116", WATCHER: "VF-117"}, "the page is newest first: the lower entry is the older")
        page = self.read(numbers.PAGE)
        self.assertEqual(numbers.entries(page), ["VF-117", "VF-116", "VF-115", "VF-114"])
        self.assertNotIn(numbers.PREFIX, page, "the citations in the entries went with their headings")
        self.assertIn("Cited as VF-116 below", page)
        self.assertIn("[VF-116](#vf-116-the-runs) and [watcher](#vf-117-after-vf-116)", page)
        self.assertEqual(json.loads(self.read(numbers.MAP))["numbered"], {RUN: "VF-116", WATCHER: "VF-117"})
        self.assertEqual(numbers.number(self.root), {"numbered": {}, "files": [], "left": {}}, "numbered once: again changes nothing")
        said = numbers.survey(self.root)
        self.assertEqual((said["duplicates"], said["waiting"], said["stale"]), ([], [], {}))
        self.write(numbers.PAGE, page + f"\n[Late](#{RUN.lower()}) [Other](notes.md#{RUN.lower()})")
        self.assertEqual(numbers.survey(self.root)["stale"], {numbers.PAGE: [RUN]})
        numbers.number(self.root)
        self.assertTrue(self.read(numbers.PAGE).endswith(f"[Late](#vf-116-the-runs) [Other](notes.md#{RUN.lower()})"))
        # The next entry takes the next number, whoever writes it and wherever.
        self.write(numbers.PAGE, self.read(numbers.PAGE).replace("### VF-117", entry(LATER) + "### VF-117"))
        self.assertEqual(numbers.number(self.root)["numbered"], {LATER: "VF-118"})
        self.assertIn("### VF-116: the run's", self.read(numbers.PAGE), "an id is replaced whole: the longer one that begins with it is another")
        # If one title completes the other's id, neither heading can be chosen on page order alone.
        page = self.read(numbers.PAGE).replace("VF-116: the run's", "VF-116: freed")
        self.assertNotIn("findings.md#" + LATER.lower(), numbers.link_targets(page, numbers.read_map(self.root)))

    def test_a_number_is_read_from_the_page_and_from_what_was_given_before(self):
        self.write(numbers.MAP, json.dumps({"schema": "finding-ids/v1", "numbered": {WATCHER: "VF-140"}}))
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        self.assertEqual(numbers.number(self.root)["numbered"], {RUN: "VF-141"}, "a number given once is never given again, "
                         "even when its entry is not on this page")
        self.assertEqual(numbers.number_of("VF-097b"), 97)

    def test_two_entries_under_one_id_and_an_id_used_again_are_left_and_said_and_hold_up_no_other(self):
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN, "one") + entry(WATCHER) + entry(RUN, "another")))
        out = numbers.number(self.root)
        self.assertEqual(out["numbered"], {WATCHER: "VF-116"}, "the entry beside the clash has its number")
        self.assertIn("share it", out["clashes"][RUN])
        self.assertEqual(self.read(numbers.PAGE).count(f"### {RUN}:"), 2, "the two entries keep the id until a person renames one")
        self.assertEqual(self.tool("check")[0], 1)
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        (self.root / numbers.MAP).unlink()
        numbers.number(self.root)
        self.write(numbers.PAGE, self.read(numbers.PAGE).replace("### VF-116", entry(RUN, "a second finding under the first one's id") + entry(LATER) + "### VF-116"))
        out = numbers.number(self.root)
        self.assertIn("was numbered before (VF-116", out["clashes"][RUN])
        self.assertEqual(out["numbered"], {LATER: "VF-117"}, "an id used again holds up no other entry, at this landing or the next")
        # Its citations cannot be told from the first entry's, so none is rewritten: no second entry becomes VF-116.
        self.assertEqual((self.read(numbers.PAGE).count("### VF-116:"), self.read(numbers.PAGE).count(f"### {RUN}:")), (1, 1))
        self.assertEqual(numbers.number(self.root)["numbered"], {})
        status, out, _ = self.tool("check")
        self.assertEqual(status, 1)
        self.assertIn("give the new entry a slug of its own", out)
        self.assertEqual(self.tool("new", "made-up-run-slots")[0], 1, "`new` says that the slug is taken")
        self.assertEqual(self.tool("new", "Not A Slug")[0], 1)
        self.assertEqual(self.tool("new", "made-up-other")[1].strip(), numbers.PREFIX + "made-up-other")

    def test_a_number_that_two_entries_have_is_an_error_of_the_check(self):
        self.write(numbers.PAGE, PAGE.format(new="### VF-115: taken twice, as on 2026-12-04\n\n"))
        status, out, _ = self.tool("check")
        self.assertEqual(status, 1)
        self.assertIn("ERROR  two entries of verification/findings.md are numbered VF-115", out)
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        status, out, _ = self.tool("check")
        self.assertEqual(status, 0, "an entry that waits for its number is no error where it was written")
        self.assertIn(f"1 finding(s) wait for the line to number them: {RUN}", out)


@cost("tool")
class Citations(Fixture):
    @cost("tool")
    def test_what_cites_a_finding_is_rewritten_what_is_kept_resolves_and_a_late_citation_is_caught(self):
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        self.write("llm-dlc/loops/made-up-brief-results.md", f"# Results\n\n{RUN} says why; {LATER} is another matter.\n")
        self.write("llm-dlc/tools/made_up.py", f"x = 1  # the slot is freed at once ({RUN})\n")
        self.write("verification/results/2026/made-up/result.json", json.dumps({"note": f"see {RUN}"}))
        self.write("verification/projects/o/r/1/a-b/runs/x/record.json", json.dumps({"finding": RUN}))
        replay = "replays/numbers/7390d201e7.json"
        saved = json.dumps({"input": {"page": [entry(RUN)]}, "answer": {"numbers": {RUN: "VF-116"}}})
        self.write(replay, saved)
        self.write("replays/numbers/component.py", f"# See {RUN}\n")
        self.tracked()
        seen = numbers.number(self.root, dry_run=True)
        self.assertEqual((seen["numbered"], seen["dryRun"], RUN in self.read(numbers.PAGE)), ({RUN: "VF-116"}, True, True), "a dry run writes nothing")
        out = numbers.number(self.root)
        self.assertEqual(out["files"], ["llm-dlc/loops/made-up-brief-results.md", "llm-dlc/tools/made_up.py",
                                        "replays/numbers/component.py", numbers.PAGE])
        self.assertEqual(self.read("replays/numbers/component.py"), "# See VF-116\n")
        self.assertEqual(self.read("llm-dlc/loops/made-up-brief-results.md"), f"# Results\n\nVF-116 says why; {LATER} is another matter.\n")
        self.assertIn("(VF-116)", self.read("llm-dlc/tools/made_up.py"))
        # A replay must keep the provisional input and the key of the answer it recorded.
        self.assertEqual(sorted(out["left"]), [replay, "verification/projects/o/r/1/a-b/runs/x/record.json",
                                               "verification/results/2026/made-up/result.json"])
        self.assertEqual(self.read(replay), saved)
        self.assertNotIn(replay, numbers.survey(self.root)["stale"])
        self.assertIn(RUN, self.read("verification/results/2026/made-up/result.json"))
        self.assertEqual((self.tool("resolve", RUN)[1].strip(), self.tool("resolve", "VF-116")[1].strip()), ("VF-116", RUN))
        self.assertEqual(self.tool("resolve", "VF-115")[0], 1)
        # A workspace that went on citing the provisional id lands later: said by the check, mended by the next numbering.
        self.write("llm-dlc/loops/made-up-brief-results.md", f"# Results\n\nVF-116 says why, and so did {RUN}.\n")
        self.tracked()
        status, said, _ = self.tool("check")
        self.assertEqual(status, 0)
        self.assertIn(f"llm-dlc/loops/made-up-brief-results.md cites {RUN}, numbered since", said)
        self.assertEqual(numbers.number(self.root), {"numbered": {}, "files": ["llm-dlc/loops/made-up-brief-results.md"],
                                                     "left": out["left"]})
        self.assertNotIn(numbers.PREFIX, self.read("llm-dlc/loops/made-up-brief-results.md"))
        # A file keeps its own line endings, and a file that cannot be written leaves every file as it was.
        self.write(numbers.PAGE, self.read(numbers.PAGE).replace("### VF-116", entry(WATCHER) + "### VF-116"))
        (self.root / "windows.txt").write_bytes(f"See {WATCHER}.\r\nAnd a second line.\r\n".encode())
        self.write("locked/notes.md", f"See {WATCHER}.\n")
        self.tracked()
        held = (self.read(numbers.PAGE), self.read(numbers.MAP))
        (self.root / "locked/notes.md").chmod(0o444), (self.root / "locked").chmod(0o555)
        try:
            if os.access(self.root / "locked/notes.md", os.W_OK):
                self.skipTest("this user writes read-only files")
            with self.assertRaisesRegex(numbers.Problem, "cannot rewrite .*: nothing was numbered, and every file is as it was"):
                numbers.number(self.root)
            self.assertEqual((self.read(numbers.PAGE), self.read(numbers.MAP)), held)
        finally:
            (self.root / "locked").chmod(0o755), (self.root / "locked/notes.md").chmod(0o644)
        numbers.number(self.root)
        self.assertEqual((self.root / "windows.txt").read_bytes(), b"See VF-117.\r\nAnd a second line.\r\n")

    @cost("tool")
    def test_a_landing_numbers_what_it_brought_and_commits_exactly_those_files(self):
        self.assertIsNone(numbers.at_landing(Path(self.enterContext(tempfile.TemporaryDirectory()))), "a checkout with no page")
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        self.write("notes.md", f"See {RUN}.\n")
        self.write("llm-dlc/tools/sync.py", "import json, sys\nopen('committed.json', 'w').write(json.dumps(sys.argv[1:]))\n")
        self.tracked()
        out = numbers.at_landing(self.root)
        self.assertEqual(out["numbered"], {RUN: "VF-116"})
        argv = json.loads(self.read("committed.json"))
        self.assertEqual(argv[:2] + sorted(argv[2:argv.index("-m")]), ["commit", "--only", "notes.md", numbers.MAP, numbers.PAGE])
        self.assertIn(f"{RUN} is VF-116", argv[-1])
        (self.root / "committed.json").unlink()
        self.assertEqual(numbers.at_landing(self.root)["numbered"], {}, "a landing that brought no finding")
        self.assertFalse((self.root / "committed.json").exists(), "and commits nothing")
        # An entry nobody can number stops nothing that landed, and fails no landing: it is said, at each one.
        self.write(numbers.PAGE, PAGE.format(new=entry(WATCHER, "one") + entry(WATCHER, "two")))
        for _ in range(2):
            self.assertEqual((numbers.at_landing(self.root)["numbered"], list(numbers.at_landing(self.root)["clashes"])), ({}, [WATCHER]))
        # A numbering whose commit fails puts every file back, so that landing again numbers again (and commits).
        self.write(numbers.PAGE, PAGE.format(new=entry(LATER)))
        self.write("notes.md", f"See {LATER}.\n")
        (self.root / numbers.MAP).unlink(missing_ok=True)
        self.tracked()
        held = (self.read(numbers.PAGE), self.read("notes.md"))
        self.write("llm-dlc/tools/sync.py", "import sys\nsys.exit('the made-up commit failed')\n")
        with self.assertRaisesRegex(run_common.Problem, "still due: recording them needs attention, and every file is as it was"):
            numbers.at_landing(self.root)
        self.assertEqual(((self.read(numbers.PAGE), self.read("notes.md")), (self.root / numbers.MAP).exists()), (held, False))
        self.write("llm-dlc/tools/sync.py", "import json, sys\nopen('committed.json', 'w').write(json.dumps(sys.argv[1:]))\n")
        self.assertEqual(numbers.at_landing(self.root)["numbered"], {LATER: "VF-116"})
        self.assertIn("notes.md", json.loads(self.read("committed.json")))

    @cost("tool")
    def test_numbers_are_given_on_the_line_and_nowhere_else(self):
        env = {"JJ_USER": "Made Up", "JJ_EMAIL": "made@up.invalid", "JJ_CONFIG": os.devnull}
        self.enterContext(mock.patch.dict(os.environ, env))
        self.write(".gitignore", "llm-dlc/loop-summaries/\n")
        jj = lambda *args, cwd=None: subprocess.run(["jj", "--quiet", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True)
        jj("git", "init", "--colocate", str(self.root))
        jj("commit", "-m", "the made-up line")
        apart = self.root.parent / (self.root.name + "-run")
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(apart)]))
        jj("workspace", "add", "--name", "run", "-r", "@-", str(apart))
        (apart / numbers.PAGE).write_text(PAGE.format(new=entry(RUN)))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            refused = numbers.main(["--root", str(apart), "number"])
            shown = numbers.main(["--root", str(apart), "number", "--dry-run"])
        self.assertEqual((refused, shown), (1, 0))
        self.assertIn("numbers are given on the line", err.getvalue())
        self.assertIn(RUN, (apart / numbers.PAGE).read_text(), "the run's workspace keeps its provisional id")
        self.assertEqual(json.loads(out.getvalue())["numbered"], {RUN: "VF-116"}, "and is shown what the line would do")
        # On the line, what is committed is numbered. An entry another session is still writing there (uncommitted)
        # is nobody's to number or to commit, and neither is a file of theirs that cites one: both are as they were.
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN)))
        self.write("advisor-draft.md", f"Unfinished: see {RUN}.\n")
        status, said, problem = self.tool("number")
        self.assertEqual(status, 0, problem)
        self.assertEqual((json.loads(said)["numbered"], json.loads(said)["deferred"]), ({}, [RUN]))
        self.assertEqual((self.read(numbers.PAGE), self.read("advisor-draft.md")), (PAGE.format(new=entry(RUN)), f"Unfinished: see {RUN}.\n"))
        jj("commit", "-m", "the run's finding, landed", numbers.PAGE)
        self.write("committed-notes.md", f"See {RUN}.\n")
        jj("commit", "-m", "notes that cite it", "committed-notes.md")
        self.write("committed-notes.md", f"See {RUN}. And a sentence its session has not committed.\n")
        self.write("llm-dlc/tools/sync.py", "import json, sys\nopen('committed.json', 'w').write(json.dumps(sys.argv[1:]))\n")
        status, said, problem = self.tool("number")
        self.assertEqual(status, 0, problem)
        said = json.loads(said)
        self.assertEqual((said["numbered"], said["files"], said["skipped"]), ({RUN: "VF-116"}, [numbers.PAGE], ["advisor-draft.md", "committed-notes.md"]))
        argv = json.loads(self.read("committed.json"))
        self.assertEqual(sorted(argv[2:argv.index("-m")]), [numbers.MAP, numbers.PAGE], "the commit names the page and the map alone")
        self.assertIn(RUN, self.read("committed-notes.md"), "a file with another session's change is left for a later numbering")
        self.assertIn(RUN, self.read("advisor-draft.md"))
        # A commit that was made, with a check after it that reported (sync.py exits 1 and "the commit stands"): the
        # numbers are on the line and stay in the files. Put back, the files would be an uncommitted reversal of the
        # commit, which every later numbering would leave alone as another session's work.
        jj("restore", numbers.PAGE)
        jj("commit", "-m", "the other sessions' files, committed", "advisor-draft.md", "committed-notes.md")
        self.write(numbers.PAGE, PAGE.format(new=entry(LATER)))
        jj("commit", "-m", "a later finding, landed", numbers.PAGE)
        self.write("llm-dlc/tools/sync.py", "import subprocess, sys\nargs = sys.argv[1:]\npaths = args[2:args.index('-m')]\n"
                                            "subprocess.run(['jj', '--quiet', 'commit', '-m', 'numbered', *paths], check=True)\n"
                                            "sys.exit('1 error(s) elsewhere in the repository')\n")
        jj("commit", "-m", "the stand-in that commits and then reports", "llm-dlc/tools/sync.py")
        with self.assertRaisesRegex(run_common.Problem, "numbered and committed; the check after that commit reported: 1 error"):
            numbers.at_landing(self.root)
        self.assertIn("### VF-117:", self.read(numbers.PAGE))
        self.assertEqual(numbers.read_map(self.root).get(LATER), "VF-117")
        left = subprocess.run(["jj", "diff", "-r", "@", "--name-only"], cwd=self.root, capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(set(left) & {numbers.PAGE, numbers.MAP}), [], "no reversal of the commit is left in the working copy")
        again = numbers.at_landing(self.root)
        self.assertEqual((again["numbered"], again.get("deferred")), ({}, None), "nothing waits, and nothing is taken for another's work")


class WriterNumbering(Fixture):
    # guards: esc-013b1f72b93e4d8c9b80718458c390d4
    def test_the_writer_numbers_the_page_and_citations_on_the_accepted_revision(self):
        from factory.landing import writer_outputs
        import writer_projections

        citation = "llm-dlc/loops/made-up-results.md"
        self.write(numbers.PAGE, PAGE.format(new=entry(RUN, "what the run found")))
        page = "../../verification/findings.md#"
        self.write(citation, f"[{RUN}]({page}{RUN.lower()}) and [details]({page}{RUN.lower()}-what-the-run-found).\n"
                             f"[Other]({page}{LATER.lower()})\n")
        authority = mock.Mock()
        listing = b"".join(b"100644 blob " + b"0" * 40 + b"\t" + path.encode() + b"\0"
                           for path in (numbers.PAGE, citation))
        authority.call.return_value = listing
        authority.command.return_value = subprocess.CompletedProcess([], 0, f"tip:{citation}\0".encode())
        with mock.patch.object(writer_outputs, "materialize") as read:
            files = writer_projections.finding_outputs(authority, "tip", self.root)
        read.assert_called_once_with(authority, "tip", [*sorted([numbers.PAGE, citation]), numbers.MAP], self.root)
        self.assertEqual(set(files), {numbers.PAGE, citation, numbers.MAP})
        self.assertIn(b"### VF-116: what the run found", files[numbers.PAGE])
        target = page + "vf-116-what-the-run-found"
        self.assertEqual(files[citation].decode(), f"[VF-116]({target}) and [details]({target}).\n[Other]({page}{LATER.lower()})\n")
        self.assertIn("findings.md#" + numbers.PREFIX.lower(), authority.command.call_args.args)
        self.assertEqual(json.loads(files[numbers.MAP])["numbered"], {RUN: "VF-116"})


class ThisRepository(unittest.TestCase):
    def test_no_number_of_its_findings_page_is_taken_twice(self):
        """The lint, in the default run. An entry that waits for its number is fine in a workspace; a number that
        two entries have, or a provisional id used twice, is what a landing can no longer mend by itself."""
        said = numbers.survey(TOOLS.parents[1])
        self.assertEqual(said["duplicates"], [], "two entries of verification/findings.md have one number")
        self.assertEqual(said["duplicateProvisional"], [], "a provisional id heads two entries, or was numbered before")


if __name__ == "__main__":
    unittest.main()
