from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import merge_portfolio
import merge_wave_view as view


class WaveView(unittest.TestCase):
    def test_historical_census_retains_every_registered_repository_and_frontier(self):
        root = view.merge_intake.ROOT
        folder = root / "verification/experiments/merge-intake-hardening"
        request = json.loads((folder / "survey.json").read_bytes())
        initial = json.loads((folder / "first-assessment.json").read_bytes())
        view.check_initial_census(root, request, initial)
        for removed in (["json"], list(request["sources"])):
            with self.subTest(removed=removed):
                cut = deepcopy(initial)
                for name in removed:
                    del cut["repositories"][name]
                with self.assertRaisesRegex(ValueError, "every registered repository"):
                    view.check_initial_census(root, request, cut)
        cut = deepcopy(initial)
        cut["repositories"]["text"]["population"] = 1
        with self.assertRaisesRegex(ValueError, "disagree with the frozen discovery export"):
            view.check_initial_census(root, request, cut)
        cut = deepcopy(initial)
        cut["repositories"]["json"]["frontier"] = initial["repositories"]["text"]["frontier"]
        with self.assertRaisesRegex(ValueError, "frontier differs"):
            view.check_initial_census(root, request, cut)

    def test_rewritten_source_read_requires_the_original_owner_digest_and_empty_run_history(self):
        case = Path("project/assessments/source")
        pins = {"parent": "a" * 40, "fix": "b" * 40}
        member = {"slot": "readme", "operation": "delegate", "assessment": "source", "revisions": pins,
                  "url": "https://github.com/example/sample/pull/1", "mergeIntake": {"subscription": "github:5"}}
        origin = {**member["mergeIntake"], "slot": "readme", "wave": ["sample", "2"]}
        route = {"trees": pins}
        route_sha = view.project_routing.digest(route)
        handoff = {"revisions": pins, "routingSha256": route_sha, "tasks": []}
        plan = {"route": {"kind": "pinned-source"}, "revisions": pins}
        def encoded(value):
            return json.dumps(value).encode()
        report = {"state": "reported", "assessment": "source", "url": member["url"], "revisions": pins, "claims": [],
                  "attempts": [], "routing": route, "sourceEvidence": handoff, "evidenceClass": "pinned-source",
                  "planSha256": view.stamp(encoded(plan))}
        evidence = {"review": str(case / "review.json"), "commit": "old", "reviewSha256": view.stamp(encoded(report))}
        outcome = {"state": "reported", "entry": "original", "newStarts": 0, "evidence": evidence}
        owner = {"case": str(case), "entry": "original", "generation": "generation", "publication": evidence,
                 "sourceReviewSha256": evidence["reviewSha256"], "subscription": "github:5", "newStarts": 0}
        completion = {"name": "original", "action": "transition", "time": "2026-12-10T12:00:05Z",
                      "after": {"state": "done", "generation": "generation", "runs": {}, "done": ["source-handoff", "publish"]}}
        files = {"review.json": report, "handoff.json": handoff, "plan.json": plan, "completion.json": completion,
                 "readme.json": {"existingIntake": owner, "entry": "original", "case": str(case), "pinned": pins,
                                 "mergeIntake": member["mergeIntake"], "admitted": {"at": completion["time"]}},
                 "admission.json": {"case": str(case), "assessment": "source", "generation": "generation",
                                    "handoff": "source-handoff", "newProofJobs": 0, "newSetupTasks": 0,
                                    "routingSha256": route_sha, "planSha256": view.project_routing.digest(plan),
                                    "handoffSha256": view.project_routing.digest(handoff)},
                 "comparison.json": {"before": pins["parent"], "after": pins["fix"], "url": member["url"],
                                     "assessment": "source", "entry": "original", "routingSha256": route_sha,
                                     "mergeIntake": origin, "submittedAt": "2026-12-10T12:00:00Z"}}
        def read(root, revision, path):
            self.assertEqual(revision, "landed")
            return encoded(files[Path(path).name])
        def git(root, command, *args):
            return {"rev-parse": b"tree", "ls-tree": b"2026-12-10", "grep": b"landed:completion.json"}[command]
        def reopen():
            return view.publication(Path("."), "landed", member, outcome, case, origin, rewritten=True)
        self.enterContext(patch.object(view, "blob", side_effect=read))
        self.enterContext(patch.object(view, "git", side_effect=git))
        got = reopen()
        self.assertEqual((got["revision"], got["landedTree"], got["publishedAt"], got["publishedBy"]),
                         ("old", "tree", None, completion["time"]))
        with patch.dict(owner, entry="other"), self.assertRaisesRegex(ValueError, "queue owner"):
            reopen()
        with patch.dict(completion["after"], runs={"domain": "paid"}), self.assertRaisesRegex(ValueError, "completed original"):
            reopen()
        with patch.dict(report, summary="different bytes"), self.assertRaisesRegex(ValueError, "does not match"):
            reopen()

    def test_refused_membership_recovers_only_its_own_published_assessment(self):
        case = Path("example")
        pins = {"parent": "a" * 40, "fix": "b" * 40}
        m = {"slot": "readme", "operation": "delegate", "url": "https://github.com/example/sample/pull/1",
             "assessment": "source", "revisions": pins}
        origin = {"slot": "readme", "wave": ["sample", "1"]}
        report = {"state": "reported", "revisions": pins, "assessment": "source", "url": m["url"],
                  "claims": [{"id": "q", "sides": {
                      "parent": {"kind": "finite original JVM", "formalConclusion": "refuted"},
                      "fix": {"kind": "finite original JVM", "formalConclusion": "open", "checkerBlocker": "first attempt"}}}],
                  "qualifiedQuestions": [{"id": "q", "formal": {
                      "parent": {"status": "refuted", "receipt": "parent.json"},
                      "fix": {"status": "unresolved", "receipt": "fix.json", "firstOperation": "unsupported JDK call"}}}]}
        files = {"comparison.json": {"mergeIntake": origin}, "review.json": report}
        def read(root, revision, path):
            return json.dumps(files[path.name]).encode()
        self.enterContext(patch.object(view, "blob", side_effect=read))
        self.enterContext(patch.object(view, "git", return_value=b"abc 2026-12-10T15:00:00Z"))
        outcome = {"state": "refused"}
        got = view.publication(Path("."), "cut", m, outcome, case, origin)
        self.assertEqual(got["basis"], "same wave's landed review")
        self.assertEqual(outcome["state"], "refused")
        self.assertEqual(got["claims"][0].get("openChecks"), {"fix": "unsupported JDK call"})
        self.assertIsNone(view.publication(Path("."), "cut", m, outcome, case, {"slot": "other"}))
        changed = {**outcome, "evidence": {"review": "example/review.json", "commit": "cut", "reviewSha256": "wrong"}}
        with self.assertRaisesRegex(ValueError, "does not match"):
            view.publication(Path("."), "cut", m, changed, case, origin)
        report["assessment"] = "other"
        with self.assertRaisesRegex(ValueError, "does not match"):
            view.publication(Path("."), "cut", m, outcome, case, origin)

    def test_live_refusal_preserves_the_published_review_and_the_failed_membership(self):
        pins = {"parent": "a"*40, "fix": "b"*40}
        link = {"merge": "merge", "observation": "observation", "enrollment": "enrollment", "comparison": "comparison"}
        member = {"slot": "docs", "operation": "delegate", "mergeIntake": link, "revisions": pins, "assessment": None,
                  "url": "https://github.com/example/sample/pull/1"}
        wave = {"parent": "sample", "round": "1", "watermark": "mark"}
        plan = {"planSha256": "plan"}
        record = {"planSha256": "plan", "slot": "docs", "mergeIntake": link, "admitted": {"at": "2026-12-10T15:00:00Z"},
                  "refused": {"why": "the completed entry keeps its original family"}}
        row = {"identity": "merge", "comparison": "comparison", "observation": "observation", "enrollment": "enrollment",
               "pin": list(pins.values()), "operatingState": "waiting for capacity"}
        state = {"waves": [], "watermark": "mark", "repositories": {"project": {"rows": [row]}}}
        origin = {**link, "wave": ["sample", "1"], "slot": "docs"}
        files = {"wave.json": wave, "declaration.json": plan, "docs.json": record, "comparison.json": {"mergeIntake": origin},
                 "review.json": {"state": "reported", "assessment": None, "revisions": pins, "url": member["url"]}}
        def git(root, command, *args):
            if command == "ls-tree":
                return b"" if Path(args[-1]).name == "results" else b"known"
            return {"rev-parse": b"cut", "merge-base": b"", "show": b"2026-12-10T15:00:00Z",
                    "log": b"published 2026-12-10T14:00:00Z"}[command]
        self.enterContext(patch.object(view, "git", side_effect=git))
        self.enterContext(patch.object(view, "blob", side_effect=lambda root, rev, path: json.dumps(files[Path(path).name]).encode()))
        self.enterContext(patch.object(view, "committed", return_value=wave))
        self.enterContext(patch.object(view.merge_intake, "declaration", return_value=plan))
        self.enterContext(patch.object(view.rounds, "memberships", return_value=[member]))
        view.active_round(Path("."), state, Path("wave.json"), "cut", "sample")
        self.assertEqual((row["operatingState"], row["activeMembership"]["disposition"]), ("published", "refused"))
        self.assertEqual(row["publication"][0]["sha256"], view.stamp(json.dumps(files["review.json"]).encode()))
        other = {**row, "publication": None}
        state["repositories"]["project"]["rows"] = [other]
        files["comparison.json"] = {"mergeIntake": {**origin, "slot": "other"}}
        view.active_round(Path("."), state, Path("wave.json"), "cut", "sample")
        self.assertEqual((other["operatingState"], other["publication"]), ("blocked", None))

    def test_shadow_estimate_prices_the_last_comparable_operation_and_keeps_unmatched_cost_unknown(self):
        def row(identity, disposition, method, total=0):
            return {"identity": identity, "disposition": disposition, "assessment": {"complete": True}, "imports": [],
                    "subjects": [{"method": method, "disposition": "scope" if method == "pinned-source" else "focused"}],
                    "cost": {"settledUsd": total}}
        paid = row("core-call", "ready-for-assessment", "original-jvm", total=100)
        paid["waveHistory"] = [{"state": "reported", "operation": "delegate", "publication": {"callerReadbacks": ["x"]},
                                "phases": [{"run": "one", "usage": {"actualUsd": 8}}]}]
        source = row("core-source", "ready-for-assessment", "pinned-source")
        source["waveHistory"] = [{"state": "reported", "operation": "delegate", "publication": {"sourceOwner": {"newStarts": 0}}, "phases": []}]
        shadow = {"rows": [row("s1", "shadow", "original-jvm"), row("s2", "shadow", "pinned-source"),
                           row("s3", "shadow", "controlled-schedule")]}
        repos = {"core": {"rows": [paid, source]}, "other": shadow}
        merge_portfolio.shadow_costs(repos)
        estimate = shadow["shadowEstimate"]
        self.assertEqual((estimate["rows"], estimate["pricedRows"], estimate["conditionalSubtotalUsd"], estimate["actualUsd"]), (3, 2, 8, 0))
        self.assertIsNone(estimate["routes"]["controlled-schedule"]["conditionalUsd"])
        paid["waveHistory"][0]["phases"][0]["usage"]["unknownTurns"] = 1
        merge_portfolio.shadow_costs(repos)
        self.assertEqual(shadow["shadowEstimate"]["pricedRows"], 1)

    def test_population_yield_keeps_imported_strict_grades_withheld_and_counts_a_reassessment_once(self):
        imported = {"state": "imported", "claims": [{"sides": {"parent": "open", "fix": "formal proof"}}]}
        checked = {"publication": {"claims": [{"id": "q", "sides": dict.fromkeys(("parent", "fix"), "finite original JVM")}]}}
        repo = {"eligibleCandidates": 2, "rows": [
            {"identity": "first", "imports": [imported]}, {"identity": "second", "imports": [], "waveHistory": [checked, checked]}]}
        counts = view.yield_counts(repo, include_imports=True)
        self.assertEqual(counts["allMerges"], 2)
        self.assertEqual(counts["pairedFormalPRs"], 0)
        self.assertEqual(counts["claims"]["finiteOnly"], 1)
        self.assertEqual(counts["sides"]["fix"]["withheld pending recheck"], 1)
        self.assertEqual(view.yield_counts(repo, include_imports=False)["claims"]["open"], 0)
        claim = checked["publication"]["claims"][0]
        claim.update(verdict="open", openChecks={"fix": "qualify the checker candidate independently"})
        counts = view.yield_counts(repo, include_imports=False)
        self.assertEqual((counts["claims"]["finiteOnly"], counts["claims"]["open"]), (1, 1))
        self.assertEqual(counts["openChecksByRevision"], {"parent": 0, "fix": 1})
        claim["formal"] = {"parent": {"status": "refuted", "receipt": "parent.json"},
                           "fix": {"status": "established", "bounds": {"unwind": 32}, "receipt": "fix.json"}}
        claim["role"] = "Formal obligation"
        counts = view.yield_counts(repo, include_imports=False)
        self.assertEqual((counts["fixSideProofPRs"], counts["pairedFormalPRs"]), (1, 0))
        self.assertEqual((counts["claims"]["boundedFormal"], counts["claims"]["finiteOnly"]), (1, 0))
        claim["role"] = "Control"
        self.assertEqual(view.yield_counts(repo, include_imports=False)["fixSideProofPRs"], 0)
        del claim["formal"]
        del claim["verdict"], claim["openChecks"]
        checked["publication"]["claims"][0]["sides"].pop("fix")
        counts = view.yield_counts(repo, include_imports=False)["claims"]
        self.assertEqual((counts["open"], counts["finiteOnly"]), (1, 0))

    def test_cost_counts_shared_executions_once_and_keeps_unknown_turns_separate(self):
        one = {"run": "first", "actualUsd": 1.25, "turns": 2, "unknownTurns": 1}
        other = {"run": "second", "reservedUsd": 7, "unpriced": True}
        got = view.cost([one, one, other])
        self.assertEqual((got["executions"], got["actualUsd"], got["reservedUsd"]), (2, 1.25, 7))
        self.assertEqual((got["turns"], got["unknownTurns"], got["unpricedExecutions"]), (2, 1, 1))

    def test_policy_hold_settles_the_row_and_clears_its_retry_backlog(self):
        row = {"operatingState": "blocked", "firstBlocker": {"stage": "setup"}, "backlog": {"owner": "watcher"},
               "mergeToReceiptSeconds": 1}
        outcome = {"policy": "provider-filter-stop", "stage": "domain", "why": "provider stopped the domain phase"}
        view.policy_hold(row, outcome)
        merge_portfolio.timing_and_backlog({"rows": [row]}, "now", view.seconds)
        self.assertEqual(row["operatingState"], "held-by-policy")
        self.assertEqual(row["policyHold"], {"policy": outcome["policy"], "stage": "domain", "reason": outcome["why"]})
        self.assertEqual(row["nextAction"], view.rounds.POLICY_NOTE)
        self.assertIsNone(row["firstBlocker"])
        self.assertNotIn("backlog", row)

    def test_multi_arm_wave_view_retains_each_slot_publication_and_effort(self):
        pins = {"parent": "a" * 40, "fix": "b" * 40}
        link = {"merge": "merge", "observation": "observation", "enrollment": "enrollment", "comparison": "comparison"}
        m1 = {"slot": "pr1--adaptive", "operation": "delegate", "mergeIntake": link, "revisions": pins,
              "assessment": "adaptive", "url": "https://github.com/example/sample/pull/1",
              "settings": {"domain": {"effort": "low"}}}
        m2 = {"slot": "pr1--fixed", "operation": "delegate", "mergeIntake": link, "revisions": pins,
              "assessment": "fixed", "url": "https://github.com/example/sample/pull/1",
              "settings": {"domain": {"effort": "max"}}}
        wave = {"parent": "sample", "round": "1", "watermark": "mark"}
        plan = {"planSha256": "plan"}
        r1 = {"planSha256": "plan", "slot": m1["slot"], "mergeIntake": link, "admitted": {"at": "2026-12-12T10:00:00Z"},
              "case": "c1", "entry": "e1"}
        r2 = {"planSha256": "plan", "slot": m2["slot"], "mergeIntake": link, "admitted": {"at": "2026-12-12T10:01:00Z"},
              "case": "c2", "entry": "e2"}
        row = {"identity": "merge", "comparison": "comparison", "observation": "observation", "enrollment": "enrollment",
               "pin": list(pins.values()), "operatingState": "waiting for capacity", "attempts": []}
        state = {"waves": [], "watermark": "mark", "repositories": {"project": {"rows": [row]}}}
        files = {
            "wave.json": wave,
            "pr1--adaptive.json": r1, "pr1--fixed.json": r2, "declaration.json": plan,
            "c1/comparison.json": {"before": pins["parent"], "after": pins["fix"], "url": m1["url"], "assessment": "adaptive",
                                   "submittedAt": "2026-12-12T10:00:00Z", "mergeIntake": {**link, "wave": ["sample", "1"], "slot": m1["slot"]}},
            "c2/comparison.json": {"before": pins["parent"], "after": pins["fix"], "url": m2["url"], "assessment": "fixed",
                                   "submittedAt": "2026-12-12T10:01:00Z", "mergeIntake": {**link, "wave": ["sample", "1"], "slot": m2["slot"]}},
        }
        def git(root, command, *args):
            if command == "ls-tree":
                name = str(args[-1])
                return b"" if name.endswith("results") or name.endswith("review.json") else b"known"
            return {"rev-parse": b"cut", "merge-base": b"", "show": b"2026-12-12T10:05:00Z"}[command]
        def read_blob(root, rev, path):
            s = str(path)
            return json.dumps(files.get(s) or files[Path(s).name]).encode()
        self.enterContext(patch.object(view, "git", side_effect=git))
        self.enterContext(patch.object(view, "blob", side_effect=read_blob))
        self.enterContext(patch.object(view, "committed", return_value=wave))
        self.enterContext(patch.object(view, "queue_events", return_value=[]))
        self.enterContext(patch.object(view.merge_intake, "declaration", return_value=plan))
        self.enterContext(patch.object(view.rounds, "memberships", return_value=[m1, m2]))
        view.active_round(Path("."), state, Path("wave.json"), "cut", "sample")
        self.assertEqual(set(row["activeMemberships"].keys()), {"pr1--adaptive", "pr1--fixed"})
