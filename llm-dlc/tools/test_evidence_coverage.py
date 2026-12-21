"""Adversarial offline controls. No repository changes, agent launches or handler dispatch."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evidence_coverage as reader
from factory_events import Group, Java, ROOT, identity, key, digest


def rows(group):
    return [dict(r, id=identity(r["source"], r["key"])) for r in group.rows]


def analyze(streams, **extra):
    report = dict(scope={"test": 1}, streams={s: dict(status="verified", priorImports="excluded")
                                              for s in streams}, sources=[])
    return reader.analyze(report, streams, dict(dict(calls=[], exhaustive=False), **extra))


class BriefEvidence(unittest.TestCase):
    def test_receipt_history_is_distinct_from_scoped_live_refusals_and_execution(self):
        import admission_history as admission
        import brief_evidence
        from factory_events import job_events
        spec = dict(id="example", outputs=["verification/experiments/example"])
        diagnostic = "missing registered project input: private-file"
        refused = admission.decision(spec, "b"*40, "c"*64, "invalid", diagnostic)
        pin, data = admission.observation(spec["id"], refused)
        run = Group(None)
        run.add("runner-admission/example", pin, "JobAdmissionRefused", data)
        unrelated = dict(spec, id="another")
        pin, data = admission.observation("another", admission.decision(
            unrelated, "b"*40, "c"*64, "invalid", diagnostic))
        run.add("runner-admission/another", pin, "JobAdmissionRefused", data)
        receipt = dict(id="example", job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                       sourceCommit="b"*40, status="passed", startedAt="then", finishedAt="later",
                       timing=dict(queue=dict(admittedAt="then", decisions=[dict(state="invalid", why=diagnostic)])))
        raw = json.dumps(receipt).encode()
        native = dict(jobs=[], results=[], legs=[])
        brief_evidence._job(native, "receiver", "example", json.dumps(spec).encode(), raw, ROOT)
        self.assertNotIn("private-file", json.dumps(native))
        self.assertEqual(native["results"][0]["ref"], "receipt/example/" + digest(raw))
        self.assertEqual(native["results"][0]["decisions"][0]["reason"], "missing-or-unrecognized-input")
        self.assertEqual(native["results"][0]["assessment"], "inapplicable")
        pending = analyze({"receiver": rows(run)}, legs=[], jobs=native["jobs"])
        self.assertEqual([r["job"] for r in pending["admissionRefusals"]], ["example"])
        self.assertEqual(pending["counts"]["executions"], 0)
        run.rows.extend(job_events.receipt_events("example", raw))
        report = analyze({"receiver": rows(run)}, **native)
        self.assertEqual(report["counts"]["executions"], 1)
        self.assertEqual(report["results"][0]["state"], "matched")
        self.assertEqual(len(report["admissionRefusals"]), 1)
        receipt["job"]["sha256"] = "d"*64
        with self.assertRaises(ValueError):
            brief_evidence._job(native, "receiver", "example", None, json.dumps(receipt).encode(), ROOT)

    def test_writer_attempt_and_explicit_step_are_independent_even_with_the_same_candidate(self):
        import brief_evidence
        from unittest.mock import Mock
        payload = dict(repository="repo", submission="sub", attempt="try", candidate="a"*40,
                       before="b"*40, tree="c"*40)
        worker, receiver = Group(None), Group(None)
        request = worker.add("writer/repo", "req", "SubmissionRecorded", dict(payload=payload), "inv", "sel")
        receiver.add("writer/repo", "req", "SubmissionRecorded", dict(payload=payload))
        wrong = dict(payload, state="accepted", after="a"*40, attempt="another")
        receiver.add("writer/repo", "other", "CommitLanded", dict(payload=wrong), request)
        turn = dict(stream="worker", invocation="inv", event="sel",
                    candidates=[dict(event=request, candidate="a"*40)])

        def joined():
            return brief_evidence.commits([turn], {"worker": rows(worker), "integration": rows(receiver)}, {})

        self.assertEqual(joined()[0]["writer"], "unconfirmed")
        receiver.add("writer/repo", "land", "CommitLanded",
                     dict(payload=dict(payload, state="accepted", after="a"*40)), request)
        result = joined()
        self.assertEqual(result[0]["writer"], "CommitLanded")
        history = Mock()
        history.contributions.return_value = dict(head="head", commit="a"*40, assertions=[
            dict(id="ok", scope="invocation", invocation="inv", withdrawn_by=None),
            dict(id="prior", scope="invocation", invocation="inv", withdrawn_by="withdrawal"),
            dict(id="other", scope="invocation", invocation="different", withdrawn_by=None),
            dict(id="broad", scope="session", withdrawn_by=None)])
        brief_evidence.assertions(dict(commits=result), [("worker", history, "copy", "head")])
        self.assertEqual(result[0]["assertions"], ["ok"])
        history.contributions.assert_called_once_with("a"*40, offline="copy", at="head")
        step = "c"*32
        candidate = dict(result[0], invocation=step, ancestry=dict(included=True))
        observation = dict(turn, invocation=step, controllerBound=True, supplied="s", binding="b", result={"exit": 0})
        def suggestions(*candidates):
            report = dict(commits=[dict(row) for row in candidates], clients=dict(observations=[observation]))
            brief_evidence.assertions(report, [("worker", history, "copy", "head")])
            return [r["suggestedLink"] for r in report["commits"] if "suggestedLink" in r]
        self.assertEqual(suggestions(candidate), [])
        history.contributions.return_value["assertions"] = []
        self.assertEqual(suggestions(candidate), [["itl", "link", "--invocation", step, "a"*40]])
        self.assertEqual(suggestions(candidate, candidate), [])
        self.assertEqual(suggestions(dict(candidate, ancestry=None)), [])
        receiver.add("writer/repo", "sat", "SubmissionSatisfied",
                     dict(payload=dict(payload, state="satisfied", after="b"*40)), request)
        self.assertEqual(joined()[0]["writer"], "ambiguous")

    def test_java_readback_verifies_the_review_pins_without_claiming_live_observation(self):
        import java_readback as java
        directory = next(ROOT.glob("verification/projects/spring-projects/spring-boot/52179/*-*"))
        case = directory.relative_to(ROOT).as_posix()
        attempt, = json.loads((directory / "review.json").read_bytes())["attempts"]
        job = attempt["job"]
        pin = dict(job=job, receipt=attempt["receiptSha256"], sourceCommit=attempt["sourceCommit"])
        item, = java._project(ROOT, case, {job: pin})
        self.assertEqual((item["registrations"], len(item["judgments"])), (5, 10))
        self.assertNotIn("stream", item)
        for other in ({}, {job: dict(pin, sourceCommit="0"*40)}, {job: dict(pin, receipt="1"*64)}):
            with self.assertRaises(ValueError):
                list(java._project(ROOT, case, other))
        rev = "c" * 40
        row = dict(item, revision=rev, ref=key(rev, item))
        data = dict(results=[pin], sources=[dict(ref=rev, status="admitted tree")], javaReadback=[row])
        java.validate(data)
        self.assertIsNone(java.project(dict(outputs=["verification/projects/a/b/../c/runs"])))
        for field in ("planSha256", "handoffSha256", "reviewSha256", "executionSha256"):
            with self.assertRaises(ValueError):
                java.validate(dict(data, javaReadback=[dict(row, **{field: "a"*64})]))
        empty_item = dict(job=job, case=case, receipt=pin["receipt"], sourceCommit=pin["sourceCommit"], judgments=[])
        empty_row = dict(empty_item, revision=rev, ref=key(rev, empty_item))
        java.validate(dict(data, javaReadback=[empty_row]))
        for bad in (
            {"ref": "x"},
            dict(row, revision=123),
            dict(row, receipt=[]),
            dict(row, sourceCommit={}),
            dict(row, judgments=[dict(claim="q1", status="established", role="side")]),
            dict(row, judgments=[dict(claim="q1", status="established", role="pair", side="fix")]),
            dict(row, planSha256=None),
            dict(row, judgments=["not-a-dict"]),
            dict(row, judgments=[dict(row["judgments"][0], claim=1)]),
            dict(row, judgments=[dict(row["judgments"][0], extra="x")]),
            dict(empty_row, extra="x"),
        ):
            # Keep the digest consistent so these exercise the payload checks.
            bad["ref"] = key(bad.get("revision"), {k: v for k, v in bad.items() if k not in ("ref", "revision")})
            with self.assertRaisesRegex(ValueError, "invalid Java readback"):
                java.validate(dict(data, javaReadback=[bad]))
        with self.assertRaisesRegex(ValueError, "invalid Java readback"):
            java.validate(dict(data, results=[dict(pin, receipt={})]))
        from unittest.mock import patch
        with patch("evidence_match.reconcile", side_effect=AssertionError):
            out = {}
            java.export(None, rev, {}, out, {}, None)
            self.assertEqual(out["javaReadback"], [])
        with self.assertRaisesRegex(ValueError, "no matching collector"):
            analyze({}, legs=[], javaReadback=[row])

    def test_queue_name_and_preparation_cannot_claim_a_global_hold_or_a_foreign_landing(self):
        import brief_evidence
        g = Group(None)
        revision = "a"*40
        p = dict(repository="repo", state="accepted", after=revision, candidate=revision)
        landing = g.add("writer/repo", "land", "CommitLanded", dict(payload=p))
        data = dict(subject=key("wanted"), revision=revision, journalSha256="c"*64)
        g.add("queue-lifecycle", "initial", "QueueTransitionRecorded",
              dict(data, before=None, after="queued", operations=[]), landing)
        g.add("queue-lifecycle", "prep", "QueueObservationRecorded",
              dict(data, action="preparation", state="ready", generation="d"*64), landing)
        step = dict(data, before="queued", after="domain", operations=[dict(event="phase-start", actor="queue", phase="domain")])
        g.add("queue-lifecycle", "phase", "QueueTransitionRecorded", step, landing)
        g.add("queue-lifecycle", "elsewhere", "QueueTransitionRecorded", dict(step, subject=key("other")), landing)
        g.add("queue-lifecycle", "hold", "QueueTransitionRecorded", dict(data, subject=None, before="open",
              after="held", operations=[dict(event="hold", actor="watcher")]), landing)
        wrong = g.add("queue-lifecycle", "wrong", "QueueTransitionRecorded", dict(step, revision="b"*40), landing)
        gaps = []
        events = brief_evidence.queue({"s": rows(g)}, dict(legs=[dict(entry="wanted", repository="repo")]),
                                      lambda s, r: gaps.append(r["id"]))
        self.assertEqual([r["scope"] for r in events], ["entry", "preparation", "entry", "global"])
        self.assertEqual(events[0]["after"], "queued")
        self.assertEqual(events[2]["operations"][0]["phase"], "domain")
        self.assertEqual(gaps, [wrong])

    def test_verified_origin_is_scoped_to_its_worktree_and_reuse_is_not_a_write(self):
        import brief_evidence
        turns = [dict(stream=s, event="same") for s in ("worker", "foreign")]
        result = dict(job="job", status="passed", origin="attributed", state="matched", requesters=[
            dict(action="write", stream="worker", turns=["same"], event="written"),
            dict(action="reuse", stream="foreign", turns=["same"], event="other")])
        report = dict(clients=dict(observations=turns), results=[result, dict(result, state="unverified"),
                      dict(result, origin="ambiguous")])
        brief_evidence.attach_work(report)
        self.assertEqual([len(t["work"]) for t in turns], [1, 0])
        self.assertEqual(turns[0]["work"][0]["resolution"], "written")

    def test_summary_keeps_cycle_zero_and_counts_all_verified_outcomes(self):
        results = [dict(state="matched", origin="attributed", status=value)
                   for value in ("passed", "failed", "error", "timeout", "out-of-memory", "cancelled",
                                 "withheld", None, "unrecognized private status")]
        results.append(dict(state="unverified", origin="unknown", status="timeout"))
        results[1]["readinessVerdict"] = "withheld"
        rendered = "\n".join(reader.summary(dict(
            status="partial", reasons={}, nativeSessions=[], results=results, reviews=[], queue=[],
            counts=dict(unconfirmedSubmissions=0, missingCalls=0, totalCalls=0, exhaustive=True,
                        observedCalls=0, resolutions=0, jobs=0, results=0, executionRetries=0),
            plans=dict(facts=0, observations=[], operations=[], observedCalls=0),
            controllers=[dict(stream="worker", binding="b", state="matched", phase="review", selections=2,
                              results=[], cycleDecisions=[], compactionPolicy=[])],
            clients=dict(knownCalls=0, matchedFacts=0, observations=[
                dict(stream="worker", controllerBound=True, legBinding="b", client="claude", purpose="compact",
                     cycle=0, paired=0, candidates=[], work=[], policy=dict(permissionMode="auto")),
                dict(stream="worker", controllerBound=True, legBinding="b", client="codex", purpose="cycle",
                     cycle=None, paired=1, candidates=[], work=[],
                     policy=dict(sandbox="danger-full-access", journalAccess="not-needed"))]))))
        self.assertIn("claude compact 0 ·", rendered)
        self.assertIn("permission mode auto · sandbox and journal access unknown", rendered)
        self.assertIn("no extra journal grant needed", rendered)
        self.assertIn("codex cycle ? ·", rendered)
        self.assertIn("9 independently matched receipts", rendered)
        self.assertIn("1 passed · 1 failed · 1 error · 1 timeout · 1 out-of-memory · 1 cancelled · 1 withheld · 2 unknown", rendered)
        self.assertIn("Readiness withheld on 1 matched receipt", rendered)
        self.assertNotIn("unrecognized private status", rendered)

    def test_readiness_is_distinct_from_the_receipt_status(self):
        import brief_evidence
        from factory_events import job_events
        spec = dict(id="resolve", workload="resolution", labels={"readiness": ["d"*64]})
        conclusion = dict(verdict="withheld", readiness=[dict(key="d"*64, verdict="withheld", why="private")])
        receipt = dict(id="resolve", status="failed", sourceCommit="a"*40, startedAt="then", finishedAt="later",
                       job=dict(spec=spec, sha256=job_events.spec_digest(spec)), outputs=[], conclusion=conclusion)
        native = dict(jobs=[], results=[])
        raw = json.dumps(receipt).encode()
        brief_evidence._job(native, "receiver", "resolve", None, raw, ROOT)
        group = Group(None)
        group.rows.extend(job_events.receipt_events("resolve", raw))
        result, = analyze({"receiver": rows(group)}, **native)["results"]
        self.assertEqual((result["status"], result["readinessVerdict"]), ("failed", "withheld"))
        self.assertNotIn("private", json.dumps(native))
        native.update(calls=[], exhaustive=False)
        reader.validate_native(native, {})
        with self.assertRaisesRegex(ValueError, "already supplied"):
            brief_evidence.enrich(ROOT, "receiver", native, {})
        native["results"][0]["readinessVerdict"] = "bad"
        with self.assertRaisesRegex(ValueError, "invalid readiness verdict"):
            reader.validate_native(native, {})


class Coverage(unittest.TestCase):
    def test_invocation_only_and_repeated_blocked_plan_facts(self):
        group = Group(None)
        selection = group.add("agent-client/agy", "s", "ContextSelected",
                              dict(attempt="first", session="s", invocation="i"), "i")
        source = "java/case"
        plan = group.add(source, key("plan", 0, "pin"), "PlanRecorded",
                         dict(case="case", revision=0, planSha256="pin"))
        blocker = group.add(source, key("blocker", plan), "PlanBlockerRecorded",
                            dict(planSha256="pin", firstBlockerSha256="b"), plan)
        for context in (selection, None):
            group.add(source, key("PlanCheckBlocked", "i", plan, context), "PlanCheckBlocked",
                      dict(invocation="i", planSha256="pin"), plan, "i", context, blocker)
        calls = [dict(ref=str(i), stream="worker", case="case", planSha256="pin", kind="PlanCheckBlocked",
                      selection=selection if i < 2 else None, due=True) for i in range(3)]
        report = analyze({"worker": rows(group)}, plans=calls)
        plans = report["plans"]
        self.assertEqual((plans["knownCalls"], plans["facts"], plans["matchedFacts"]), (3, 2, 1))
        self.assertEqual([r["state"] for r in plans["comparisons"]], ["shared fact", "shared fact", "unknown"])
        self.assertEqual(len(plans["unmatched"]), 1)
        self.assertNotIn("selection", plans["observations"][-1])

    def test_lost_ack_readback_and_invalid_resolution_do_not_erase_the_call(self):
        group = Group(None)
        call = group.add("jobs/direct", "call", "JobSubmitted",
                         dict(job="j", work=None, request="q", attempt="a"))
        group.add("jobs/direct", "bad", "JobResolved", {"returned": "wrong"}, call)
        roster = [dict(ref="x", job="j", route="direct", stream="w", attempt="a", due=True)]
        early = analyze({"w": []}, calls=roster, legs=[])
        late = analyze({"w": rows(group)}, calls=roster, legs=[])
        self.assertEqual(early["counts"]["missingCalls"], 1)
        self.assertEqual(late["counts"]["matchedCalls"], 1)
        self.assertEqual(late["counts"]["unresolvedCalls"], 1)
        self.assertEqual(len(late["gaps"]), 1)
        self.assertEqual(late["observations"][0]["turns"], [])
        self.assertEqual(reader.compare(early, late)["newlyVisible"][0]["event"], call)
        prior = [dict(r, _prior=True) for r in rows(group)[:1]]
        self.assertFalse(analyze({"w": prior})["observations"])

    def test_result_and_tool_arrive_later_and_source_loss_cannot_count_as_recovery(self):
        group = Group(None)
        selected = group.add("agent-client/agy", "s", "ContextSelected",
                             dict(attempt="a", session="s", invocation="i", promptSha256="p", number=1), "i")
        native = dict(stream="w", session="s", client="agy", number=1, promptSha256="p", ref="r", due=True)
        first = analyze({"w": rows(group)}, turns=[native])
        before = deepcopy(first)
        supplied = group.add("agent-client/agy", "d", "ContextSupplied", dict(attempt="a"), selected)
        bound = group.add("agent-client/agy", "b", "ThreadBound", dict(attempt="a", thread="t"), supplied)
        group.add("agent-client/agy", "open", "ToolStarted", dict(attempt="a", tool="file_read"), bound)
        group.add("agent-client/agy", "done", "ClientAttempt", dict(attempt="a", outcome="success"), bound)
        second = analyze({"w": rows(group)}, turns=[native])
        delta = reader.compare(first, second)
        self.assertEqual(first, before)
        self.assertEqual({i["unit"] for i in delta["newlyVisible"]}, {"supplied", "binding", "tool", "result"})
        self.assertEqual(second["clients"]["observations"][0]["paired"], 0)
        lost = reader.compare(second, analyze({}, turns=[native]))
        self.assertTrue(lost["noLongerVisible"])
        self.assertFalse(lost["newlyRecovered"])
        self.assertEqual(lost["later"]["clients"]["comparisons"][0]["state"], "unavailable")
        # Incomplete native turns/plans entries stay unknown instead of crashing.
        incomplete = analyze(
            {"w": rows(group)},
            turns=[dict(stream="w", session="s", client="agy", number=1, ref="partial-turn")],
            plans=[dict(stream="w", case="c", kind="PlanChecked", ref="partial-plan")],
        )
        self.assertEqual(incomplete["clients"]["comparisons"][0]["state"], "unknown")
        self.assertEqual(incomplete["plans"]["comparisons"][0]["state"], "unknown")

        # The retained fixture has no controller chain. Selection matching
        # is independent of the separate missing-controller finding.
        dispatch = group.add("agent-client/agy", "other", "ContextSelected",
                             dict(attempt="b", session="s", invocation="j", promptSha256="p", number=2,
                                  legBinding="leg", run="run"), "j", "leg")
        exact = dict(native, number=2, selection=dispatch, invocation="j", legBinding="leg", ref="dispatch")
        overlap = dict(native, number=2, ref="legacy")
        partial = dict(exact, ref="incomplete", legBinding=None)
        wrong = dict(exact, ref="other-leg", legBinding="other")
        for roster in ([native, overlap, exact, partial, wrong], [wrong, exact, partial, overlap, native]):
            mixed = analyze({"w": rows(group)}, legs=[], turns=roster)["clients"]
            self.assertEqual(mixed["matchedFacts"], 2)
            self.assertEqual({r["expected"]: r["state"] for r in mixed["comparisons"]},
                             {"r": "matched", "dispatch": "matched", "legacy": "ambiguous",
                              "incomplete": "unknown", "other-leg": "missing"})
        self.assertFalse(analyze({"w": rows(group)}, legs=[], turns=[wrong, partial])["clients"]["observations"])

    def test_runner_finishes_join_other_journals_only_by_exact_stage_and_keep_prefix_context(self):
        from factory_events import job_events
        worker, collector = Group(None), Group(None)
        job, token, pin = "job", "job.001.abcdef", "b"*64
        source = "runner-attempts/job"
        spec = dict(id=job)
        data = dict(job=job, attempt=token)
        start = worker.add(source, token, "RunnerAttemptOpened", dict(**data, sourceCommit="a"*40))
        end = worker.add(source, token + "/end", "RunnerAttemptFinished", dict(**data, status="passed"), start)
        worker.add(source, token + "/stage", "RunnerResultStaged",
                   dict(**data, status="passed", stagedSha256=pin), end)
        receipt = dict(id=job, job=dict(spec=spec, sha256=job_events.spec_digest(spec)), status="passed",
                       startedAt="a", finishedAt="b", attempt=dict(id=token), sourceCommit="a"*40,
                       collected=dict(at="c", staged=pin))
        collector.rows.extend(job_events.receipt_events(job, json.dumps(receipt).encode()))
        work, results = rows(worker), rows(collector)
        work[0]["_prior"] = True
        first = analyze({"worker": work})
        self.assertFalse(first["runnerFinishes"][0]["receipts"])
        self.assertFalse(first["gaps"])
        self.assertFalse(first["results"])
        joined = analyze({"worker": work, "collector": results})
        self.assertEqual(joined["runnerFinishes"][0]["receipts"],
                         [dict(stream="collector", event=results[0]["id"])])
        work[-1]["data"]["stagedSha256"] = "e"*64
        self.assertFalse(analyze({"worker": work, "collector": results})["runnerFinishes"][0]["receipts"])

    def test_loop_compactions_bind_to_one_turn_and_keep_unknown_values_private(self):
        import loop_events as loop
        from unittest.mock import patch
        from test_factory_events import History
        from tempfile import TemporaryDirectory
        from pathlib import Path
        journal = History(Path("."))
        inv, session, leg, selection = (ch*32 for ch in "abcd")
        turn = dict(selection=selection, invocation=inv, itlSession=session, legBinding=leg,
                    client="agy", cycle=2, purpose="cycle")
        env = dict(ITL_EVENT_SESSION=session, ITL_EVENT_LOOP_KIND="cycle", ITL_EVENT_LOOP_CYCLE="2")
        with TemporaryDirectory() as home, patch.object(loop.factory_launch, "destination", return_value=journal):
            def begin(manual=False):
                path = Path(home) / ("feature-loop-observation." + str(manual))
                path.touch(mode=0o600)
                env.update(ITL_EVENT_LOOP_MARKER=str(path), ITL_EVENT_LOOP_KIND="compact" if manual else "cycle")
                loop.notify(env, journal, "e"*32 if manual else inv, leg, "agy", None if manual else selection)
                return loop.Progress(path, "/fixture", manual)
            observer = begin()
            boundary = observer.boundary(dict(reported_input_tokens=91, pre_tokens=True, summary="private"))
            question = observer.question(boundary, 7)
            observer.decision(question, "continue")
            manual = begin(True)
            manual.boundary(dict(trigger="manual", preTokens=320, postTokens=34))
            manual.result(dict(subtype="success", result="private"), dict(turnUsd=0.25))
            manual.close()
        events = list(journal.rows.values())
        self.assertNotIn("private", json.dumps(events))
        legs = {leg: {}}
        loop.attach(events, legs, [turn], None)
        first, second = legs[leg]["compactions"]
        self.assertEqual((first["reportedInput"], first["before"], first["after"], first["decision"]),
                         (91, None, None, "continue"))
        self.assertEqual(second["boundaries"][0]["after"], 34)
        self.assertEqual(second["results"][0]["turnUsd"], 0.25)
        events[2]["inputs"][0] = "e"*32
        gaps = []
        loop.attach(events, {leg: {}}, [turn], gaps.append)
        self.assertEqual(gaps, [events[2]])

    def test_turn_outcome_depends_only_on_the_leg_owning_that_selection(self):
        import run_events
        import writer_events
        brief = dict(briefId="b1", revision=1, definitionSha256="d" * 64)
        multi = Group(None)
        leg_rows = []
        seq = 1
        for idx, ended in ((1, True), (2, False)):
            cmd = f"cmd-{idx}"
            stages = run_events.STAGES if ended else run_events.STAGES[:-1]
            records = []
            for kind in stages:
                ident = run_events.position("repo", "run1", cmd, kind)
                payload = dict(id=ident, kind=kind, repository="repo", aggregate="run/run1")
                if kind == "ContinueRun":
                    payload.update(command=cmd, generation=idx,
                                   payload=dict(run="run1", phase="p1", entry="e1", leg=idx,
                                                memberGeneration=1, parent="par1", brief=brief))
                elif kind == "LaunchAgentLeg":
                    payload.update(cause=cmd, run="run1", leg=idx, reservation=cmd, parent="par1")
                elif kind == "AgentLegStarted":
                    payload.update(cause=cmd, run="run1", leg=idx, reservation=cmd, parent="par1")
                else:
                    payload.update(cause=cmd, run="run1", leg=idx, outcome="done", status=0)
                records.append(dict(seq=seq, id=ident, kind=kind, payload=payload))
                seq += 1
            seen = writer_events.observe_records(multi, records)
            start_ref = seen[run_events.position("repo", "run1", cmd, "AgentLegStarted")]
            b = multi.add("writer-run/repo", cmd, "AgentLegBound",
                          dict(repository="repo", command=cmd, run="run1", phase="p1", entry="e1", leg=idx,
                               memberGeneration=1, parent="par1", session=f"s{idx}", brief=brief), start_ref)
            if idx == 1:
                multi.add("managed-recording", b, "ManagedRecordingGap",
                          dict(protocol="managed-worker/v1", required=False, gap="worker-missing-batch",
                               roster=False, attempts=False, journalWrite=False), b)
            else:
                multi.add("managed-recording", b, "ManagedRecordingSelected",
                          dict(protocol="managed-worker/v1", required=False, gap=None,
                               roster=True, attempts=True, journalWrite=True, workerFeatures={"planReceipts": False}), b)
            sel = multi.add("agent-client/agy", f"a{idx}/selection", "ContextSelected",
                            dict(attempt=f"a{idx}", session=f"s{idx}", invocation=f"i{idx}",
                                 run="run1", phase="p1", legBinding=b), f"i{idx}", b)
            sup = multi.add("agent-client/agy", f"a{idx}/argv", "ContextSupplied", dict(attempt=f"a{idx}"), sel)
            multi.add("agent-client/agy", f"a{idx}/binding", "ThreadBound",
                      dict(attempt=f"a{idx}", thread=f"t{idx}"), sup)
            if idx == 1:
                payload = dict(repository="repo", candidate="c"*40, attempt="a", submission="s",
                               before="a"*40, tree="b"*40)
                multi.add("writer/repo", "request", "SubmissionRecorded", dict(seq=1, payload=payload), "i1", sel)
                multi.add("writer/repo", "mismatch", "SubmissionRecorded", dict(seq=2, payload=payload), "i2", sel)
            leg_rows.append(dict(ref=f"leg-{idx}", stream="w", repository="repo", command=cmd, run="run1",
                                 phase="p1", session=f"s{idx}", parent="par1", memberGeneration=1,
                                 brief=brief, due=True))
        multi_report = analyze({"w": rows(multi)}, legs=leg_rows)
        turn_reasons = {f["observed"][0]["event"]: f["reason"]
                        for f in multi_report["findings"] if f["unit"] == "turn" and f["firstMissing"] == "outcome"}
        self.assertEqual(multi_report["controllers"][0]["recording"]["gap"], "worker-missing-batch")
        self.assertNotIn("workerFeatures", multi_report["controllers"][0]["recording"])
        self.assertEqual(multi_report["controllers"][1]["recording"]["workerFeatures"], {"planReceipts": False})
        self.assertIn("worker-missing-batch", [f["firstMissing"] for f in multi_report["findings"]])
        obs = multi_report["clients"]["observations"]
        self.assertEqual([r["candidate"] for r in obs[0]["candidates"]], ["c"*40])
        self.assertEqual(obs[1]["candidates"], [])
        text = "\n".join(reader.summary(multi_report))
        self.assertIn("Worker source markers unknown at launch", text)
        self.assertIn("missing planReceipts", text)
        self.assertIn("No independent match · 2 client selections", text)
        self.assertIn("cccccccccccc · p1 submission · ancestry unknown · writer outcome unconfirmed · invocation unchecked", text)
        candidate, = multi_report["commits"]
        candidate.update(ancestry=dict(included=True), assertions=[])
        self.assertIn("p1 submission · on admitted line · writer outcome unconfirmed · invocation unlinked",
                      next(reader._submission_lines(multi_report)))
        candidate.update(stream="foreign", assertions=["link"])
        self.assertIn("unknown phase submission", next(reader._submission_lines(multi_report)))
        self.assertEqual((turn_reasons[obs[0]["event"]], turn_reasons[obs[1]["event"]]), ("unknown", "pending"))

        event = next(r for r in multi.rows if r["kind"] == "ManagedRecordingSelected")
        event["data"]["workerFeatures"]["planReceipts"] = 1
        invalid = analyze({"w": rows(multi)}, legs=leg_rows)
        self.assertEqual([r["kind"] for r in invalid["gaps"]], ["ManagedRecordingSelected"])

    def test_accepted_review_needs_matching_judgment_receipt_revision_and_separate_delivery(self):
        case = Java(ROOT, next(ROOT.glob("verification/projects/apache/commons-io/879/*-*")))
        group = Group(None)
        case.register(group)
        case.collect(group)
        source = rows(group)
        receipt, = [r for r in source if r["kind"] == "JobCollected"]
        data = receipt["data"]
        pins = dict(job=data["job"], receipt=receipt["key"], sourceCommit=data["sourceCommit"])
        edition = dict(case=case.path, reviewSha256=case.review_pin, revision="accepted")
        writer = Group(None)
        published = writer.add("writer/fixture", "published", "ViewPublished", dict(payload=dict(
            repository="fixture", aggregate="review/" + case.path, files={"review.json": case.review_pin},
            revision="accepted", receipts={data["job"]: dict(receipt=pins["receipt"], source=pins["sourceCommit"])})))
        ack = dict(ref="delivered", stream="integration", edition=published, **edition, **pins)
        import job_evidence
        with patch.object(job_evidence.Evidence, "for_plans", wraps=job_evidence.Evidence.for_plans) as built:
            first = analyze({"worker": source, "integration": []})
        # One evidence pass per stream when collector results are present (plus one empty integration pass).
        self.assertEqual(built.call_count, 2)
        second = analyze({"worker": source, "integration": rows(writer)}, deliveries=[ack])
        self.assertEqual(first["reviews"][0]["firstMissing"], "accepted")
        chain, = second["reviews"]
        self.assertTrue(chain["judgments"])
        self.assertEqual(set(chain["delivered"]), {"delivered"})
        self.assertIsNone(chain["firstMissing"])
        self.assertTrue(any(i["unit"] == "accepted" for i in reader.compare(first, second)["newlyVisible"]))
        for changed in (dict(receipt="wrong"), dict(sourceCommit="wrong"), dict(revision="wrong"),
                        dict(stream="worker"), dict(edition=None)):
            late = analyze({"worker": source, "integration": rows(writer)}, deliveries=[dict(ack, **changed)])
            self.assertEqual(late["reviews"][0]["firstMissing"], "delivered")
        wrong = rows(writer)
        wrong[0]["data"]["payload"]["receipts"][data["job"]]["source"] = "other"
        self.assertEqual(analyze({"worker": source, "integration": wrong})["reviews"][0]["firstMissing"], "accepted")
        no_judgment = [r for r in source if r["kind"] != "ClaimReviewed"]
        self.assertEqual(analyze({"worker": no_judgment, "integration": rows(writer)})["reviews"][0]["firstMissing"],
                         "judgments")

    def test_unrelated_collector_cannot_change_a_standalone_plan_check(self):
        from factory_events import job_events
        source = "java/case"
        worker = Group(None)
        claims = [worker.add(source, key("p", name), "ClaimRegistered",
                             dict(case="case", revision=0, claim=name, planSha256="p",
                                  revisions={"parent": "old", "fix": "new"})) for name in ("c", "d")]
        # No round links this plan. The check identifies the exact registration,
        # independently of other claim observations sharing those plan bytes.
        plan = worker.add(source, key("plan", 0, "p"), "PlanRecorded",
                          dict(case="case", revision=0, planSha256="p", url="fixture"), claims[0])
        worker.add(source, key("PlanChecked", "i", plan, None), "PlanChecked",
                   dict(invocation="i", planSha256="p"), plan, "i")
        spec = dict(id="other")
        receipt = dict(id="other", status="passed", job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                       sourceCommit="c"*40, startedAt="start", finishedAt="end")
        before = analyze({"w": rows(worker)})
        worker.rows.extend(job_events.receipt_events("other", json.dumps(receipt).encode()))
        after = analyze({"w": rows(worker)})
        self.assertEqual(before["plans"]["facts"], 1)
        self.assertEqual(after["plans"], before["plans"])
        self.assertEqual(after["gaps"], before["gaps"])

    def test_edition_and_delivery_indexes_preserve_order_and_exact_pin_requirements(self):
        project = reader.evidence_projection.reviews
        pin = dict(job="one", receipt="receipt", sourceCommit="source")
        review = dict(case="case", reviewSha256="review")
        result = dict(**pin, event="result", plans=[dict(case="case", planSha256="p", execution="run")],
                      outputs=[dict(event="output", execution="run")],
                      judgments=[dict(**review, event="verdict", inputs=["output"])])
        results = [("worker", pin["job"], result)]
        edition = dict(**review, revision="rev", stream="integration", receipts=[pin, pin], event="first")
        second = dict(edition, ref="second")
        del second["event"]
        ack = dict(**review, **pin, stream="integration", edition="first", revision="rev", ref="a")
        native = dict(editions=[second], deliveries=[dict(ack, edition="second", ref="b"), ack, ack,
                                                      dict(ack, stream="other", ref="c"), dict(ack, ref="d")])
        chain, = project(results, [edition], native)
        self.assertEqual([r.get("ref") or r["event"] for r in chain["accepted"]], ["first", "second"])
        self.assertEqual(chain["delivered"], ["a", "d", "b"])
        joined, = project(results, [dict(edition, writerRef="second")], native)
        accepted, = joined["accepted"]
        self.assertEqual((accepted["ref"], accepted["event"]), ("second", "first"))
        self.assertEqual(joined["delivered"], chain["delivered"])
        other, = project(results, [dict(edition, writerRef="second")],
                         dict(editions=[dict(second, revision="another")]))
        self.assertEqual(len(other["accepted"]), 2)
        # Keep the original short circuit once every requested pin is found.
        trailing = dict(edition, receipts=[pin, {}])
        self.assertEqual(project(results, [trailing], native), [chain])
        # An incomplete acknowledgment for this receipt must still fail the report.
        broken = dict(ack)
        del broken["case"]
        with self.assertRaises(KeyError):
            project(results, [edition], dict(deliveries=[broken]))
        # A different receipt never needs that acknowledgment's edition fields.
        chain, = project(results, [edition], dict(deliveries=[dict(broken, receipt="other")]))
        self.assertEqual(chain["firstMissing"], "delivered")

    def test_managed_scope_excludes_unrelated_native_gaps(self):
        hooks = Group(None)
        hooks.add("native/codex", "bad", "ToolStarted", {}, "other")
        self.assertEqual(len(analyze({"w": rows(hooks)})["gaps"]), 1)
        report = analyze({"w": rows(hooks)}, legs=[])
        self.assertEqual(report["gaps"], [])
        self.assertEqual(report["nativeSessions"], [])

    def test_collector_cut_retains_admission_and_never_recounts_prior_receipts(self):
        from factory_events import job_events
        spec = dict(id="sample", resultInputs=[dict(job="earlier", canonicalCommit="a"*40, receiptSha256="b"*64)])
        receipt = dict(id=spec["id"], status="passed", job=dict(spec=spec, sha256=job_events.spec_digest(spec)),
                       sourceCommit="c"*40, startedAt="start", finishedAt="end", timing=dict(queue=dict(admittedAt="then")))
        group = Group(None)
        group.rows.extend(job_events.receipt_events(spec["id"], json.dumps(receipt).encode()))
        admission, completed, inputs = rows(group)
        admission["_prior"] = True
        later = analyze({"w": [admission, completed, inputs]})
        self.assertEqual(later["results"][0]["observed"][0]["admittedAt"], "then")
        self.assertEqual(later["counts"]["admissions"], 1)
        completed["_prior"] = True
        suffix = analyze({"w": [admission, completed, inputs]})
        self.assertFalse(suffix["results"])
        self.assertEqual(suffix["counts"]["admissions"], 0)

    def test_checked_inputs_and_output_guard(self):
        with tempfile.TemporaryDirectory() as base:
            directory = Path(base)
            manifest, receipt = directory / "manifest.json", directory / "native.json"
            receipt.write_text('{"calls":[],"exhaustive":false}')
            stream = dict(status="missing", stream="test", utc="now", priorImports="indeterminate")
            cli = directory / "standin"
            cli.write_bytes(b"never executed")
            doc = dict(schema="itl-evidence/v1", scope={"fixture": 1}, streams=[stream], utc="now",
                       native=receipt.name, nativeSha256=digest(receipt.read_bytes()), binary=digest(cli.read_bytes()))
            manifest.write_text(json.dumps(doc))
            for p in (manifest, receipt):
                p.chmod(0o600)
            out = directory / "outside"
            out.mkdir()
            with patch.object(reader.factory.Events, "read", side_effect=AssertionError):
                report, histories, streams, native = reader.load(manifest, cli)
            self.assertFalse(histories)
            self.assertEqual(reader.analyze(report, streams, native)["status"], "partial")
            receipt.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "digest"):
                reader.load(manifest, cli)
            with self.assertRaises(ValueError):
                reader.child(directory, "../escape")
            (out / ".git").mkdir()
            with self.assertRaises(ValueError):
                reader.external(out / "new-report")
            with self.assertRaises(ValueError):
                reader.read(duplicate_json(directory))
            alias = directory / "alias.json"
            alias.symlink_to(receipt)
            with self.assertRaises(ValueError):
                reader._read_bytes(alias)
            with patch.object(reader.os, "fstat", return_value=manifest.stat()):
                with self.assertRaises(ValueError):
                    reader._read_bytes(receipt)
            receipt.chmod(0o644)
            with self.assertRaises(ValueError):
                reader._read_bytes(receipt)


def duplicate_json(folder):
    path = folder / "duplicate.json"
    path.write_bytes(b'{"same":1,"same":2}')
    path.chmod(0o600)
    return path
