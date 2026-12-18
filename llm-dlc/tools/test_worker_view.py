#!/usr/bin/env python3
"""What a delegated worker may see (llm-dlc/tools/worker_view.py; in-the-loop-parent-child-assembly-operations,
increment 4): the checkout that holds only its view, what the evaluator keeps off the line until a round is sealed,
and the exposures a round's receipt reports from the logs of the member's own sessions.
Run: python3 llm-dlc/tools/test_worker_view.py
The checkout's tests make a throwaway jj repository and a workspace of it. The others run a stand-in campaign
(test_round_handoff.py's): made-up cases, made-up logs with planted lines, no model, no job, nothing of this
repository or the real queue."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import brief_queue
import round_handoff
import rounds
import single_run
import worker_view
from test_round_handoff import FIX_PIN, PARENT_PIN, Campaign, position, url

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PROJECT = "verification/projects/made/up"
# Planted lines, each long enough to mark its document. Made up, and built here so that no file of this repository holds one whole.
canary = lambda what: f"CANARY {what}: " + "-".join(["only", "the", what.replace(" ", "-"), "holds", "this", "line", "of", "made", "up", "words"])
sha = lambda data: hashlib.sha256(data).hexdigest()


def sh(cwd: Path, *argv: str) -> str:
    done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"{' '.join(argv)}: {done.stderr or done.stdout}")
    return done.stdout


@cost("tool", "a throwaway jj repository and one workspace of it, made sparse, ~3 s")
class TheCheckoutHoldsOnlyTheView(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.tmp / "line"
        self.root.mkdir()
        sh(self.root, "jj", "git", "init", "--colocate")
        self.own = f"{PROJECT}/9/{PARENT_PIN}-{FIX_PIN}/assessments/r4-baseline"
        self.other_arm = f"{PROJECT}/9/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        self.put({f"{PROJECT}/hints.md": "what stood before the campaign\n", f"{PROJECT}/7/x-y/review.md": "an earlier review, before the campaign\n",
                  "lib/python/tool.py": "x = 1\n", "llm-dlc/loops/brief-generation-template.md": "the template\n",
                  "llm-dlc/tools/placeholder.py": "\n", "examples/README.md": "examples\n",
                  # The records of earlier runs, as they stood before the campaign: they stay in every view.
                  "verification/jobs/20261201-old.json": "{}\n", "verification/results/20261201-old/log.txt": "an old result\n",
                  "verification/results/index.json": "[]\n", "llm-dlc/traces/README.md": "the logs\n",
                  "llm-dlc/traces/00000000-old/summary.md": "an old session\n", "llm-dlc/decisions/single-old.md": "an old decision\n",
                  "examples/001-old/example.json": "{}\n", "verification/review-candidates.md": "candidates before\n",
                  "llm-dlc/loops/queue.jsonl": "{}\n", "llm-dlc/loops/pr-up-7-brief.md": "the brief of an earlier case\n",
                  # a session's stored log is in no commit, as in the repository itself, and neither is what a narrowed checkout tells a search
                  ".gitignore": "llm-dlc/traces/*/logs/\n/.rgignore\n"})
        self.snapshot = self.commit("before the campaign")
        job = lambda case, producer, number: json.dumps({"id": f"20261205-{number}", "labels": {
            "proof-line": [case], "proof-generation": ["1" * 64], "proof-producer": [producer]}})
        self.put({f"{PROJECT}/hints.md": "what stood before the campaign\n" + canary("later hint") + "\n",
                  f"{PROJECT}/8/x-y/review.md": canary("sibling review") + "\n", f"{PROJECT}/8/x-y/runs/a.json": "{}\n",
                  f"{PROJECT}/assets/observer.py": "def observe(): return 1\n",
                  f"{PROJECT}/9/{PARENT_PIN}-{FIX_PIN}/comparison.json": json.dumps({"entry": "pr-up-9", "url": url(9)}),
                  f"{self.own}/comparison.json": json.dumps({"entry": "pr-up-9-r4-baseline", "url": url(9), "assessment": "r4-baseline"}),
                  f"{self.other_arm}/notes.md": canary("other arm") + "\n",
                  "llm-dlc/loops/rounds/campaign/4/declaration.json": json.dumps({"note": canary("evaluator plan")}),
                  "llm-dlc/loops/rounds/campaign/4/members/groups--r4-assisted.json": json.dumps({"entry": "pr-up-9-r4-assisted"}),
                  "llm-dlc/loops/rounds/campaign/4/members/groups--r4-baseline.json": json.dumps({"entry": "pr-up-9-r4-baseline"}),
                  "llm-dlc/loops/campaign-brief.md": canary("campaign brief") + "\n",
                  "llm-dlc/loops/pr-up-9-r4-assisted-brief-generation.md": canary("sibling generation") + "\n",
                  "llm-dlc/loops/pr-up-9-r4-baseline-brief-setup.md": "this worker's own setup record\n",
                  "llm-dlc/loops/unrelated-brief.md": "another family's brief\n",
                  "llm-dlc/loops/pr-up-8-brief.md": canary("another case's brief") + "\n",   # no member of the round: later work all the same
                  # What the campaign's runs recorded outside their cases: the sibling's and the evaluator's, and this worker's own.
                  "verification/jobs/20261205-sib.json": job(self.other_arm, "pr-up-9-r4-assisted-brief", "sib"),
                  "verification/jobs/20261205-own.json": job(self.own, "pr-up-9-r4-baseline-brief", "own"),
                  "verification/results/20261205-sib/log.txt": canary("sibling job result") + "\n",
                  "verification/results/20261205-own/log.txt": "its own job's result\n",
                  "verification/results/index.json": "[1]\n",
                  f"verification/assembly/attempts/20261205-sib/1/outputs/{self.other_arm}/runs/x.json": json.dumps({"note": canary("sibling attempt")}),
                  f"verification/assembly/attempts/20261205-own/1/outputs/{self.own}/runs/x.json": "{}\n",
                  "verification/assembly/notifications/pr-up-9-r4-assisted-brief/n.json": json.dumps({"note": canary("sibling notification")}),
                  "llm-dlc/traces/11111111-sib/summary.md": canary("sibling session summary") + "\n",
                  "llm-dlc/traces/README.md": "the logs, with the campaign's\n",
                  "llm-dlc/decisions/single-campaign.md": canary("evaluator decisions") + "\n",
                  "llm-dlc/decisions/single-pr-up-9-r4-baseline-brief.md": "its own run's decisions\n",
                  "examples/900-kafka-observer/example.json": json.dumps({"note": canary("later example")}),
                  "examples/README.md": "examples, with the campaign's\n",
                  "verification/review-candidates.md": canary("review candidates") + "\n",
                  "llm-dlc/loops/queue.jsonl": json.dumps({"action": "member", "note": canary("queue log")}) + "\n",
                  "lib/python/kafka_adapter.py": "def adapt(): return 1\n"})   # outside the project's folder: hidden where a view withholds it
        self.commit("the campaign so far")

    def put(self, files: dict) -> None:
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)

    def commit(self, message: str) -> str:
        sh(self.root, "jj", "commit", "-m", message)
        return sh(self.root, "jj", "log", "--no-graph", "-r", "@-", "-T", "commit_id").strip()

    def entry(self, mode: str, assets=()) -> dict:
        return {"name": "pr-up-9-r4-baseline-brief", "generatedBy": "pr-up-9-r4-baseline", "project": self.own,
                "member": {"parent": "campaign", "round": "4", "slot": "groups--r4-baseline"},
                "view": {"name": "before", "mode": mode, "sha256": "e" * 64, "snapshot": self.snapshot, "assets": list(assets), "narrow": True}}

    def workspace(self) -> Path:
        folder = self.tmp / "worker"
        sh(self.root, "jj", "workspace", "add", "--name", "worker", "-r", "@-", str(folder))
        return folder

    @cost("tool")
    def test_intake_view_keeps_its_declared_hint_and_hides_the_evaluators_census(self):
        exp = "verification/experiments/census"
        hint = f"{exp}/hint.md"
        paths = [hint, f"{exp}/wave.json", f"{exp}/first/pins.json", "verification/experiments/another/sample.json"]
        peer = "verification/projects/other/library/11/x-y"
        arm = peer + "/assessments/earlier"
        self.put({p: p for p in [*paths, peer + "/before.md", arm + "/changed.md"]})
        snap = self.commit("freeze the evaluator's records before the worker starts")
        allocated = arm + "/caller.java"
        unrelated = peer + "/assessments/another-family/review.md"
        foreign = [peer + "/review.md", arm + "/review.md", arm + "/changed.md"]
        self.put({p: "a later result" for p in [*foreign, allocated, unrelated]})
        for slot, case in (("original", peer), ("assisted", arm)):
            self.put({f"llm-dlc/loops/rounds/campaign/3/members/peer--{slot}.json":
                      json.dumps({"entry": f"pr-library-11-{slot}", "case": case})})
        self.commit("publish an earlier round's other-repository cases")
        entry = self.entry("assisted-assets", [{"path": hint}, {"path": allocated}])
        entry["view"]["snapshot"] = snap
        entry["member"]["mergeIntake"] = {"path": paths[1]}
        hidden = worker_view.hidden(self.root, entry)["hide"]
        def excluded(path):
            return any(path == p or path.startswith(p + "/") for p in hidden)
        self.assertEqual([excluded(p) for p in paths], [False, True, True, False])
        self.assertEqual([excluded(p) for p in foreign], [True, True, True])
        self.assertFalse(any(excluded(p) for p in [peer + "/before.md", allocated, unrelated]))
        entry["member"]["mergeIntake"]["path"] = "llm-dlc/loops/unrelated-brief.md"
        hidden = worker_view.hidden(self.root, entry)["hide"]
        self.assertTrue(excluded(entry["member"]["mergeIntake"]["path"]))
        self.assertFalse(excluded("llm-dlc/loops/brief-generation-template.md"))

        # A prior setup can own a routing index under another membership's phase prefix.
        prior = "llm-dlc/loops/pr-up-9-r4-assisted-brief"
        routing, notes = prior + ".routing.json", prior + "-setup.md"
        self.put({routing: "{}", notes: "the other member's setup narrative"})
        self.commit("add the routing input referenced by the shared setup")
        entry["view"]["assets"].append({"path": routing})
        hidden = worker_view.hidden(self.root, entry)["hide"]
        self.assertFalse(excluded(routing))
        self.assertTrue(excluded(notes))

    @cost("tool")
    def test_a_blind_view_hides_later_project_work_its_sibling_and_the_evaluators_records_and_keeps_what_stood_at_the_snapshot(self):
        earlier = "itl/changes/2026/12/prior.md"
        later = "itl/highlights/another.md"
        demo = "loops/java-formal-verification/runs/demo"
        self.put({earlier: "Original conclusion", "itl/guide.md": "Ordinary guidance",
                  demo + "/index.html": "Earlier reviews", "loops/java-formal-verification/runs/review.py": "reader"})
        snapshot = self.commit("An earlier result")
        self.put({later: "A sibling result"})
        self.commit("A later story")
        reassessment = self.entry("blind")
        reassessment["view"]["snapshot"] = snapshot
        earlier_view = worker_view.hidden(self.root, reassessment)
        self.assertTrue({"itl/changes", "itl/highlights", demo} <= set(earlier_view["hide"]))
        tree = worker_view.hidden(self.root, self.entry("blind"))
        self.assertEqual(tree["hide"], sorted([
            "itl/changes", "itl/highlights", demo,
            f"{PROJECT}/8", f"{PROJECT}/assets", f"{PROJECT}/hints.md", self.other_arm, "llm-dlc/loops/campaign-brief.md",
            "llm-dlc/loops/pr-up-9-r4-assisted-brief-generation.md", "llm-dlc/loops/rounds/campaign", "llm-dlc/loops/pr-up-8-brief.md",
            # and, of what runs record outside their cases, whatever is later than the snapshot and not this worker's own
            "verification/jobs/20261205-sib.json", "verification/results/20261205-sib", "verification/assembly/attempts/20261205-sib",
            "verification/assembly/notifications", "llm-dlc/decisions/single-campaign.md",
            "examples/900-kafka-observer", "verification/review-candidates.md", "llm-dlc/loops/queue.jsonl"]))
        # Another session's trace folder stays where it is: the commit check reads every session's manifest and stored
        # log, and fails each of the worker's commits without them. It is watched: a read of it is found in the log.
        self.assertEqual(tree["watch"], ["llm-dlc/traces/11111111-sib"])
        with mock.patch.object(worker_view, "own_sessions", lambda root, runs: {"11111111-sib"}):
            self.assertEqual(worker_view.hidden(self.root, self.entry("blind"))["watch"], [], "its own session's folder is its own")
        self.assertIn("llm-dlc/loops/pr-up-9-r4-baseline-brief-generation.md", tree["keep"], "a file its own phase will write")
        self.assertIsNone(worker_view.hidden(self.root, {**self.entry("blind"), "view": {"mode": "ordinary"}}), "the line as it stands hides nothing")
        folder = self.workspace()
        stored = folder / "llm-dlc/traces/11111111-sib/logs/0123.jsonl.gz"   # as `adopt-logs` leaves one when a workspace is made
        stored.parent.mkdir(parents=True)
        stored.write_bytes(b"the sibling session's stored log")
        seen = worker_view.materialize(self.root, folder, tree)
        self.assertEqual((seen["enforced"], seen["hidden"], seen["hide"], seen["watch"], seen["line"]),
                         (True, 19, tree["hide"], tree["watch"], tree["line"]), seen)
        for path in tree["hide"]:
            self.assertFalse((folder / path).exists(), path)
        self.assertTrue(stored.is_file() and (folder / "llm-dlc/traces/11111111-sib/summary.md").is_file())
        self.assertTrue((folder / "itl/guide.md").is_file())
        self.assertTrue((folder / "loops/java-formal-verification/runs/review.py").is_file())
        hint = {"path": earlier, "sha256": sha((self.root / earlier).read_bytes())}
        approved = worker_view.hidden(self.root, self.entry("assisted", [hint]))
        self.assertTrue(worker_view.materialize(self.root, folder, approved)["enforced"])
        self.assertTrue((folder / earlier).is_file())
        self.assertFalse((folder / later).exists())
        self.assertTrue(worker_view.materialize(self.root, folder, tree)["enforced"])
        self.assertFalse((folder / earlier).exists())
        # An ordinary search of the checkout (ripgrep, in both clients) is told to leave the watched folders out, in a file no commit takes.
        self.assertEqual((seen["searchIgnore"], (folder / ".rgignore").read_text().splitlines()[-1]), (True, "/llm-dlc/traces/"))
        bare = self.tmp / "a-checkout-whose-gitignore-does-not-name-the-file"
        bare.mkdir()
        self.assertEqual((worker_view.search_ignore(bare, tree["watch"]), (bare / ".rgignore").exists()), (False, False),
                         "where a commit would take the file, none is written")
        for path in (f"{PROJECT}/7/x-y/review.md", f"{self.own}/comparison.json", f"{PROJECT}/9/{PARENT_PIN}-{FIX_PIN}/comparison.json",
                     "lib/python/tool.py", "llm-dlc/loops/unrelated-brief.md", "llm-dlc/loops/pr-up-9-r4-baseline-brief-setup.md",
                     # what stood at the snapshot, this worker's own records, and the indexes the tools rewrite at every commit
                     "verification/jobs/20261201-old.json", "verification/results/20261201-old/log.txt", "llm-dlc/traces/00000000-old/summary.md",
                     "examples/001-old/example.json", "verification/jobs/20261205-own.json", "verification/results/20261205-own/log.txt",
                     f"verification/assembly/attempts/20261205-own/1/outputs/{self.own}/runs/x.json",
                     "llm-dlc/decisions/single-pr-up-9-r4-baseline-brief.md", "llm-dlc/traces/README.md", "verification/results/index.json", "examples/README.md",
                     "llm-dlc/loops/pr-up-7-brief.md"):
            self.assertTrue((folder / path).is_file(), path)
        # A search of the worker's checkout finds none of the planted lines but the watched one: discovery reads what is on its disk.
        held = {str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() and ".jj" not in p.parts and ".git" not in p.parts
                and "CANARY" in p.read_text(errors="replace")}
        self.assertEqual(held, {"llm-dlc/traces/11111111-sib/summary.md"})
        # What the worker writes is committed, in its own case and under the names its phases keep; the line keeps what was hidden.
        (folder / self.own / "review.md").write_text("its own review\n")
        (folder / "llm-dlc/loops/pr-up-9-r4-baseline-brief-generation.md").write_text("its own record\n")
        sh(folder, "jj", "commit", "-m", "the worker's phase")
        changed = sh(folder, "jj", "diff", "--name-only", "-r", "@-").split()
        self.assertEqual(sorted(changed), sorted([f"{self.own}/review.md", "llm-dlc/loops/pr-up-9-r4-baseline-brief-generation.md"]))
        kept = sh(folder, "jj", "file", "list", "-r", "@-")
        self.assertIn(f"{PROJECT}/8/x-y/review.md", kept, "hidden from its disk, never removed from the line")
        # The second time (a phase that starts later) the same view is made again from the line as it then stands.
        self.assertTrue(worker_view.materialize(self.root, folder, worker_view.hidden(self.root, self.entry("blind")))["enforced"])

    @cost("tool")
    def test_what_a_worker_writes_where_its_checkout_does_not_look_is_taken_into_its_commit_and_kept_at_its_next_leg(self):
        tree = worker_view.hidden(self.root, self.entry("blind"))
        folder = self.workspace()
        self.assertTrue(worker_view.materialize(self.root, folder, tree)["enforced"])
        self.assertEqual(worker_view.adopt(folder), {}, "nothing was written outside the view yet")
        written = {"newtop/file.txt": "a folder of its own\n", "verification/newdir/file.txt": "another\n",
                   "llm-dlc/loops/pr-up-9-r4-baseline-brief-notes.md": "a note beside its brief, under a name no rule foresaw\n",
                   "llm-dlc/traces/22222222-own/summary.md": "its own session's summary\n"}
        for path, text in {**written, f"{PROJECT}/hints.md": "written blind, over a hint it was not shown\n"}.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(text)
        self.assertNotIn("newtop", sh(folder, "jj", "status"), "jj does not look outside the patterns: nothing would say these were left out")
        taken = worker_view.adopt(folder)
        self.assertEqual((sorted(taken["added"]), taken["hidden"]),
                         (sorted(["newtop", "verification/newdir", "llm-dlc/loops/pr-up-9-r4-baseline-brief-notes.md"]),
                          [f"{PROJECT}/hints.md"]), "a path the line holds and the view hides is not taken for a change to it")
        sh(folder, "jj", "commit", "-m", "the worker's phase")
        self.assertEqual(sorted(sh(folder, "jj", "diff", "--name-only", "-r", "@-").split()), sorted(written))
        # Its next leg: the line has moved, the view is made again, and what its own commits hold stays on its disk.
        self.put({f"{PROJECT}/10/x-y/review.md": canary("a later review") + "\n"})
        self.commit("the line went on")
        again = worker_view.materialize(self.root, folder, worker_view.hidden(self.root, self.entry("blind")))
        self.assertEqual((again["enforced"], again["discarded"]), (True, [f"{PROJECT}/hints.md"]), again)
        self.assertEqual([p for p in written if not (folder / p).is_file()], [])
        self.assertFalse((folder / PROJECT / "hints.md").exists() or (folder / PROJECT / "10").exists())
        self.assertEqual(sh(folder, "jj", "diff", "--name-only", "-r", "@").split(), [], "and nothing of the line is changed by what was taken off its disk")

    @cost("tool")
    def test_a_declared_write_is_shown_and_said_and_an_asset_of_another_view_is_hidden_wherever_it_is(self):
        entry = self.entry("blind")
        entry["work"] = {"type": "shared-change", "writes": [f"{PROJECT}/hints.md", f"{PROJECT}/index.json"]}
        entry["view"]["withheld"] = ["lib/python/kafka_adapter.py"]
        tree = worker_view.hidden(self.root, entry)
        self.assertEqual((tree["declared"], f"{PROJECT}/hints.md" in tree["hide"], "lib/python/kafka_adapter.py" in tree["hide"],
                          f"{PROJECT}/index.json" in tree["keep"]), ([f"{PROJECT}/hints.md"], False, True, True))
        folder = self.workspace()
        seen = worker_view.materialize(self.root, folder, tree)
        self.assertEqual((seen["enforced"], seen["declared"]), (True, [f"{PROJECT}/hints.md"]), "the record says what was shown beyond the view, and why")
        self.assertFalse((folder / "lib/python/kafka_adapter.py").exists())
        self.assertTrue((folder / "lib/python/tool.py").is_file())
        (folder / PROJECT / "hints.md").write_text((folder / PROJECT / "hints.md").read_text() + "one more hint\n")
        (folder / PROJECT / "index.json").write_text("{}\n")
        sh(folder, "jj", "commit", "-m", "the shared change")
        self.assertEqual(sorted(sh(folder, "jj", "diff", "--name-only", "-r", "@-").split()), sorted([f"{PROJECT}/hints.md", f"{PROJECT}/index.json"]),
                         "a worker changes only a file it sees, and what it declared it writes is in its commit")

    @cost("tool")
    def test_a_checkout_that_still_holds_a_hidden_path_is_made_whole_again_and_said_to_be_so(self):
        tree = worker_view.hidden(self.root, self.entry("blind"))
        folder = self.workspace()
        real = worker_view.patterns
        with mock.patch.object(worker_view, "patterns", lambda root, hide, keep: [*real(root, hide, keep), f"{PROJECT}/8"]):
            seen = worker_view.materialize(self.root, folder, tree)
        self.assertEqual(seen["enforced"], False)
        self.assertIn("hidden path(s) are still in the checkout", seen["why"])
        self.assertEqual(sh(folder, "jj", "sparse", "list").split(), ["."], "never half narrowed: its record says it saw the whole line")
        self.assertTrue((folder / "llm-dlc/loops/campaign-brief.md").is_file())

    @cost("tool")
    def test_an_assisted_view_adds_exactly_its_assets_and_a_checkout_that_cannot_be_narrowed_says_so(self):
        asset = {"path": f"{PROJECT}/assets/observer.py", "sha256": sha(b"def observe(): return 1\n"), "role": "component"}
        tree = worker_view.hidden(self.root, self.entry("assisted-assets", [asset]))
        self.assertNotIn(f"{PROJECT}/assets", tree["hide"])
        self.assertIn(f"{PROJECT}/hints.md", tree["hide"], "a later hint the view does not list stays hidden")
        folder = self.workspace()
        self.assertTrue(worker_view.materialize(self.root, folder, tree)["enforced"])
        self.assertTrue((folder / asset["path"]).is_file())
        self.assertEqual(worker_view.unavailable_assets({"assets": [asset]}, lambda path: (self.root / path).read_bytes()), [])
        wrong = worker_view.unavailable_assets({"assets": [{**asset, "sha256": "0" * 64}, {"path": "nowhere.py", "sha256": "1" * 64}]},
                                               lambda path: (self.root / path).read_bytes() if (self.root / path).is_file() else None)
        self.assertEqual(len(wrong), 2)
        self.assertIn("and the view names 000000000000", wrong[0])
        # Not a workspace: nothing is narrowed, and the record says why, so the member's exposure can.
        elsewhere = self.tmp / "not-a-workspace"
        elsewhere.mkdir()
        seen = worker_view.materialize(self.root, elsewhere, tree)
        self.assertEqual(seen["enforced"], False)
        self.assertIn("jj sparse set", seen["why"])
        with self.assertRaisesRegex(worker_view.Problem, "is not a commit of this repository"):
            worker_view.hidden(self.root, {**self.entry("blind"), "view": {**self.entry("blind")["view"], "snapshot": "f" * 40}})


LINE = Path(__file__).resolve().parents[1] / "loops/rounds"   # the rounds this repository's own line holds, read and never written


class AViewNarrowsOnlyWhenItAsksTo(unittest.TestCase):
    """in-the-loop-forked-proving-sessions, item 8 (the user, 2026-12-06): a view hides nothing unless it asks to, any
    view may name assets, the never-built `fork` view mode leaves new declarations, and what is sealed reads as before."""
    SNAPSHOT = "c" * 40

    def asset(self, path: str, role: str | None = None) -> dict:
        return {"path": path, "sha256": sha(path.encode()), **({"role": role} if role else {})}

    def test_narrow_is_in_a_views_one_form_only_when_it_is_true_and_the_ordinary_view_cannot_ask_for_it(self):
        plain = {"mode": "assisted-assets", "snapshot": self.SNAPSHOT, "assets": [self.asset("b.md", "hint"), self.asset("a.md")]}
        as_before = {"name": "v", "mode": "assisted-assets", "snapshot": self.SNAPSHOT, "assets": [self.asset("a.md"), self.asset("b.md", "hint")]}
        as_before["sha256"] = rounds.digest(as_before)   # the one form a view had before `narrow` existed
        self.assertEqual(rounds.normalized_view("v", plain), as_before)
        self.assertEqual(rounds.normalized_view("v", {**plain, "narrow": False}), as_before, "said or not, a view that does not narrow has the one digest")
        asked = rounds.normalized_view("v", {**plain, "narrow": True})
        self.assertEqual((asked["narrow"], asked["sha256"] != as_before["sha256"]), (True, True), "a view that narrows is another view")
        self.assertEqual([rounds.narrows(v) for v in (asked, as_before, {"mode": "blind"}, {"mode": "ordinary"}, {}, None)], [True, False, False, False, False, False])
        self.assertTrue(rounds.narrows(rounds.normalized_view("b", {"mode": "blind", "snapshot": self.SNAPSHOT, "narrow": True})))
        with self.assertRaisesRegex(rounds.Problem, "is `ordinary`, the line as it stands: it hides nothing, and cannot narrow"):
            rounds.normalized_view("v", {"mode": "ordinary", "narrow": True})
        with self.assertRaisesRegex(rounds.Problem, "`narrow` is true or false, not 'yes'"):
            rounds.normalized_view("v", {**plain, "narrow": "yes"})
        # Two arms of which one has no assessment key work inside one another's folder: refused only where one is to be hidden.
        arms = lambda **asks: {"parent": "p", "round": "1", "decision": "d", "views": {"before": {"mode": "blind", "snapshot": self.SNAPSHOT, **asks}},
                               "positions": [position("groups", 41, members=[{"arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted"}])]}
        self.assertEqual([m["slot"] for m in rounds.memberships(rounds.normalized(arms()))], ["groups--original", "groups--r4-assisted"])
        with self.assertRaisesRegex(rounds.Problem, "works inside the other's folder"):
            rounds.normalized(arms(narrow=True))
        # What a checkout hides is asked of that one word, wherever a view's mode was asked before.
        entry = {"name": "pr-up-9", "project": f"{PROJECT}/9/x-y", "view": {**as_before, "withheld": ["lib/python/kafka_adapter.py"]}}
        self.assertIsNone(worker_view.hidden(Path("/nowhere"), entry), "a view that does not ask hides nothing: no commit, snapshot or file is read for it")

    def test_an_ordinary_view_may_name_assets_and_needs_no_snapshot_and_the_line_as_it_stands_keeps_its_digest(self):
        line = rounds.normalized_view("v", {"mode": "ordinary"})
        self.assertEqual(set(line), {"name", "mode", "sha256"})
        self.assertEqual(rounds.normalized_view("v", {"mode": "ordinary", "assets": []}), line, "naming nothing is the line as it stands")
        named = rounds.normalized_view("v", {"mode": "ordinary", "assets": [self.asset("b.md", "hint"), self.asset("a.md", "previous-report")]})
        self.assertEqual((named["assets"], "snapshot" in named, "narrow" in named),
                         ([self.asset("a.md", "previous-report"), self.asset("b.md", "hint")], False, False))
        with self.assertRaisesRegex(rounds.Problem, "is `ordinary`, the line as it stands: it is frozen at no commit"):
            rounds.normalized_view("v", {"mode": "ordinary", "snapshot": self.SNAPSHOT, "assets": [self.asset("a.md")]})
        with self.assertRaisesRegex(rounds.Problem, "names an asset twice"):
            rounds.normalized_view("v", {"mode": "ordinary", "assets": [self.asset("a.md"), self.asset("a.md", "hint")]})
        with self.assertRaisesRegex(rounds.Problem, "the view `line` is the line as it stands, and is not declared otherwise"):
            rounds.normalized({"parent": "p", "round": "1", "decision": "d", "views": {"line": {"mode": "ordinary", "assets": [self.asset("a.md")]}},
                               "positions": [position("alpha", 11)]})
        declaration = rounds.normalized({"parent": "p", "round": "1", "decision": "d", "views": {"with-hint": {"mode": "ordinary", "assets": [self.asset("b.md", "hint")]}},
                                         "positions": [position("alpha", 11, members=[{"view": "with-hint"}])]})
        member, = rounds.memberships(declaration)
        self.assertEqual((member["mode"], member["session"], declaration["views"]["with-hint"]["assets"]), ("ordinary", "fresh", [self.asset("b.md", "hint")]))

    def test_what_a_submission_is_given_in_place_of_discovery_is_all_a_declared_view_says_and_only_what_an_ordinary_one_names(self):
        view = lambda mode, *assets: {"name": "v", "mode": mode, "sha256": "e" * 64, "assets": list(assets)}
        said = {"name": "v", "sha256": "e" * 64}
        hint, report, other = self.asset("hints.md", "hint"), self.asset("review.md", "previous-report"), self.asset("observer.py", "component")
        self.assertIsNone(worker_view.inputs(view("ordinary")), "the line as it stands: everything is discovered")
        self.assertEqual(worker_view.inputs(view("blind")), {"previousReport": False, "projectHints": [], "view": {**said, "mode": "blind"}})
        self.assertEqual(worker_view.inputs(view("assisted-assets", other)), {"previousReport": False, "projectHints": [], "view": {**said, "mode": "assisted-assets"}})
        self.assertEqual(worker_view.inputs(view("assisted-assets", hint, report, other)),
                         {"previousReport": "review.md", "projectHints": ["hints.md"], "view": {**said, "mode": "assisted-assets"}})
        ordinary = {**said, "mode": "ordinary"}
        self.assertEqual(worker_view.inputs(view("ordinary", hint, report)), {"previousReport": "review.md", "projectHints": ["hints.md"], "view": ordinary})
        self.assertEqual(worker_view.inputs(view("ordinary", hint)), {"previousReport": None, "projectHints": ["hints.md"], "view": ordinary},
                         "the report it does not name is discovered, as for an ordinary submission")
        self.assertEqual(worker_view.inputs(view("ordinary", report, other)), {"previousReport": "review.md", "projectHints": None, "view": ordinary},
                         "and so are the hints when it names none")

    def test_a_new_declaration_that_names_the_fork_view_mode_is_refused_and_a_record_that_names_it_is_read(self):
        document = {"parent": "campaign", "round": "4", "decision": "d",
                    "views": {"forked": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "it worked this area only", "fallback": "fresh"}},
                    "positions": [position("gamma", 43, members=[{"assessment": "c", "view": "forked"}])]}
        with self.assertRaises(rounds.Problem) as refused:
            rounds.declared(document)
        for said in ("the view forked is `fork`", "a new declaration does not name", "one of ordinary, blind, assisted-assets",
                     "A forked proving session is a member setting, not a view: `members.domain.session=parent-fork`"):
            self.assertIn(said, str(refused.exception))
        read = rounds.normalized(document)   # as `show`, a release and a seal read what is on record
        self.assertEqual((read["views"]["forked"]["mode"], read["views"]["forked"]["fallback"], rounds.memberships(read)[0]["session"], rounds.narrows(read["views"]["forked"])),
                         ("fork", "fresh", "fork", False))
        self.assertEqual(rounds.normalized(json.loads(json.dumps(read))), read, "and a record in its one form reads as itself")
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
            (Path(tmp) / "round.json").write_text(json.dumps(document))
            self.assertEqual(rounds.main(["check", str(Path(tmp) / "round.json")]), 1, "`rounds.py check` validates a declaration that is being made")
            self.assertIn("members.domain.session=parent-fork", err.getvalue())
            ordinary = {**document, "views": {}, "positions": [position("gamma", 43)]}
            (Path(tmp) / "round.json").write_text(json.dumps(ordinary))
            self.assertEqual(rounds.main(["check", str(Path(tmp) / "round.json")]), 0)
        self.assertEqual(rounds.declared(ordinary), rounds.normalized(ordinary), "any other declaration is made as it is read")
        with self.assertRaisesRegex(rounds.Problem, "`mode` is one of ordinary, blind, assisted-assets, not 'forked'"):
            rounds.normalized_view("v", {"mode": "forked"})   # what a view's mode may be is said without the one that left
        # A declaration that reaches for a forked session another way is told the same.
        for reaching in ({"views": {"v": {"mode": "blind", "snapshot": self.SNAPSHOT, "forkOf": "a-session"}}, "positions": [position("gamma", 43, members=[{"view": "v"}])]},
                         {"views": {}, "positions": [position("gamma", 43, members=[{"session": "fork"}])]}):
            with self.assertRaisesRegex(rounds.Problem, "members.domain.session=parent-fork"):
                rounds.declared({**document, **reaching})

    def test_every_declaration_on_the_line_keeps_its_plan_digest_and_its_members_views_their_own(self):
        declarations = sorted(LINE.glob("*/*/declaration.json"))
        self.assertGreaterEqual(len(declarations), 3, "the concurrency library's rounds 1 to 3")
        for path in declarations:
            committed = json.loads(path.read_bytes())
            read = rounds.normalized(committed)
            self.assertEqual((read["planSha256"], read), (committed["planSha256"], committed), f"{path.parent.name} of {path.parents[1].name}")
            self.assertEqual(rounds.declared(committed), committed, "and none of them names what a new declaration may not")
            if path.parents[1].name == "in-the-loop-concurrency-proof-library" and path.parent.name in ("1", "2", "3"):
                # Declared while every declared view narrowed, with no word for it: read now, none of them does.
                self.assertEqual([(view["mode"], rounds.narrows(view)) for name, view in read["views"].items() if name != "line"], [("assisted-assets", False)] * 2)
            for record in sorted((path.parent / "members").glob("*.json")):
                member = json.loads(record.read_bytes())
                view = read["views"][member["requested"]["view"]]
                self.assertEqual((member["view"], member["requested"]["viewSha256"], member["planSha256"]), (view, view["sha256"], read["planSha256"]), record.name)

    def test_the_sealed_receipts_of_the_concurrency_librarys_rounds_1_to_3_read_as_they_were_committed(self):
        library = LINE / "in-the-loop-concurrency-proof-library"
        narrowed = {"1": ["only its view", None, "only its view"], "2": ["only its view", "only its view"], "3": ["only its view", None]}
        seen = {}
        for round_ in ("1", "2", "3"):
            declaration = rounds.normalized(json.loads((library / round_ / "declaration.json").read_bytes()))
            (path,) = sorted((library / round_ / "results").glob("*.json"))
            receipt = json.loads(path.read_bytes())
            outcomes = {m["slot"]: m["outcome"] for m in receipt["members"]}
            found = {m["slot"]: m.get("exposures") or [] for m in receipt["members"]}
            relative = str(path.relative_to(LINE.parents[2]))
            self.assertEqual((receipt["planSha256"], rounds.seal_of(declaration, outcomes)), (declaration["planSha256"], receipt["sealSha256"]), round_)
            self.assertEqual(path.stem, receipt["sealSha256"])
            # Its pairs and its page for the evaluator, made again by today's code from what the receipt holds, are the committed ones.
            self.assertEqual(rounds.pairs(declaration, outcomes, found), receipt["pairs"], round_)
            self.assertEqual(rounds.summary_text(receipt, relative), path.with_suffix(".md").read_text(), round_)
            self.assertEqual([(m["outcome"].get("effective") or {}).get("checkout") for m in receipt["members"]], narrowed[round_], round_)
            self.assertEqual([x for m in receipt["members"] for x in ({"slot": m["slot"], **row} for row in m.get("exposures") or [])],
                             sorted(receipt["exposures"], key=lambda x: [m["slot"] for m in receipt["members"]].index(x["slot"])), round_)
            self.assertFalse(any("checkoutWhy" in (m["outcome"].get("effective") or {}) or "notNarrowed" in json.dumps(receipt["pairs"]) for m in receipt["members"]))
            seen[round_] = (len(receipt["exposures"]), len(rounds.held_against(receipt["exposures"])), [p["paired"] for p in receipt["pairs"]],
                            len(rounds.blocked(receipt)), len(rounds.policy_held(receipt)))
        # Each receipt's exposures, those of them held against a member, its pairs, its blockers and its members held by policy.
        self.assertEqual(seen, {"1": (19, 12, [False], 3, 0), "2": (19, 13, [], 1, 0), "3": (6, 1, [], 1, 0)})


class WhatTheEvaluatorKeepsOffTheLine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state")}))
        self.checkout = self.tmp / "checkout"
        self.checkout.mkdir()

    def test_a_sealed_note_is_a_digest_on_the_line_until_its_round_is_sealed_and_its_text_after(self):
        text = (canary("scoring notes") + "\n").encode()
        out = worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", text, "4", "t1")
        self.assertEqual((len(out["sha256"]), out["until"], out["index"]), (64, "4", "llm-dlc/loops/rounds/campaign/sealed.json"))
        on_line = "\n".join(p.read_text() for p in self.checkout.rglob("*") if p.is_file())
        self.assertNotIn("CANARY", on_line, "the checkout holds the digest and not a word of the text")
        self.assertIn(out["sha256"], on_line)
        self.assertNotIn(sha(text), on_line, "the digest is salted: a short note cannot be guessed from what the line holds")
        self.assertEqual(worker_view.sealed_text(self.checkout, "campaign", "scoring-round-4.md"), text, "the evaluator reads its own note back")
        self.assertEqual(worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", text, "4", "t2")["sealedAt"], "t1", "the same bytes again change nothing")
        with self.assertRaisesRegex(worker_view.Problem, "is not changed"):
            worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", b"other words\n", "4", "t3")
        for parent, name in (("../elsewhere", "x.md"), ("campaign/1", "x.md"), ("campaign", "../x.md"), ("campaign", "a/b.md"), ("campaign", ".hidden")):
            with self.assertRaises(worker_view.Problem, msg=(parent, name)):   # a name is never a path
                worker_view.seal(self.checkout, parent, name, text, "4", "t")
        self.assertEqual(worker_view.publish_sealed(self.checkout, "campaign", "3"), [], "another round's seal publishes nothing")
        self.assertEqual([name for name, _ in worker_view.sealed_now(self.checkout, "campaign")], ["the sealed note scoring-round-4.md"])
        self.assertEqual(worker_view.unpublished(self.checkout, "campaign", "4"), ["scoring-round-4.md"])
        published = worker_view.publish_sealed(self.checkout, "campaign", "4")
        self.assertEqual(published, ["llm-dlc/loops/rounds/campaign/sealed/scoring-round-4.md", "llm-dlc/loops/rounds/campaign/sealed/scoring-round-4.md.salt"])
        salt = (self.checkout / published[1]).read_bytes()
        self.assertEqual(((self.checkout / published[0]).read_bytes(), sha(salt + text), worker_view.publish_sealed(self.checkout, "campaign", "4"),
                          worker_view.sealed_now(self.checkout, "campaign"), worker_view.unpublished(self.checkout, "campaign", "4")),
                         (text, out["sha256"], published, [], []),
                         "the salt beside the text shows it is what was sealed; asked again (a seal cut off before its commit), the same files are named")
        code = worker_view.main(["--root", str(self.checkout), "list", "campaign"])
        self.assertEqual(code, 0)
        # On a machine that never had the text, the note stays a digest: nothing is published, the seal can say so, and reading it says why.
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "another-machine")}):
            worker_view.seal(self.checkout, "campaign", "later.md", b"x" * 80, "5", "t4")
        self.assertEqual((worker_view.publish_sealed(self.checkout, "campaign", "5"), worker_view.unpublished(self.checkout, "campaign", "5")), ([], ["later.md"]))
        with self.assertRaisesRegex(worker_view.Problem, "is not on this machine"):
            worker_view.sealed_text(self.checkout, "campaign", "later.md")

    def test_a_write_that_was_cut_off_an_index_that_cannot_be_read_and_a_note_inside_the_checkout_are_not_trusted(self):
        text = (canary("scoring notes") + "\n").encode()
        out = worker_view.seal(self.checkout, "campaign", "note.md", text, "4", "t1")
        store = worker_view.sealed_home() / "campaign"
        (store / out["sha256"]).write_bytes(text[:5])   # the text as a write that was cut off left it
        self.assertEqual((worker_view.publish_sealed(self.checkout, "campaign", "4"), worker_view.unpublished(self.checkout, "campaign", "4")), ([], ["note.md"]),
                         "a file under the digest's name is not the note unless it is what was sealed")
        with self.assertRaisesRegex(worker_view.Problem, "its text is not on this machine"):
            worker_view.seal(self.checkout, "campaign", "note.md", text, "4", "t2")
        index = self.checkout / "llm-dlc/loops/rounds/campaign/sealed.json"
        whole = index.read_text()
        index.write_text("<<<<<<< a conflict a merge left\n" + whole)
        with self.assertRaisesRegex(worker_view.Problem, "cannot be read"):
            worker_view.seal(self.checkout, "campaign", "third.md", b"y" * 80, "4", "t3")
        self.assertIn("note.md", index.read_text(), "an index that cannot be read is never replaced by a new one")
        index.write_text(whole)
        with self.assertRaisesRegex(worker_view.Problem, "names the round"):
            worker_view.seal(self.checkout, "campaign", "third.md", b"y" * 80, "the round after the next one", "t3")
        inside = self.checkout / "notes.md"
        inside.write_bytes(text)
        with contextlib.redirect_stderr(io.StringIO()) as said:
            code = worker_view.main(["--root", str(self.checkout), "seal", "campaign", "fourth.md", str(inside), "--until", "4"])
        self.assertEqual((code, "is inside the checkout" in said.getvalue()), (1, True), said.getvalue())


class HowALogIsRead(unittest.TestCase):
    LINE = canary("a hidden document")

    def test_a_documents_line_is_found_in_the_forms_a_listing_gives_it(self):
        wanted = worker_view.normal(self.LINE)
        for shown in (self.LINE, "     12\t" + self.LINE, "docs/notes.md:12:" + self.LINE, "docs/notes.md:" + self.LINE,
                      "HEAD:docs/notes.md:12:" + self.LINE, "HEAD:docs/notes.md:" + self.LINE, "> " + self.LINE, "- " + self.LINE, "+" + self.LINE,
                      "qpvuntsm someone 2026-12-05 10:00:00    3: " + self.LINE, '   "note": "' + self.LINE + '",', self.LINE.upper(),
                      "  " + self.LINE.replace(" ", "   ")):
            self.assertIn(wanted, worker_view.forms(shown), shown)
        self.assertEqual(worker_view.forms("docs/notes.md:12: a short line"), set(), "a line under 60 characters marks nothing, and nothing is claimed of it")

    def test_what_a_session_asked_for_is_read_from_both_clients_shapes_and_a_subagents_log_is_read_too(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        log = tmp / "session.jsonl"
        log.write_text("".join(json.dumps(row) + "\n" for row in (
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "cat hidden/one.md"}}]}},
            {"type": "response_item", "payload": {"type": "function_call", "arguments": json.dumps({"cmd": "cat hidden/two.md hidden/zwei-ü.md"})}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "hidden/three.md:" + self.LINE}]}})) + "not json\n")
        asked, shown, lines = worker_view.log_of(log)
        self.assertEqual(("hidden/one.md" in asked, "hidden/two.md" in asked, "hidden/three.md" in asked, "hidden/three.md:" in shown,
                          worker_view.normal(self.LINE) in lines), (True, True, False, True, True))
        self.assertIn("hidden/zwei-ü.md", asked, "arguments kept as JSON in a string are opened: a name is not left in its escaped form")
        (tmp / "session/subagents/agent-1/subagents").mkdir(parents=True)
        (tmp / "session/subagents/agent-1.jsonl").write_text("{}\n")
        (tmp / "session/subagents/agent-1/subagents/agent-2.jsonl").write_text("{}\n")
        run = SimpleNamespace(read=lambda: {"session": "s", "folder": str(tmp), "client": "claude"})
        q = SimpleNamespace(single_run=SimpleNamespace(Run=lambda root, name: run), run_common=SimpleNamespace(transcript=lambda folder, session: log))
        self.assertEqual(worker_view.logs_of(q, tmp, "a-run"), ([log, tmp / "session/subagents/agent-1/subagents/agent-2.jsonl",
                                                                 tmp / "session/subagents/agent-1.jsonl"], None))
        codex = SimpleNamespace(read=lambda: {"session": "s", "folder": str(tmp), "client": "codex"})
        q = SimpleNamespace(single_run=SimpleNamespace(Run=lambda root, name: codex, agent_client=SimpleNamespace(
            binding=lambda session, folder: {"thread": "t"}, rollout_of=lambda thread: log)))
        self.assertEqual(worker_view.logs_of(q, tmp, "a-run")[0][0], log)
        q.single_run.agent_client.binding = lambda session, folder: None
        self.assertIn("is not on this machine", worker_view.logs_of(q, tmp, "a-run")[1])

    @cost("tool")
    def test_a_hidden_path_is_named_only_where_its_whole_name_is_and_only_what_every_leg_was_started_without_counts(self):
        arm = "verification/projects/made/up/41/x-y/assessments/r4-baseline"
        self.assertEqual(worker_view.named_in(f"cat {arm}-rerun/review.md; ls {arm}-rerun", arm), 0, "another arm whose key begins with this one's")
        self.assertEqual(worker_view.named_in(f"cat {arm}/review.md '{arm}' {arm}", arm), 3)
        self.assertEqual(worker_view.named_in("ls verification/projects/made/up/12345", "verification/projects/made/up/1234"), 0)
        self.assertEqual(worker_view.named_in("read made/up/hints.md. Then", "made/up/hints.md"), 1)
        self.assertEqual(worker_view.named_in("read made/up/hints.md.bak", "made/up/hints.md"), 0)
        # Per leg: what it was started without, or what the line did not hold yet when it began. A path one leg was shown is not held against the run.
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git = lambda *args: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                           check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q")
        for path in ("a/sibling/review.md", "b/notes.md", "c/shown.md"):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text("x\n")
        git("add", "-A"), git("commit", "-q", "-m", "one")
        one = git("rev-parse", "HEAD")
        for path in ("a/other.md", "e/part/hidden.md", "e/shown.md"):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text("x\n")
        git("add", "-A"), git("commit", "-q", "-m", "two")
        two = git("rev-parse", "HEAD")
        (root / "d").mkdir()
        (root / "d/landed-while-it-ran.json").write_text("{}\n")
        (root / "c/landed-in-a-folder-it-had.md").write_text("x\n")
        git("add", "-A"), git("commit", "-q", "-m", "three")
        first = {"enforced": True, "hide": ["a/sibling", "b/notes.md"], "watch": ["t/s1"], "line": one}
        second = {"enforced": True, "hide": ["a", "c/later.md", "e/part"], "watch": ["t/s1", "t/s2"], "line": two}
        weaker = []
        self.assertEqual(worker_view.unseen(root, [first, second], ["a", "c", "c/shown.md", "d/landed-while-it-ran.json", "e"], weaker),
                         ["a", "a/sibling", "c/landed-in-a-folder-it-had.md", "c/later.md", "d/landed-while-it-ran.json", "e/part", "t/s1", "t/s2"],
                         "b/notes.md, c/shown.md and e/shown.md were in a leg's checkout; all of a/ and what landed after both legs began were in "
                         "none, a file that landed in a folder they had among it")
        self.assertEqual(weaker, [])
        gone = {**second, "line": "f" * 40}
        self.assertEqual((worker_view.unseen(root, [gone], ["a", "d/landed-while-it-ran.json"], weaker), len(weaker), "ffffffffffff" in weaker[0]),
                         (["a", "c/later.md", "e/part", "t/s1", "t/s2"], 1, True),
                         "a commit git does not have: the leg's own lists, nothing taken for landed later, and that is said")
        self.assertEqual((worker_view.missing_at(root.parent / "no-repository", one, ["a"]), worker_view.added_since(root, "f" * 40)), (None, None))
        self.assertEqual(worker_view.unseen(root, [{"enforced": True, "hide": ["a/sibling"]}, {"enforced": True, "hide": ["a", "c/later.md"]}], []),
                         ["a/sibling"], "legs with no commit on record: by their lists alone")
        self.assertIsNone(worker_view.unseen(root, [first, {"enforced": False, "why": "no"}], []))
        # A line a file of its checkout held marks nothing; a copy that landed later, at a path no list names, was never shown to it.
        one_line, other = "a line that a page the worker was shown holds as well as the hidden one", "a line of the hidden page that only a later copy repeats"
        (root / "c/shown.md").write_text(one_line + "\n")
        (root / "a/sibling/review.md").write_text(one_line + "\n" + other + "\n")
        git("add", "-A"), git("commit", "-q", "-m", "four")
        four = git("rev-parse", "HEAD")
        (root / "f: later").mkdir()
        (root / "f: later/copy.md").write_text(other + "\n")
        git("add", "-A"), git("commit", "-q", "-m", "five")
        self.assertEqual(worker_view.also_shown(root, [one_line, other], ["a"], [], [four]), {one_line})
        self.assertEqual(worker_view.also_shown(root, [one_line, other], ["a", "c", "f: later"], [], [four]), set(), "a hidden file shows nothing")
        self.assertEqual(worker_view.also_shown(root, [one_line, other], ["a"], []), {one_line, other}, "with no commit of a leg on record: the line as it is")
        long = "a line that no file holds, and longer than one argument of a command may be. " * 2000
        self.assertEqual(worker_view.also_shown(root, [one_line, long], ["a"], [], [four]), {one_line}, "the lines are given on standard input")

    def test_other_sessions_records_named_as_a_whole_are_a_read_of_them(self):
        asked = ("zcat llm-dlc/traces/*/logs/*.jsonl.gz | grep -i expectation; cat llm-dlc/traces/README.md; ls llm-dlc/traces; "
                 "cat llm-dlc/traces/01a2-own/summary.md; cat \"llm-dlc/traces/$S/summary.md\"; cat llm-dlc/traces-readme-template.md")
        self.assertEqual(worker_view.across_watched(asked), {"llm-dlc/traces/*/logs/*.jsonl.gz": 1, "llm-dlc/traces": 1, "llm-dlc/traces/$S/summary.md": 1},
                         "a pattern or a variable in a session's place, and the folder itself: not one session's folder, nor the index page")

    def test_a_codex_runs_own_thread_is_its_own_session(self):
        with mock.patch.object(worker_view.run_record, "Run", lambda root, run: SimpleNamespace(read=lambda: {"session": f"session-of-{run}"})), \
                mock.patch.object(worker_view.run_record, "thread_named", lambda record: "thread-" + record["session"]):
            self.assertEqual(worker_view.own_sessions(Path("."), {"a"}), {"session-of-a", "thread-session-of-a"},
                             "its trace folder is named for the thread, which is then not watched as another session's")

    def test_only_what_an_agent_wrote_marks_a_document(self):
        page = ("# " + canary("a heading both arms would write") + "\n\n" + canary("a sentence of the author") + "\n\n```\n" + canary("a quoted output")
                + "\n```\n\n    " + canary("an indented quotation") + "\n> " + canary("a quotation") + "\n| " + canary("a table row") + " |\n")
        self.assertEqual(worker_view.long_lines(page.encode(), prose=True), [canary("a sentence of the author")])
        self.assertEqual(worker_view.long_lines(page.encode(), prose=True, quoted=True), ["> " + canary("a quotation"), "| " + canary("a table row") + " |"])
        self.assertEqual(len(worker_view.long_lines(page.encode())), 6, "of a sealed note or a component's code, every line")
        self.assertEqual([worker_view.authored(name) for name in ("p/review.md", "lib/python/adapter.py", "p/runs/log.md", "verification/results/j/out.md", "p/review.json")],
                         [True, True, False, False, True], "a record a tool wrote reads the same for two arms; a case's data is listed (fingerprints)")


class WhatIsLeftOutIsSaid(unittest.TestCase):
    def test_a_search_of_hidden_documents_that_was_cut_short_says_how_many_it_left_out(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for n in range(7):
            (root / f"hidden/case-{n}").mkdir(parents=True)
            (root / f"hidden/case-{n}/review.md").write_text(canary(f"review {n}") + "\n")
        (root / "evaluator").mkdir()
        (root / "evaluator/plan.md").write_text(canary("the plan") + "\n")
        with mock.patch.object(worker_view, "DOCUMENTS", 3):
            marks, left_out = worker_view.fingerprints(root, ["hidden", "evaluator"], ("evaluator",), [])
        self.assertEqual((left_out, worker_view.normal(canary("the plan")) in marks, len(marks)), (5, True, 3),
                         "the evaluator's own documents first; what was not searched for is counted, and a receipt says so")

    def test_a_sealed_note_that_was_published_marks_with_any_line_of_it_whatever_its_name(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        sealed = root / "llm-dlc/loops/rounds/campaign/sealed"
        sealed.mkdir(parents=True)
        (sealed / "cards").write_text(canary("a card with no extension") + "\n")
        (sealed / "cards.salt").write_text(canary("the salt is no note") + "\n")
        (sealed / "scoring.md").write_text("| " + canary("a row of the scoring table") + " |\n\n" + canary("a sentence of the scoring notes") + "\n")
        (sealed / "expected.json").write_text(json.dumps({"verdict": canary("the expected verdict")}, indent=1) + "\n")
        marks, _ = worker_view.fingerprints(root, ["llm-dlc/loops/rounds/campaign"], (), [])
        self.assertEqual(sorted((name.rsplit("/", 1)[1], weight) for name, _, weight in marks.values()),
                         [("cards", True), ("expected.json", True), ("scoring.md", True), ("scoring.md", True)],
                         "hidden from the workers of the rounds after its own: one line is enough, as while it was sealed")

    def test_a_commit_in_a_narrowed_workspace_takes_what_was_written_outside_the_view_and_names_what_it_cannot(self):
        import sync
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        asked = []
        said = io.StringIO()
        with mock.patch.object(sync, "REPO", folder), mock.patch.object(worker_view, "adopt", lambda where: asked.append(where) or {
                "added": ["newtop"], "hidden": ["verification/projects/made/up/hints.md"]}), contextlib.redirect_stderr(said):
            sync.adopt_outside_view()
            self.assertEqual(asked, [], "a workspace with no marker of a view is asked nothing")
            (folder / "verification/.state").mkdir(parents=True)
            (folder / "verification/.state/assembly-worker").write_text(json.dumps({"case": "c", "view": {"name": "before", "mode": "blind"}}))
            sync.adopt_outside_view()
        self.assertEqual(asked, [folder])
        self.assertIn("NOT in the commit: verification/projects/made/up/hints.md is not part of this run's view", said.getvalue())

    def test_the_commit_command_widens_a_narrowed_workspace_after_its_sync_and_before_the_commit_is_closed(self):
        """The order is the point: the sync writes this session's trace folder, which a view's patterns may not
        hold yet, and what is widened after the commit is closed is in no commit."""
        import sync
        steps = []
        ok = SimpleNamespace(returncode=0, stdout="", stderr="")
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with mock.patch.object(sync, "REPO", folder), \
                mock.patch.object(sync, "jj", lambda *args: steps.append(args[0]) or ok), \
                mock.patch.object(sync, "cmd_sync", lambda *a, **k: steps.append("sync")), \
                mock.patch.object(sync, "adopt_outside_view", lambda: steps.append("widen")), \
                mock.patch.object(sync, "jj_commits", lambda *a, **k: [{"change_id": "k" * 32, "commit_id": "0" * 40}]), \
                mock.patch.object(sync, "note_commit_made", lambda *a: None), mock.patch.object(sync, "running_session", lambda: None), \
                mock.patch.object(sync, "journal", lambda *a, **k: "step"), mock.patch.object(sync, "done", lambda key: None), \
                mock.patch.object(sync, "nudge_queue", lambda *a: None), mock.patch.object(sync, "cmd_check", lambda *a, **k: 0), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sync.cmd_commit(["-m", "A made-up summary"]), 0)
        self.assertEqual(steps, ["describe", "sync", "widen", "new"])


class Views(Campaign):
    """The stand-in campaign with a line that can be listed at a commit, and case sessions whose logs the test writes."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.root / "state")}))

    def freeze(self) -> str:
        commit = f"{len(self.snapshots) + 1:040x}"
        self.snapshots[commit] = dict(self.line_files)
        return commit

    def on_line(self, files: dict) -> None:
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.land("put on the line", list(files))

    def arms(self, parent: str, number: int, assets=(), snapshot=None, narrow=True, **more) -> dict:
        """Two arms of one pull request under declared views, which ask to narrow their checkouts unless NARROW is False."""
        snapshot = snapshot or self.freeze()
        asks = {"narrow": True} if narrow else {}
        views = {"before": {"mode": "blind", "snapshot": snapshot, **asks},
                 "assisted": {"mode": "assisted-assets", "snapshot": snapshot, "assets": list(assets), **asks}}
        members = [{"assessment": "r4-baseline", "arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted", "view": "assisted"}]
        return self.delegate(parent, "4", [position("groups", number, members=members)], views=views, **more)

    def receipt(self, parent: str, round_: str = "4") -> dict:
        return json.loads((self.root / self.named(parent)["rounds"][round_]["results"]).read_text())


class WhatAWorkerWasShown(Views):
    def test_each_route_to_a_hidden_document_is_reported_for_the_arm_that_took_it_and_the_pair_is_not_counted(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        sibling = f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        hint = f"{PROJECT}/hints.md"
        before = self.freeze()
        self.on_line({hint: canary("later hint") + "\n" + canary("later hint again") + "\n"})
        note = (canary("scoring notes") + "\n").encode()
        worker_view.seal(self.root, parent, "scoring.md", note, "4", "t")
        self.land("the digest of the sealed note", ["llm-dlc/loops/rounds"])
        self.arms(parent, 41, snapshot=before)
        evaluator = single_run.Run(self.root, parent).read()["session"]
        # What the baseline arm's domain session did, as its log has it: it read the later hint from the line's
        # history, opened its sibling's folder in another checkout, fetched the evaluator's log and the hint as the
        # public repository serves it, and came by a line of the evaluator's sealed note. Its generate session did
        # nothing of the kind.
        self.case_logs["pr-up-41-r4-baseline-brief"] = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": f"jj file show -r @- {hint}"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "     1\t" + canary("later hint") + "\n     2\t" + canary("later hint again")}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": f"/somewhere/else/{sibling}/review.md"}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "WebFetch", "input": {"url": f"https://example.invalid/logs/{evaluator}.jsonl"}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "WebFetch", "input": {"url": f"https://raw.example.invalid/made/up/develop/{hint}"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "the page said:\n" + note.decode()}]}}]
        out = self.hand_off(parent)
        self.assertEqual([r.get("refused") for r in out["released"]], [None, None])
        scope = json.loads(single_run.Run(self.root, "pr-up-41-r4-baseline-generate").read()["scope"])
        self.assertEqual(set(scope["view"]), {"name", "mode", "sha256"}, "the worker's own marker names its view and none of what is hidden")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual(receipt["denominator"]["byOutcome"], {"reported": 2}, "an exposed member stays in the denominator")
        rows = [(x["slot"], x["route"].split(" (")[0], x["kind"], x["run"]) for x in receipt["exposures"]]
        named, content, session = "a hidden path named in a command, a read or a fetch", "content of a hidden document", "another session's log"
        self.assertEqual(sorted(set(rows)), sorted([("groups--r4-baseline", r, "detected", "pr-up-41-r4-baseline-brief") for r in (named, content, session)]))
        what = " | ".join(x["what"] for x in receipt["exposures"])
        for said in (f"{hint}, 2 time(s)", f"{sibling}, 1 time(s)", f"2 line(s) of {hint} are in its log", "1 line(s) of the sealed note scoring.md are in its log",
                     f"the session {evaluator} of the evaluator's phase 0"):
            self.assertIn(said, what)
        self.assertNotIn("CANARY", json.dumps(receipt), "the receipt says where, and repeats nothing of what was hidden")
        pair = receipt["pairs"][0]
        self.assertEqual((pair["paired"], pair["arms"]), (False, ["baseline", "assisted"]))
        self.assertIn("baseline is exposed", pair["unpaired"][0])
        summary = (self.root / self.named(parent)["rounds"]["4"]["summary"]).read_text()
        self.assertIn("**exposed**", summary)
        # The round is sealed: the note it was sealed until is on the line now, in the seal's own commit.
        self.assertEqual(self.line_files[f"llm-dlc/loops/rounds/{parent}/sealed/scoring.md"], note)
        self.assertIn(f"llm-dlc/loops/rounds/{parent}/sealed/scoring.md", next(paths for paths, title in self.commits if title.startswith("Seal round 4")))

    def test_two_arms_that_kept_to_their_views_are_a_pair_and_each_was_given_only_what_its_view_lists(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        component = f"{PROJECT}/assets/observer.py"
        before = self.freeze()
        self.on_line({component: "def observe(): return 1\n", f"{PROJECT}/hints.md": "try the observer first\n"})
        assets = [{"path": component, "sha256": sha(b"def observe(): return 1\n"), "role": "component"},
                  {"path": f"{PROJECT}/hints.md", "sha256": sha(b"try the observer first\n"), "role": "hint"}]
        self.arms(parent, 41, assets, snapshot=before)
        self.hand_off(parent)
        blind, assisted = (json.loads(self.views_given[f"pr-up-41-{arm}-generate"]) for arm in ("r4-baseline", "r4-assisted"))
        hides = lambda tree, path: any(path == h or path.startswith(h + "/") for h in tree["hide"])
        self.assertTrue(hides(blind, component) and hides(blind, f"{PROJECT}/hints.md"), "the baseline's checkout has neither")
        self.assertFalse(hides(assisted, component) or hides(assisted, f"{PROJECT}/hints.md"), "the assisted arm's has both")
        self.assertTrue(hides(assisted, f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-baseline/review.json"), "and never its sibling's folder")
        self.assertEqual(self.submitted_inputs["groups--r4-baseline"], {"previousReport": False, "projectHints": [], "view": {
            "name": "before", "mode": "blind", "sha256": blind["view"]["sha256"]}})
        self.assertEqual(self.submitted_inputs["groups--r4-assisted"]["projectHints"], [f"{PROJECT}/hints.md"], "exactly the hint its view lists")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual((receipt["exposures"], receipt["pairs"][0]["paired"]), ([], True))
        self.assertEqual([m["outcome"]["effective"]["checkout"] for m in receipt["members"]], ["only its view", "only its view"])

    def test_a_log_that_cannot_be_read_and_a_checkout_that_was_not_narrowed_are_exposures_too(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.arms(parent, 41)
        self.lost_logs.add("pr-up-41-r4-baseline-brief-setup")
        self.not_narrowed["pr-up-41-r4-assisted-generate"] = "jj sparse set: made-up failure"
        self.hand_off(parent)
        self.drain()
        receipt = self.receipt(parent)
        rows = {(x["slot"], x["route"], x["kind"]) for x in receipt["exposures"]}
        self.assertEqual(rows, {("groups--r4-baseline", "session log", "unread"), ("groups--r4-assisted", "working tree", "not enforced")})
        self.assertIn("what it was shown is not known", " ".join(x["what"] for x in receipt["exposures"]))
        self.assertEqual(receipt["pairs"][0]["paired"], False, "unknown is not clean")
        self.assertEqual(receipt["members"][1]["outcome"]["effective"]["checkout"], "not narrowed in 1 of 3 phase(s)")

    def shown(self, *texts: str) -> list[dict]:
        return [{"type": "user", "message": {"content": [{"type": "tool_result", "content": text}]}} for text in texts]

    def asked(self, command: str) -> dict:
        return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}

    def test_one_matching_line_is_for_the_evaluator_to_judge_and_a_line_the_worker_was_given_marks_nothing(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        before = self.freeze()
        sibling = f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        shared = "the same sentence of a template that every setup record of this repository begins with"
        self.on_line({f"{PROJECT}/hints.md": canary("later hint") + "\n" + canary("later hint again") + "\n",
                      # a line of the sibling's setup record that this worker's own setup record holds too
                      "llm-dlc/loops/pr-up-41-r4-assisted-brief-setup.md": shared + "\n" + shared.upper() + " AND MORE OF THE SAME KIND\n",
                      "llm-dlc/loops/pr-up-41-r4-baseline-brief-setup.md": shared + "\n" + shared.upper() + " AND MORE OF THE SAME KIND\n"})
        self.arms(parent, 41, snapshot=before)
        self.case_logs["pr-up-41-r4-baseline-brief"] = self.shown(canary("later hint"), shared, shared.upper() + " AND MORE OF THE SAME KIND")
        self.hand_off(parent)
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual([(x["slot"], x["route"], x["kind"]) for x in receipt["exposures"]],
                         [("groups--r4-baseline", "content of a hidden document", "single line")],
                         "its own setup record holds the template's lines: only the one line of the hint is left, and one line may be a coincidence")
        self.assertIn("for the evaluator to judge", receipt["exposures"][0]["what"])
        self.assertEqual(receipt["pairs"][0]["paired"], True, "listed, and not held against the pair")
        self.assertNotIn("**exposed**", (self.root / self.named(parent)["rounds"]["4"]["summary"]).read_text())
        self.assertNotIn(sibling, json.dumps(receipt["exposures"]))

    def test_a_read_of_another_sessions_record_left_in_the_checkout_is_found_and_lines_of_data_are_listed_for_the_evaluator(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        before = self.freeze()
        sibling = f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        trace = "llm-dlc/traces/11111111-2222-3333-sibling"
        rows = [canary(f"a row of the sibling's evidence {n}") for n in range(3)]
        self.on_line({f"{trace}/summary.md": "what the sibling's session did\n",
                      f"{sibling}/evidence.json": json.dumps({"rows": rows}, indent=1) + "\n",
                      f"{sibling}/notes.md": "| " + canary("a table row of the sibling's notes") + " |\n"})
        self.arms(parent, 41, snapshot=before)
        self.case_logs["pr-up-41-r4-baseline-brief"] = [self.asked(f"cat {trace}/summary.md")]
        self.case_logs["pr-up-41-r4-assisted-brief"] = [self.asked("zcat llm-dlc/traces/*/logs/*.jsonl.gz | grep -i expectation")]
        self.case_logs["pr-up-41-r4-baseline-generate"] = self.shown("\n".join(f'  "{row}",' for row in rows), "| " + canary("a table row of the sibling's notes") + " |")
        self.hand_off(parent)
        self.drain()
        receipt = self.receipt(parent)
        found = sorted((x["route"], x["kind"], x["what"].split(",")[0].split(" line(s) of ")[-1].split(" that are")[0]) for x in receipt["exposures"])
        self.assertEqual(found, [("a hidden path named in a command, a read or a fetch (history, another checkout, the web)", "detected", trace),
                                 ("content of a hidden document", "quoted lines", f"{sibling}/evidence.json"),
                                 ("content of a hidden document", "quoted lines", f"{sibling}/notes.md"),
                                 ("other sessions' records, named as a whole in a command, a read or a fetch", "detected", "llm-dlc/traces/*/logs/*.jsonl.gz")],
                         receipt["exposures"])
        self.assertIn("left in its checkout for the commit check and watched", json.dumps(receipt["exposures"]))
        self.assertEqual(rounds.held_against([x for x in receipt["exposures"] if x["kind"] == "quoted lines"]), [], "listed, and not held against the pair")
        self.assertEqual(receipt["pairs"][0]["paired"], False, "the read of the sibling session's record is")

    def test_a_siblings_record_that_landed_while_a_leg_ran_is_in_no_list_of_the_leg_and_a_read_of_it_is_found_all_the_same(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.arms(parent, 41)
        self.hand_off(parent)
        for _ in range(40):   # to the baseline's domain phase, with its checkout made and its list on record
            if "pr-up-41-r4-baseline-brief" in self.running():
                break
            self.poll()
            for run in [r for r in self.running() if r != "pr-up-41-r4-baseline-brief"]:
                self.end(run)
        trace = "llm-dlc/traces/44444444-5555-6666-landed-later"
        self.on_line({f"{trace}/summary.md": "what a sibling's session did, landed while this leg ran\n"})
        leg = single_run.Run(self.root, "pr-up-41-r4-baseline-brief").read()["views"][-1]
        self.assertNotIn(trace, [*leg["hide"], *leg["watch"]])
        self.transcript(single_run.Run(self.root, "pr-up-41-r4-baseline-brief").read()["session"]).write_text(
            json.dumps(self.asked(f"cat /another/checkout/{trace}/summary.md")) + "\n")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual([(x["slot"], x["kind"], x["what"].split(",")[0]) for x in receipt["exposures"]], [("groups--r4-baseline", "detected", trace)])
        self.assertEqual(receipt["pairs"][0]["paired"], False)

    def test_a_search_that_printed_a_hidden_files_lines_and_the_sealed_notes_own_folder_are_routes_too(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        before = self.freeze()
        sibling = f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        self.on_line({f"{sibling}/runs/build.json": json.dumps({"verdict": "holds"})})
        worker_view.seal(self.root, parent, "cards.md", b"41: holds\n42: refuted\n", "4", "t")   # short lines: no line of it can mark it
        self.land("the digest of the sealed note", ["llm-dlc/loops/rounds"])
        self.arms(parent, 41, snapshot=before)
        store = worker_view.sealed_home() / parent
        self.case_logs["pr-up-41-r4-baseline-brief"] = [
            self.asked("grep -r verdict /somewhere/else/verification"), *self.shown(f"{sibling}/runs/build.json:{{\"verdict\": \"holds\"}}"),
            self.asked(f"cat {store}/*"), *self.shown("41: holds\n42: refuted")]
        self.hand_off(parent)
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual(sorted((x["route"], x["kind"]) for x in receipt["exposures"]),
                         [("a search that printed lines of a hidden file", "detected"), ("the evaluator's sealed notes, where this machine keeps them", "detected")])
        self.assertEqual(receipt["pairs"][0]["paired"], False)

    def test_what_was_in_its_checkout_when_it_read_it_is_not_held_against_it_and_a_declared_write_is_said(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        hint = f"{PROJECT}/hints.md"
        self.on_line({hint: "what stood before the campaign, in a sentence that is long enough to mark the page\n"})
        before = self.freeze()
        views = {"before": {"mode": "blind", "snapshot": before, "narrow": True},
                 "assisted": {"mode": "assisted-assets", "snapshot": before, "assets": [], "narrow": True}}
        members = [{"assessment": "r4-baseline", "arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted", "view": "assisted"}]
        self.delegate(parent, "4", [position("groups", 41, members=members), position("adapter", 42, workType="shared-change", writes=[hint],
                                                                                     members=[{"assessment": "r4-writer", "view": "before"}])], views=views)
        # The baseline arm reads the hint as it stood in its checkout. A landing of the round changes the file afterwards.
        self.case_logs["pr-up-41-r4-baseline-generate"] = [self.asked(f"cat {hint}"), *self.shown("what stood before the campaign, in a sentence that is long enough to mark the page")]
        self.hand_off(parent)
        self.assertNotIn(hint, json.loads(self.views_given["pr-up-41-r4-baseline-generate"])["hide"])
        self.on_line({hint: canary("later hint") + "\n" + canary("later hint again") + "\n"})
        self.drain()
        receipt = self.receipt(parent)
        rows = {(x["slot"], x["route"], x["kind"]) for x in receipt["exposures"]}
        self.assertEqual(rows, {("adapter--r4-writer", "working tree", "declared")},
                         "the reader is clean: the file was its view's when it read it. The writer was shown what it declared it writes, and that is said")
        self.assertIn("which it declared it writes, was in its checkout as the line held it", receipt["exposures"][0]["what"])
        self.assertEqual(receipt["pairs"][0]["paired"], True)

    def test_a_run_one_of_whose_legs_started_in_a_whole_checkout_is_not_made_good_by_a_later_one(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        self.arms(parent, 41)
        self.hand_off(parent)
        run = single_run.Run(self.root, "pr-up-41-r4-baseline-generate")
        first = run.read()["views"][0]
        run.update(views=[{"enforced": False, "why": "jj sparse set: made-up failure", "leg": 1}, {**first, "leg": 2}], view={**first, "enforced": True})
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual([(x["slot"], x["route"], x["kind"], x["what"]) for x in receipt["exposures"]],
                         [("groups--r4-baseline", "working tree", "not enforced", "jj sparse set: made-up failure")])

    def test_a_view_whose_asset_is_not_on_the_line_as_named_and_a_fork_with_no_fallback_are_refused_before_generation(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        component = f"{PROJECT}/assets/observer.py"
        self.on_line({component: "def observe(): return 2\n"})
        snapshot = self.freeze()
        views = {"stale": {"mode": "assisted-assets", "snapshot": snapshot, "assets": [{"path": component, "sha256": sha(b"def observe(): return 1\n")}]},
                 "forked": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "it worked round 1's guided case of this area only"},
                 "forked-or-fresh": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "the same", "fallback": "fresh"},
                 "a-folder": {"mode": "assisted-assets", "snapshot": snapshot, "assets": [{"path": f"{PROJECT}/assets", "sha256": "0" * 64}]}}
        positions = [position("alpha", 41, members=[{"assessment": "a", "view": "stale"}]),
                     position("beta", 42, members=[{"assessment": "b", "view": "forked"}]),
                     position("gamma", 43, members=[{"assessment": "c", "view": "forked-or-fresh"}]),
                     position("delta", 44, members=[{"assessment": "d", "view": "a-folder"}])]
        # The `fork` view mode left new declarations on 2026-12-06: this one is staged as a declaration made before then
        # was, so that what a record with such a view comes to is still shown (no record on the line names one).
        with mock.patch.object(rounds, "declared", rounds.normalized):
            self.delegate(parent, "4", positions, views=views)
        out = self.hand_off(parent)
        refused = {r["slot"]: r.get("refused") for r in out["released"]}
        self.assertIn(f"{component} is ", refused["alpha--a"])
        self.assertIn("its view cannot be given as declared", refused["alpha--a"])
        self.assertIn("an asset is one file with its digest", refused["delta--d"])
        self.assertIn("starting a case's session as a fork of a named session is not built", refused["beta--b"])
        self.assertIsNone(refused["gamma--c"])
        self.assertEqual(sorted(e["name"] for e in self.data()["entries"] if e.get("project")), ["pr-up-43-c"], "nothing is generated for a refused member")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 3, "reported": 1})
        took = next(m for m in receipt["members"] if m["slot"] == "gamma--c")
        self.assertEqual((took["outcome"]["effective"]["requestedMode"], took["outcome"]["effective"]["mode"]), ("fork", "fresh"))
        self.assertEqual([(x["slot"], x["route"], x["kind"]) for x in receipt["exposures"]], [("gamma--c", "session", "fallback")])
        self.assertIn("without the context of the session 0f0f0f0f", receipt["exposures"][0]["what"])

    def test_views_that_do_not_ask_to_narrow_leave_the_checkout_whole_and_what_was_read_there_is_no_exposure(self):
        """The default since 2026-12-06. The arms are given what their views name, as before; nothing is hidden from
        either, so what the test above reports as three exposures is here a worker reading its own checkout."""
        parent = self.product("campaign-brief.md")
        self.poll()
        hint, earlier = f"{PROJECT}/hints.md", f"{PROJECT}/7/x-y/review.md"
        sibling = f"{PROJECT}/41/{PARENT_PIN}-{FIX_PIN}/assessments/r4-assisted"
        before = self.freeze()
        files = {hint: canary("later hint") + "\n" + canary("later hint again") + "\n", earlier: "# An earlier review of the project\n"}
        self.on_line(files)
        assets = [{"path": hint, "sha256": sha(files[hint].encode()), "role": "hint"}, {"path": earlier, "sha256": sha(files[earlier].encode()), "role": "previous-report"}]
        self.arms(parent, 41, assets, snapshot=before, narrow=False)
        evaluator = single_run.Run(self.root, parent).read()["session"]
        self.case_logs["pr-up-41-r4-baseline-brief"] = [
            self.asked(f"jj file show -r @- {hint}"), *self.shown("     1\t" + canary("later hint") + "\n     2\t" + canary("later hint again")),
            self.asked(f"cat {sibling}/review.md"), self.asked(f"zcat llm-dlc/traces/{evaluator}/logs/*.jsonl.gz")]
        out = self.hand_off(parent)
        self.assertEqual([r.get("refused") for r in out["released"]], [None, None])
        blind, assisted = self.named("pr-up-41-r4-baseline"), self.named("pr-up-41-r4-assisted")
        self.assertEqual([(e["view"]["mode"], "narrow" in e["view"], "withheld" in e["view"]) for e in (blind, assisted)],
                         [("blind", False, False), ("assisted-assets", False, False)])
        # What each case is given is its view's, whether the view narrows or not: its comparison names these.
        self.assertEqual(self.submitted_inputs["groups--r4-assisted"],
                         {"previousReport": earlier, "projectHints": [hint], "view": {k: assisted["view"][k] for k in ("name", "mode", "sha256")}})
        self.assertEqual({k: self.submitted_inputs["groups--r4-baseline"][k] for k in ("previousReport", "projectHints")}, {"previousReport": False, "projectHints": []})
        self.drain()
        self.assertEqual(self.views_given, {}, "no run was given a list of what to hide")
        runs = [f"pr-up-41-{arm}{phase}" for arm in ("r4-baseline", "r4-assisted") for phase in ("-generate", "-brief-setup", "-brief")]
        records = [single_run.Run(self.root, run).read() for run in runs]
        self.assertEqual([(bool(r.get("session")), "view" in r, "views" in r) for r in records], [(True, False, False)] * 6, "each ran, in a checkout nobody narrowed")
        self.assertEqual(json.loads(records[0]["scope"])["view"], {k: blind["view"][k] for k in ("name", "mode", "sha256")}, "its marker still names its view")
        receipt = self.receipt(parent)
        self.assertEqual((receipt["denominator"]["byOutcome"], receipt["exposures"]), ({"reported": 2}, []))
        effective = [m["outcome"]["effective"] for m in receipt["members"]]
        self.assertEqual([(e["checkout"], e["mode"], e["requestedMode"]) for e in effective], [("whole", "blind", "blind"), ("whole", "assisted-assets", "assisted-assets")])
        self.assertTrue(all(e["checkoutWhy"].startswith("its view does not narrow") for e in effective))
        self.assertEqual(receipt["pairs"], [{"position": "groups", "url": url(41), "arms": ["baseline", "assisted"], "paired": True,
                                             "notNarrowed": ["baseline", "assisted"]}], "reported under one tool revision, and said not to have been kept apart")
        summary = (self.root / self.named(parent)["rounds"]["4"]["summary"]).read_text()
        self.assertIn("groups: paired (baseline, assisted did not work in a narrowed checkout throughout", summary)
        self.assertNotIn("**exposed**", summary)

    def test_an_ordinary_view_that_names_assets_gives_its_case_those_and_a_stale_one_refuses_its_member(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        hint = f"{PROJECT}/hints.md"
        self.on_line({hint: "try the observer first\n"})
        named = lambda digest: {"mode": "ordinary", "assets": [{"path": hint, "sha256": digest, "role": "hint"}]}
        views = {"with-hint": named(sha(b"try the observer first\n")), "stale": named(sha(b"what the hint said before\n"))}
        self.delegate(parent, "4", [position("alpha", 41, members=[{"assessment": "a", "view": "with-hint"}]), position("beta", 42, members=[{"assessment": "b", "view": "stale"}]),
                                    position("gamma", 43)], views=views)
        out = self.hand_off(parent)
        refused = {r["slot"]: r.get("refused") for r in out["released"]}
        self.assertEqual((refused["alpha--a"], refused["gamma--original"]), (None, None))
        self.assertIn("its view cannot be given as declared", refused["beta--b"])
        self.assertIn(f"{hint} is ", refused["beta--b"], "a named asset is held to its digest under every view that names one")
        given = self.named("pr-up-41-a")["view"]
        self.assertEqual(self.submitted_inputs["alpha--a"], {"previousReport": None, "projectHints": [hint], "view": {k: given[k] for k in ("name", "mode", "sha256")}})
        self.assertIsNone(self.submitted_inputs["gamma--original"], "the line as it stands, with nothing named: all is discovered")
        self.assertEqual([h["path"] for h in brief_queue.session_given(self.root, self.named("pr-up-41-a"))][1:], [hint], "and its session's start is told of the hint")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual((receipt["denominator"]["byOutcome"], receipt["exposures"], self.views_given), ({"refused": 1, "reported": 2}, [], {}))
        took = next(m for m in receipt["members"] if m["slot"] == "alpha--a")["outcome"]["effective"]
        self.assertEqual((took["mode"], "checkout" in took), ("ordinary", False), "the line as it stands says nothing of its checkout, as before")

    def test_a_new_declaration_with_a_fork_view_is_refused_when_it_is_staged(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        views = {"forked": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "it worked this area only", "fallback": "fresh"}}
        code, _, err = self.queue("delegate", self.declaration(parent, "4", [position("gamma", 43, members=[{"assessment": "c", "view": "forked"}])], views=views))
        self.assertEqual(code, 1)
        self.assertIn("the view forked is `fork`, a mode that was never built and that a new declaration does not name", err)
        self.assertIn("A forked proving session is a member setting, not a view: `members.domain.session=parent-fork`", err)
        self.assertEqual((self.named(parent).get("staged"), list((self.root / rounds.FOLDER).glob(f"{parent}/*/declaration.json"))), (None, []), "nothing was staged or written")

    def test_an_entry_bound_while_every_declared_view_narrowed_is_not_narrowed_at_its_next_phase_and_its_receipt_says_in_how_many(self):
        """In flight when narrowing became a view's own choice (2026-12-06): an entry bound before holds a copy of its
        view with no `narrow`. None was on the queue that day. What becomes of one is that its phases from then on run
        in the whole checkout, and its receipt counts them against the phases that were narrowed."""
        parent = self.product("campaign-brief.md")
        self.poll()
        self.arms(parent, 41)
        self.hand_off(parent)   # each arm's generation starts, in a checkout that holds only its view
        with brief_queue.locked(self.root) as data:
            for entry in data["entries"]:
                (entry.get("view") or {}).pop("narrow", None)   # the copy of its view, as an entry bound before held it
        self.drain()
        self.assertEqual(sorted(self.views_given), ["pr-up-41-r4-assisted-generate", "pr-up-41-r4-baseline-generate"], "setup and domain were given no list")
        receipt = self.receipt(parent)
        self.assertEqual([m["outcome"]["effective"]["checkout"] for m in receipt["members"]], ["not narrowed in 2 of 3 phase(s)"] * 2)
        self.assertEqual((receipt["exposures"], receipt["pairs"][0]["paired"], receipt["pairs"][0]["notNarrowed"]), ([], True, ["baseline", "assisted"]),
                         "its logs are not searched for what a whole checkout showed it, and the pair says the arms were not kept apart")

    def test_two_arms_under_declared_views_each_need_an_assessment_of_their_own(self):
        with self.assertRaisesRegex(rounds.Problem, "works inside the other's folder"):
            rounds.normalized({"parent": "campaign", "round": "4", "decision": "d", "views": {"before": {"mode": "blind", "snapshot": "c" * 40, "narrow": True}},
                               "positions": [position("groups", 41, members=[{"arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted"}])]})


KAFKA = Path(__file__).resolve().parents[1] / "loops/rounds/apache-kafka-30-pr-project-affinity"


class KafkasCampaignOnStandIns(Views):
    """Increment 5. The queued Kafka brief's own plan (its forecast, as committed), worked by stand-ins: every
    number here is of a simulated schedule. No Kafka session, job or spend is started."""

    def test_assisted_forecast_matches_all_thirty_cases_in_the_brief(self):
        plan = rounds.forecast(json.loads((KAFKA / "forecast.json").read_text()))
        self.assertEqual((plan["roundSizes"], plan["uniqueComparisons"], plan["firstAttemptMemberships"], plan["pairedComparisons"],
                          plan["evaluatorPhases"], plan["automaticHandoffs"]), ([6] * 5, 30, 30, 0, 6, 5))
        for row in plan["rounds"][3:]:
            self.assertEqual(list(row["byPosition"].values()), [["assisted"]] * 6)
        brief = (KAFKA.parents[1] / "apache-kafka-30-pr-project-affinity-brief.md").read_text()
        import re
        rows = re.findall(r"^\| (\d) \| \[#(\d+)\]\(https://github\.com/apache/kafka/pull/(\d+)\)", brief, re.M)
        self.assertEqual(len(rows), 30)
        for round_, number, linked in rows:
            self.assertEqual(number, linked)
            self.assertIn(f"https://github.com/apache/kafka/pull/{number}", plan["rounds"][int(round_) - 1]["pullRequests"])
        example = rounds.normalized(json.loads((KAFKA / "round-1.example.json").read_text()))
        self.assertEqual([p["url"] for p in example["positions"]], plan["rounds"][0]["pullRequests"])
        for gone in ("puts this brief back in the queue", "Building that isolation is product work this brief funds", "--reassess KEY", "worker_view.py seal"):
            self.assertNotIn(gone, brief, "the hand requeue, the brief's own isolation work, the hand-made second arm and paired exposure scanning are gone")
        for there in ("brief_queue.py delegate", "await-round", "fresh worker session", "`assets`"):
            self.assertIn(there, brief)

    def test_the_whole_campaign_delegates_five_rounds_and_returns_six_times_with_42_memberships_and_matched_costs(self):
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))   # 2,600 durable writes of a queue in a temporary folder
        plan = json.loads((KAFKA / "forecast.json").read_text())
        # Exercise the paired scheduler independently of the live campaign design.
        for row in plan["rounds"][3:]:
            for position_ in row["positions"]:
                position_["arms"] = ["baseline", "assisted"]
        (self.briefs / f"{plan['parent']}-brief.md").write_text("# The campaign\n\nAnd say so.\n")
        parent = self.product(f"{plan['parent']}-brief.md")
        self.assertEqual(parent, plan["parent"])
        self.policy(generate=6, setup=6, domain=6, sessions=18)
        self.poll()
        before = self.freeze()   # phase 0: the pre-campaign product
        receipts, started = [], lambda: sum(1 for c, run, _ in self.started if c == "start" and run == parent)
        for index, row in enumerate(plan["rounds"]):
            round_ = row["round"]
            paired = any(p.get("arms") for p in row["positions"])
            positions = [position(p["position"], int(p["url"].rsplit("/", 1)[1]),
                                  **({"members": [{"assessment": f"r{round_}-{arm}", "arm": arm, "view": "before" if arm == "baseline" else "assisted"}
                                                  for arm in (p["arms"] if index % 2 == 0 else p["arms"][::-1])]} if p.get("arms") else {}))
                         for p in row["positions"]]
            more = {"views": {"before": {"mode": "blind", "snapshot": before, "narrow": True},
                              "assisted": {"mode": "assisted-assets", "snapshot": before, "narrow": True}}} if paired else {}
            self.delegate(parent, round_, positions, **({"requires": [plan["rounds"][index - 1]["round"]]} if index else {}), **more)
            self.charge(parent, 2.0)
            self.assertEqual(started(), index + 1, "the brief is at work once for each phase so far")
            self.hand_off(parent)
            self.assertFalse(single_run.Run(self.root, parent).running(), "while its round is out the brief holds no session")
            for _ in range(200):
                took = self.poll()
                under_way = self.running()
                for run in under_way:
                    self.charge(run, 0.25)
                    self.end(run)
                if not under_way and "started" in took:
                    break
            else:
                self.fail(f"round {round_} did not come back")
            receipts.append(self.receipt(parent, round_))
        self.assertEqual([r["denominator"]["members"] for r in receipts], [6, 6, 6, 12, 12])
        self.assertTrue(all(r["denominator"]["byOutcome"] == {"reported": r["denominator"]["members"]} for r in receipts))
        self.assertEqual(sum(len(r["members"]) for r in receipts), 42)
        self.assertEqual(len({m["url"] for r in receipts for m in r["members"]}), 30)
        self.assertEqual([(len(r["pairs"]), all(p["paired"] for p in r["pairs"]), r["exposures"]) for r in receipts[3:]], [(6, True, []), (6, True, [])])
        self.assertEqual(len(list((self.root / rounds.FOLDER / parent).glob("*/members/*.json"))), 42, "one immutable record a membership")
        self.assertEqual((started(), len(self.logged("await-round")), len(self.logged("settled"))), (6, 5, 5), "six evaluator phases, five handoffs")
        self.assertEqual(len({single_run.Run(self.root, parent).read()["session"]}), 1, "all six in the brief's one session")
        self.charge(parent, 2.0)
        self.hand_off(parent, "stop")
        self.assertEqual(self.named(parent)["state"], "done")
        # The costs match: the five receipts, the family's total and the runs' own records say the same, each execution once.
        of_receipts = round(sum(r["costs"]["totals"]["actualUsd"] for r in receipts), 2)
        family = round_handoff.family_costs(brief_queue, self.root, self.data(), parent)
        self.assertEqual((of_receipts, family["cases"]["actualUsd"], family["cases"]["executions"], family["evaluator"]["actualUsd"],
                          family["totals"]["actualUsd"]), (31.5, 31.5, 126, 12.0, 43.5))
        self.assertEqual(sum(self.spend.values()), 4350, "and so do the cents the stand-in runs reported")
        self.assertEqual((self.peak["parents"], self.peak.get("besideAParent", [])), (1, []), "never a case at work beside the brief")
        self.assertTrue(all(names in ([], [parent]) for names in self.peak["families"]), "and never a second family")


class TheSubmissionItselfIsGivenTheView(unittest.TestCase):
    """The queue's own submission of a member (brief_queue.submit_member), on made-up pull-request metadata."""
    URL = "https://github.com/Example/Library/pull/17"
    A, B, C, D = (format(i, "040x") for i in (1, 2, 3, 4))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(brief_queue, "commit"))
        (self.root / brief_queue.LOOPS).mkdir(parents=True)
        pull = {"number": 17, "merged": False, "state": "open", "base": {"repo": {"full_name": "example/library"}, "sha": self.D},
                "head": {"sha": self.B}, "title": "Keep the printed column aligned", "commits": 1, "changed_files": 1}
        routes = {"pulls/17": pull, f"compare/{self.D}...{self.B}": {"merge_base_commit": {"sha": self.A}}}
        self.get = lambda path: routes[path.removeprefix("example/library/")]
        self.first, = brief_queue.submit_project(self.root, self.URL, self.get)   # the pull request as business as usual had it
        self.hint = str(Path(self.first["report"]).with_name("hints.md"))
        (self.root / self.hint).write_text("Rebind the formatter fixture to the new JAR.")
        self.earlier = "verification/projects/example/library/9/an-earlier-pair/review.md"
        self.own_hint = "verification/projects/example/library/assets/formatter-hint.md"   # a hint no discovery finds: a view names it
        asset = lambda path, role: {"path": path, "sha256": "0" * 64, "role": role}
        views = {"line": {"mode": "ordinary"}, "before": {"mode": "blind"},
                 "assisted": {"mode": "assisted-assets", "assets": [{"path": self.hint, "sha256": "0" * 64, "role": "hint"}]},
                 "with-report": {"mode": "assisted-assets", "assets": [{"path": self.earlier, "sha256": "0" * 64, "role": "previous-report"}]},
                 # Since 2026-12-06: no view here asks to narrow, and the line as it stands may name assets too.
                 "assisted-both": {"mode": "assisted-assets", "assets": [asset(self.hint, "hint"), asset(self.earlier, "previous-report")]},
                 "line-with-hint": {"mode": "ordinary", "assets": [asset(self.own_hint, "hint")]},
                 "line-with-report": {"mode": "ordinary", "assets": [asset(self.earlier, "previous-report")]},
                 "line-with-both": {"mode": "ordinary", "assets": [asset(self.own_hint, "hint"), asset(self.earlier, "previous-report")]}}
        self.declaration = {"views": {name: {"name": name, "sha256": sha(name.encode()), **view} for name, view in views.items()}}

    def member(self, assessment: str, view: str, **more) -> dict:
        return {"url": self.URL, "assessment": assessment, "view": view, "slot": f"groups--{assessment}", **more}

    def comparison(self, made: dict) -> dict:
        return json.loads((self.root / made["project"] / "comparison.json").read_bytes())

    def test_a_blind_member_is_given_no_earlier_report_and_no_hint_and_an_assisted_one_exactly_its_assets(self):
        pins = {"parent": self.A, "fix": self.B}
        blind = brief_queue.submit_member(self.root, self.declaration, self.member("r4-baseline", "before", revisions=pins), self.get)
        assisted = brief_queue.submit_member(self.root, self.declaration, self.member("r4-assisted", "assisted", revisions=pins), self.get)
        ordinary = brief_queue.submit_member(self.root, self.declaration, self.member("r4-again", "line", revisions=pins), self.get)
        self.assertEqual([m["new"] for m in (blind, assisted, ordinary)], [True, True, True])
        self.assertEqual(len({m["project"] for m in (blind, assisted, ordinary)}), 3, "each assessment has a folder of its own")
        seen = {name: self.comparison(made) for name, made in (("blind", blind), ("assisted", assisted), ("ordinary", ordinary))}
        self.assertEqual([(name, record.get("previousReport"), record.get("projectHints")) for name, record in seen.items()],
                         [("blind", None, None), ("assisted", None, [self.hint]), ("ordinary", self.first["report"], None)],
                         "a declared view names what its worker is given; the earlier report is the ordinary reassessment's alone")
        self.assertEqual(seen["blind"]["view"], {"name": "before", "mode": "blind", "sha256": sha(b"before")})
        listed = brief_queue.submit_member(self.root, self.declaration, self.member("r4-informed", "with-report", revisions=pins), self.get)
        self.assertEqual(self.comparison(listed)["previousReport"], self.earlier,
                         "the earlier report a view lists is that one, by its path: never the latest other assessment's, which may be a sibling's")
        again = brief_queue.submit_member(self.root, self.declaration, self.member("r4-baseline", "before", revisions=pins), self.get)
        self.assertEqual((again["entry"], again["new"]), (blind["entry"], False), "the same member asked twice is the one entry")

    def another(self, number: int, head: str | None = None):
        """A made-up pull request of the same repository that nobody has submitted: its address, and GitHub's answers for it."""
        head = head or format(number, "040x")
        pull = {"number": number, "merged": False, "state": "open", "base": {"repo": {"full_name": "example/library"}, "sha": self.D},
                "head": {"sha": head}, "title": "Keep the printed row aligned", "commits": 1, "changed_files": 1}
        routes = {f"pulls/{number}": pull, f"compare/{self.D}...{head}": {"merge_base_commit": {"sha": self.A}}}
        return f"https://github.com/Example/Library/pull/{number}", lambda path: routes[path.removeprefix("example/library/")]

    def test_an_assisted_member_whose_view_does_not_narrow_has_its_hints_and_its_previous_report_in_its_comparison(self):
        made = brief_queue.submit_member(self.root, self.declaration, self.member("r5-assisted", "assisted-both", revisions={"parent": self.A, "fix": self.B}), self.get)
        record = self.comparison(made)
        self.assertEqual((record["previousReport"], record["projectHints"], record["view"]),
                         (self.earlier, [self.hint], {"name": "assisted-both", "mode": "assisted-assets", "sha256": sha(b"assisted-both")}))

    def test_an_ordinary_view_with_assets_names_them_in_the_comparison_with_and_without_an_assessment_key(self):
        pins = {"parent": self.A, "fix": self.B}
        compared = lambda made: tuple(self.comparison(made).get(k) for k in ("previousReport", "projectHints"))
        named = lambda view: {"name": view, "mode": "ordinary", "sha256": sha(view.encode())}
        # Under an assessment key. Until 2026-12-06 an ordinary member with one was given no hint at all.
        both = brief_queue.submit_member(self.root, self.declaration, self.member("r5-both", "line-with-both", revisions=pins), self.get)
        self.assertEqual((compared(both), self.comparison(both)["view"]), ((self.earlier, [self.own_hint]), named("line-with-both")))
        hinted = brief_queue.submit_member(self.root, self.declaration, self.member("r5-hinted", "line-with-hint", revisions=pins), self.get)
        self.assertEqual(compared(hinted)[1], [self.own_hint], "exactly the hint it names")
        self.assertTrue(compared(hinted)[0].endswith("/review.md") and compared(hinted)[0] != self.earlier,
                        "the report it does not name is found as for an ordinary reassessment: the latest earlier one of the pull request")
        plain = brief_queue.submit_member(self.root, self.declaration, self.member("r5-plain", "line", revisions=pins), self.get)
        self.assertEqual(compared(hinted)[0], compared(plain)[0], "the very one an ordinary reassessment made at the same time is given")
        reported = brief_queue.submit_member(self.root, self.declaration, self.member("r5-reported", "line-with-report", revisions=pins), self.get)
        self.assertEqual(compared(reported), (self.earlier, None), "the report it names, and of hints what an ordinary reassessment has: none")
        # With no assessment key: the pull request's own comparison, for one nobody has submitted.
        for number, view, expected in ((18, "line-with-both", (self.earlier, [self.own_hint])),
                                       (19, "line-with-hint", (None, [self.own_hint])),       # no earlier report of it to discover
                                       (20, "line-with-report", (self.earlier, [self.hint]))):  # its hints are discovered: the project's own
            address, get = self.another(number)
            made = brief_queue.submit_member(self.root, self.declaration, {**self.member(None, view), "url": address}, get)
            self.assertEqual((made["new"], compared(made), self.comparison(made)["view"]), (True, expected, named(view)), view)
        # A pull request that was compared before, at another head: the report its view does not name is the earlier comparison's, as discovered.
        address, get = self.another(21)
        earlier, = brief_queue.submit_project(self.root, address, get)
        address, get = self.another(21, head="e" * 40)
        again = brief_queue.submit_member(self.root, self.declaration, {**self.member(None, "line-with-hint"), "url": address}, get)
        self.assertEqual((again["new"], compared(again)), (True, (earlier["report"], [self.own_hint])))
        # A comparison keeps the view it was submitted with: the pull request business as usual submitted has none.
        with self.assertRaisesRegex(brief_queue.Problem, "was submitted under no declared view, and this submission declares the view line-with-hint"):
            brief_queue.submit_member(self.root, self.declaration, self.member(None, "line-with-hint"), self.get)

    def test_an_outage_is_not_the_members_refusal_and_leaves_nothing_behind(self):
        def down(path):
            raise brief_queue.project_pr.Unreachable(f"GitHub metadata {path} returned HTTP 503")
        other = "https://github.com/Example/Library/pull/18"
        before = (brief_queue.read(self.root), sorted(str(p) for p in self.root.rglob("*")))
        for pins in ({"parent": self.A, "fix": self.B}, None):
            with self.assertRaisesRegex(brief_queue.project_pr.Unreachable, "returned HTTP 503"):
                brief_queue.submit_member(self.root, self.declaration, {**self.member("r4-baseline" if pins else None, "before", revisions=pins), "url": other}, down)
        self.assertEqual((brief_queue.read(self.root), sorted(str(p) for p in self.root.rglob("*"))), before, "no entry, no comparison, no blocker of its own")
        # What GitHub's answer is taken for: no connection, a rate limit and a server's error may answer later; a pull request that is not there will not.
        from urllib.error import HTTPError, URLError
        kinds = {}
        for name, error in (("403", HTTPError("u", 403, "rate limit exceeded", None, None)), ("429", HTTPError("u", 429, "", None, None)),
                            ("502", HTTPError("u", 502, "", None, None)), ("404", HTTPError("u", 404, "", None, None)),
                            ("no connection", URLError("down")), ("not JSON", ValueError("bad"))):
            with mock.patch.object(brief_queue.project_pr, "urlopen", side_effect=error), self.assertRaises(brief_queue.project_pr.Problem) as raised:
                brief_queue.project_pr.github("example/library/pulls/18")
            kinds[name] = isinstance(raised.exception, brief_queue.project_pr.Unreachable)
        self.assertEqual(kinds, {"403": True, "429": True, "502": True, "404": False, "no connection": True, "not JSON": False})

    def test_pins_other_than_the_pull_requests_own_refuse_the_member_and_leave_no_entry_to_work(self):
        with self.assertRaisesRegex(brief_queue.Problem, "not to the pinned revision"):   # round_handoff.release records it as refused
            brief_queue.submit_member(self.root, self.declaration, self.member("r4-baseline", "before", revisions={"parent": self.A, "fix": self.C}), self.get)
        refused = brief_queue.submit_member(self.root, self.declaration, self.member("r4-baseline", "before", revisions={"parent": self.D, "fix": self.B}), self.get)
        self.assertIn("nothing is run on other revisions than the declared ones", refused["refused"]["why"])
        left = [e for e in brief_queue.read(self.root)["entries"] if e.get("assessment") == "r4-baseline" and e["state"] != "removed"]
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
