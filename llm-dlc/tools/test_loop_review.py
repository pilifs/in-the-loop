"""A job's complete observed path, a changed request and a bad disclosure."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from loop_review import implementation, outbox, page, path_graph, session_worker
from loop_review import branch, bundle, capture, digest, edits, encode, engine, files, observation, phases, recheck, rules
from loop_review import admission, admissions, downstream, session_capture, session_case, session_replay as sessions, workers
from test_viewer_snapshot_jobs import fixture


def original_budget(_, purpose, estimate, explicit, ceiling):
    """Fix the fixture's budget independently of the policy currently under review."""
    return rules.job_limit(estimate, {} if explicit is None else {"timeout": explicit}, ceiling)


def history():
    spec = dict(run="unpublished command")
    progress = rules.StepProgress(400, 900, 30)
    progress.stop(405, lambda: (4, 100))
    tree = fixture(spec={"submitted": {"run": "single-experiment"}, "steps": [spec]},
                   receipt=dict(estimate={"durationSeconds": 100}, limits={"timeoutSeconds": 400},
                                runner={"maxTimeoutSeconds": 900, "stallWindowSeconds": 30},
                                steps=[dict(spec, index=1, timeoutSeconds=400, wallSeconds=410,
                                            timeoutJournal=progress.journal(), overranTimeout=True,
                                            stoppedFor=None, status="passed")],
                                usage={"durationOfEstimate": 4.1}, attention=["took 410s, 4.1× the estimate"]))
    tree.sha = "a" * 40
    for i, event in enumerate([dict(action="add"), dict(action="start", run="experiment"),
                               dict(action="set", definitionSha256="f" * 64)]):
        data = encode(dict(event, name="sample", time=f"2026-12-10T01:02:0{i}Z"))
        tree[f"llm-dlc/loops/queue-journal/2026-12-10/20261210T01020{i}.000000Z-{digest(data)[:12]}.json"] = data
    return capture.capture(tree)


class Review(unittest.TestCase):
    def test_budget_blocks_the_entire_measurement_before_a_fresh_publisher_decision(self):
        from loop_review import consequences, finite_paths

        nodes = {"job/base": dict(kind="job", gap=None, needs=[], status="passed", wall=3),
                 "job/read": dict(kind="job", gap=None, needs=["job/base"], status="passed", wall=4)}
        choice = dict(changed={"job/base": {}}, states=["blocked"])
        graph = dict(nodes=nodes, selected="pick", choices=dict(pick=choice), questionsTotal=2)
        reading = dict(case="pr", gap=None, needs=["job/read"], verdict="established", reviewSha256="a"*64)
        joined = [dict(reading, id="registry", linked=None, proposed="established"),
                  dict(reading, id="detector", linked=0, proposed="open")]
        job = dict(id="base", before=dict(timeout=40), after=dict(timeout=20),
                   recordedRequest="old", candidateRequest="new")
        rows, requests, extra = finite_paths.trace(graph, joined, path_graph.order(nodes), [job])
        self.assertEqual((requests[0]["users"], extra), ([0, 1], [0]))
        worker = dict(pathsSha256="b"*64, additional=extra)
        rule = dict(comparisonSha256="c"*64)
        scope = finite_paths.expansion(worker, rule, rows, None)
        with self.assertRaisesRegex(ValueError, "expanded worker scope"):
            finite_paths.expansion(worker, rule, rows, dict(scope, additional=[]))
        finite_paths.expansion(worker, rule, rows, scope)
        self.assertFalse(worker["additional"])

        def view(fresh):
            return consequences._view(rows, [dict(indices=[0, 1])], 1, budget=True, publisher=True, fresh=fresh)

        self.assertEqual(view(None)["verdicts"], [None, None])
        self.assertEqual(view({1: dict(verdict="open")})["outcomes"], [None])
        checked = view({1: dict(verdict="open"), 0: dict(verdict="established")})
        self.assertEqual(checked["outcomes"], ["partial"])
        self.assertEqual(checked["states"], ["preserved", "intended"])

    def test_matching_an_experiment_checks_the_step_even_with_an_identical_job_limit(self):
        from types import SimpleNamespace
        from loop_review import finite_match, impact

        fact, = history()["jobs"]
        row = engine.compare(fact, dict(engine.DEFAULT, multiplier=2, allow=["all"]), engine.baseline(fact))
        old = dict(row, steps=[dict(s) for s in row["steps"]])
        for side, key in (("before", "recordedRequest"), ("after", "candidateRequest")):
            old[key] = impact._request(fact, row[side]["timeout"], [[1, float(row["steps"][0][side])]])
        graph = dict(historySha256="a"*64, evidenceSha256="b"*64)
        link = dict(bundleSha256="c"*64)
        pick = SimpleNamespace(graph=graph, origin=dict(pickSha256="d"*64), select=lambda *_: (row, link))
        source = SimpleNamespace(graph=graph, origin=dict(number=1), select=lambda *_: (old, link))
        self.assertNotEqual(old["candidateRequest"], row["candidateRequest"])
        context = finite_match.context(pick, fact["id"])
        self.assertEqual(context, finite_match.context(source, fact["id"]))
        old["steps"][0]["after"] = 90.0
        with self.assertRaisesRegex(ValueError, "native encoding"):
            finite_match.context(source, fact["id"])
        old["candidateRequest"] = impact._request(fact, row["after"]["timeout"], [[1, 90.0]])
        self.assertNotEqual(context, finite_match.context(source, fact["id"]))
        row["steps"][0]["after"] = 90.0
        with self.assertRaisesRegex(ValueError, "step limit"):
            finite_match.context(pick, fact["id"])

    def test_budget_pick_keeps_unlinked_peers_and_separates_replacements(self):
        from types import SimpleNamespace
        from loop_review import finite_forks, paths, precision

        h = history()
        keys = ("first", "other", "peer", "replacement")
        h["jobs"] = [dict(h["jobs"][0], id=k, steps=[]) for k in keys]
        sha = digest(encode(h))
        intent = files.receipt(files.review(h, sha, dict(engine.DEFAULT, multiplier=2, allow=["all"])))
        gates = {k: dict(supersedes="first" if k in ("peer", "replacement") else None) for k in keys}
        nodes = {"job/" + k: dict(kind="job", needs=[], wall=1, status="passed", gap=None, purpose="legacy",
                                  before=400, inputs=[dict(key="b" if k == "other" else "a")]) for k in keys}
        questions = [dict(case="a/b/owner/project/123", id=k, needs=["job/" + k], verdict="established")
                     for k in ("replacement", "first", "other")]
        graph = dict(nodes=nodes, questions=questions, questionsTotal=3, branch=None)
        with mock.patch("loop_review.path_graph.graph", return_value=(graph, {})):
            study = paths.Scope(h, sha, {}, "d" * 64, intent, None)
            report, _ = study.minimum([0], "questions")
        parent = SimpleNamespace(summary=dict(scoped=True, complete=True, ok=False, scope="all", transcriptSha256="e"*64),
                                 cases=[(None, SimpleNamespace(study=study, target=report))],
                                 plan=dict(page=dict(inputs=dict(gates=gates))))
        planner = precision.Planner(parent)
        offers = planner.offers([0])["options"]
        self.assertEqual(offers["estimate"]["added"], [1, 2])
        self.assertEqual(offers["job"]["jobs"], ["replacement"])
        pick = offers["prepared"]
        self.assertEqual(pick["jobs"], ["peer", "replacement"])
        self.assertEqual(planner.replay(pick).paths["choices"]["picked"]["states"], ["blocked", "available", "available"])
        with self.assertRaisesRegex(ValueError, "minimum"):
            planner.replay(dict(pick, jobs=["replacement"]))

        # A resource check depends on either of two groups we could change.
        # Keeping the first question rules out the smaller group.
        joined = [dict(q, linked=i) for i, q in enumerate(questions)]
        joined.append(dict(questions[0], id="resource", linked=None, needs=["job/replacement", "job/first"]))
        joined.append(dict(questions[0], id="control", linked=None, needs=["job/first"]))
        menu = finite_forks.Menu(planner, joined, [dict(indices=[0, 1]), dict(indices=[2])])
        free = menu.offers(3, [])
        self.assertEqual(free["options"]["prepared"]["reached"], [0, 3])
        self.assertEqual(free["unavoidable"]["prepared"], [])
        kept = menu.offers(3, [0])
        self.assertIsNone(kept["options"]["estimate"])
        alternative = kept["options"]["prepared"]
        self.assertEqual(alternative["reached"], [1, 3, 4])
        self.assertEqual(menu.replay(alternative).paths["choices"]["picked"]["scope"]["intended"], [1])
        with self.assertRaisesRegex(ValueError, "full budget choice"):
            menu.replay(dict(alternative, keep=[]))

        joint = menu.plans([0, 1, 3], "prepared", [])["outcomes"]
        self.assertEqual(joint["jobs"], ["first", "peer", "replacement"])
        self.assertEqual(joint["affectedPrimary"], [0])
        self.assertEqual(menu.replay(joint).paths["choices"]["picked"]["scope"]["intended"], [0, 1])
        with self.assertRaisesRegex(ValueError, "full budget choice"):
            menu.replay(dict(joint, affectedPrimary=[]))
        self.assertEqual(menu.plans([1, 3], "estimate", [0]), dict(unreachable=[1, 3]))

        # Changing the direct measurement can recover all three of its questions.
        # If another selected group changes an input too, the resource stays blocked.
        for i in (1, 3, 4):
            joined[i]["job"] = "first"
        support = {}
        plans = menu.plans([3], "prepared", [], assume=[1, 3, 4], support=support)
        self.assertEqual(plans["questions"]["jobs"], ["peer", "replacement"])
        self.assertEqual(plans["evidence"]["jobs"], ["first"])
        self.assertEqual(support["evidence"]["recovered"], [1, 3, 4])
        with self.assertRaisesRegex(ValueError, "full budget choice"):
            menu.replay(plans["evidence"], assume=[1, 4])
        menu.plans([0, 1, 3], "prepared", [], assume=[1, 3, 4], support=support)
        self.assertEqual(support["evidence"], dict(unanswered=[0, 3], missingPrimary=[0], recovered=[1, 4]))

    def test_minimum_counts_requests_and_protects_inputs_to_passes(self):
        from loop_review import question_scope, scope_minimum

        # Choosing a single guard can cost more requests than choosing two.
        choices = {0: {0, 1}, 1: {0}, 2: {1}, 3: {0, 1}}
        self.assertEqual(scope_minimum.cover(choices, [4, 1, 2, 4]), (1, 2))
        self.assertEqual(scope_minimum.cover(choices, [3, 1, 2, 3]), (0,))
        # A single question reached twice still counts only once outside the target.
        extra = {0: {2, 3}, 1: {4}, 2: {4}, 3: {5, 6}}
        self.assertEqual(scope_minimum.cover(choices, [1, 2, 2, 1], extra=extra), (1, 2))
        # A larger footprint can protect a PR. Count a shared outcome only once.
        extra = {0: {2}, 1: {3}, 2: {4}, 3: {5, 6}}
        self.assertEqual(scope_minimum.cover(choices, [1, 2, 2, 1], extra=extra), (0,))
        priorities = {0: {0, 1}, 1: {0}, 2: {0}, 3: {1, 2}}
        self.assertEqual(scope_minimum.cover(choices, [1, 2, 2, 1], extra=extra, outcomes=priorities), (1, 2))
        groups = [dict(purpose="test", estimate=n, jobs=[k]) for n, k in enumerate(("job/a", "job/b", "job/c"))]
        scope = dict(target=[0, 1], groups=groups,
                     users={"job/a": [0], "job/b": [1], "job/c": [0], "phase/p": [1]})
        wide = question_scope.ExactRule(engine.DEFAULT, {"test": [0, 1, 2]})
        graph = {"job/a": dict(needs=[]), "job/pass": dict(needs=["job/a"])}
        clocks = ({}, ["b"], ["pass"], 0)
        with mock.patch.object(scope_minimum.stall_fit, "clocks", return_value=clocks):
            # a is cheaper by tie-break, but would invalidate an upstream input to a protected pass.
            # The phase edit already reaches question 1, so b is needed only for its failure window.
            self.assertEqual(scope_minimum.select(scope, graph, path_graph.order(graph), {}, wide, "questions"), {"test": [2]})
            self.assertEqual(scope_minimum.select(scope, graph, path_graph.order(graph), {}, wide, "stalls"), {"test": [1, 2]})
            self.assertTrue(scope["minimum"]["exact"])
            graph["phase/p"] = dict(needs=[])
            graph["job/pass"]["needs"].append("phase/p")
            scope_minimum.select(scope, graph, path_graph.order(graph), {}, wide, "stalls")
            self.assertFalse(scope["minimum"]["exact"])

    def test_witnessed_rule_can_match_every_call_and_miss_a_question(self):
        from loop_review import exchange, paths, proposal, review_reference, scope_exchange, scope_review

        h = history()
        sha = digest(encode(h))
        data = dict(proof=dict(historySha256=sha))
        intent = files.receipt(files.review(h, sha, dict(engine.DEFAULT, multiplier=2, allow=["all"])))
        # Two published observations require the same measurement. No estimate guard can isolate one.
        questions = [dict(case="a/b/owner/project/123", id=k, needs=["job/one"], verdict="established")
                     for k in ("first", "second")]
        graph = dict(nodes={"job/one": dict(kind="job", needs=[], wall=1, status="passed", gap=None)},
                     questions=questions, questionsTotal=2, branch=None)
        with mock.patch("loop_review.path_graph.graph", return_value=(graph, {})), tempfile.TemporaryDirectory() as tmp:
            study = paths.Scope(h, sha, data, digest(encode(data)), intent, None)
            report, rule = study.select(selectors=["owner/project#123@-:first"], selected="rule")
            page = scope_exchange.render(h, data, report, digest(encode(report)), None)
            scope = report["scope"]["proposal"]
            candidate, _ = proposal.build(dict(choices=rule.source().decode(), rules=proposal._source(rules).decode()))
            plan = dict(page=dict(schema=scope_exchange.SCHEMA, history=h, inputs=data, scope=scope, answers=None),
                        pageSha256=digest(page), scope=scope, candidates=[candidate])
            cases, _ = scope_review.prepare(plan)
            path = Path(tmp) / "signed"
            with exchange.journal(path, scope_review.FRAME) as (pin, publish):
                publish(plan)

                def respond(program, attempt, q):
                    answers = dict(implementation.answer(q), code=attempt["code"])
                    result = dict(status="returned", exit=0, answers=answers, elapsedNs=1)
                    publish(result)
                    return result

                with mock.patch("runner_time.budget", original_budget), mock.patch("runner_time.warning", lambda _, p, r: rules.warn(r)):
                    proposal.attempts(cases, publish, respond)
            raw = path.read_bytes()
            # Share the evidence once. Restoring even a failed review must keep every signed byte.
            basis = Path(tmp) / "jobs", Path(tmp) / "dependencies"
            files.save(basis[0], h)
            files.save(basis[1], data)
            ref = review_reference.detach(raw)
            self.assertNotIn(encode(h), ref)
            self.assertNotIn(encode(data), ref)
            rebuilt = review_reference.restore(ref, basis, digest(raw))
            self.assertEqual(rebuilt, raw)
            embedded = [files.Embedded(files.frame(doc)) for doc in (h, data)]
            self.assertEqual(review_reference.restore(ref, embedded, digest(raw)), raw)
            with self.assertRaisesRegex(ValueError, "journal digest"):
                review_reference.restore(ref.splitlines(keepends=True)[0], basis, digest(raw))
            with self.assertRaisesRegex(ValueError, "supplied pin"):
                review_reference.restore(ref, basis[::-1], digest(raw))
            summary, shown, _ = proposal.inspect(rebuilt, fingerprint=pin, page_sha=digest(page), scope=scope)
            attempt, = summary["attempts"]
            self.assertEqual(attempt["reportSha256"], digest(encode(shown)))
            self.assertEqual(attempt["pathsSha256"], digest(encode(shown["paths"])))
            source = {k: v for k, v in shown.items() if k != "paths"}
            self.assertEqual(shown["paths"]["sourceReportSha256"], digest(encode(source)))
            self.assertEqual((attempt["controls"], attempt["drift"], attempt["missedQuestions"]), (0, 0, 1))
            self.assertFalse(summary["ok"])
            from loop_review import scope_forks
            trials = scope_forks.Trials(cases[0][1])
            # This recorded pass was exposed to a stall. Expanding the question
            # scope cannot authorize losing the pass under the minimum objective.
            protected = trials.request(dict(target=[0], minimize="questions", suggest=True))
            self.assertEqual(protected["suggestion"]["unreachable"], [0])
            full = trials.request(dict(target=[0, 1], audit=True))
            self.assertTrue(full["exact"])
            self.assertEqual(full["questions"]["intended"], [0, 1])
            self.assertEqual(trials.request(dict(target=[0]))["scope"], scope)
            with self.assertRaisesRegex(ValueError, "another selection"):
                proposal.inspect(raw, fingerprint=pin, scope=dict(scope, target=[1]))

    def test_reopening_one_question_can_require_changing_an_indistinguishable_request(self):
        from loop_review import path_graph, question_scope

        # A shared input blocks both questions, even when the first has its own changed worker too.
        nodes = {"job/shared": dict(needs=[]), "job/a": dict(needs=["job/shared"]), "job/b": dict(needs=[])}
        questions = [dict(case="one", needs=["job/a"]), dict(case="two", needs=["job/b", "job/shared"])]
        users = question_scope.consumers(nodes, path_graph.order(nodes), questions, nodes)
        self.assertEqual(users, {"job/a": [0], "job/b": [1], "job/shared": [0, 1]})
        scope = dict(users=users, target=[0], surprises=[], groups=[
            dict(purpose="test", estimate=600, jobs=["job/a", "job/b"], protected=[]),
            dict(purpose="test", estimate=900, jobs=["job/shared"], protected=[])])
        policy = dict(engine.DEFAULT, multiplier=2, allow=["test"])
        jobs, rule = question_scope.narrow(scope, policy)
        self.assertEqual(jobs["keepJobs"], ["b", "shared"])
        self.assertFalse(rule.bands)
        self.assertEqual([(c["scoped"], c["rule"]) for c in question_scope.cases(questions, scope)],
                         [(True, False), (True, False)])
        scope["target"].append(1)
        scope["groups"][1]["protected"].append("job/exempt")
        _, rule = question_scope.narrow(scope, policy)
        self.assertEqual(rule.bands, {"test": [600]})
        self.assertIs(rule.terms(dict(purpose="test", estimate=600.0)), rule.policy)
        self.assertIs(rule.terms(dict(purpose="test", estimate=601)), engine.DEFAULT)
        # A fixed change can reach publication despite a protected worker.
        users["phase/edited"] = [0, 1]
        self.assertFalse(any(c["scoped"] for c in question_scope.cases(questions, scope)))

    def test_new_question_can_depend_only_on_an_earlier_change(self):
        from loop_review import stall_transfer

        nodes = {"old": dict(id="old", needs=[]), "new": dict(id="new", needs=["old"]),
                 "consumer": dict(id="consumer", needs=["old"]), "other": dict(id="other", needs=[])}
        questions = [dict(needs=[key]) for key in ("consumer", "new", "other")]
        groups = stall_transfer.origins(nodes, questions, {"old", "new", "other"}, {"consumer", "new", "other"})
        self.assertEqual(groups, dict(oldOnly=[0], both=[1], newOnly=[2]))
        with self.assertRaisesRegex(ValueError, "widen"):
            stall_transfer.contained({"test": [100, 200]}, {"test": [100, 201]})

        # The more precise edge must still lead to the same submitting phase.
        graph = {"job": dict(kind="job", needs=["leg", "input"], gap=None),
                 "leg": dict(kind="leg", run="a"), "input": dict(kind="job")}
        old = dict(needs=["phase/a", "input"], gap=None)
        self.assertTrue(stall_transfer._kept(graph, "job", old, True))
        graph["leg"]["run"] = "b"
        self.assertFalse(stall_transfer._kept(graph, "job", old, True))

    def test_fit_separates_guarded_estimates_and_verifies_the_range_edges(self):
        from loop_review import stall_fit

        # Two targets on either side of an estimate needed by a published
        # question. An unrelated job at that estimate must stay put too.
        rows = [dict(id=str(i), open=True, evidence=dict(estimate=n, purpose="test"))
                for i, n in enumerate((100, 150, 200, 200.0, 250, 250, 310))]
        fit = dict(targets=["1", "4"], required=["2"], exceptions=[], outside=[])
        options = stall_fit.intervals(rows, fit)
        self.assertEqual(options, dict(purposes={}, focused={"test": [150, 150]}, wide={"test": [250, 310]}))
        fit["exceptions"] = ["5"]
        self.assertEqual(stall_fit.intervals(rows, fit)["wide"], {"test": [100, 150]})
        rule = stall_fit.Rule(dict(engine.DEFAULT, allow=["test"], multiplier=1), options["wide"])
        # A one-ULP widening can agree on every historical job.
        import math
        checks = {k[2]: v for k, v in rule.controls() if k[0:2] == ("budget", "test") and k[3:] == (None, 86400)}
        self.assertEqual(checks[250], 300)
        self.assertGreater(checks[math.nextafter(250, 0)], 900)
        self.assertEqual(checks[310], 310)
        self.assertGreater(checks[math.nextafter(310, math.inf)], 1200)

    def test_resolution_can_block_a_question_through_two_unchanged_inputs(self):
        from loop_review import path_graph

        ready = "2026-12-03T12:00:00Z"
        facts = dict(build=dict(startedAt=ready),
                     resolve=dict(purpose="resolve", status="passed", startedAt="2026-12-03T11:59:00Z",
                                  finishedAt="2026-12-03T12:01:00Z"))
        link = dict(resolver="resolve", key="a"*64, bundleSha256="b"*64, outputSha256="c"*64,
                    basis="output", receiptAt=ready, gap=None)
        inputs = dict(gates={"build": dict(readiness=1)}, supply=dict(consumers=[dict(job="build", inputs=[link])]))
        nodes = {k: dict(kind="job", needs=[], gap=None, receiptSha256="d"*64, status="passed", wall=1)
                 for k in ("job/build", "job/resolve", "job/check")}
        # The bundle is available while the resolution is still reporting its own success.
        self.assertEqual(path_graph._supply(nodes, inputs, facts)["early"], 1)
        nodes["phase/domain"] = dict(kind="phase", needs=["job/build"], gap="no recorded invocation")
        nodes["job/check"]["needs"].append("phase/domain")
        q = dict(needs=["job/check", "job/build"], verdict="refuted")
        base = dict(nodes=nodes, questions=[q], questionsTotal=2)
        order = path_graph.order(nodes)
        cited, required = path_graph.required(nodes, order, [q])
        self.assertEqual((cited, required), (set(q["needs"]), set(nodes)))
        self.assertEqual(path_graph.consequences(base, order, {})["states"], ["unknown"])
        affected = path_graph.consequences(base, order, {"job/resolve": {}})
        self.assertEqual(affected["summary"]["questions"], dict(available=0, unknown=1, blocked=1,
                         blockedRefutations=1, indirect=1, alreadyUnknown=1))
        both = path_graph.consequences(base, order, {"job/resolve": {}, "job/check": {}})
        self.assertEqual(both["blocked"], affected["blocked"])
        self.assertEqual(both["shadowed"], ["job/check"])
        link["receiptAt"] = "2026-12-03T12:00:01Z"
        with self.assertRaisesRegex(ValueError, "clock contradicts"):
            path_graph._supply(nodes, inputs, facts)

    def test_setup_change_withholds_a_refutation_at_an_unchanged_jvm_request(self):
        from loop_review import claims

        h = history()
        setup, = h["jobs"]
        jvm = dict(setup, id="two", explicit=400, purpose="verify")
        jvm["sources"] = [dict(path="two/result.json", sha256="b"*64), dict(path="two/index.json")]
        h["jobs"].append(jvm)
        sha = digest(encode(h))
        report = files.review(h, sha, dict(engine.DEFAULT, multiplier=1, allow=["all"]))
        ref = next(s["sha256"] for s in setup["sources"] if s["path"].endswith("/result.json"))
        sides = dict(parent=dict(outcome="unexpected difference"), fix=dict(outcome="matched"))
        row = dict(case="sample", reviewSha256=sha, id="one", verdict="refuted", gap=None, statement="Check both sides.",
                   sides=sides, revisions=dict(parent="a"*40, fix="b"*40), expected=dict(parent={}, fix={}),
                   evidenceClass="finite original JVM", planSha256=sha, handoffSha256=sha,
                   observationsSha256=sha, executionSha256=sha, job="two", receiptSha256="b"*64,
                   tasks=[dict(job=setup["id"], task="build", receiptSha256=ref)])
        links = dict(schema=claims.EVIDENCE, historySha256=sha, revision=h["revision"], rows=[row],
                     inventory=[dict(case="sample", sha256=sha, ids=["one"])])
        choices = claims.compare(h, report, links, "original")["choices"]
        self.assertEqual(choices["original"]["summary"]["setupOnly"], 1)
        kept = choices["refuted"]
        self.assertEqual(kept["states"], ["available"])
        self.assertEqual(kept["restored"], [setup["id"]])
        self.assertFalse(files.reproduce(kept["receipt"], h, sha)["summary"]["open"])
        # If the unchanged job took measurements from an earlier job, the
        # measuring request matters even when setup itself is unchanged.
        measuring = dict(setup, id="three")
        measuring["sources"] = [dict(path="three/result.json", sha256="c"*64), dict(path="three/index.json")]
        h["jobs"].insert(1, measuring)
        sha = digest(encode(h))
        links.update(schema=claims.REUSE, historySha256=sha)
        row["measured"] = dict(job="three", receiptSha256="c"*64, key=sha, runtimeSha256=sha, executionSha256=sha)
        report = files.review(h, sha, kept["receipt"]["policy"])
        choices = claims.compare(h, report, links, "original")["choices"]
        self.assertEqual(choices["original"]["summary"]["setupOnly"], 0)
        self.assertEqual(choices["original"]["states"], ["blocked"])
        self.assertEqual(choices["all"]["restored"], ["three"])
        paths = claims.consequences(report, links)
        self.assertEqual(paths["summary"]["blockedRefutations"], 1)
        self.assertIn(dict(role="measurement", job="three"), paths["paths"][0]["workers"])
        row["tasks"][0]["receiptSha256"] = "b"*64
        with self.assertRaisesRegex(ValueError, "matching collected pass"):
            claims.compare(h, report, links, "all")

    def test_earlier_stall_stop_requires_matching_polls_and_blocks_the_next_step(self):
        from loop_review import progress

        h = history()
        fact, = h["jobs"]
        step, = fact["steps"]
        fact["steps"].append(dict(step, index=2))
        earlier = rules.StepProgress(300, 900, 30)
        for t in (315, 345):
            earlier.stop(t, lambda: (1, 20))
        step["preview"] = dict(timeout=300, journal=earlier.journal(), overranTimeout=True, stoppedFor="stalled")

        def comparison(multiplier):
            review = files.review(h, digest(encode(h)), dict(engine.DEFAULT, multiplier=multiplier))
            return [s["state"] for s in progress.compare(review)["rows"][0]["steps"]]

        self.assertEqual(comparison(3), ["stop", "blocked"])
        self.assertEqual(comparison(3.1), ["stop", "blocked"])  # first poll past either threshold at 315
        self.assertEqual(comparison(3.15), ["open", "blocked"])  # equality skips that sample
        self.assertEqual(comparison(3.8), ["short", "short"])
        # At 405 the original requested a sample. The preview cannot omit
        # that same poll and claim it kept running through its own last poll.
        step["preview"] = dict(timeout=300, journal=rules.StepProgress(300, 900, 30).journal(),
                               overranTimeout=False, stoppedFor=None)
        with self.assertRaisesRegex(ValueError, "shared polls"):
            comparison(3)

    def test_portable_stall_choice_carries_over_to_the_full_review(self):
        from loop_review import window, window_example
        import json

        choice = json.loads((Path(__file__).parent / "loop_review/examples/two-estimates.json").read_bytes())
        data, _, _ = window.compare(*window_example.unpack(), allowed=["all"], example=True, choice=choice)
        original, current = data["first"], data["later"]
        self.assertEqual(data["tick"], 2000)
        self.assertEqual(window.preview(current, original["lower"])["passes"], 1)
        self.assertEqual(window.preview(current, data["tick"])["passes"], 0)
        # Counting steps with room for a stall is a different question.
        clocks, _, _ = window.compare(*window_example.unpack(), allowed=["all"], example=True, stalls=True)
        later = clocks["later"]
        self.assertNotEqual(clocks["selection"], data["selection"])
        self.assertEqual((later["lower"], later["upper"]), (1335, 1204))
        self.assertEqual([window.preview(later, tick)["failures"] for tick in (2000, 2001)], [1, 0])

    def test_stall_window_checks_the_last_crossing_and_the_next_thousandth(self):
        from loop_review import runner_case, window

        def job(name, status, *walls):
            return dict(id=name, status=status, purpose="test", estimate=300, explicit=None, ceiling=1200,
                        timeout=1200, contextSha256="a" * 64, wall=None,
                        steps=[dict(index=i, wall=w, explicit=None, timeout=1200) for i, w in enumerate(walls, 1)])

        h = dict(revision="b" * 40, sourceGaps=0, jobs=[
            job("a", "passed", 300, 600), job("b", "failed", 450, 600.01, 1201), dict(id="c", gap="no receipt")])

        def review(tick):
            return files.review(h, digest(encode(h)), window.policy(tick, ["all"]))

        start = review(1000)
        group = window.cohort(start)
        self.assertEqual((group["lower"], group["upper"], group["unknown"]), (2000, 2000, 1))
        for tick in (1000, 1999, 2000, 2001, 4000):
            window.validate(group, review(tick), tick)
        protected = runner_case._stall_evidence(review(2000))
        self.assertEqual(protected["jobs"], ["a", "b"])
        self.assertEqual(protected["crossingSteps"], {"b": [2]})
        with self.assertRaisesRegex(ValueError, "a · expected steps"):
            runner_case._check_stalls(dict(schema=runner_case.STALL, stall=protected), review(1999))
        h["jobs"].append(job("d", "passed", 601))
        later = review(1000)
        self.assertGreater(window.cohort(later)["lower"], group["upper"])
        self.assertEqual(window.continuity(later, start)["disrupted"], ["d"])

    def test_planner_refusal_and_lost_prompt_measurement(self):
        from loop_review import meter

        limit, cases = meter.load()
        def assess(tokens, edit=None):
            return meter.compare(limit, cases, tokens, edit)["cases"][0]["rows"]
        self.assertEqual(assess(252236)[-1]["proposed"], "refuse")
        last = assess(252237)[-1]
        self.assertEqual((last["outcome"], last["retainedCharge"]), ("fresh", None))
        self.assertEqual(assess(225703)[-1]["blockedBy"], 14)
        original = cases[0]["rows"][1]["prompt"]
        self.assertEqual(sum(r["prompt"] == original for r in cases[0]["rows"]), 13)
        changed = assess(limit, dict(case="verified", number=2, prompt=digest(b"New task")))
        self.assertEqual(changed[1]["outcome"], "unmeasured")
        self.assertTrue(all(r["proposed"] is None and r["retainedCharge"] is None for r in changed[1:]))

    def test_offline_example_keeps_the_last_step_open_until_the_eighth_job(self):
        from loop_review import demo

        with mock.patch.object(implementation, "answer", side_effect=AssertionError("demo executed a rule")):
            review, _, (seven, eight) = demo.compare()
        self.assertEqual([a["fixed"] for a in review.summary["attempts"]], [0, 2, 3])
        self.assertEqual((seven["observed"], seven["ok"]), (1, False))
        self.assertEqual((eight["observed"], eight["ok"]), (2, True))
        step, = [g for g in seven["groups"] if not g["matches"]]
        self.assertEqual(step["typedInput"], '["step",14392.0,91.0]')

    def test_repaired_input_needs_a_distinct_observation_and_the_old_receipts(self):
        from loop_review import repair

        def fact(name):
            return dict(id=name, runnerCommit="same", status="passed", runnerDigest="digest",
                        sources=[dict(path=name + "/result.json", sha256=digest(name.encode()))])

        old = [fact("a"), fact("b")]
        prior = dict(history=dict(jobs=old), versions={}, evidence={})
        call = ["step", 14392.0, 91.0]
        check = dict(typedInput=encode(call).decode(), actual=91.0)
        checked = dict(collectionSha256=digest(encode(prior)),
                       rows=[dict(job=f["id"], conflict=True, checks=[check]) for f in old])
        rows = [dict(id=f["id"], evidence=f, state="outside", version=None, detail=None) for f in old]
        current = dict(job="c", decision="step 1", call=call, observed=91.0)
        rows.append(dict(id="c", evidence=fact("c"), state="matched", checks=[current]))
        audit = dict(attempt=2, revision="new", collectionSha256="pin", rows=rows,
                     summary=dict(sourceGaps=0, conflict=0))
        result = repair.followup(checked, prior, audit, local=False)
        self.assertTrue(result["ok"])
        self.assertEqual(result["observed"], 1)
        self.assertEqual(result["groups"][0]["original"], ["a", "b"])
        current["call"] = ["step", 14392, 91.0]
        self.assertFalse(repair.followup(checked, prior, audit, local=False)["ok"])
        current["call"] = call
        rows[-1]["evidence"] = dict(fact("c"), sources=old[0]["sources"])
        self.assertFalse(repair.followup(checked, prior, audit, local=False)["ok"])
        rows[-1]["evidence"] = fact("c")
        rows.pop(0)
        self.assertFalse(repair.followup(checked, prior, audit, local=False)["ok"])

    @mock.patch("runner_time.warning", lambda _, purpose, ratio: rules.warn(ratio))
    def test_worker_repair_blocks_a_warning_behind_a_changed_typed_limit(self):
        from loop_review import impact, repair

        parent = history()
        compare = impact.prepare(parent, digest(encode(parent)), None, {})
        receipt, _ = files.read(Path(__file__).parent / "loop_review/examples/unseen-budget.call")
        budget = receipt["check"]
        limit = budget["expected"]
        case = dict(rows=[dict(conflict=True, checks=[budget]), dict(conflict=True, checks=[
            dict(budget, observed=limit), dict(call=["step", limit, 91.0], observed=91.0, expected=91.0),
            dict(call=["warning", "test", 2.41], observed=False, expected=True)])])

        def run(cast):
            seen = []

            def ask(q):
                seen.extend(q["calls"])
                return implementation.answer(q)

            def edited(*args):
                value = original_budget(*args)
                return cast(value) if args[2] == 3599 else value

            with mock.patch("runner_time.budget", edited):
                report, _ = compare(ask, repair=repair.Replay(case))
            self.assertEqual(report["impact"]["drift"], 0)
            return report["repair"], seen

        bad, _ = run(lambda _: 60)
        self.assertEqual(bad["failed"], 2)
        typed, seen = run(int)
        self.assertEqual(typed["rows"][1]["state"], "open")
        self.assertNotIn(["warning", "test", 2.41], seen)
        corrected, seen = run(float)
        self.assertIn(["warning", "test", 2.41], seen)
        self.assertEqual(corrected["fixed"], 2)
        self.assertEqual(repair.regression(corrected), case)

    def test_collected_rule_uses_the_runner_revision_and_stops_at_a_bad_budget(self):
        from loop_review import audit_capture, audit_runner, call_case

        # The collector and the original runner can have different source bytes.
        runner = mock.Mock(sha="1" * 40)
        blobs = {"jobs/pipeline.py": b"caller", "jobs/timeout_policy.py": b"rules", "jobs/runner_time.py": b"edit"}
        runner.read_many.return_value = blobs
        layout = [(path, (None, len(raw))) for path, raw in sorted(blobs.items())]
        collector = mock.Mock(sha="2" * 40)
        with (mock.patch.object(capture, "LocalTree", return_value=runner) as open_tree,
              mock.patch.object(audit_capture.capacity_versions, "_layout", return_value=layout)):
            version = audit_capture._version(collector, runner.sha)
            open_tree.assert_called_once_with(collector.repo_root, runner.sha)
            self.assertEqual(version["code"]["choices"], digest(b"edit"))
            collector.read_many.assert_not_called()

        example = Path(__file__).parent / "loop_review/examples/unseen-budget.call"
        case, _ = files.read(example, "474485ccff4cff229592fe2de0c4e4fd9f1d89c09c8578738811afcbb625492d")
        check = case["check"]
        _, purpose, estimate, explicit, ceiling = check["call"]
        fact = dict(purpose=purpose, estimate=estimate, explicit=explicit, ceiling=ceiling, timeout=check["observed"])
        evidence = dict(completed=True, spec=True, roles=True, skippedClean=True)
        row = dict(checks=[])
        result = audit_runner._decisions(fact, evidence, audit_runner._terms(dict(policy=engine.DEFAULT)), {}, row)
        self.assertEqual(result, ("conflict", "budget differs"))
        self.assertEqual(encode(row["checks"]), encode([check]))
        with mock.patch("runner_time.budget", return_value=60):
            self.assertFalse(call_case.replay(case)["matched"])
        with mock.patch("runner_time.budget", original_budget):
            self.assertTrue(call_case.replay(case)["matched"])

    def test_combined_budget_keeps_a_warning_only_with_its_original_request(self):
        from loop_review import combination, impact

        h = history()
        one, = h["jobs"]
        other = dict(one, ratio=1, warning=False)
        h["jobs"].extend([dict(other, id="peer"), dict(other, id="short", estimate=90, timeout=360, steps=[]),
                          dict(other, id="typed", estimate=100.0)])
        h["inbox"] = {"one": dict(otherAttention=0, conflicts=0)}
        sha = digest(encode(h))
        budget = files.review(h, sha, dict(engine.DEFAULT, multiplier=1, allow=["all"]))
        warning = files.review(h, sha, dict(engine.DEFAULT, warning=5, allow=["legacy"], keep=sorted(
            set(engine.PURPOSES) - {"legacy"})))
        cases = list(combination._options(budget, warning))
        self.assertEqual(len(cases), 3)
        for index, (joint, matching) in enumerate(cases):
            self.assertEqual(matching, {"one": "one", "peer": "one"})

            def limit(_, purpose, estimate, explicit, ceiling):
                keep = purpose == "legacy" and (index == 1 or index == 2 and estimate >= 100)
                return rules.job_limit(estimate, {} if explicit is None else {"timeout": explicit}, ceiling,
                                       multiplier=4 if keep else 1)

            def warn(_, purpose, ratio):
                return rules.warn(ratio, 5 if purpose == "legacy" else 2)

            with mock.patch("runner_time.budget", limit), mock.patch("runner_time.warning", warn):
                report, _ = combination._compare(joint, h, sha, impact.baseline(h), {}, budget, warning,
                                                 matching, implementation.answer)
            self.assertFalse(report["impact"]["controls"])
            self.assertEqual(report["summary"]["open"], [4, 0, 1][index])
            self.assertEqual(report["inbox"]["changed"], int(index != 0))
            change, = report["combination"]["interactions"]
            self.assertEqual(change["state"], "preserved" if index else "open")

    def test_signed_edit_uses_its_own_limits_for_later_questions(self):
        from loop_review import exchange, proposal

        h = history()
        report = files.review(h, digest(encode(h)), engine.DEFAULT)
        package, _ = bundle.seal(h, report, {})
        sources = dict(choices=proposal.BASE, rules=proposal._source(rules).decode())
        candidate, _ = proposal.build(sources)
        plan = dict(package=package, intent=None, candidates=[candidate, candidate])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "review"
            with exchange.journal(path, proposal.FRAME) as (pin, publish):
                publish(plan)

                def respond(program, attempt, q):
                    # Two replies with the same program identity, independent of the checkout's current policy.
                    calls = []
                    for kind, purpose, *args in q["calls"]:
                        if kind == "warning":
                            calls.append(rules.warn(*args))
                        else:
                            estimate, explicit, ceiling = args
                            resources = {} if explicit is None else {"timeout": explicit}
                            calls.append(301.0 if attempt["number"] == 1 else rules.job_limit(estimate, resources, ceiling))
                    steps = [rules.time_v1.step_limit(limit, {"timeout": explicit}) for limit, explicit in q["steps"]]
                    answers = dict(schema=implementation.ANSWERS, code=attempt["code"],
                                   calls=calls, steps=steps, questionsSha256=digest(encode(q)))
                    event = dict(status="returned", exit=0, answers=answers, elapsedNs=1)
                    publish(event)
                    return event

                proposal.evaluate(plan, publish, respond)
            raw = path.read_bytes()
        with mock.patch.object(implementation, "answer", side_effect=AssertionError("offline replay ran code")):
            summary, report, _ = proposal.inspect(raw, fingerprint=pin)
            first, second = summary["attempts"]
            self.assertFalse(summary["ok"])
            self.assertEqual((first["open"], second["open"]), (1, 0))
            self.assertEqual(report["impact"]["withheldWarnings"], 1)
            for index in (1, 2):
                self.assertNotEqual(first["rounds"][index]["questionsSha256"], second["rounds"][index]["questionsSha256"])
            prefix = b"".join(raw.splitlines(True)[:-1])
            partial, _, _ = proposal.inspect(prefix, fingerprint=pin, selected=2)
            self.assertFalse(partial["ok"])
            self.assertEqual(partial["attempts"][1]["status"], "awaiting report")
            with self.assertRaisesRegex(ValueError, "signature"):
                proposal.inspect(raw.replace(b'301.0', b'302.0'), fingerprint=pin)
        self.assertTrue(proposal.inspect(raw, fingerprint=pin, selected=2)[0]["ok"])

    @mock.patch("runner_time.budget", original_budget)
    def test_source_edit_keeps_typed_partial_inputs_and_stops_at_a_changed_step(self):
        import runner_time
        import timeout_policy
        from loop_review import impact

        h = history()
        full, = h["jobs"]
        h["jobs"] += [dict(full, id="two", ceiling=None, ratio=0.0, warning=False)]
        inbox = {f["id"]: dict(otherAttention=0, conflicts=0) for f in h["jobs"]}
        seen = []

        def respond(q):
            seen.extend(q["calls"])
            return implementation.answer(q)

        def warn(_, purpose, ratio):
            return (type(ratio) is float and ratio == 0) or rules.warn(ratio)

        with mock.patch.object(runner_time, "warning", warn), mock.patch.object(timeout_policy, "step_limit", return_value=300):
            report, answers = impact.compare(h, digest(encode(h)), None, inbox, respond)
        changed, partial = report["rows"]
        self.assertEqual(changed["before"]["timeout"], changed["after"]["timeout"])
        self.assertNotEqual(changed["candidateRequest"], changed["recordedRequest"])
        self.assertTrue(changed["delivery"]["open"])
        self.assertNotIn(("warning", full["purpose"], 4.1), seen)
        self.assertEqual(partial["drift"], [dict(rule="warning", expected=False, actual=True)])
        self.assertTrue(partial["delivery"]["open"])
        self.assertEqual(report["impact"]["partial"], 1)
        self.assertEqual(report["impact"]["withheldWarnings"], 1)
        replies = iter(answers)
        self.assertEqual(impact.compare(h, digest(encode(h)), None, inbox, lambda _: next(replies))[0], report)

        # The original fixed challenge kept the generated integer zero and lost
        # the observed floating-point argument. Its answer cannot fill that gap.
        review = files.review(h, digest(encode(h)), dict(engine.DEFAULT, warning=1.25))
        with mock.patch.object(runner_time, "warning", warn):
            old = implementation.answer(implementation.questions(review, legacy=True))
            new = implementation.answer(implementation.questions(review))
        partial = implementation.compare(review, old)
        self.assertEqual(partial["unasked"], {"two": [dict(rule="warning")]})
        self.assertEqual(partial["summary"]["unknown"], 1)
        self.assertEqual(implementation.compare(review, new)["differences"][0]["id"], "two")

    def test_witness_accounts_for_a_missing_answer_even_after_an_earlier_match(self):
        import io
        import json
        from types import SimpleNamespace
        from loop_review import exchange, witness

        h = history()
        report = files.review(h, digest(encode(h)), dict(engine.DEFAULT, warning=5))
        request = witness.challenge(report, None)
        answers = implementation.answer(request["questions"])
        raw = encode(answers) + b"\n"
        program = dict(programSha256=digest(b"local program"), code=answers["code"])
        with tempfile.TemporaryDirectory() as folder:
            args = SimpleNamespace(challenge=Path(folder) / "request", out=Path(folder) / "record",
                                   candidate=[("one", "pin"), ("two", "pin")])
            args.challenge.write_bytes(encode(request) + b"\n")
            with (mock.patch("sys.stdout", io.StringIO()),
                  mock.patch.object(exchange, "_candidate", return_value=(program, b"local program")),
                  mock.patch.object(exchange, "observe", side_effect=[("returned", 0, raw), ("timeout", None, None)])):
                self.assertEqual(exchange.run(args), 1)
            data = args.out.read_bytes()
            args.out.write_bytes(b"".join(data.splitlines(keepends=True)[:-1]))
            options = SimpleNamespace(witness=args.out, attempt=1, expect_program=None,
                                      expect_witness=digest(bytes.fromhex(json.loads(data.splitlines()[0])["body"]["witness"])),
                                      check=False, check_runner=False)
            with mock.patch.object(implementation, "compare", return_value=dict(
                    summary=dict(differences=0, unasked=0, unaskedControls=0, violations=0, matched=1, unknown=0),
                    controls=[])):
                selected, _ = witness.check(report, None, options)
            self.assertTrue(selected["matched"])
            self.assertFalse(selected["ok"])
        frames = data.splitlines(keepends=True)
        pin = digest(bytes.fromhex(json.loads(frames[0])["body"]["witness"]))
        complete, replies = witness.inspect(data, request, pin)
        self.assertEqual(replies, {1: answers})
        self.assertEqual(complete["attempts"][1]["status"], "timeout")
        prefix, _ = witness.inspect(b"".join(frames[:-1]), request, pin)
        self.assertFalse(prefix["complete"])
        self.assertEqual(prefix["attempts"][1]["status"], "unconfirmed")
        with self.assertRaisesRegex(ValueError, "sequence"):
            witness.inspect(b"".join(frames[:2] + frames[3:]), request, pin)
        with self.assertRaisesRegex(ValueError, "signature"):
            witness.inspect(data.replace(b'"timeout"', b'"missing"'), request, pin)
        with self.assertRaisesRegex(ValueError, "exact review"):
            witness.inspect(data, dict(request, reviewSha256="1" * 64), pin)

    @mock.patch("runner_time.budget", original_budget)
    @mock.patch("runner_time.warning", lambda _, purpose, ratio: rules.warn(ratio))
    def test_an_implementation_cannot_hide_a_changed_budget_behind_the_right_warning(self):
        import runner_time

        h = history()
        h["inbox"] = {"one": dict(otherAttention=0, conflicts=0)}
        report = files.review(h, digest(encode(h)), dict(engine.DEFAULT, warning=5, allow=["all"]))
        probes = implementation.questions(report)
        self.assertNotIn(b"single-experiment", encode(probes))
        self.assertNotIn(b'"one"', encode(probes))
        baseline = implementation.compare(report, implementation.answer(probes))
        self.assertEqual(baseline["differences"][0]["flag"], dict(reviewed=False, implemented=True))
        # This history contains no ratio at equality. Generated checks still catch the bug.
        def warning(_, purpose, ratio):
            return ratio is not None and ratio >= 5

        with mock.patch.object(runner_time, "warning", warning):
            wrong = implementation.compare(report, implementation.answer(probes))
            self.assertFalse(wrong["differences"])
            self.assertEqual(len(wrong["controls"]), len(engine.PURPOSES))
            with mock.patch.object(runner_time, "budget", return_value=1000):
                answers = implementation.answer(probes)
                result = implementation.compare(report, answers)
                self.assertEqual(result["differences"][0]["rule"], "budget")
                self.assertEqual(result["summary"]["violations"], 1)
                self.assertEqual(result["summary"]["withheldWarnings"], 1)
                self.assertEqual(result["summary"]["linked"], 0)
                with self.assertRaisesRegex(ValueError, "missing or extra"):
                    implementation.compare(report, dict(answers, calls=[]))

    def test_joint_capacity_conflicts_survive_ties_and_missing_claims(self):
        from loop_review import admission_capture, capacity, capacity_fork

        start, end = "2026-12-15T00:00:00Z", "2026-12-15T00:00:01Z"
        facts, inputs = [], {}
        for name, cpu, mem in [("a", 1, 5), ("b", 1, 5), ("c", 5, 1), ("d", 5, 1)]:
            facts.append(dict(id=name, purpose="test", status="passed", admittedAt=start, startedAt=start,
                              finishedAt=end, runnerCommit="a" * 40, runnerDigest="b" * 64))
            runner = dict(backend="local", host="fixture", pid=10, workers=5, cpus=16, memoryBudgetBytes=16 << 30)
            inputs[name] = admission_capture.project({}, dict(runner=runner, attempt=dict(number=1),
                                                     limits=dict(cpus=cpu, memoryLimitBytes=mem << 30)))
        data = dict(schema=admission.HISTORY, inputs=inputs,
                    history=dict(schema=files.HISTORY, jobs=facts, sourceGaps=0, revision="a" * 40))
        context = capacity.prepare(data, "pin")
        plan = dict(workers=None, cpus=7, memoryGiB=7, allow=[])
        # Three can fit either limit separately, only two fit both.
        for policy in [dict(plan, cpus=None), dict(plan, memoryGiB=None)]:
            self.assertEqual(capacity.compare(context, policy)["summary"]["minimum"], 1)
        result = capacity.compare(context, plan)
        self.assertEqual(result["summary"]["changed"], 0)
        self.assertEqual(result["summary"]["minimumPasses"], 2)
        self.assertEqual(result["summary"]["extraUnexpected"], 2)
        # Even one protected job could have arrived last in the group.
        facts[0]["purpose"] = "resolve"
        context = capacity.prepare(data, "pin")
        parent = capacity.compare(context, dict(plan, allow=["test"]))
        fork = capacity_fork.offer(context, parent)
        self.assertEqual(fork["report"]["policy"], dict(plan, cpus=12, memoryGiB=12, allow=["test"]))
        self.assertEqual(fork["reasons"][0]["together"], list("abcd"))
        # The recalculated proposal fits the entire visible tie. Hidden
        # reservations still prevent crediting the protected admission.
        coverage = capacity_fork.coverage(fork["report"])
        self.assertEqual((coverage["ok"], coverage["unknown"], coverage["firstUnknown"]), (False, 1, "a"))
        original = capacity.compare(context, dict(plan, cpus=None, memoryGiB=None, allow=["test"]))
        self.assertTrue(capacity_fork.coverage(original)["ok"])
        packet = encode(fork["receipt"]) + b"\n"
        capacity_fork.check(fork, packet)
        with self.assertRaisesRegex(ValueError, "fork differs"):
            capacity_fork.check(fork, packet.replace(b"12.0", b"11.0"))
        w = inputs["d"]["worker"]
        w["assignment"] = workers.slots.assignment("1" * 32, 7, [6], True)
        w["capacity"] = dict(schema=capacity.gate.SCHEMA, floorBytes=1 << 30,
                             active=[dict(sequence=6, cpus=2, memoryBytes=5 << 30)],
                             probes=[dict(cpus=5, memoryBytes=1 << 30, availableBytes=None),
                                     dict(cpus=6, memoryBytes=3 << 30, availableBytes=4 << 30)])

        def observed():
            return next(r for r in capacity.compare(capacity.prepare(data, "pin"), plan)["rows"] if r["id"] == "d")

        self.assertEqual(observed()["exceeded"], ["cpus", "memoryBytes"])
        w["capacity"]["probes"][-1]["availableBytes"] -= 1
        self.assertTrue(observed()["violations"])
        self.assertEqual(observed()["outcome"], "unknown")

    def test_same_second_conflicts_are_anonymous_until_we_have_claim_order(self):
        start, end = "2026-12-15T00:00:00Z", "2026-12-15T00:00:01Z"
        jobs = [dict(id=key, purpose="test", status="passed", admittedAt=start, startedAt=start, finishedAt=end,
                     runnerCommit="a" * 40, runnerDigest="b" * 64) for key in "abc"]
        worker = dict(group="0" * 64, workers=3, memoryBudgetBytes=1000, cpus=3, isolation="none")
        data = dict(schema=admission.HISTORY, inputs={k: dict(worker=worker.copy(), attemptNumber=1) for k in "abc"},
                    history=dict(schema=files.HISTORY, jobs=jobs, sourceGaps=0, revision="a" * 40))
        result = workers.review(data, "pin", 2, ["test"])
        self.assertEqual(result["summary"]["changed"], 0)
        self.assertEqual(result["summary"]["minimumPasses"], 1)
        self.assertEqual(result["ties"][0]["members"], list("abc"))
        for key, n, active in [("c", 1, []), ("b", 2, [1]), ("a", 3, [1, 2])]:
            data["inputs"][key]["worker"]["assignment"] = workers.slots.assignment("1" * 32, n, active, False)
        result = workers.review(data, "pin", 2, ["test"])
        self.assertEqual((result["summary"]["first"], result["ties"]), ("a", []))
        self.assertEqual(result["rows"][2]["peers"], ["c", "b"])
        data["inputs"]["b"]["worker"]["assignment"]["early"] = True
        self.assertEqual(workers.review(data, "pin", 2, ["test"])["summary"]["changed"], 2)
        data["inputs"]["b"]["worker"]["assignment"]["active"] = []
        invalid = workers.review(data, "pin", 2, ["test"])
        self.assertEqual(invalid["summary"]["violations"], 2)
        self.assertIn("missing before its recorded finish", invalid["rows"][1]["violations"][0])
        self.assertIn("reappeared", invalid["rows"][2]["violations"][0])

    def test_gate_exceptions_must_cover_the_earlier_and_the_hidden_change(self):
        def moment(n):
            return f"2026-12-15T00:00:{n:02d}Z"

        def job(key, start, status="passed"):
            return dict(id=key, purpose="test", runnerCommit="a" * 40, runnerDigest="b" * 64, status=status,
                        admittedAt=moment(start), startedAt=moment(start), finishedAt=moment(start + 1),
                        collectedAt=moment(start + 6))

        # A failed pin has a replacement. Its consumer will also supersede it,
        # but cannot use its own future pass. IDs are out of execution order.
        history = dict(schema=files.HISTORY, sourceGaps=0, revision="a" * 40,
                       jobs=[job("consumer", 7), job("pin", 0, "failed"), job("retry", 2), job("setup", 5)])
        inputs = {k: dict(needs=n, supersedes=p, attemptNumber=1) for k, n, p in [
            ("pin", [], None), ("retry", [], "pin"), ("setup", ["pin"], "pin"), ("consumer", ["setup"], None)]}
        version = dict(scheduler=files.source_digest(admission.scheduling), digests=["b" * 64])
        data = dict(schema=admission.HISTORY, history=history, inputs=inputs, promotion=None, versions={"a" * 40: version})
        context, gates = admission.context(data, "pin")
        self.assertEqual(gates[0]["needs"][0]["by"], "retry")
        context["evidence"]["consumer"]["time"] = dict(outcome="intended", open=False)
        policy = dict(admissions.BASE, collectBefore="test", allow=["test"])
        report = admission.compare(context, gates, policy)
        self.assertEqual([r["outcome"] for r in report["rows"]], ["intended", "dependent"])
        repair = admission.protect(report)
        self.assertEqual(repair["keep"], ["consumer", "setup"])
        self.assertEqual(admission.compare(context, gates, repair)["summary"]["lost"], 0)
        for key in repair["keep"]:
            self.assertEqual(admission.compare(context, gates, dict(policy, keep=[key]))["summary"]["lost"], 1)
        context["evidence"]["retry"]["time"] = dict(outcome="intended", open=True)
        self.assertEqual(admission.compare(context, gates, repair)["summary"]["dependent"], 2)
        history["jobs"][2]["collectedAt"] = moment(5)
        self.assertEqual(admission.compare(*admission.context(data, "pin"), policy)["summary"]["unknown"], 2)
        version["digests"] = ["c" * 64]
        self.assertEqual(admission.compare(*admission.context(data, "pin"), policy)["summary"]["matched"], 0)

    def test_review_at_443240_tokens(self):
        case = bundle.read(Path(__file__).parent / "loop_review/examples/review-at-boundary.json")
        history = session_capture.checkout(case["revision"], case["through"])
        result = session_case.compare(case, history)
        self.assertTrue(result["matched"], result)
        # Compare the original report in its own code version, so an unrelated
        # source edit need not freeze the current reader at that version.
        worker = bundle.read(Path(__file__).parent / "loop_review/examples/review-worker.json")
        reported = dict(result, testedCode=case["code"])
        pin = "a1621d6247175cccb041e33d8eebc3348607a0f500d426ab01adeb68be419ae8"
        session_worker.verify(worker, reported, pin)
        with self.assertRaisesRegex(ValueError, "response"):
            session_worker.verify(worker, dict(reported, stateSha256="0" * 64))
        with self.assertRaisesRegex(ValueError, "observation"):
            session_worker.verify(dict(worker, logSha256="1" * 64), reported, pin)
        with self.assertRaisesRegex(ValueError, "test evidence"):
            session_worker.verify(dict(worker, executed=0), reported)
        # A strict greater-than cutoff gives the same recorded actions at
        # 450k. Only the reviewed fork catches the equality change.
        original = sessions.handover_policy.handover_decision

        def strict(setting, context, threshold, compacted):
            return original(setting, context, threshold + 1, compacted)

        with mock.patch.object(sessions.handover_policy, "handover_decision", strict):
            changed = session_case.compare(case, history)
        self.assertFalse(changed["matched"])
        self.assertEqual([d["sequence"] for d in changed["differences"]],
                         [2099, 2119, 2189, 2197, 2238, 2294, 2445, 2491, 2494])

    def test_restart_follows_a_changed_session_into_a_different_brief_and_final(self):
        shared, other = "a" * 64, "b" * 64

        def start(n, brief, session, tokens):
            h = dict(session=session, contextTokens=tokens, compactedSince=False,
                     setting="compact", threshold=450000, did="nothing") if tokens is not None else None
            return dict(brief=brief, run=f"run-{n}", phase="review" if h else "final", session=session, handover=h,
                        time="2026-12-15T00:00:00Z", sequence=n, sha256=f"{n:064x}", locator=f"queue.jsonl:{n}")

        starts = [start(2, "a", shared, 400000), start(3, "b", other, 300000),
                  start(4, "c", shared, 5), start(5, "c", other, None)]
        history = dict(schema=sessions.HISTORY, revision="c" * 40, starts=starts, eventSha256=["0" * 64] + [s["sha256"] for s in starts])
        sessions.validate(history)
        policy = dict(sessions.BASE, threshold=400000, allow=["review"])
        first = sessions.replay(history, policy, 2)
        resumed = sessions.replay(history, policy, 5, first)
        self.assertEqual(encode(resumed), encode(sessions.replay(history, policy, 5)))
        rows = sessions.report(history, "pin", resumed)["rows"]
        self.assertEqual([r["outcome"] for r in rows], ["intended", "preserved", "dependent", "dependent"])
        self.assertEqual((rows[3]["blockedBy"], rows[3]["via"], rows[2]["proposed"]), (2, 4, None))
        # A time review can establish a warning change for an admitted job.
        # Its submission is unsupported after an earlier session fork.
        launch = dict(action="start", **{k: starts[2][k] for k in ("sequence", "run", "locator", "time", "sha256")})
        add = dict(action="add", sequence=1, sha256=history["eventSha256"][0])
        fact = dict(run="single-run-4", status="passed", lineage=dict(brief="c", events=[add, launch]))
        worker = dict(id="job", evidence=fact, outcome="intended", before=dict(warning=False),
                      after=dict(warning=True), reason="duration warning added", open=False)
        time_review = dict(rows=[worker], policy={}, historySha256="pin", summary=dict(unexpected=0))
        links = downstream.join(history, time_review)
        impact = downstream.assess(links, dict(rows=rows))
        self.assertEqual((impact["lost"], impact["blocked"], impact["assessed"]), (1, 1, 0))
        launch["sha256"] = "e" * 64
        with self.assertRaisesRegex(ValueError, "different queue"):
            downstream.join(history, time_review)
        with self.assertRaisesRegex(ValueError, "behind"):
            sessions.replay(history, dict(policy, threshold=500000), 5, first)
        starts[0]["handover"]["contextTokens"] += 1
        with self.assertRaisesRegex(ValueError, "prefix"):
            sessions.replay(history, policy, 5, first)
        starts[2]["handover"]["did"] = "compact-first"
        with self.assertRaisesRegex(ValueError, "differs at event 4"):
            sessions.replay(history, policy, 5)

    def test_changed_phase_never_inherits_the_finish_or_later_launch(self):
        request = dict(client="codex", model="gpt-example", effort="high")
        inputs = [dict(generation=g, stage=s, run=g + s, finish="done", invocation=request,
                       requested=request, briefSha256="old", contextSha256=g + s)
                  for g in ("one", "two") for s in phases.STAGES]
        for effort, brief in ((None, "edited"), ("medium", None)):
            rows, summary = phases.compare(inputs, "setup", effort, "one", brief)
            self.assertEqual(summary["counts"], dict(preserved=4, fresh=1, dependent=1))
            self.assertEqual([r["historicalFinish"] for r in rows], ["done", None, None, "done", "done", "done"])
            self.assertEqual(rows[2]["blockedBy"], "onesetup")
            self.assertNotIn("after", rows[2])
        _, same = phases.compare(inputs, "setup", None, "one", "old")
        self.assertEqual(same["finishes"], 6)

        # Losing the settings doesn't erase the bytes frozen for setup.
        missing = [dict(generation=r["generation"], stage=r["stage"], run=r["run"],
                        briefSha256="old", gap="no recorded invocation") for r in inputs[:3]]
        for replacement, expected in (("old", ["unknown"] * 3), ("edited", ["unknown", "fresh", "dependent"])):
            rows, counts = phases.compare(missing, "setup", None, "one", replacement)
            self.assertEqual([r["outcome"] for r in rows], expected)
            self.assertEqual((counts["finishes"], counts["invocations"]), (0, 0))
            self.assertNotIn("after", rows[1])
        self.assertEqual(rows[2]["blockedBy"], "onesetup")

    def test_shared_session_can_lose_a_publication_but_keep_its_worker(self):
        from loop_review import path_graph, proof_fork

        # A submits an observation, B starts, A returns to cite it. The two
        # reviews share context even though their generation digests differ.
        session = [dict(run=k, leg=i, commit="c", path="event") for k, i in (("a", 1), ("b", 1), ("a", 2))]
        rows = [dict(run="a", outcome="preserved", historicalFinish="done", after="same"),
                dict(run="b", outcome="fresh")]
        proof_fork._session(rows, session)
        self.assertEqual((rows[0]["sessionBlock"]["leg"], rows[0]["blockedBy"]), (2, "b"))
        self.assertIsNone(rows[0]["historicalFinish"])
        self.assertNotIn("after", rows[0])

        nodes = {"phase/"+k: dict(kind="phase", case=k, generation=k, stage="domain", needs=[], gap=None)
                 for k in ("a", "b")}
        path_graph._context(nodes, session)
        nodes["job/test"] = dict(kind="job", needs=["phase/a"], gap=None, wall=3, status="passed")
        nodes["leg/a/2"]["needs"].append("job/test")
        q = dict(needs=["job/test", "leg/a/2"], verdict="established")
        base = dict(nodes=nodes, questions=[q], questionsTotal=1, reconstructed=2)
        order = path_graph.order(nodes)
        changed = path_graph.consequences(base, order, {"phase/b": {}})
        self.assertEqual(changed["blocked"], ["leg/a/2", "phase/b"])
        self.assertEqual(changed["summary"]["questions"]["publicationOnly"], 1)
        worker = path_graph.consequences(base, order, {"job/test": {}})
        self.assertEqual(worker["blocked"], ["job/test", "leg/a/2"])
        self.assertEqual(worker["summary"]["questions"]["publicationOnly"], 0)

    def test_shared_setup_blocks_another_generation_even_without_its_invocation(self):
        from loop_review import proof_fork

        sha = "a"*64
        workers, jobs, rows = [], [], []
        # The consumer sorts first and has no recorded effort, but cites an exact setup receipt.
        for key, stage, role in (("a", "domain", "measurement"), ("z", "setup", "setup · test")):
            scope = dict(producer=key, generation=key, case=key)
            jobs.append(dict(id=key, scope=scope, gap=None, status="passed", wall=3, specSha256=sha,
                             manifestSha256=sha, receiptSha256=sha, sourceCommit="b"*40))
            workers.append(dict(job=key, role=role, receiptSha256=sha))
            rows.append(dict(run=key, stage=stage, generation=key, case=key, historicalFinish=None))
        rows[0].update(outcome="unknown", gap="missing", tasks=[dict(job="z", sha256=sha)])
        rows[1].update(outcome="fresh")
        q = dict(case="a", id="same", reviewSha256=sha, workers=workers, verdict="refuted")
        evidence = dict(jobs=jobs, jobsTotal=2, questions=[q], questionsTotal=1)
        summary = {}
        path, = proof_fork._work(evidence, rows, summary)
        self.assertEqual((rows[0]["blockedBy"], rows[0]["gap"]), ("z", "missing"))
        self.assertEqual((path["state"], summary["questions"]["alreadyUnknown"]), ("blocked", 1))
        self.assertEqual(summary["jobs"]["blockedPasses"], 2)
        rows[0]["tasks"][0]["sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "unmatched collected pass"):
            proof_fork._work(evidence, rows, {})

    def test_fresh_branch_keeps_the_command_and_has_no_output_patch(self):
        h = history()
        job, = h["jobs"]
        job.update(sourceCommit="a" * 40, purpose="test")
        report = files.review(h, digest(encode(h)), dict(engine.DEFAULT, multiplier=1, allow=["test"]))
        saved, row = files.receipt(report), report["rows"][0]
        original = dict(schema="itl-job/v2", title="Check once", purpose="test", steps=[dict(run="test command")],
                        resources=dict(cpus=1, memory="1G", duration="100s"), outputs=["report"])
        proposal = branch.draft(saved, row, original, "20261215-000000")
        self.assertEqual(proposal["steps"][0]["run"], original["steps"][0]["run"])
        self.assertEqual(proposal["resources"]["timeout"], "300.0s")
        self.assertFalse({"outputs", "supersedes", "submitted"} & proposal.keys())
        branch.check(proposal, saved, row, original)
        for change in (dict(outputs=["report"]), dict(environment=dict(network="host")), dict(steps=original["steps"])):
            with self.assertRaisesRegex(ValueError, "differs"):
                branch.check(dict(proposal, **change), saved, row, original)
        with self.assertRaisesRegex(ValueError, "independent"):
            branch.draft(saved, row, dict(original, needs=[dict(job="other")]), "20261215-000000")

        fresh = dict(job, id=proposal["id"], attempt=proposal["id"] + ".001.test", collectedAt="later",
                     explicit=300, timeout=300, steps=[dict(index=1, explicit=None, timeout=300, wall=1)])
        packet = dict(schema=observation.SCHEMA, revision="b" * 40, links=proposal["links"], fact=fresh,
                      test=dict(executed=1, skipped=0, minimum=1, failed=0, errors=0, unmet=False),
                      worker=dict(status="passed", network="none", fulfillment="fulfilled", exit=0,
                                  overran=False, stoppedFor=None))
        observation.check(packet, saved, row)
        for changed in (dict(fact=dict(fresh, sourceCommit="b" * 40)), dict(links=dict(proposal["links"], loopRequests=[])),
                        dict(test=dict(packet["test"], executed=0, skipped=1))):
            with self.assertRaises(ValueError):
                observation.check(dict(packet, **changed), saved, row)
        self.assertTrue(row["open"])

    def test_jvm_comparison_requires_both_revisions_and_typed_execution_evidence(self):
        from loop_review import jvm_comparison, prepared_test
        from types import SimpleNamespace

        workers = [dict(job="measure", role="measurement"), dict(job="prepare", role="setup")]
        graph = dict(branch=None, questions=[dict(workers=workers)])
        review = SimpleNamespace(summary=dict(scoped=True, ok=True, transcriptSha256="a"*64, scope=2))
        choice = SimpleNamespace(paths=dict(graph, pick=dict(parentSha256="a"*64)), time=dict(rows=[]),
                                 users={}, sha="b"*64)
        target = prepared_test.Target(review, choice)
        self.assertEqual(target.schema("prepare"), prepared_test.PICK_TEST)
        self.assertEqual(target.schema("measure"), prepared_test.PICK_JVM)
        with self.assertRaisesRegex(ValueError, "evidence class"):
            prepared_test.verify(dict(target.origin, schema=prepared_test.PICK_TEST, original="measure"), target)

        pin = "a" * 64
        sides = ("parent", "fix")
        cp = {s: ["archive"] for s in sides}
        runtime = dict(sha256={"archive": pin}, jdkReleaseSha256=pin, deployments=dict(pins=dict(classpath=cp)))
        rows = [dict(side=s, id="control", outcome={"return": 1}) for s in sides]
        caller = dict(callerClasses={"Caller.class": pin}, observations=rows)
        obs = dict(schema="public-observations/v1", runtimeSha256=pin, comparisonSha256=pin, inputs={"Caller.java": pin},
                   launcherSha256=pin, deployments=dict(pins=caller))
        run = dict(schema="project-execution/v1", jdk="21", job="fresh", observations="observations.json", planSha256=pin,
                   handoffSha256=pin, classpath=dict(pins={s: [dict(file="archive", sha256=pin)] for s in sides}),
                   rows=[dict(side=s, claim="control", kind="finite", outcome={"return": 1}) for s in sides])
        self.assertEqual(len(jvm_comparison.readings(run, obs, runtime, pin, "fresh")), 2)
        for change in (dict(rows=run["rows"][:1]), dict(measurement=dict(reused=True)), dict(job="old")):
            with self.assertRaises(ValueError):
                jvm_comparison.readings(dict(run, **change), obs, runtime, pin, "fresh")
        rows[1]["outcome"] = {"return": True}
        with self.assertRaisesRegex(ValueError, "differ"):
            jvm_comparison.readings(run, obs, runtime, pin, "fresh")

        # A matching return alone cannot support a registered file effect.
        from loop_review import optional_audit
        expected = {"return": "ok", "files": {"windows.txt": pin}}
        for trial in rows:
            trial.update(outcome=expected, prediction="matched")
        rows[1]["outcome"] = {"return": "ok", "files": {"windows.txt": "b" * 64}}
        run.update(roleAdmission={}, url="local", revisions={s: s for s in sides})
        claims = dict(control=dict(expected={s: expected for s in sides}))
        execution = ({("control", r["side"]): r for r in rows}, dict(deployment="pins"), run, obs)
        with self.assertRaisesRegex(ValueError, "file prediction"):
            optional_audit._grade(claims, execution, {}, baseline=False)
        rows[1]["prediction"] = "refuted"
        grades = optional_audit._grade(claims, execution, {}, baseline=False)
        self.assertEqual(grades["control"]["sides"]["fix"]["conclusion"], "unexpected difference")

    def test_stricter_controls_trace_the_first_loss_through_mutual_checks_in_one_assessment(self):
        from loop_review import controls

        def row(key, control, failures, case="one"):
            return dict(case=case, id=key, control=control, failures=failures, gap=None,
                        role="Intent" if key == "target" else "Control", verdict="established")

        rows = [row("target", "a", []), row("a", "b", []), row("b", "a", ["stable"]),
                row("a", "a", [], case="another"), dict(gap="Already open")]
        users = controls._dependents(rows)
        direct = controls._choice(rows, users, {"stable"}, {"Control"})
        self.assertEqual((direct["reopened"], direct["intended"], direct["unexpected"]), ({"2": [2]}, 1, 0))
        full = controls._choice(rows, users, {"stable", "cascade"}, {"Control"})
        self.assertEqual(full["reopened"], {"0": [0, 1, 2], "1": [1, 2], "2": [2]})
        self.assertEqual((full["firstUnexpected"], full["indirect"], full["preserved"], full["unknown"]), (0, 2, 1, 1))
        self.assertFalse(controls._choice(rows, users, {"cascade"}, set())["changed"])

    def test_finite_candidate_preserves_call_order_and_self_control_when_removing_evidence(self):
        import json
        from loop_review import control_source, finite_calls, finite_v1

        claim = dict(id="sample", role="Control", control="sample", domain="one input", falsifier="another result",
                     expected={s: {"return": "ok"} for s in ("parent", "fix")},
                     sides={s: dict(kind="finite original JVM", receipt="observations.json", conclusion="matched")
                            for s in ("parent", "fix")})
        def candidate(question, control, agrees):
            self.assertEqual(next(iter(question["expected"])), "parent")
            if control is not None:
                self.assertIs(control, question)
            return finite_v1.qualify(question, control, agrees)

        inputs = finite_calls.inputs([[[claim, claim], True]])
        reply = dict(finite_calls.answer(json.loads(inputs), candidate), inputsSha256=digest(inputs))
        first, *others = control_source._answers(reply, digest(inputs), 8)
        self.assertEqual(first["verdict"], "established")
        self.assertEqual([r["verdict"] for r in others], ["open"] * 7)
        reply["order"][0] = False
        with self.assertRaises(ValueError):
            control_source._answers(reply, digest(inputs), 8)

    def test_publisher_regression_keeps_the_intact_question_behind_a_failed_omission(self):
        from loop_review import control_cases

        rows = [dict(id=i, control=9, verdict="established") for i in range(3)]
        labels = [(kind, i) for i in range(3) for kind in ("history", "invariant")]
        yes, unknown = (dict(verdict=v, sides={}) for v in ("established", "open"))
        keep, (first,) = control_cases._select(rows, labels, [yes, unknown] * 3,
                                               [[yes, unknown, yes, unknown, yes, yes]])
        self.assertEqual(keep, {0, 2})
        self.assertEqual(first["invariant"]["call"], 5)

    def test_finite_replay_regrades_controls_before_accepting_a_fresh_answer(self):
        import json
        from loop_review import jvm_comparison, jvm_replay, review_reference

        packet, _ = files.unpack(review_reference._example("hop-test.loop"), review_reference.EXAMPLES["hop"][2])
        publication = json.loads(packet["published"])
        questions = list(enumerate(publication["qualifiedQuestions"]))
        claims = jvm_replay._registration(publication, questions, "pins")
        gate = publication["environmentAdmission"]
        fresh = jvm_comparison._execution(packet["after"], packet["fact"], publication)

        def assess():
            return jvm_replay._assess(questions, jvm_replay._grade(claims, fresh, gate, baseline=False))

        results, omitted = assess()
        self.assertEqual([q["verdict"] for q in results], ["established"] * 2)
        self.assertEqual([o["opened"] for o in omitted if o["id"] == "factory"], [["factory", "legacy"]] * 2)
        control = fresh.values["factory", "fix"]
        control["outcome"] = {"return": "different"}
        with self.assertRaisesRegex(ValueError, "worker prediction"):
            assess()
        control["prediction"] = "refuted"
        changed, _ = assess()
        self.assertEqual([q["verdict"] for q in changed], ["open"] * 2)
        self.assertEqual([s["grade"] for s in changed[0]["sides"].values()], ["matched"] * 2)
        control["bindingBlocker"] = "unexpected caller"
        with self.assertRaises(jvm_replay.Unsupported):
            assess()

    def test_prepared_test_requires_matching_junit_and_task_counts_at_the_requested_revision(self):
        from loop_review import prepared_logs

        revision = "a" * 40
        spec = dict(name="fix", run=f"CASE_FIX={revision} bash task.sh",
                    promises=dict(tests=dict(min=1, reports=["reports/**/*.xml"])))
        tests = dict(type="tests", source="junit-xml", reports=2, executed=7, skipped=1, failed=0, errors=0,
                     promised=dict(min=1), unreadable=[], unmet=[])
        step = dict(evidence=[tests], status="passed", expectExit=[0], exitCode=0)
        record = dict(case="reader", step="fix", revision=revision, buildExit=0, reports=2,
                      tests=8, skipped=1, failures=0, errors=0)
        self.assertEqual(prepared_logs._counts({}, spec, step, encode(record))["executed"], 7)
        for changed in (dict(tests=7), dict(skipped=0), dict(revision="b" * 40), dict(buildExit=1)):
            with self.assertRaises(ValueError):
                prepared_logs._counts({}, spec, step, encode(dict(record, **changed)))
        with self.assertRaises(ValueError):
            prepared_logs._counts({}, spec, step, (encode(record) + b"\n") * 2)

    def test_recheck_joins_by_identity_and_refuses_a_replaced_exception(self):
        old = history()
        job, = old["jobs"]
        step, = job["steps"]
        step.update(wall=350, journal=None)
        broad = files.review(old, digest(encode(old)), dict(engine.DEFAULT, multiplier=1, allow=["all"]))
        named = files.review(old, broad["historySha256"], dict(broad["policy"], keepJobs=["one"]), broad)
        later = dict(old, jobs=[dict(job, id="earlier"), dict(job, sources=[]), dict(id="two", gap="missing receipt")])
        current, delta = recheck.compare(named, later, digest(encode(later)))
        conflict = implementation.conflicts(current)
        self.assertEqual(conflict["minimum"], 1)
        group, = conflict["groups"]
        self.assertEqual([v["example"] for v in group["choices"]], ["earlier", "one"])
        offer = edits.offer(current, edits.alternatives(current), edits.identity(current))
        self.assertEqual(offer["restored"], 1)
        extended = files.review(later, current["historySha256"], edits.by_purpose(current), current)
        edits.check(extended, offer["proposal"]["preview"])
        self.assertEqual(implementation.conflicts(extended)["groups"], [])
        self.assertEqual(delta["counts"], {"added": 2, "references": 1})
        self.assertEqual(delta["additions"]["unknown"], 1)
        self.assertEqual(delta["newPassingCrossings"], ["earlier"])
        later["jobs"][1]["contextSha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "named exception"):
            recheck.compare(named, later, digest(encode(later)))

    def test_numbered_fork_round_trip_and_notification_boundary(self):
        h = history()
        h["jobs"].append(dict(id="two", gap="missing receipt"))
        inbox = {"one": dict(otherAttention=0, conflicts=0, notificationSha256="b" * 64)}
        original = files.review(h, digest(encode(h)), dict(engine.DEFAULT, warning=5))
        package, private = bundle.seal(h, original, inbox)
        for withheld in (b"single-experiment", b"verification/jobs", b"b" * 64, private["nonces"][0].encode()):
            self.assertNotIn(withheld, encode(package))
        review, evidence = bundle.inspect(package)
        self.assertEqual(review["summary"]["unknown"], 1)
        self.assertEqual(review["inbox"]["changed"], 1)
        key = "job-000001"
        child = files.review(package["history"], review["historySha256"], dict(review["policy"], keepJobs=[key]), review)
        self.assertEqual(dict(review["rows"][0], **edits.alternatives(review)[key]), child["rows"][0])
        restored = bundle.reconcile(package, evidence, child, h, inbox, None)
        self.assertEqual(restored["policy"]["keepJobs"], ["one"])
        self.assertEqual(restored["fork"]["restored"], ["one"])
        changed = files.review(package["history"], review["historySha256"], dict(engine.DEFAULT, multiplier=1))
        self.assertIsNone(changed["rows"][0]["delivery"]["after"])
        self.assertEqual(changed["inbox"]["open"], 1)
        with self.assertRaisesRegex(ValueError, "no supported"):
            outbox.plan(changed, 16)

        journal = outbox.Journal(outbox.plan(review, 16))
        journal.apply(journal.proposal())
        outputs = journal.expected()
        cut = journal.packet(outputs)
        self.assertEqual(outbox.verify(review, cut)["rows"][0]["status"], "awaiting acknowledgement")
        with self.assertRaisesRegex(ValueError, "sink differs"):
            journal.proposal({})
        journal.apply(journal.proposal(outputs))
        settled = journal.packet(outputs)
        outbox.require_prefix(cut, settled)
        self.assertTrue(outbox.verify(review, settled)["complete"])
        with self.assertRaisesRegex(ValueError, "missing"):
            outbox.verify(review, dict(settled, outputs={}))
        with self.assertRaisesRegex(ValueError, "unexpected event"):
            outbox.verify(child, settled)

    def test_open_one_record_and_reject_misattribution(self):
        h = history()
        h["jobs"].append(dict(h["jobs"][0], id="two"))
        pkg, private = bundle.seal(h, files.review(h, digest(encode(h)), engine.DEFAULT), {})
        pin = bundle.authenticate(pkg)
        item = bundle.disclose(pkg, private, h, "job-000002")
        _, evidence = bundle.inspect(pkg, [item], pin)
        self.assertEqual(list(evidence["opened"]), ["job-000002"])
        self.assertEqual(evidence["opened"]["job-000002"]["fact"], h["jobs"][1])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            bundle.inspect(pkg, publisher="0" * 64)
        for tampered in (dict(item, index=1), dict(item, fact=dict(item["fact"], id="one"))):
            with self.assertRaisesRegex(ValueError, "opening"):
                bundle.inspect(pkg, [tampered])
        with self.assertRaisesRegex(ValueError, "signed digest"):
            bundle.inspect(dict(pkg, history=dict(pkg["history"], jobs=pkg["history"]["jobs"][1:])))
        with self.assertRaisesRegex(ValueError, "signature"):
            bundle.inspect(dict(pkg, body=dict(pkg["body"], originalReceiptSha256="0" * 64)))

    def test_same_request_supports_a_warning_edit_only(self):
        h = history()
        self.assertNotIn(b"unpublished command", encode(h))
        job, = h["jobs"]
        self.assertEqual([e["action"] for e in job["lineage"]["events"]], ["add", "start"])
        sha = digest(encode(h))
        with mock.patch("subprocess.Popen", side_effect=AssertionError), mock.patch("socket.socket", side_effect=AssertionError):
            changed = engine.review(h, sha, dict(engine.DEFAULT, multiplier=1))
            warned = engine.review(h, sha, dict(engine.DEFAULT, warning=5, allow=["legacy"]))
        row, = changed["rows"]
        self.assertEqual((row["checkedJournals"], row["outcome"], row["after"]),
                         (1, "unexpected", {"timeout": 300, "warning": None}))
        self.assertNotEqual(row["recordedRequest"], row["candidateRequest"])
        self.assertFalse(row["steps"][0]["crossed"])  # already over the old threshold
        other, = warned["rows"]
        self.assertEqual(other["recordedRequest"], other["candidateRequest"])
        self.assertEqual((other["outcome"], other["after"]["warning"]), ("intended", False))

    def test_divergent_baseline_and_gaps_are_never_preserved(self):
        h = history()
        good, = h["jobs"]
        h["jobs"] += [dict(good, id="two", timeout=399), dict(id="unknown", gap="missing receipt")]
        s = engine.review(h, digest(encode(h)), engine.DEFAULT)["summary"]
        self.assertEqual((s["violations"], s["unknown"], s["preserved"]), (1, 2, 1))

    def test_share_a_fork_and_detect_edits(self):
        h = history()
        step, = h["jobs"][0]["steps"]
        step.update(wall=400, journal=None)
        with tempfile.TemporaryDirectory() as folder:
            source, saved = Path(folder) / "history", Path(folder) / "receipt"
            sha = files.save(source, h)
            parent = engine.review(h, sha, dict(engine.DEFAULT, multiplier=2))
            child = engine.fork(engine.review(h, sha, dict(parent["policy"], keepJobs=["one"])), parent)
            self.assertEqual(child["fork"]["coveredPasses"], 1)
            files.put(saved, encode(files.receipt(child)))
            imported = files.verify(saved, *files.load(source, sha))
            self.assertEqual(imported, child)
            self.assertEqual(page.render(imported), page.render(child))
            saved.write_bytes(saved.read_bytes().replace(b'"coveredPasses":1', b'"coveredPasses":0'))
            with self.assertRaisesRegex(ValueError, "differs from replay"):
                files.verify(saved, *files.load(source))
            source.write_bytes(source.read_bytes().replace(b'"passed"', b'"failed"'))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                files.load(source)


if __name__ == "__main__":
    unittest.main()
