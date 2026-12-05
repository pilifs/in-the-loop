#!/usr/bin/env python3
"""What a delegated worker may see (llm-dlc/tools/worker_view.py; in-the-loop-parent-child-assembly-operations,
increment 4): the checkout that holds only its view, what the evaluator keeps off the line until a round is sealed,
and the exposures a round's receipt reports from the logs of the member's own sessions.
Run: python3 llm-dlc/tools/test_worker_view.py
The checkout's tests make a throwaway jj repository and a workspace of it. The others run a stand-in campaign
(test_round_handoff.py's): made-up cases, made-up logs with planted lines, no model, no job, nothing of this
repository or the real queue."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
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
                  "llm-dlc/tools/placeholder.py": "\n", "examples/README.md": "examples\n"})
        self.snapshot = self.commit("before the campaign")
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
                  "llm-dlc/loops/unrelated-brief.md": "another family's brief\n"})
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
                "view": {"name": "before", "mode": mode, "sha256": "e" * 64, "snapshot": self.snapshot, "assets": list(assets)}}

    def workspace(self) -> Path:
        folder = self.tmp / "worker"
        sh(self.root, "jj", "workspace", "add", "--name", "worker", "-r", "@-", str(folder))
        return folder

    @cost("tool")
    def test_a_blind_view_hides_later_project_work_its_sibling_and_the_evaluators_records_and_keeps_what_stood_at_the_snapshot(self):
        tree = worker_view.hidden(self.root, self.entry("blind"))
        self.assertEqual(tree["hide"], sorted([
            f"{PROJECT}/8", f"{PROJECT}/assets", f"{PROJECT}/hints.md", self.other_arm, "llm-dlc/loops/campaign-brief.md",
            "llm-dlc/loops/pr-up-9-r4-assisted-brief-generation.md", "llm-dlc/loops/rounds/campaign"]))
        self.assertIn("llm-dlc/loops/pr-up-9-r4-baseline-brief-generation.md", tree["keep"], "a file its own phase will write")
        self.assertIsNone(worker_view.hidden(self.root, {**self.entry("blind"), "view": {"mode": "ordinary"}}), "the line as it stands hides nothing")
        folder = self.workspace()
        seen = worker_view.materialize(self.root, folder, tree)
        self.assertEqual((seen["enforced"], seen["hidden"]), (True, 7), seen)
        for path in tree["hide"]:
            self.assertFalse((folder / path).exists(), path)
        for path in (f"{PROJECT}/7/x-y/review.md", f"{self.own}/comparison.json", f"{PROJECT}/9/{PARENT_PIN}-{FIX_PIN}/comparison.json",
                     "lib/python/tool.py", "llm-dlc/loops/unrelated-brief.md", "llm-dlc/loops/pr-up-9-r4-baseline-brief-setup.md"):
            self.assertTrue((folder / path).is_file(), path)
        # A search of the worker's checkout finds none of the planted lines: discovery reads what is on its disk.
        held = "\n".join(p.read_text(errors="replace") for p in folder.rglob("*") if p.is_file() and ".jj" not in p.parts and ".git" not in p.parts)
        self.assertNotIn("CANARY", held)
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


class WhatTheEvaluatorKeepsOffTheLine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "state")}))
        self.checkout = self.tmp / "checkout"
        self.checkout.mkdir()

    def test_a_sealed_note_is_a_digest_on_the_line_until_its_round_is_sealed_and_its_text_after(self):
        text = (canary("scoring notes") + "\n").encode()
        out = worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", text, "4", "t1")
        self.assertEqual((out["sha256"], out["until"], out["index"]), (sha(text), "4", "llm-dlc/loops/rounds/campaign/sealed.json"))
        on_line = "\n".join(p.read_text() for p in self.checkout.rglob("*") if p.is_file())
        self.assertNotIn("CANARY", on_line, "the checkout holds the digest and not a word of the text")
        self.assertIn(sha(text), on_line)
        self.assertEqual(worker_view.sealed_text(self.checkout, "campaign", "scoring-round-4.md"), text, "the evaluator reads its own note back")
        self.assertEqual(worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", text, "4", "t2")["sealedAt"], "t1", "the same bytes again change nothing")
        with self.assertRaisesRegex(worker_view.Problem, "is not changed"):
            worker_view.seal(self.checkout, "campaign", "scoring-round-4.md", b"other words\n", "4", "t3")
        self.assertEqual(worker_view.publish_sealed(self.checkout, "campaign", "3"), [], "another round's seal publishes nothing")
        self.assertEqual([name for name, _ in worker_view.sealed_now(self.checkout, "campaign")], ["the sealed note scoring-round-4.md"])
        published = worker_view.publish_sealed(self.checkout, "campaign", "4")
        self.assertEqual(published, ["llm-dlc/loops/rounds/campaign/sealed/scoring-round-4.md"])
        self.assertEqual(((self.checkout / published[0]).read_bytes(), worker_view.publish_sealed(self.checkout, "campaign", "4"),
                          worker_view.sealed_now(self.checkout, "campaign")), (text, [], []))
        code = worker_view.main(["--root", str(self.checkout), "list", "campaign"])
        self.assertEqual(code, 0)
        # On a machine that never had the text, the note stays a digest: nothing is published, and reading it says why.
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.tmp / "another-machine")}):
            worker_view.seal(self.checkout, "campaign", "later.md", b"x" * 80, "5", "t4")
        self.assertEqual(worker_view.publish_sealed(self.checkout, "campaign", "5"), [])
        with self.assertRaisesRegex(worker_view.Problem, "is not on this machine"):
            worker_view.sealed_text(self.checkout, "campaign", "later.md")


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

    def arms(self, parent: str, number: int, assets=(), snapshot=None, **more) -> dict:
        snapshot = snapshot or self.freeze()
        views = {"before": {"mode": "blind", "snapshot": snapshot},
                 "assisted": {"mode": "assisted-assets", "snapshot": snapshot, "assets": list(assets)}}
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
        self.on_line({hint: canary("later hint") + "\n"})
        note = (canary("scoring notes") + "\n").encode()
        worker_view.seal(self.root, parent, "scoring.md", note, "4", "t")
        self.land("the digest of the sealed note", ["llm-dlc/loops/rounds"])
        self.arms(parent, 41, snapshot=before)
        evaluator = single_run.Run(self.root, parent).read()["session"]
        # What the baseline arm's domain session did, as its log has it: it read the later hint from the line's
        # history, opened its sibling's folder in another checkout, fetched the evaluator's log, and came by a
        # line of the evaluator's sealed note. Its generate session did nothing of the kind.
        self.case_logs["pr-up-41-r4-baseline-brief"] = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": f"jj file show -r @- {hint}"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "     1\t" + canary("later hint")}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": f"/somewhere/else/{sibling}/review.md"}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "WebFetch", "input": {"url": f"https://example.invalid/logs/{evaluator}.jsonl"}}]}},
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
        for said in (f"{hint}, 1 time(s)", f"{sibling}, 1 time(s)", f"1 line(s) of {hint} are in its log", "1 line(s) of the sealed note scoring.md are in its log",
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

    def test_a_view_whose_asset_is_not_on_the_line_as_named_and_a_fork_with_no_fallback_are_refused_before_generation(self):
        parent = self.product("campaign-brief.md")
        self.poll()
        component = f"{PROJECT}/assets/observer.py"
        self.on_line({component: "def observe(): return 2\n"})
        snapshot = self.freeze()
        views = {"stale": {"mode": "assisted-assets", "snapshot": snapshot, "assets": [{"path": component, "sha256": sha(b"def observe(): return 1\n")}]},
                 "forked": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "it worked round 1's guided case of this area only"},
                 "forked-or-fresh": {"mode": "fork", "forkOf": "0f0f0f0f-0000-4000-8000-000000000000", "admissible": "the same", "fallback": "fresh"}}
        self.delegate(parent, "4", [position("alpha", 41, members=[{"assessment": "a", "view": "stale"}]),
                                    position("beta", 42, members=[{"assessment": "b", "view": "forked"}]),
                                    position("gamma", 43, members=[{"assessment": "c", "view": "forked-or-fresh"}])], views=views)
        out = self.hand_off(parent)
        refused = {r["slot"]: r.get("refused") for r in out["released"]}
        self.assertIn(f"{component} is ", refused["alpha--a"])
        self.assertIn("its view cannot be given as declared", refused["alpha--a"])
        self.assertIn("starting a case's session as a fork of a named session is not built", refused["beta--b"])
        self.assertIsNone(refused["gamma--c"])
        self.assertEqual(sorted(e["name"] for e in self.data()["entries"] if e.get("project")), ["pr-up-43-c"], "nothing is generated for a refused member")
        self.drain()
        receipt = self.receipt(parent)
        self.assertEqual(receipt["denominator"]["byOutcome"], {"refused": 2, "reported": 1})
        took = next(m for m in receipt["members"] if m["slot"] == "gamma--c")
        self.assertEqual((took["outcome"]["effective"]["requestedMode"], took["outcome"]["effective"]["mode"]), ("fork", "fresh"))
        self.assertEqual([(x["slot"], x["route"], x["kind"]) for x in receipt["exposures"]], [("gamma--c", "session", "fallback")])
        self.assertIn("without the context of the session 0f0f0f0f", receipt["exposures"][0]["what"])

    def test_two_arms_under_declared_views_each_need_an_assessment_of_their_own(self):
        with self.assertRaisesRegex(rounds.Problem, "works inside the other's folder"):
            rounds.normalized({"parent": "campaign", "round": "4", "decision": "d", "views": {"before": {"mode": "blind"}},
                               "positions": [position("groups", 41, members=[{"arm": "baseline", "view": "before"}, {"assessment": "r4-assisted", "arm": "assisted"}])]})


KAFKA = Path(__file__).resolve().parents[1] / "loops/rounds/apache-kafka-30-pr-project-affinity"


class KafkasCampaignOnStandIns(Views):
    """Increment 5. The queued Kafka brief's own plan (its forecast, as committed), worked by stand-ins: every
    number here is of a simulated schedule. No Kafka session, job or spend is started."""

    def test_the_plan_as_committed_is_five_rounds_of_6_6_6_12_and_12_and_agrees_with_the_briefs_tables(self):
        plan = rounds.forecast(json.loads((KAFKA / "forecast.json").read_text()))
        self.assertEqual((plan["roundSizes"], plan["uniqueComparisons"], plan["firstAttemptMemberships"], plan["pairedComparisons"],
                          plan["evaluatorPhases"], plan["automaticHandoffs"]), ([6, 6, 6, 12, 12], 30, 42, 12, 6, 5))
        brief = (KAFKA.parents[1] / "apache-kafka-30-pr-project-affinity-brief.md").read_text()
        import re
        rows = re.findall(r"^\| (\d) \| \[#(\d+)\]\(https://github\.com/apache/kafka/pull/(\d+)\)", brief, re.M)
        self.assertEqual(len(rows), 30)
        for round_, number, linked in rows:
            self.assertEqual(number, linked)
            self.assertIn(f"https://github.com/apache/kafka/pull/{number}", plan["rounds"][int(round_) - 1]["pullRequests"])
        example = rounds.normalized(json.loads((KAFKA / "round-1.example.json").read_text()))
        self.assertEqual([p["url"] for p in example["positions"]], plan["rounds"][0]["pullRequests"])
        for gone in ("puts this brief back in the queue", "Building that isolation is product work this brief funds", "--reassess KEY"):
            self.assertNotIn(gone, brief, "the hand requeue, the brief's own isolation work and the hand-made second arm are gone")
        for there in ("brief_queue.py delegate", "await-round", "worker_view.py seal", "`exposures`"):
            self.assertIn(there, brief)

    def test_the_whole_campaign_delegates_five_rounds_and_returns_six_times_with_42_memberships_and_matched_costs(self):
        self.enterContext(mock.patch.object(os, "fsync", lambda fd: None))   # 2,600 durable writes of a queue in a temporary folder
        plan = json.loads((KAFKA / "forecast.json").read_text())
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
            more = {"views": {"before": {"mode": "blind", "snapshot": before}, "assisted": {"mode": "assisted-assets", "snapshot": before}}} if paired else {}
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


if __name__ == "__main__":
    unittest.main()
