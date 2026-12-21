"""Read-only controls for the private attempt inventory and linked ITL observations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from factory_events import Group, identity
import attempt_roster
import evidence_match
import evidence_projection


def materialize(group):
    return [dict(row, id=identity(row["source"], row["key"])) for row in group.rows]


class Attempts(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.folder = self.base / "receipts"
        self.folder.mkdir(mode=0o700)
        self.enterContext(patch.dict(os.environ, ITL_EVENT_ATTEMPT_ROSTER=str(self.folder)))
        self.work = self.base / "work"
        self.work.mkdir()
        (self.work / ".git").touch()
        self.stream = attempt_roster.stream_id(self.work)
        self.group = Group(None)
        self.start = self.group.add("job-attempts/direct", "test", "JobSubmissionAttempted",
                                    dict(operation="submit", attempt="test", job="count",
                                         requestedSpec="a" * 64), at="now")

    def test_selection_and_repeated_plan_calls_survive_append_failures_and_reused_prompts(self):
        import client_events as client
        import observation_roster
        import project_plan
        from test_factory_events import History
        from factory_events import key
        from contextlib import redirect_stderr
        from io import StringIO

        history = History(self.work)
        binding = "b"*32
        given = dict(client="claude", purpose="cycle", prompt=dict(sha256="a"*64, text="discard"),
                     model="model", effort="unknown", resumed=None, started=client.now())
        def environment(step, leg=binding):
            return dict(ITL_EVENT_ATTEMPT_ROSTER=str(self.folder), ITL_EVENT_INVOCATION=step,
                        ITL_EVENT_LEG=leg, ITL_EVENT_CLI="/fixture")

        leg = dict(stream=self.stream, utc=client.now(), binding=binding, controller=dict(session="s"))
        step = "e"*32
        with (patch.object(client.Events, "launched", return_value=(history, step)),
              patch.object(client, "active_leg", return_value={"run":"r"})):
            turn = client.Recording(environment(step), self.work, "s", 1, given)
        other_history = History(self.work)
        with (patch.object(client.Events, "launched", return_value=(other_history, "a"*32)),
              patch.object(client, "active_leg", return_value={"run":"r"}),
              patch.object(observation_roster, "save", side_effect=PermissionError("private path")),
              redirect_stderr(StringIO())):
            rejected = client.Recording(environment("a"*32), self.work, "s", 2, given)
        observed, = client.turns(list(other_history.rows.values()))
        self.assertEqual((observed["selection"], observed["rosterError"]), (rejected.selection, "denied"))
        # Identical prompt in the same leg and then an unrelated leg in this worktree.
        for other, owner in (("f"*32, binding), ("d"*32, "c"*32)):
            with patch.object(client.Events, "launched", side_effect=TimeoutError), self.assertRaises(TimeoutError):
                client.Recording(environment(other, owner), self.work, "s", 1, given)
        case = "verification/projects/org/repo/1/case"
        pin = "c"*64
        with (patch.dict(os.environ, ITL_EVENT_INPUT=turn.selection, ITL_EVENT_CLI="/fixture"),
              patch("claim_events.record", side_effect=TimeoutError), redirect_stderr(StringIO())):
            for _ in range(2):
                project_plan.observe_plan(self.work, self.work / case, pin, "PlanChecked")
        leg.update(throughUTC=client.now())
        native = {}
        observation_roster.include(native, self.folder, self.stream, [leg])
        self.assertEqual((len(native["turns"]), len(native["plans"])), (2, 2))
        self.assertEqual(list(attempt_roster.calls(self.folder, self.stream)), [])
        self.assertEqual(len({p["ref"] for p in native["plans"]}), 2)
        def project():
            gaps = []
            _, projected = evidence_projection.project(
                {self.stream: list(history.rows.values())}, native, lambda _, row: gaps.append(row["id"]))
            # This stand-in has no writer chain. Matching a receipt cannot supply it.
            self.assertEqual(gaps, [turn.selection])
            self.assertFalse(projected["clients"]["observations"][0]["controllerBound"])
            return [[r["state"] for r in projected[k]["comparisons"]] for k in ("clients", "plans")]
        turns, plans = project()
        self.assertCountEqual(turns, ["matched", "missing"])
        self.assertEqual(plans, ["missing", "missing"])
        source = "java/" + case
        group = Group(history)
        plan = group.add(source, key("plan", 0, pin), "PlanRecorded", dict(case=case, revision=0, planSha256=pin))
        group.add(source, key("PlanChecked", step, plan, turn.selection), "PlanChecked",
                  dict(invocation=step, planSha256=pin), plan, step, turn.selection)
        group.flush()
        self.assertEqual(project()[1], ["shared fact", "shared fact"])
        stale = dict(leg, utc=leg["throughUTC"], throughUTC=client.now())
        foreign = {}
        observation_roster.include(foreign, self.folder, self.stream, [stale])
        self.assertFalse(foreign)
        files = list((self.folder / "activity").glob("*.json"))
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 and "discard" not in p.read_text() for p in files))
        import json
        sample = json.loads(files[0].read_bytes())
        for bad in (dict(sample, utc="2026-12-21T14:00:00"), dict(sample, utc="not-a-time"),
                    dict(sample, promptSha256=123) if "client" in sample else dict(sample, planSha256=123)):
            with self.assertRaisesRegex(ValueError, "invalid activity receipt"):
                observation_roster._check(bad)
        files[0].write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "damaged"):
            observation_roster.include({}, self.folder, self.stream, [leg])

    def test_private_receipt_survives_the_worker_and_rejects_tampering(self):
        row, = self.group.rows
        for _ in range(2):
            attempt_roster.record(self.work, row)
        (self.work / ".git").unlink()
        self.work.rmdir()
        call, = attempt_roster.calls(self.folder, self.stream)
        self.assertTrue(call["expectStart"])
        self.assertNotIn("due", call)
        self.assertEqual(list(attempt_roster.calls(self.folder, "elsewhere")), [])
        saved, = self.folder.iterdir()
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        saved.write_bytes(saved.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            list(attempt_roster.calls(self.folder, self.stream))
        saved.unlink()
        bad_utc = self.base / "bad-utc"
        bad_utc.mkdir(mode=0o700)
        raw = attempt_roster.immutable.encoded(dict(
            schema="itl-submission-attempt/v1", stream=self.stream, utc="",
            route="direct", attempt="test", job="count", operation="submit", requestedSpec="a" * 64))
        bad_file = bad_utc / (attempt_roster.immutable.digest(raw) + ".json")
        attempt_roster.immutable.publish(bad_file, raw)
        with self.assertRaisesRegex(ValueError, "damaged"):
            list(attempt_roster.calls(bad_utc, self.stream))

    def test_conflicting_roster_cannot_silently_supply_a_partial_answer(self):
        attempt_roster.record(self.work, self.group.rows[0])
        saved, = self.folder.iterdir()
        with self.assertRaises(ValueError):
            attempt_roster.immutable.publish(saved, b"other")
        with self.assertRaisesRegex(ValueError, "conflicting"):
            next(attempt_roster.calls(self.folder, self.stream))
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_unsafe_destinations_and_fields_cannot_capture_details(self):
        row, = self.group.rows
        alias = self.base / "alias"
        alias.symlink_to(self.folder)
        for where in (alias, self.work, self.work / ".git"):
            with self.assertRaises(ValueError):
                attempt_roster.private(where)
        self.folder.chmod(0o755)
        with self.assertRaises(ValueError):
            attempt_roster.record(self.work, row)
        self.folder.chmod(0o700)
        row["data"]["extra"] = "discard"
        attempt_roster.record(self.work, row)
        self.assertNotIn("discard", next(self.folder.iterdir()).read_text())
        with self.assertRaises(ValueError):
            attempt_roster.checked(dict(row, key="other"))

    def test_interrupted_start_then_receipt_only_counts_one_physical_attempt(self):
        attempt_roster.record(self.work, self.group.rows[0])
        roster = list(attempt_roster.calls(self.folder, self.stream))
        def answer(observations):
            native = dict(legs=[], calls=roster, exhaustive=False)
            def gap(*_):
                self.fail("unexpected unreadable event")
            scoped, _ = evidence_projection.project({self.stream: observations}, native, gap)
            report = evidence_match.reconcile(scoped, native, gap)
            self.assertEqual(report["counts"]["observedCalls"], 1)
            self.assertEqual(report["counts"]["matchedCalls"], 1)
            return report
        early = answer(materialize(self.group))
        self.assertEqual(early["counts"]["unconfirmedSubmissions"], 1)
        self.assertEqual(early["counts"]["jobs"], 0)
        submission = self.group.add("jobs/direct", "test", "JobSubmitted",
                                    dict(attempt="test", request="r", job="count", work=None), self.start)
        self.group.add("jobs/direct", "return", "JobResolved", dict(returned=dict(job="count", work=None),
                       spec="b" * 64, file_action="reuse"), submission)
        rows = materialize(self.group)
        matched = answer(rows)
        self.assertEqual(matched["counts"]["unconfirmedSubmissions"], 0)
        self.assertEqual(matched["observations"][0]["publication"], "confirmed")
        self.assertEqual(matched["counts"]["reuse"], 1)
        from test_evidence_coverage import analyze
        rows[0]["data"]["rosterError"] = "denied"
        denied = analyze({self.stream: rows})
        self.assertEqual(denied["observations"][0]["publication"], "confirmed")
        self.assertEqual(denied["reasons"]["denied"], 1)
        self.assertNotIn("denied", analyze({self.stream: [dict(rows[0], _prior=True), *rows[1:]]})["reasons"])
        for corrupt in (dict(rows[0], data=dict(rows[0]["data"], rosterError="bogus")),
                        dict(rows[0], _prior=True, data=dict(rows[0]["data"], rosterError="bogus"))):
            bad = analyze({self.stream: [corrupt, *rows[1:]]})
            self.assertEqual([g["event"] for g in bad["gaps"]], [rows[0]["id"]])
            self.assertNotIn("start", bad["observations"][0])
            self.assertNotIn("rosterError", bad["observations"][0])
        alone = analyze({self.stream: [dict(rows[0], data=dict(rows[0]["data"], rosterError="bogus"))]})
        self.assertEqual(([g["event"] for g in alone["gaps"]], alone["observations"]), ([rows[0]["id"]], []))
        del rows[0]["data"]["rosterError"]
        rows[1]["inputs"] = []
        disputed = answer(rows)
        self.assertEqual(disputed["observations"][0]["publication"], "conflict")
        self.assertTrue(disputed["observations"][0]["rows"][0]["disputed"])
        dropped = answer(rows[1:])
        self.assertTrue(any(r["firstMissing"] == "durable start" for r in dropped["findings"]))

    def test_malformed_due_start_is_invalid_even_before_a_submission(self):
        attempt_roster.record(self.work, self.group.rows[0])
        roster = list(attempt_roster.calls(self.folder, self.stream))
        rows = materialize(self.group)
        bad_start = [dict(rows[0], data=dict(rows[0]["data"], requestedSpec="short"))]
        gaps = []
        invalid_report = evidence_match.reconcile(
            {self.stream: bad_start}, dict(calls=[dict(roster[0], due=True)], exhaustive=True),
            lambda s, r: gaps.append((s, r["id"])))
        self.assertEqual((invalid_report["calls"][0]["state"], invalid_report["counts"]["missingCalls"]), ("invalid", 0))
        self.assertEqual(gaps, [(self.stream, rows[0]["id"])])
        native = dict(legs=[], calls=[dict(roster[0], due=True)])
        damaged = dict(rows[0], data={})
        window, _ = evidence_projection.project({self.stream: [damaged]}, native, self.fail)
        result = evidence_match.reconcile(window, native, lambda *_: None)
        self.assertEqual(result["calls"][0]["state"], "invalid")

    def test_selected_context_aliases_survive_cutoffs_without_inflating_totals(self):
        scoped = Group(None)
        sel = scoped.add("agent-client/agy", "t/selection", "ContextSelected",
                         dict(attempt="t", session="s", invocation="i"), "i")
        sup = scoped.add("agent-client/agy", "t/argv", "ContextSupplied", dict(attempt="t"), sel)
        bound = scoped.add("agent-client/agy", "t/thread", "ThreadBound", dict(attempt="t", thread="session"), sup)
        st = scoped.add("job-attempts/direct", "via-sup", "JobSubmissionAttempted",
                        dict(operation="submit", attempt="via-sup", job="count", requestedSpec="a" * 64), sup)
        sub = scoped.add("jobs/direct", "via-sup", "JobSubmitted",
                         dict(attempt="via-sup", request="r", job="count", work=None), st, sup)
        scoped.add("jobs/direct", "via-sup/result", "JobResolved",
                   dict(returned=dict(job="count", work=None), spec="a" * 64, file_action="write"), sub)
        scoped.rows[0]["data"].update(promptSha256="pin", number=1)
        native = dict(legs=[], turns=[dict(stream=self.stream, session="s", client="agy",
                                         number=1, promptSha256="pin", ref="selection")])
        for link in (sel, sup, bound):
            for cut in (0, 1, 2, 3, 4):
                events = materialize(scoped)
                events[3]["inputs"] = [link]
                events[4]["inputs"] = [st, link]
                for row in events[:cut]:
                    row["_prior"] = True
                for selected in (events, events[:4]) if cut < 4 else (events,):
                    window, projected = evidence_projection.project({self.stream: selected}, native, self.fail)
                    result = evidence_match.reconcile(window, native, self.fail)
                    call, = result["observations"]
                    self.assertEqual(call["publication"], "confirmed" if len(selected) > 4 else "unconfirmed")
                    self.assertEqual(call["turns"], [sel])
                    self.assertEqual(projected["clients"]["facts"], int(cut == 0))
                    self.assertEqual(result["counts"]["recordedStarts"], int(cut < 4))

    def test_native_command_disagreement_survives_a_lower_boundary(self):
        import native_events
        import native_session
        inv = "c" * 32
        cmd = "python3 -IB llm-dlc/tools/native_session.py command conflict01 -- true"
        p_ev = native_events.make_event("codex", inv, dict(hook_event_name="UserPromptSubmit", session_id="s", turn_id="t"))
        t_payload = dict(hook_event_name="PreToolUse", session_id="s", turn_id="t",
                         tool_use_id="u", tool_name="Bash", tool_input=dict(command=cmd))
        t_ev = native_events.make_event("codex", inv, t_payload)
        m_ev = native_session._marker(t_ev, inv, t_payload)
        t_id = identity(t_ev["source"], t_ev["key"])
        m_id = identity(m_ev["source"], m_ev["key"])
        tok = native_session._token(inv, "conflict01")
        c_ev = native_events.event(native_session.SOURCE, "claim/" + tok, "CommandClaimed", {}, inputs=[inv, m_id])
        mix = Group(None)
        mix.rows.extend([p_ev, t_ev, m_ev, c_ev])
        st_n = mix.add("job-attempts/direct", "nat", "JobSubmissionAttempted",
                       dict(operation="submit", attempt="nat", job="count", requestedSpec="a" * 64), inv, t_id)
        sub_n = mix.add("jobs/direct", "nat", "JobSubmitted",
                        dict(attempt="nat", request="r", job="count", work=None), st_n, inv)
        mix.add("jobs/direct", "nat/result", "JobResolved",
                dict(returned=dict(job="count", work=None), spec="a" * 64, file_action="write"), sub_n)
        for cut in (0, 1, 3, 4, 5):
            for conflict in (True, False):
                events = materialize(mix)
                if not conflict:
                    events[-2]["inputs"] = [st_n, inv, t_id]
                for row in events[:cut]:
                    row["_prior"] = True
                window, _ = evidence_projection.project({self.stream: events}, {}, self.fail)
                result = evidence_match.reconcile(window, {}, self.fail)
                call, = result["observations"]
                self.assertEqual(call["publication"], "conflict" if conflict else "confirmed")
                self.assertEqual(bool(call["rows"][0].get("disputed")), conflict)
                self.assertEqual(call["turns"], [] if conflict else [events[0]["id"]])
                self.assertEqual(result["counts"]["writes"], int(not conflict))

    def test_batch_row_count_is_not_a_submission_count(self):
        group = Group(None)
        group.add("job-attempts/batch", "request", "BatchSubmissionAttempted",
                  dict(attempt="request", batch="work", manifest="b" * 64, rows=15))
        attempt_roster.record(self.work, group.rows[0])
        calls = list(attempt_roster.calls(self.folder, self.stream))
        report = evidence_match.reconcile({self.stream: materialize(group)}, dict(calls=calls),
                                          lambda *_: self.fail())
        self.assertEqual(report["observations"][0]["requestedRows"], 15)
        self.assertEqual(report["counts"]["observedCalls"], 1)
        self.assertEqual(report["counts"]["resolutions"], 0)

    def test_direct_writes_require_the_requested_pin_and_operation_even_if_only_the_roster_survives(self):
        attempt_roster.record(self.work, self.group.rows[0])
        roster = list(attempt_roster.calls(self.folder, self.stream))

        def submit(operation, action, spec, start):
            group = Group(None)
            selection = group.add("agent-client/agy", "turn", "ContextSelected",
                                  dict(session="s", invocation="i", attempt="t"), "i")
            if start:
                group.add("job-attempts/direct", "test", "JobSubmissionAttempted",
                          dict(self.group.rows[0]["data"], operation=operation), selection)
            request = group.add("jobs/direct", "test", "JobSubmitted",
                                dict(attempt="test", request="r", job="count", work=None),
                                self.start if start else None, selection)
            group.add("jobs/direct", "return", "JobResolved", dict(returned=dict(job="count", work=None),
                      spec=spec, file_action=action), request)
            native = dict(calls=[dict(roster[0], operation=operation)], results=[
                dict(ref="receipt", job="count", spec=spec, sourceCommit="source", receipt="pin")])
            report = evidence_match.reconcile({self.stream: materialize(group)}, native, lambda *_: self.fail())
            return report["observations"][0], report["results"][0]

        for start in (True, False):
            for operation, action, spec in (("submit", "write", "b"), ("resubmit", "resubmit", "b"),
                                            ("resubmit", "write", "a"), ("submit", "resubmit", "a")):
                call, result = submit(operation, action, spec * 64, start)
                self.assertEqual(call["publication"], "conflict")
                self.assertTrue(call["rows"][0]["disputed"])
                self.assertEqual((result["origin"], result["requesters"]), ("unknown", []))
            for action, pin, expected in (("write", "a", "attributed"), ("reuse", "b", "unknown")):
                call, result = submit("submit", action, pin * 64, start)
                self.assertEqual(result["origin"], expected)
                self.assertEqual(result["requesters"][0]["action"], action)

    def test_partial_and_duplicate_batch_returns_leave_unique_siblings_usable(self):
        group = Group(None)
        start = group.add("job-attempts/batch", "a", "BatchSubmissionAttempted",
                          dict(attempt="a", batch="b", manifest="a"*64, rows=2))
        request = group.add("jobs/batch", "a", "BatchSubmitted",
                            dict(request="r", attempt="a", batch="b", manifest="a"*64), start)

        def add(row, key):
            group.add("jobs/batch", key, "JobResolved", dict(batch="b", row=row,
                      returned=dict(job=row, work="work"), file_action="write"), request)

        def read():
            results = [dict(job=row, ref=row, receipt=row, sourceCommit="c", spec="s",
                            batch=dict(id="b", row=row, work="work")) for row in ("one", "two")]
            report = evidence_match.reconcile({self.stream: materialize(group)}, dict(results=results),
                                              lambda *_: self.fail())
            first, second = report["results"]
            self.assertEqual(len(first["requesters"]), 1)
            return report, second

        add("one", "1")
        partial, second = read()
        self.assertEqual(partial["observations"][0]["publication"], "partial")
        self.assertEqual(partial["counts"]["batchRows"], 1)
        self.assertEqual(partial["counts"]["unresolvedCalls"], 1)
        self.assertTrue(any(f["reason"] == "conflict" for f in partial["findings"]))
        self.assertFalse(second["requesters"])
        add("two", "2")
        complete, second = read()
        self.assertEqual(complete["observations"][0]["publication"], "confirmed")
        self.assertEqual(len(second["requesters"]), 1)
        add("two", "3")
        duplicate, second = read()
        self.assertFalse(second["requesters"])
        self.assertEqual([duplicate["counts"][k] for k in ("batchRows", "resolutions", "writes")], [2, 3, 1])
        self.assertEqual(duplicate["observations"][0]["publication"], "partial")

    def test_lower_boundary_preserves_only_the_referenced_start_as_context(self):
        attempt_roster.record(self.work, self.group.rows[0])
        native = dict(calls=list(attempt_roster.calls(self.folder, self.stream)), legs=[])
        group = Group(None)
        selection = group.add("agent-client/agy", "turn", "ContextSelected",
                              dict(session="s", invocation="i", attempt="t"), "i")
        data = self.group.rows[0]["data"]
        group.add("job-attempts/direct", "other", "JobSubmissionAttempted", dict(data, attempt="other"), selection)
        group.add("job-attempts/direct", "test", "JobSubmissionAttempted", data, selection)
        request = group.add("jobs/direct", "test", "JobSubmitted",
                            dict(attempt="test", request="r", job="count", work=None), self.start, selection)
        group.add("jobs/direct", "return", "JobResolved",
                  dict(returned=dict(job="count", work=None), spec=data["requestedSpec"], file_action="write"), request)
        rows = materialize(group)
        for row in rows[:3]:
            row["_prior"] = True
        scoped, projected = evidence_projection.project({self.stream: rows}, native, lambda *_: self.fail())
        report = evidence_match.reconcile(scoped, native, lambda *_: self.fail())
        call, = report["observations"]
        self.assertEqual((call["start"], call["turns"], call["publication"]), (self.start, [selection], "confirmed"))
        self.assertEqual((report["counts"]["recordedStarts"], projected["clients"]["facts"]), (0, 0))
        self.assertFalse(any(f["firstMissing"] == "durable start" for f in report["findings"]))
        # An unconfirmed post-boundary start also retains its prior ContextSelected turn link.
        unconfirmed_rows = [rows[0], dict(rows[2])]
        unconfirmed_rows[1].pop("_prior", None)
        scoped_u, _ = evidence_projection.project({self.stream: unconfirmed_rows}, native, lambda *_: self.fail())
        report_u = evidence_match.reconcile(scoped_u, native, lambda *_: self.fail())
        self.assertEqual(report_u["observations"][0]["turns"], [selection])
