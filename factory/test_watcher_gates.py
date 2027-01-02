"""Synthetic watcher evidence only. No live repository, reports, grants or dispatcher calls."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import key
from factory.rules import watcher_gates as rules
from factory.services.watcher_gate_fixture import example, oid
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


class Evidence(unittest.TestCase):
    def setUp(self):
        self.x = example()
        self.p, self.f = self.x.proposal, self.x.facts

    def review(self):
        rules.proposal(self.p)
        rules.review(self.p, self.f["members"], self.f["verdict"], self.f["series"])

    def controls(self):
        return rules.controls(self.p, self.f["writer"], self.f["orders"], self.x.now())

    def test_only_a_current_ordinary_handoff_with_exact_scope_can_continue(self):
        self.review()
        for name in ("assignment", "reviewers", "team", "round", "phase", "base", "edition", "repository",
                     "revision", "handoff", "expectedLine", "scope", "generation", "control", "policy", "grant"):
            with self.subTest(name=name), patch.dict(self.p, {name:None}), self.assertRaises(rules.Refusal):
                self.review()
        for who in ("members", "verdict"):
            for name in (*rules.IDENTITY, "head", "seq", "handoffDigest"):
                with self.subTest(who=who, name=name), patch.dict(self.f[who], {name:key("different")}), self.assertRaises(rules.Refusal):
                    self.review()
        for change in (dict(active=False), dict(cancelled=True), dict(kind="setup"), dict(blockers=["open"])):
            with self.subTest(change=change), patch.dict(self.f["members"], change), self.assertRaises(rules.Refusal):
                self.review()

    def test_every_required_reviewer_must_be_present_and_clear(self):
        v = self.f["verdict"]
        first, second = v["responses"]
        for change in (dict(responses=[first]), dict(responses=[first, first]), dict(nextCheck="true"),
                       dict(disposition="withdrawn"), dict(authorized=True), dict(reasons=["pending"])):
            with self.subTest(change=change), patch.dict(v, change), self.assertRaises(rules.Refusal):
                self.review()
        for change in (dict(disposition="conditional"), dict(review=first["review"]), dict(decision=None),
                       dict(blockers=1), dict(blockers=False), dict(reportDigest=""), dict(limitations=-1)):
            with self.subTest(change=change), patch.dict(second, change), self.assertRaises(rules.Refusal):
                self.review()
        self.review()

    def test_a_passed_series_still_has_to_match_the_reviewed_digest_and_range(self):
        for change in (dict(run=key("another")), dict(status="failed"), dict(complete=1), dict(revision=oid(2))):
            with patch.dict(self.f["series"], change), self.assertRaises(rules.Refusal):
                self.review()
        self.f["series"]["revision"] = oid("other")
        self.f["verdict"]["series"] = key(self.f["series"])
        with self.assertRaises(rules.Refusal):
            self.review()

    def test_writer_policy_grant_and_clock_must_all_be_current(self):
        self.assertFalse(self.controls())
        for change in (dict(expectedLine=oid("new")), dict(repository=key("other")[:32]), dict(generation=9),
                       dict(control=oid("new")), dict(policy=key("new")), dict(grant=key("other")),
                       dict(cancelled=True), dict(active=1), dict(validUntil=1000), dict(validFrom=1001)):
            with self.subTest(change=change), patch.dict(self.f["writer"], change), self.assertRaises(rules.Refusal):
                self.controls()

    def test_an_explicit_remote_stop_is_independent_of_a_local_freeze_or_idle_wait(self):
        order = self.f["orders"]
        order["pushStop"] = True
        self.assertTrue(self.controls())
        for change in (dict(freeze=True), dict(localStop=True), dict(complete=False), dict(idleSince=881),
                       dict(superseded=[self.p["edition"]]), dict(never=None), dict(pushStop="false")):
            with self.subTest(change=change), patch.dict(order, change), self.assertRaises(rules.Refusal):
                self.controls()
        order["idleSince"] = 880
        self.assertTrue(self.controls())


class Holds(unittest.TestCase):
    def setUp(self):
        from factory.services.watcher_gate_fixture import hold
        self.x = example()
        self.p, self.f = self.x.proposal, self.x.facts
        self.buried = oid("earlier")
        self.start = hold(self.x, original=self.buried, current=oid("different seat"))

    def history(self):
        from factory.rules import watcher_gate_holds as checks
        return checks.history(self.p, self.f["members"], self.f["writer"]["installed"], self.f["holds"], self.f["history"])

    def test_a_changed_seat_cannot_move_or_hide_the_original_hold(self):
        from factory.rules import watcher_gate_holds as checks
        open_, _ = self.history()
        for rev in (self.p["revision"], self.buried):
            with self.subTest(rev=rev), self.assertRaisesRegex(rules.Refusal, "holds.active"):
                checks.check(self.p, open_, {rev, self.buried}, {self.p["assignment"]})
        checks.check(self.p, open_, {oid("different seat")}, {self.p["assignment"]})
        with self.assertRaisesRegex(rules.Refusal, "holds.active"):
            checks.check(self.p, open_, set(), {self.start["assignment"]})
        with patch.dict(self.start, handoffs=[]):
            checks.check(self.p, open_, {self.p["revision"]}, {self.p["assignment"]})
            with self.assertRaises(rules.Refusal):
                checks.check(dict(self.p, team="birch", round="birch-3"), open_, set(), set())

    def test_only_the_verified_exact_personal_release_settles_a_known_hold(self):
        from factory.rules import watcher_gate_holds as checks
        _, original = self.history()
        self.f["holds"]["stdout"] = "[]"
        with self.assertRaisesRegex(rules.Refusal, "incomplete"):
            self.history()
        doc = dict(format="pairs.dispatch.lift/1", **{k:self.start[k] for k in ("scope","grant","batch","team","round")})
        self.start["release"] = dict(document=doc, actor="Filip", verified=True)
        unresolved, lifted = self.history()
        self.assertFalse(unresolved)
        checks.continuity(original, lifted)
        for field in doc:
            with self.subTest(field=field), patch.dict(doc, {field:"another"}), self.assertRaises(rules.Refusal):
                self.history()
        for change in (dict(actor="manager"), dict(verified=1)):
            with patch.dict(self.start["release"], change), self.assertRaises(rules.Refusal):
                self.history()
        with self.assertRaises(rules.Refusal):
            checks.continuity(original, {})

    def test_a_failed_partial_or_ambiguous_hold_answer_blocks_the_group(self):
        data = self.f["holds"]
        row = data["stdout"][1:-1]
        for change in (dict(exit=False), dict(exit=1), dict(stderr="partial"), dict(installed=key("other")),
                       dict(argv=["dispatch", "holds"]), dict(stdout=""), dict(stdout="[]"), dict(stdout="null"),
                       dict(stdout="["+row+","+row+"]"), dict(stdout='[{"team":"a","team":"b"}]'),
                       dict(stdout=data["stdout"]+" extra"), dict(stdout=data["stdout"].replace("B7", "B8"))):
            with self.subTest(change=change), patch.dict(data, change), self.assertRaises(rules.Refusal) as error:
                self.history()
            self.assertEqual(error.exception.impact, "group")


class History(unittest.TestCase):
    def setUp(self):
        self.x = example()
        self.p, self.f = self.x.proposal, self.x.facts

    def paths(self, path, *, label="ordinary", modes=("100644", "100644"), helper=None):
        from factory.services import watcher_gate_paths as paths
        paths.check(self.p, self.f["writer"], dict(scope=self.p["scope"], allowed=[path],
                    classification={path:label}, helpers={} if helper is None else {path:helper}), {path:{modes}})

    def test_a_reverted_rename_is_present_even_after_the_path_disappears(self):
        from factory.services import watcher_gate_git as objects
        before, tip, mid = self.p["base"], self.p["revision"], oid("middle")
        protected = "nested/CLAUDE.md"
        data = self.f["objects"]
        data["graph"].update({mid:[before], tip:[mid]})
        data["edges"] = {mid:{before:{protected:["000000","100644"]}},
                         tip:{mid:{protected:["100644","000000"]}}}
        added, touched = objects.coverage(self.p, data)
        self.assertEqual(added, {mid,tip})
        self.assertEqual(touched[protected], {("000000","100644"),("100644","000000")})
        with self.assertRaisesRegex(rules.Refusal, "protected"):
            self.paths(protected)
        del data["edges"][mid]
        with self.assertRaisesRegex(rules.Refusal, "coverage"):
            objects.coverage(self.p, data)

    def test_scan_all_ownership_including_rewritten_ancestors_and_wait_pins(self):
        owners, tip = self.f["owners"], self.p["revision"]
        mid, prior = oid("second"), oid("earlier")
        owners[mid] = dict(owners[tip], predecessors=[prior])
        owners[prior] = dict(owners[tip])
        added = {tip,mid}
        all_, people = rules.provenance(self.p, added, owners)
        self.assertEqual(all_, {tip,mid,prior})
        self.assertEqual(people, {self.p["assignment"]})
        for target in (mid, prior):
            for role in ("proof", "job", "campaign", "setup", "unknown"):
                with self.subTest(role=role), patch.dict(owners[target], kind=role), self.assertRaisesRegex(rules.Refusal, "reserved"):
                    rules.provenance(self.p, added, owners)
            for pin in ("never", "wait", "replaced", "heldResults"):
                with patch.dict(self.f["orders"], {pin:[target]}), self.assertRaises(rules.Refusal):
                    rules.exclusions(self.f["orders"], all_)
        del owners[prior]
        with self.assertRaisesRegex(rules.Refusal, "missing"):
            rules.provenance(self.p, added, owners)

    def test_a_move_opens_no_page_or_declaration_to_the_pilot(self):
        from factory.base import layout
        from factory.services import watcher_gate_paths as paths, watcher_runner_checks as checks
        before = ["factory", "lib/tools", "llm-dlc/tools"]    # the list until 2 January 2027
        folders = {*layout.PLANNED, *layout.SPLIT, "verification/projects/made-up"}
        names = {f"{folder}/{name}" for folder in folders if "." not in folder.rpartition("/")[2] for name in ("page.md", "kinds.toml", "example.py")}
        refused = {path: paths.reason(path, {("100644", "100644")}, checks.RUNNER) for name in names for path in layout.places(name)}
        for name in names:
            if refused[name]:
                self.assertEqual([place for place in layout.places(name) if not refused[place]], [], name)
        for place in ("factory/operational/pairs.md", "build/observability/pairs.md", "factory/services/session-events.toml", "build/publication/sessions/session-events.toml"):
            self.assertIsNotNone(paths.reason(place, {("100644", "100644")}, checks.RUNNER), place)
        # Only more is refused than before, and the pilot still takes nothing but pages directly below docs/.
        self.assertLessEqual(set(before), set(checks.RUNNER))
        self.assertEqual({path for path, why in refused.items() if not why and paths.reason(path, {("100644", "100644")}, before)}, set())
        self.assertEqual((checks.ROOTS, checks.DOCUMENT.pattern), (["docs"], r"docs/[a-zA-Z0-9_-]{1,64}\.md"))
        self.assertIsNone(paths.reason("docs/trees.md", {("100644", "100644")}, checks.RUNNER))

    def test_trusted_definitions_cover_new_maintenance_sources_and_the_runner(self):
        from factory.services import writer_service
        self.paths("docs/trees.md")
        for path in ("factory/services/new.py", "llm-dlc/tools/new.sh", "verification/layout.py",
                     "tools/ordinary-runner.py", "lib/tools/guard_preview.py", "engine/python/itl_work.py"):
            with self.subTest(path=path), self.assertRaises(rules.Refusal):
                self.paths(path)
        with (patch.object(writer_service, "FOLDERS", (*writer_service.FOLDERS, "invented")),
              patch.object(writer_service, "source", return_value=True), self.assertRaisesRegex(rules.Refusal, "maintenance")):
            self.paths("invented/new.xyz")
        with (patch.object(writer_service, "REQUIRED", writer_service.REQUIRED | {"another/required.file"}),
              self.assertRaisesRegex(rules.Refusal, "maintenance")):
            self.paths("another/required.file")

    def test_modes_controls_jobs_and_uncertain_labels_need_judgment(self):
        for path in ("A/.claude/local", ".itl/events/extra.toml", "sub/AGENTS.override.md", "settings.toml",
                     "approval-list.json", "tools/grants.txt", "llm-dlc/allowlist.json", "ops/test.service",
                     "verification/jobs/new.json", "verification/readiness/x", "briefs/accepted/a", "hooks/post"):
            with self.subTest(path=path), self.assertRaises(rules.Refusal):
                self.paths(path)
        for mode in ("100755", "120000", "160000"):
            with self.subTest(mode=mode), self.assertRaisesRegex(rules.Refusal, "mode"):
                self.paths("docs/trees.md", modes=("100644",mode))
        with self.assertRaisesRegex(rules.Refusal, "uncertain"):
            self.paths("unknown", label="unclassified")

    def test_only_trusted_generated_resolutions_and_the_cost_inventory_qualify(self):
        self.paths("lib/tests/costs.json", label="generated", helper="costs")
        self.paths("llm-dlc/index.json", label="generated", helper="trace")
        with self.assertRaisesRegex(rules.Refusal, "paths.protected"):
            self.paths("llm-dlc/loops/queue.jsonl", label="generated", helper="journal")
        for path, helper in (("lib/tests/costs.json","journal"), ("verification/findings.md","findings"),
                             ("briefs/work.md","brief")):
            with self.subTest(path=path), self.assertRaisesRegex(rules.Refusal, "resolution"):
                self.paths(path, label="generated", helper=helper)

    def test_a_join_includes_the_actual_result_and_has_exactly_two_expected_parents(self):
        from factory.services import watcher_gate_git as objects
        p, data = self.p, self.f["objects"]
        base, incoming = p["base"], p["revision"]
        p.update(candidate=oid("join"), expectedLine=oid("new line"))
        result, line = p["candidate"], p["expectedLine"]
        data["graph"].update({line:[base], result:[line,incoming]})
        data["edges"][result] = {line:{}, incoming:{}}
        data["combined"]["new.service"] = ["000000","100644"]
        with self.assertRaisesRegex(rules.Refusal, "combined"):
            objects.coverage(p, data)
        data["edges"][result][line] = data["combined"]
        added, touched = objects.coverage(p, data)
        self.assertEqual(added, {result,incoming})
        self.assertIn("new.service", touched)
        with patch.dict(data["graph"], {result:[line,incoming,base]}), self.assertRaises(rules.Refusal):
            objects.coverage(p, data)

    @cost("tool")
    def test_real_git_scan_rejects_a_buried_rename_and_observes_executable_bits(self):
        from factory.services.watcher_gate_lab import Lab
        from factory.services import watcher_gate_git as objects
        lab = self.enterContext(Lab())
        base = lab.commit({"docs/leaf":"one"})
        mid = lab.commit({"docs/AGENTS.md":"one"}, base)
        tip = lab.commit({"docs/leaf":("100755","one")}, mid)
        trial = lab.example(base, tip)
        added, touched = objects.coverage(trial.proposal, trial.facts["objects"])
        journal = subprocess.check_output(["git", "--no-replace-objects", "rev-list", tip, "--not", base],
                                          cwd=lab.root, env=lab.env, timeout=4, text=True)
        self.assertEqual(added, set(journal.split()))
        self.assertEqual(added, {mid,tip})
        self.assertIn("docs/AGENTS.md", touched)
        self.assertIn(("100644","100755"), touched["docs/leaf"])


class Fence(unittest.TestCase):
    def plan(self, x):
        from factory.services.watcher_gates import examine
        plan = examine(x.proposal, x)
        self.assertEqual(plan.report["disposition"], "eligible", plan.report)
        self.assertEqual(plan.report["stage"], "plan")
        self.assertIs(plan.report["authorized"], False)
        return plan

    def refused(self, plan, request, expected=None):
        reason = plan.fence(request)
        self.assertIsInstance(reason, str)
        self.assertTrue(reason)
        self.assertNotEqual(plan.last["disposition"], "eligible")
        if expected:
            self.assertEqual(plan.last["reason"], expected)
        self.assertIs(plan.last["authorized"], False)

    def test_check_the_exact_writer_request_once_and_refresh_every_source(self):
        x = example()
        plan = self.plan(x)
        self.assertIsNone(plan.fence(x.request))
        self.assertEqual(plan.last["stage"], "writer")
        self.assertEqual(plan.last["evidence"], plan.report["evidence"])
        self.assertNotEqual(plan.last["observation"], plan.report["observation"])
        self.assertEqual(plan.last["checkpointing"], "separate")
        for name in x.facts:
            probes = [stamp for kind, stamp in x.reads if kind == name]
            self.assertEqual(len(probes), 2)
            self.assertNotEqual(*probes)
        self.refused(plan, x.request, "plan.unavailable")

    def test_every_actual_writer_field_is_compared_including_a_retry(self):
        for k in example().request:
            x = example()
            plan = self.plan(x)
            del x.request[k]
            with self.subTest(field=k):
                self.refused(plan, x.request, "request.changed")
        for change in (dict(before=oid(7)), dict(tree=oid(5)), dict(phase={}), dict(parents=[]),
                       dict(paths=[]), dict(candidate=oid("other")), dict(predecessor=key("prior"))):
            x = example()
            plan = self.plan(x)
            with self.subTest(change=change):
                self.refused(plan, dict(x.request, **change), "request.changed")

    def test_a_hold_added_after_a_clear_plan_stops_this_attempt_and_the_next(self):
        from factory.services.watcher_gate_fixture import hold
        from factory.services.watcher_gates import examine
        x = example()
        plan = self.plan(x)
        hold(x, original=x.proposal["revision"], current=oid("replacement"))
        self.refused(plan, x.request, "holds.active")
        self.assertEqual(plan.last["violationScope"], "revision")
        retry = examine(x.proposal, x)
        self.assertEqual(retry.report["disposition"], "wait")
        retry.report["disposition"] = "eligible"
        self.refused(retry, x.request, "plan.unavailable")

    def test_an_unrelated_hold_allows_only_proven_independent_work(self):
        from factory.services.watcher_gate_fixture import hold
        x = example()
        hold(x, original=oid("other"), current=x.proposal["revision"])
        plan = self.plan(x)
        self.assertIsNone(plan.fence(x.request))
        plan = self.plan(x)
        x.facts["holds"]["stdout"] = "[]"
        x.facts["history"]["starts"] = []
        self.refused(plan, x.request, "holds.missing-history")
        self.assertEqual(plan.last["violationScope"], "group")

    def test_changed_approval_or_owner_is_refused_even_after_earlier_success(self):
        for name, field, value in (
                ("writer", "generation", 9), ("writer", "grant", key(1)), ("writer", "cancelled", True),
                ("writer", "policy", key(2)), ("writer", "approved", False), ("members", "generation", 8),
                ("members", "cancelled", True), ("members", "head", key(2)), ("orders", "localStop", True),
                ("orders", "freeze", True), ("orders", "idleSince", 999), ("verdict", "nextCheck", False)):
            x = example()
            plan = self.plan(x)
            x.facts[name][field] = value
            with self.subTest(name=name, field=field):
                self.refused(plan, x.request)
        x = example()
        plan = self.plan(x)
        x.facts["orders"]["pushStop"] = True
        self.assertIsNone(plan.fence(x.request))
        self.assertEqual(plan.last["checkpointing"], "blocked")

    def test_missing_or_replayed_observations_and_lost_last_lock_fail_closed(self):
        for name in example().facts:
            x = example()
            plan = self.plan(x)
            del x.facts[name]
            with self.subTest(name=name):
                self.refused(plan, x.request)
        x = example()
        plan = self.plan(x)
        old = x.read("holds", x.reads[-1][1])
        read = x.read
        x.read = lambda k, stamp: old if k == "holds" else read(k, stamp)
        self.refused(plan, x.request, "holds.stale")
        self.assertEqual(plan.last["violationScope"], "group")
        for unreliable in (False, 1, None, "true"):
            x = example()
            plan = self.plan(x)
            x.stable = unreliable
            self.refused(plan, x.request, "evidence.moved")

    def test_integrity_custody_resolution_and_guard_history_each_matter(self):
        for change in (dict(request=key(4)), dict(state="stale"), dict(bindings=[]), dict(custody=[key(6)]),
                       dict(resolutions=False), dict(owners=False), dict(heldLine=False), dict(integrity={})):
            x = example()
            plan = self.plan(x)
            x.facts["preview"].update(change)
            with self.subTest(change=change):
                self.refused(plan, x.request)
        for change in (dict(state="unknown"), dict(history="unknown"), dict(tree=oid("different")),
                       dict(issues=[{}]), dict(strategyIssue="open"), dict(errors=1)):
            x = example()
            plan = self.plan(x)
            x.facts["preview"]["guardAdvice"].update(change)
            with self.subTest(change=change):
                self.refused(plan, x.request, "preview.guards")
            self.assertEqual(plan.last["disposition"], "review")

    def test_a_slow_or_moving_last_capture_is_never_current(self):
        x = example()
        plan = self.plan(x)
        def stall(probe, evidence):
            x.time += 16
            return True
        x.current = stall
        self.refused(plan, x.request, "evidence.expired")
        x = example()
        plan = self.plan(x)
        def move(probe, evidence):
            x.request["tree"] = oid("unexpected")
            return True
        x.current = move
        self.refused(plan, x.request, "request.changed")

    def test_missing_intermediate_path_and_late_cancellation_do_not_match_the_cut(self):
        from factory.services.watcher_gates import examine
        x = example()
        x.facts["objects"]["edges"][x.proposal["revision"]][x.proposal["base"]].clear()
        self.assertEqual(examine(x.proposal, x).report["reason"], "git.combined")
        x = example()
        plan = self.plan(x)
        read = x.read
        def cancelling(name, probe):
            if name == "holds":
                x.facts["writer"]["cancelled"] = True
            return read(name, probe)
        x.read = cancelling
        self.refused(plan, x.request, "evidence.moved")

    def test_the_writer_request_builder_and_the_fixture_agree_before_any_write(self):
        from types import SimpleNamespace
        from factory.landing.commit_writer import Authority
        x = example()
        request = x.request
        class Captured(Exception):
            pass
        def capture(body, parents):
            self.assertEqual(parents, [request["candidate"],request["before"]])
            raise Captured(body)
        writer = SimpleNamespace(
            baseline=lambda: dict(repository=request["repository"],line="develop"), guard_candidate=lambda _:None,
            call=lambda *args: " ".join([request["tree"], *request["parents"]]).encode(),
            changes=lambda old,new: request["paths"], compose=capture)
        with self.assertRaises(Captured) as frozen:
            Authority.request(writer, request["submission"], request["before"], request["candidate"],
                              producer=request["producer"], policy=request["policy"], selection=request["selection"])
        body, = frozen.exception.args
        self.assertEqual(body, request)
        self.assertIsNone(self.plan(x).fence(body))

    def test_a_fresh_retry_still_needs_its_own_second_check(self):
        from factory.services.watcher_gate_fixture import hold
        x = example()
        earlier = self.plan(x)
        old = x.request["attempt"]
        x.request["predecessor"] = old
        x.proposal["attempt"] = x.request["attempt"] = key({k:v for k,v in x.request.items() if k != "attempt"})
        self.refused(earlier, x.request)
        x.facts["request"] = dict(x.request)
        x.facts["preview"]["request"] = key(x.request)
        x.facts["writer"]["subject"] = key(x.proposal)
        retry = self.plan(x)
        hold(x, original=x.proposal["revision"])
        self.refused(retry, x.request, "holds.active")

    def test_an_unknown_or_missing_operator_input_is_never_a_default_no_stop(self):
        from factory.services.watcher_gates import examine
        x = example()
        for field in list(x.facts["orders"]):
            with self.subTest(field=field), patch.dict(x.facts["orders"]):
                del x.facts["orders"][field]
                answer = examine(x.proposal, x).report
                self.assertEqual(answer["violationScope"], "group")
                self.assertIn(field, answer["reason"])
        with patch.dict(x.facts["orders"], unexplained=True):
            self.assertEqual(examine(x.proposal, x).report["disposition"], "blocked")


class ReviewCases(unittest.TestCase):
    def evaluate(self, x):
        from factory.services.watcher_gates import examine
        return examine(x.proposal, x).report

    # guards: esc-23eceecd7227402a855d19c215984d0c
    def test_same_round_display_must_be_in_the_original_inventory(self):
        import json
        from factory.services.watcher_gate_fixture import hold
        x = example()
        old = hold(x, original=oid("old"), current=oid("other"))
        self.assertEqual(self.evaluate(x)["disposition"], "eligible")
        answer = x.facts["holds"]
        row, = json.loads(answer["stdout"])
        row["current"] = old["round"]
        answer["stdout"] = json.dumps([row])
        self.assertEqual(self.evaluate(x)["violationScope"], "group")
        row["revision"] = oid("old")
        answer["stdout"] = json.dumps([row])
        self.assertEqual(self.evaluate(x)["disposition"], "eligible")

    # guards: esc-d3f353393fc248789d7e8f330e5f882d
    def test_an_unreported_helper_overlap_still_requires_judgment(self):
        from factory.services.watcher_gate_git import coverage, helpers
        from factory.services.watcher_gate_fixture import pin
        x = example()
        p, data = x.proposal, x.facts["objects"]
        base, incoming = p["base"], p["revision"]
        p.update(candidate=oid("join"), expectedLine=oid("advanced"))
        line, result = p["expectedLine"], p["candidate"]
        data["graph"].update({line:[base], result:[line,incoming]})
        data["edges"][result] = {line:data["combined"], incoming:{}}
        self.assertIsInstance(coverage(p, data)[1], dict)
        helpers(data)
        for path in ("verification/findings.md", "llm-dlc/loops/queue.jsonl",
                     "briefs/accepted/part.md", "planning/accepted/part.md", "llm-dlc/loops/part.md"):
            with self.subTest(path=path), patch.dict(data, shared=[path]), self.assertRaisesRegex(rules.Refusal, "helper"):
                helpers(data)
            with patch.dict(data, shared=[path]):
                pin(x, data)
                self.assertEqual(self.evaluate(x)["reason"], "git.implicit-helper")

    # guards: esc-e791d7bd9d584a4aac2f438f9e588b57
    def test_ordinary_label_and_submitted_scope_cannot_expand_pilot_paths(self):
        from factory.services import watcher_gate_paths as paths
        x = example()
        def check(path):
            scope = dict(scope=x.proposal["scope"], allowed=[path], classification={path:"ordinary"}, helpers={})
            paths.check(x.proposal, x.facts["writer"], scope, {path:{("000000","100644")}})
        check("docs/trees.md")
        for path in ("briefs/inbox/auto/task.md", "json.py", "examples/tools/json.py", "verification/pipeline.py",
                     "llm-dlc/loops/part.md", "factory/README.md", "verification/README.md", "lib/README.md",
                     "briefs/README.md", "llm-dlc/specification.md", "llm-dlc/finding-confirmation.md",
                     "docs/.mcp.json", ".envrc", ".cargo/config.toml", "docs/.ignore", "unknown/project.md"):
            with self.subTest(path=path), self.assertRaises(rules.Refusal):
                check(path)

    # guards: esc-1f0594a3d967482687b5fe563a419281
    def test_writer_and_pairs_have_independently_pinned_repository_ids(self):
        from factory.services.watcher_gate_fixture import pin
        x = example()
        x.proposal["writerRepository"] = key("other writer")[:32]
        pin(x, x.facts["objects"])
        self.assertNotEqual(x.request["repository"], x.facts["verdict"]["repository"])
        self.assertEqual(self.evaluate(x)["disposition"], "eligible")
        with patch.dict(x.facts["writer"], writerRepository=key("changed")[:32]):
            self.assertNotEqual(self.evaluate(x)["disposition"], "eligible")
        with patch.dict(x.facts["members"], repository=x.request["repository"]):
            self.assertNotEqual(self.evaluate(x)["disposition"], "eligible")

    # guards: esc-bbb7164f0d1d4cd19efbc65e47b96eda
    def test_line_merge_excludes_inherited_paths_but_checks_the_pairs_own_merge(self):
        from factory.services.watcher_gate_git import coverage
        x = example()
        p, data = x.proposal, x.facts["objects"]
        base, child = p["base"], p["revision"]
        added = data["combined"]
        tip, line = oid("merge"), oid("advanced")
        p.update(revision=tip, candidate=tip, expectedLine=line)
        data["graph"].update({line:[base], tip:[child,line]})
        path = "factory/main.py"
        data["edges"][tip] = {child:{path:["100644","100644"]}, line:added}
        self.assertNotIn(path, coverage(p, data)[1])
        added[path] = ["100644","100644"]
        self.assertIn(path, coverage(p, data)[1])
        del added[path]
        data["edges"][child][base][path] = ["100644","000000"]
        self.assertIn(path, coverage(p, data)[1])

    # guards: esc-c15bf25710a94cb88354be4034c1cead
    def test_line_movement_and_prior_inclusion_ask_the_runner_for_different_actions(self):
        x = example()
        x.facts["writer"]["expectedLine"] = oid("new line")
        moved = self.evaluate(x)
        self.assertEqual((moved["owner"],moved["reason"]), ("runner","writer.moved"))
        x = example()
        x.facts["writer"]["expectedLine"] = x.proposal["revision"]
        landed = self.evaluate(x)
        self.assertEqual((landed["owner"],landed["reason"]), ("runner","revision.included"))
        self.assertNotEqual(landed["next"], moved["next"])

    # guards: esc-afed037a93314bc1a464e3b6e2baa608
    @cost("tool")
    def test_the_lab_owns_only_its_disposable_store(self):
        from factory.services.watcher_gate_lab import Lab
        with Lab() as lab:
            root = lab.root
            self.assertTrue((root/"objects").is_dir())
            self.assertEqual(subprocess.check_output(["git", "rev-parse", "--is-bare-repository"],
                                                     env=lab.env, cwd=root, timeout=4), b"true\n")
        self.assertFalse(root.exists())


def invalid(field, value):
    """Keep the wire type and break one fact. Use an invalid type where both Booleans are legal."""
    if type(value) is dict:
        return dict(value, unexpected=True)
    if type(value) is list:
        return [None]
    if type(value) is bool:
        return int(value) if field in ("pushStop", "idleRequired") else not value
    if type(value) is int:
        return 1 if field in ("errors", "blockers", "exit") else -1
    if type(value) is str:
        if value in ("ordinary", "passed", "clear"):
            return {"ordinary":"campaign", "passed":"failed", "clear":"conditional"}[value]
        if rules.digest(value, (32,40,64)):
            return "0"*len(value)
        return "invalid value"
    return "missing"


def variations(row):
    """Yield each modified location and restore it before varying the next one."""
    if type(row) is list:
        for i, entry in enumerate(row):
            for at in variations(entry):
                yield (i, *at)
    if type(row) is dict:
        for k, original in list(row.items()):
            try:
                del row[k]
                yield (k,"absent")
                row[k] = invalid(k, original)
                yield (k,"invalid")
            finally:
                row[k] = original
            for at in variations(original):
                yield (k, *at)


class Sweep(unittest.TestCase):
    """Bound each group separately so every control can stay in the quick selection."""

    def deny(self, *names):
        from factory.services.watcher_gates import examine
        x = example()
        self.assertEqual(examine(x.proposal, x).report["disposition"], "eligible")
        for name in names:
            value = x.proposal if name == "proposal" else x.facts[name]
            for at in variations(value):
                report = examine(x.proposal, x).report
                self.assertNotEqual(report["disposition"], "eligible", (name,at))

    def test_wrong_proposal_fields(self):
        self.deny("proposal")

    def test_wrong_verdict_fields(self):
        self.deny("verdict")

    def test_wrong_roster_or_series_fields(self):
        self.deny("members","series")

    def test_wrong_permission_and_operator_fields(self):
        self.deny("writer","orders")

    def test_wrong_history_and_owner_fields(self):
        self.deny("objects","owners","paths")

    def test_wrong_preview_and_request_fields(self):
        self.deny("preview","request")

    def test_wrong_hold_or_personal_release_fields(self):
        from factory.services.watcher_gate_fixture import hold
        from factory.services.watcher_gates import examine
        x = example()
        start = hold(x, original=oid("unrelated"))
        start["release"] = dict(verified=True, actor="Filip",
                                document=dict(format="pairs.dispatch.lift/1",
                                              **{k:start[k] for k in ("scope","grant","batch","team","round")}))
        x.facts["holds"]["stdout"] = "[]"
        self.assertEqual(examine(x.proposal,x).report["disposition"], "eligible")
        for name in ("history","holds"):
            for at in variations(x.facts[name]):
                report = examine(x.proposal,x).report
                self.assertEqual(report["violationScope"], "group", (name,at))

    def test_receipt_continuity_survives_only_append_or_verified_lift(self):
        from factory.rules import watcher_gate_holds as holds
        from factory.services.watcher_gate_fixture import hold
        x = example()
        start = hold(x, original=oid("unrelated"))
        def snapshot():
            return holds.history(x.proposal, x.facts["members"], x.facts["writer"]["installed"],
                                 x.facts["holds"], x.facts["history"])[1]
        original = snapshot()
        start["handoffs"].append(dict(handoff=key("later"), revision=oid("later")))
        holds.continuity(original, snapshot())
        for field in ("assignment", "scope", "grant", "handoffs"):
            with self.subTest(field=field), patch.dict(start, {field: [] if field=="handoffs" else key("different")}):
                with self.assertRaisesRegex(rules.Refusal, "history-changed"):
                    holds.continuity(original, snapshot())
        start["release"] = dict(verified=True, actor="Filip",
                                document=dict(format="pairs.dispatch.lift/1",
                                              **{k:start[k] for k in ("scope","grant","batch","team","round")}))
        x.facts["holds"]["stdout"] = "[]"
        with self.assertRaisesRegex(rules.Refusal, "history-changed"):
            holds.continuity(snapshot(), original)

    def test_final_capture_rejects_changed_records_even_with_well_formed_ids(self):
        from factory.services.watcher_gates import examine
        for name, field, value in (
            ("members", "handoff", key("other")), ("series", "run", key("other")[:32]),
            ("verdict", "scope", key("other")), ("verdict", "assignment", key("other")),
            ("verdict", "handoffDigest", key("other")), ("writer", "subject", key("other")),
            ("writer", "writerRepository", key("other")[:32]), ("writer", "pilotPaths", ["elsewhere"]),
            ("preview", "request", key("other")), ("preview", "objects", key("other")),
            ("orders", "policy", key("other")), ("paths", "scope", key("other")),
            ("history", "head", key("other")), ("holds", "installed", key("other")),
        ):
            x = example()
            plan = examine(x.proposal, x)
            self.assertEqual(plan.report["disposition"], "eligible")
            x.facts[name][field] = value
            with self.subTest(name=name, field=field):
                self.assertTrue(plan.fence(x.request))

    def test_contradictions_present_before_the_first_plan_cannot_hide_behind_stability(self):
        from factory.services.watcher_gates import examine
        x = example()
        f = x.facts
        preview, writer = f["preview"], f["writer"]
        integrity = preview["integrity"]
        old = preview["custody"]
        self.assertEqual(examine(x.proposal, x).report["disposition"], "eligible")
        for row, changed, reason in (
            (preview, dict(custody=[key("unrelated")]), "preview.custody"),
            (preview, dict(custody=old+old), "preview.custody"),
            (integrity, dict(bindings=2), "preview.bindings"),
            (integrity, dict(bindings=True), "preview.bindings"),
            (integrity, dict(commits=2), "preview.integrity"),
            (integrity, dict(commits=True), "preview.integrity"),
            (writer, dict(scanner=key("another scanner")), "request.objects"),
            (writer, dict(maxAge=True), "writer.scope"),
            (writer, dict(runner=[]), "paths.definitions"),
            (f["history"], dict(seq=f["members"]["seq"]+1), "holds.history"),
            (f["history"], dict(version=True), "holds.history"),
            (f["paths"], dict(allowed=["docs/leaves"]), "paths.outside"),
            (f["paths"], dict(allowed=["docs","docs"]), "paths.definitions"),
            (f["owners"], {oid("extra"):next(iter(f["owners"].values()))}, "owners.unrelated"),
            (f["orders"], dict(idleSince=True), "orders.invalid"),
            (f["orders"], dict(idleFor=True), "orders.invalid"),
            (f["orders"], dict(superseded=[oid("short")]), "orders.editions"),
        ):
            with self.subTest(changed=changed), patch.dict(row, changed):
                result = examine(x.proposal, x).report
                self.assertNotEqual(result["disposition"], "eligible")
                self.assertEqual(result["reason"], reason)
        x.request["policy"] = key("other")
        f["request"] = dict(x.request)
        preview["request"] = key(x.request)
        self.assertEqual(examine(x.proposal, x).report["reason"], "request.objects")

    def test_duplicate_or_disagreeing_originals_in_one_blanket_window(self):
        from factory.services.watcher_gate_fixture import hold
        from factory.services.watcher_gates import examine
        x = example()
        a = hold(x, original=oid("old"))
        b = hold(x, team="cedar", round_name="cedar-2", original=oid("another"))
        self.assertEqual(examine(x.proposal, x).report["disposition"], "eligible")
        for row, change in ((a, dict(grant=key("different"))), (b, dict(scope=key("different"))),
                            (a, dict(assignment=a["assignment"].upper())), (b, dict(handoffs=b["handoffs"]*2)),
                            (x.facts["history"], dict(starts=[a,b,a]))):
            with self.subTest(change=change), patch.dict(row, change):
                self.assertEqual(examine(x.proposal, x).report["violationScope"], "group")

    def test_unexplained_fields_at_each_observation_boundary_are_not_optional(self):
        from factory.services.watcher_gate_fixture import hold
        from factory.services.watcher_gates import examine
        x = example()
        start = hold(x, original=oid("old"))
        f = x.facts
        records = dict(f, proposal=x.proposal, response=f["verdict"]["responses"][0],
                       start=start, original=start["handoffs"][0], owner=f["owners"][x.proposal["revision"]])
        self.assertEqual(examine(x.proposal, x).report["disposition"], "eligible")
        for name, row in records.items():
            with self.subTest(name=name), patch.dict(row, unexplained=True):
                self.assertNotEqual(examine(x.proposal, x).report["disposition"], "eligible")

    # guards: esc-101258195e6c4de2a674c43daddc0b42
    def test_writer_campaign_registry_preserves_ordinary_ownership_checks(self):
        from factory.services.watcher_gate_fixture import pin
        from factory.services.watcher_gates import examine

        def registered(value):
            x = example()
            x.request["selection"]["mode"]["campaigns"] = value
            pin(x, x.facts["objects"])
            return x

        a, b = sorted((key("cedar"), key("pine")))
        for value in ([a], [], [a, b]):
            x = registered(value)
            plan = examine(x.proposal, x)
            self.assertEqual(plan.report["disposition"], "eligible", plan.report["reason"])
            self.assertIsNone(plan.fence(x.request))
            self.assertFalse(plan.last["authorized"])
        x = registered([a])
        x.facts["owners"][x.proposal["revision"]]["kind"] = "campaign"
        self.assertEqual(examine(x.proposal, x).report["reason"], "owners.reserved")
        for value in (None, a, [a, a], [b, a], [oid("short")], [a.upper()], ["0"*64], [{}]):
            with self.subTest(value=value):
                x = registered(value)
                self.assertEqual(examine(x.proposal, x).report["reason"], "request.campaigns")
        x = registered([a])
        plan = examine(x.proposal, x)
        x.request["selection"]["mode"]["campaigns"].append(b)
        x.facts["request"] = x.request
        x.facts["preview"]["request"] = key(x.request)
        self.assertTrue(plan.fence(x.request))
        self.assertEqual(plan.last["reason"], "evidence.changed")

    def test_named_results_still_need_both_scopes_and_no_brief_helper(self):
        from factory.services import watcher_gate_git as git, watcher_gate_paths as paths
        x = example()
        root = "llm-dlc/loops"
        writer = x.facts["writer"]
        def check(name, allowed=root, mode="100644", helper=False):
            path = root + "/" + name
            scope = dict(scope=x.proposal["scope"], allowed=[allowed], classification={path:"ordinary"},
                         helpers={path:"brief"} if helper else {})
            paths.check(x.proposal, writer, scope, {path:{("000000", mode)}})

        report = "trees-results.md"
        with self.assertRaisesRegex(rules.Refusal, "outside-pilot"):
            check(report)
        writer["pilotPaths"] = [root]
        check(report)
        with self.assertRaisesRegex(rules.Refusal, "outside"):
            check(report, allowed="docs")
        with self.assertRaisesRegex(rules.Refusal, "paths.mode"):
            check(report, mode="100755")
        with self.assertRaisesRegex(rules.Refusal, "paths.resolution"):
            check(report, helper=True)
        with self.assertRaisesRegex(rules.Refusal, "git.implicit-helper"):
            git.helpers({"shared":[root + "/" + report]})
        for name in ("domain-prompt-results.md", "domain-prompt-ash-results.md", "trees-setup.md", "trees.md",
                     "sub/trees-results.md", "brief-kinds.json", "queue.jsonl", "queue-journal/one.json",
                     "policy-results.md", "-results.md"):
            with self.subTest(name=name), self.assertRaisesRegex(rules.Refusal, "paths.protected"):
                check(name)
