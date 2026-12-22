#!/usr/bin/env python3
"""One declaration of what a Proof Workflow phase writes (jobs/assembly_records.py: PHASE_FILES, PHASE_RULES): the
prompts name a phase's files from it and the landing admits a phase's files by it, so the two cannot drift.

Until 2026-12-04 the generate prompt had the brief author save two files beside the brief in its own words, the
landing kept a list of its own without them, and every generate land of the first live wave was refused until the
list was mended by hand (qulmkuty). The last two tests here take a real generation run, on a stand-in client in a
made-up jj repository, from `single_run.py generate` through the loop to `single_run.py land`.
Run: python3 llm-dlc/tools/test_phase_outputs.py
No model is called and nothing touches this repository or ~/.claude."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.append(str(TOOLS.parents[1] / "lib/tools"))
sys.path.append(str(TOOLS.parents[1] / "jobs"))
import assembly_records as records  # noqa: E402

ENTRY = "pr-made-up-1-0a1b2c3d4e5f"
CASE = "verification/projects/made/up/1/" + "a" * 8 + "-" + "b" * 8
BRIEF = f"llm-dlc/loops/{ENTRY}-brief.md"
SCOPE = {"case": CASE, "generation": "c" * 64, "producer": ENTRY + "-generate"}


def a_case(root: Path) -> None:
    (root / CASE).mkdir(parents=True)
    (root / CASE / "comparison.json").write_text(json.dumps(
        {"entry": ENTRY, "url": "https://github.com/made/up/pull/1", "before": "1" * 40, "after": "2" * 40}))


def placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{([a-z]+)\}", text))


class OneDeclaration(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        a_case(self.root)

    def lands(self, *paths: str) -> None:
        records.phase_outputs(self.root, SCOPE, lambda path: None, list(paths))

    def test_a_batch_the_case_named_for_its_entry_lands_and_another_entrys_is_refused(self):
        """The prompt says "the batches named for this entry": a case that names its batches by purpose
        (`ENTRY-coverage`, `ENTRY-paired`) lands their manifests and histories, as it does `ENTRY-proof`; a batch of
        another entry, or one whose name only begins like this entry's, is refused."""
        self.lands(f"verification/batches/{ENTRY}-proof.json", f"verification/batches/{ENTRY}-coverage.json",
                   f"verification/batches/history/{ENTRY}-coverage/{'d' * 64}.json",
                   f"verification/batches/{ENTRY}-paired.json", f"verification/batches/history/{ENTRY}-paired/{'e' * 64}.json")
        for other in ("verification/batches/pr-made-up-2-ffffffffffff-coverage.json",
                      f"verification/batches/{ENTRY}x-coverage.json",
                      f"verification/batches/history/{ENTRY}9/{'d' * 64}.json",
                      f"verification/batches/{ENTRY}-.json"):
            with self.subTest(other), self.assertRaisesRegex(ValueError, "cannot land"):
                self.lands(other)

    def test_a_declared_write_lands_from_a_fresh_base_and_a_stale_one_holds_the_whole_landing(self):
        """A case a round delegated with `writes` lands a file inside them when the line has not changed it since the
        phase began. When it has, the landing is refused before anything is applied, with both digests; and what
        nobody may declare stays refused whatever the scope says."""
        helper, other = "lib/python/made_up_adapter.py", "lib/python/another.py"
        scope = {**SCOPE, "writes": ["lib/python/made_up_adapter.py", "verification/projects/made/up/assets"]}
        began = {helper: b"def adapt(): return 1\n"}
        lands = lambda paths, line, scope_=scope: records.phase_outputs(self.root, scope_, began.get, paths, line.get)
        lands([helper, CASE + "/plan.json", "verification/projects/made/up/assets/index.json"], dict(began))
        with self.assertRaisesRegex(ValueError, "cannot land lib/python/another.py directly; keep the source patch"):
            lands([helper, other], dict(began))   # the control: beside the declared file, an undeclared one is a proposal's
        with self.assertRaisesRegex(ValueError, "cannot land lib/python/made_up_adapter.py directly"):
            lands([helper], dict(began), SCOPE)   # and with nothing declared the same file is one too
        moved = {helper: b"def adapt(): return 2\n"}
        with self.assertRaises(ValueError) as held:
            lands([CASE + "/plan.json", helper], moved)
        said = str(held.exception)
        for part in ("has a stale base", records.immutable.digest(began[helper])[:12], records.immutable.digest(moved[helper])[:12],
                     "held whole and nothing of it is applied", CASE + "/proposals/"):
            self.assertIn(part, said)
        with self.assertRaisesRegex(ValueError, "this phase began from no file"):
            records.phase_outputs(self.root, scope, lambda path: None, [helper], moved.get)   # someone else made the file meanwhile
        # What nobody may declare: the queue's records, the traces, a person's decisions, another case, the rendered inventory.
        for path in ("llm-dlc/allowlist.json", "llm-dlc/traces/x.jsonl", "llm-dlc/loops/rounds/campaign/1/declaration.json",
                     "verification/projects/made/up/2/x/review.json", "lib/tests/costs.json", "CLAUDE.md", "lib/../CLAUDE.md", ".claude/settings.json"):
            self.assertIsNotNone(records.declarable(path), path)
            if not path.startswith("llm-dlc/traces/"):   # the tools' own traces land by their own rule, declared or not
                with self.assertRaises(ValueError, msg=path):
                    lands([path], {}, {**SCOPE, "writes": [path]})
        for path in ("lib/python", "jobs/readiness.py", "examples/tools/find.py", "llm-dlc/tools/project_pr.py",
                     "verification/projects/apache/kafka/hints.md", "verification/projects/apache/kafka/assets"):
            self.assertIsNone(records.declarable(path), path)
        told = records.outputs_text(self.root, scope, "domain")
        self.assertIn("declared it writes beyond its own case: `lib/python/made_up_adapter.py`, `verification/projects/made/up/assets`", told)
        self.assertNotIn("declared it writes", records.outputs_text(self.root, SCOPE, "domain"))

    def test_two_siblings_measured_test_costs_both_land_and_one_projection_reads_them_together(self):
        """Each of two cases of a round measures the same test and commits its own observation: both landings are
        admitted (an observation is added, never changed), and the inventory's projection reads the two together."""
        import cost_observations
        one, two = dict(SCOPE, producer="pr-a-domain"), dict(SCOPE, producer="pr-b-domain")
        test = dict(tree="a" * 40, profile="debug", language="python", file="lib/python/test_made_up.py", name="T.test_x", scope="run alone",
                    outcome="passed")
        first = cost_observations.observation(self.root, attempt="pr-a.001", seconds=2.0, producer=one["producer"], **test)
        records.phase_outputs(self.root, one, lambda path: None, [first.relative_to(self.root).as_posix()], lambda path: None)
        landed = {first.relative_to(self.root).as_posix(): first.read_bytes()}
        second = cost_observations.observation(self.root, attempt="pr-b.001", seconds=4.0, producer=two["producer"], **test)
        records.phase_outputs(self.root, two, landed.get, [second.relative_to(self.root).as_posix()], landed.get)
        self.assertNotEqual(first, second)
        frozen = {"evidence": {"python": {}, "rust": {}}}
        tests = {"python": [{"file": test["file"], "name": test["name"]}], "rust": []}
        samples = cost_observations.project(self.root, frozen, tests, lambda sample: sorted(value for value, _ in sample["single"]))
        self.assertEqual(samples["python", test["file"], test["name"]], [2.0, 4.0], "neither sibling's measurement replaced the other's")
        first.write_bytes(first.read_bytes().replace(b"2.0", b"9.0"))
        with self.assertRaisesRegex(ValueError, "changed an already published record"):   # the control: a sibling cannot rewrite one
            records.phase_outputs(self.root, two, landed.get, [first.relative_to(self.root).as_posix()], landed.get)

    def test_the_rest_of_what_a_phase_may_land_is_told_from_the_same_rows(self):
        scope = {**SCOPE, "setup": "verification/setups/made-up-setup", "writes": ["lib/python/made_up_adapter.py"]}
        told = records.outputs_text(self.root, scope, "domain")
        for words in (f"`{CASE}/`", "`verification/setups/made-up-setup/`", "sync.py allow propose", "verification/jobs/",
                      "verification/batches/", "verification/readiness/", "--reserve-example", f"`{CASE}/proposals/`"):
            self.assertIn(words, told)
        self.assertNotIn("llm-dlc/traces", told, "what the tools write is the landing's to know, not the agent's")
        self.assertNotIn("setups", records.outputs_text(self.root, SCOPE, "domain"), "no setup folder, none named")
        # Each rule that is told is a rule the landing asks, by one table: nothing is told that is not checked.
        self.assertEqual(sum(1 for _, text, _ in records.PHASE_RULES if text), told.count("\n- ") - 0)
        with self.assertRaisesRegex(ValueError, "no phase"):
            records.outputs_text(self.root, SCOPE, "review")


if __name__ == "__main__":
    unittest.main()
