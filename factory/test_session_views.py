"""The offline refresh and full rebuild share no prior output in these comparisons."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services.session_history import History, Incomplete, digest, encode, restore
from factory.services.session_views import Views
from factory.test_session_events import attempt, receipt, request, target
from factory.test_session_history import Example, FIRST, MAIN, OLD, RATES, REVISION, SECOND, TAIL, exchange, ref, say


def accepted(sid, kind, data):
    return True


def pending_tail(data):
    old = data.rows[-1]
    body = MAIN + TAIL
    data.events += [say(20, "CutObserved", session=ref(501), stream=ref(800), generation=1,
                        source=ref(420), boundary=20, previous=ref(11)),
                    say(21, "CutSealed", observation=ref(20), normalizer=ref(301), redaction=ref(302),
                        decisions=ref(303), length=len(body), digest=digest(body))]
    data.rows.append(dict(old, occurrence=ref(21), cut=ref(21), kind="tail", sha256=digest(body),
                          bytes=len(body), commits=[], visibility="pending", current=False))


class SessionViews(unittest.TestCase):
    def test_stationary_tip_refresh_matches_pinned_rebuild_and_known_usage(self):
        data = Example()
        first = Views(data.open(), accepted)
        before = first.read()
        self.assertEqual(set(before["sessions"]), {"neighbor", "old", "main"})
        self.assertEqual(before["sessions"]["neighbor"]["manifest"]["commits"], [])
        self.assertEqual(before["aggregate"]["totals"]["input_tokens"], 27)
        self.assertEqual(before["aggregate"]["totals"]["usd"], 0.000035)
        self.assertEqual(before["aggregate"]["time"]["agent_ms"], 6000)
        data.advance(20, MAIN + TAIL, SECOND)
        frozen = data.open()
        second = Views(frozen, accepted, first)
        self.assertEqual(second.work, dict(rebuilt=1, reused=2, removed=0, bytes=len(MAIN + TAIL)))
        self.assertEqual(second.pin.revision, first.pin.revision)
        doc = second.read()
        self.assertEqual(doc["sessions"]["neighbor"], before["sessions"]["neighbor"])
        self.assertEqual([(r["date"], r["model"], r["input_tokens"], r["output_tokens"], r["unpriced_calls"])
                          for r in doc["usage"]],
                         [("2026-12-20", "blue", 3, 1, 0), ("2026-12-21", "blue", 24, 3, 0),
                          ("2026-12-22", "green", 7, 3, 1)])
        self.assertEqual(doc["aggregate"]["time"]["model_ms"], 4000)
        self.assertEqual(doc["aggregate"]["totals"]["api_calls"], 4)
        self.assertEqual([r["commit_id"] for r in doc["sessions"]["main"]["manifest"]["commits"]], [FIRST, SECOND])
        restored = restore(frozen.export(), data.current, lambda: data.current)
        self.assertEqual(Views(restored, accepted).read(), doc)
        duplicate = Views(restored, accepted, second)
        self.assertEqual(duplicate.work, dict(rebuilt=0, reused=3, removed=0, bytes=0))
        self.assertEqual(duplicate.read(), doc)
        with self.assertRaisesRegex(Incomplete, "stale"):
            first.read()

    def test_correction_repricing_note_and_withdrawal_replace_stale_metrics(self):
        data = Example()
        data.advance(20, MAIN + TAIL, SECOND)
        old = data.open()
        stale = Views(old, accepted)
        corrected = MAIN + exchange(23, "green", 5, 4)
        data.advance(30, corrected, REVISION, revise=True)
        data.deny(ref(21), "held")
        new = Views(data.open(), accepted, stale)
        self.assertEqual(new.trace(SECOND)["bindings"], [dict(state="held")])
        self.assertNotIn(digest(MAIN + TAIL), str(new.read()))
        self.assertEqual(new.read()["usage"][-1]["input_tokens"], 5)
        data.pricing["models"]["green"] = RATES.copy()
        priced = Views(data.open(), accepted, new)
        self.assertEqual(priced.work["rebuilt"], 1)
        self.assertEqual(priced.read()["aggregate"]["totals"]["usd"], 0.000048)
        self.assertEqual(priced.read()["aggregate"]["totals"]["unpriced_calls"], 0)
        data.pages[ref(31)]["note"] = "Updated note"
        noted = Views(data.open(), accepted, priced)
        self.assertEqual(noted.work["rebuilt"], 1)
        self.assertIn("Updated note", noted.read()["sessions"]["main"]["summary"])
        data.withdraw(30)
        end = Views(data.open(), accepted, noted)
        self.assertEqual(end.work, dict(rebuilt=0, reused=2, removed=1, bytes=0))
        self.assertEqual(end.verify()["states"]["withdrawn"], 1)
        self.assertEqual(end.read()["aggregate"]["totals"]["input_tokens"], 16)
        self.assertNotIn("main", end.read()["sessions"])
        self.assertNotIn(digest(corrected), str(end.read()))
        for late in (lambda: Views(old, accepted, end), lambda: noted.trace(REVISION), lambda: stale.entries("main")):
            with self.assertRaisesRegex(Incomplete, "stale"):
                late()

    def test_summary_omission_safe_prior_and_rehold_during_render(self):
        data = Example()
        first = Views(data.open(), accepted)
        page = first.read()["sessions"]["main"]
        data.pages[ref(11)].update(note="Omit the example", approval=digest(b"second"))

        def check(sid, kind, raw):
            return b"Omit the example" not in raw

        short = Views(data.open(), check, first)
        self.assertEqual(short.read()["sessions"]["main"]["page"], "abridged")
        self.assertNotIn("Omit the example", str(short.read()))
        data.pages[ref(11)].update(prior=dict(summary=page["summary"], source=page["source"]),
                                   approval=digest(b"third"))

        def prior(sid, kind, raw):
            return sid != "main" or kind != "summary" or raw == page["summary"].encode()

        fallback = Views(data.open(), prior, short)
        self.assertEqual(fallback.read()["sessions"]["main"]["page"], "prior")
        self.assertEqual(fallback.verify()["visible"], 3)
        data.pages[ref(11)]["prior"]["source"] = digest(b"another cut")
        omitted = Views(data.open(), prior, fallback)
        self.assertIsNone(omitted.read()["sessions"]["main"]["summary"])
        self.assertEqual(omitted.read()["sessions"]["old"]["page"], "current")

        def changed(sid, kind, raw):
            if sid == "main" and kind == "summary":
                data.current = None
            return True

        with self.assertRaisesRegex(Incomplete, "unavailable"):
            Views(data.open(), changed)

    def test_pending_append_needs_positive_prior_and_no_intervening_hold(self):
        data = Example()
        pending_tail(data)
        prior = Views(data.open(), accepted)
        self.assertEqual(prior.pending, {"main"})
        self.assertEqual(prior.read()["coverage"]["prior"], 1)
        self.assertEqual(prior.read()["sessions"]["main"]["metrics"]["totals"]["api_calls"], 1)
        data.withdraw(10)
        after = Views(data.open(), accepted, prior)
        self.assertNotIn("main", after.read()["sessions"])
        self.assertEqual(after.trace(FIRST)["state"], "withdrawn")
        data.rows[-1]["visibility"] = "held"
        with self.assertRaisesRegex(Incomplete, "stale"):
            data.open()

    def test_in_flight_permission_keeps_a_selected_prior_without_supplying_a_url(self):
        for count in range(4):
            data = Example()
            data.advance(20, MAIN + TAIL, SECOND)
            data.events = data.events[:len(data.events)-4+count]
            data.deny(ref(21), "pending")
            data.rows[-1]["current"], data.rows[-2]["current"] = False, True
            prior = Views(data.open(), accepted)
            self.assertEqual(prior.pending, {"main"})
            self.assertEqual(prior.trace(SECOND)["bindings"], [dict(state="pending")])

    def test_revisions_of_one_change_and_withheld_helpers_do_not_inflate_counts(self):
        data = Example()
        data.advance(20, MAIN + TAIL, SECOND)
        for event in data.events:
            if event["kind"] == "CutBindingPrepared":
                event["data"]["change"] = ref(140)
        data.rows[2]["visibility"] = "held"
        doc = Views(data.open(), accepted).read()
        self.assertEqual(doc["coverage"]["withheldHelpers"], 1)
        self.assertEqual(doc["aggregate"]["totals"]["commits"], 2)  # one old, one with two revisions
        self.assertEqual(len(doc["sessions"]["main"]["manifest"]["commits"]), 2)
        self.assertNotIn(ref(140), str(doc))

    def test_public_helper_counts_once_and_private_helper_is_never_opened(self):
        data = Example()
        child = exchange(20, "blue", 5, 2)
        data.add("helper", child, "llm-dlc-traces", [], kind="helper")
        data.rows[-1].update(session="old", access="ordinary", current=False)
        data.grants["helper"].update(id="old", url=None)
        source = data.open()
        full = Views(source, accepted)
        self.assertEqual(full.read()["aggregate"]["totals"]["input_tokens"], 32)
        self.assertEqual(full.read()["sessions"]["old"]["metrics"]["totals"]["subagents"], 1)
        self.assertEqual(Views(restore(source.export(), source.pin, lambda: data.current), accepted).read(), full.read())
        data.deny("helper", "private")
        del data.objects[digest(child)]
        hidden = Views(data.open(), accepted, full)
        self.assertEqual(hidden.work["rebuilt"], 1)
        self.assertEqual(hidden.read()["aggregate"]["totals"]["input_tokens"], 27)
        self.assertEqual(hidden.verify()["visible"], 3)

    def test_missing_wrong_or_truncated_snapshot_cannot_become_zero_usage(self):
        data = Example()
        source = data.open()
        raw = source.export()
        for bad in (None, raw[:-1], b"{}"):
            with self.assertRaises(Incomplete):
                restore(bad, data.current, lambda: data.current)
        doc = json.loads(raw)
        doc["objects"][digest(MAIN)] = "eA=="
        with self.assertRaisesRegex(Incomplete, "stale"):
            Views(restore(encode(doc), data.current, lambda: data.current), accepted)
        del data.objects[digest(MAIN)]
        with self.assertRaisesRegex(Incomplete, "missing"):
            Views(source, accepted)

    def test_withdrawal_covers_released_bytes_when_the_rendering_differs(self):
        data = Example()
        # A release can differ from the rendering to which the approval refers.
        other = MAIN + b"\n"
        data.events[1]["data"].update(digest=digest(other), length=len(other))
        data.rows[-1].update(sha256=digest(other), bytes=len(other))
        data.withdraw(10)
        data.advance(20, MAIN, SECOND, revise=True)
        with self.assertRaisesRegex(Incomplete, "held"):
            data.open()

    def test_missing_binding_evidence_is_distinct_from_a_known_unbound_revision(self):
        data = Example()
        self.assertEqual(data.open().trace("9" * 40)["state"], "unknown")
        data.events.append(say(90, "CutBindingPrepared", attempt=ref(901), revision=SECOND, change=ref(902),
                               pins=[dict(cut=ref(11), activity=ref(903), basis="unknown", authors=[])]))
        self.assertEqual(data.open().trace(SECOND)["state"], "pending")
        data.events[-1] = say(90, "CutGitObserved", attempt=ref(901), revision=SECOND,
                              landing=SECOND, line=REVISION, outcome="accepted")
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            data.open()

    def test_a_tail_bridges_a_verified_candidate_but_never_a_hold(self):
        body = MAIN + TAIL
        for purpose, allow in (("candidate", True), ("read", False)):
            data = Example()
            data.advance(20, body, SECOND)
            data.events = data.events[:-4]
            where = target(20, 1, cut=ref(21), access="public", encoding="release", purpose=purpose,
                           representation=ref(220), length=len(body), digest=digest(body))
            decision, asked = request(24, data.events[-1]["id"], where)
            decision["data"]["allow"] = allow
            data.events += ([decision, asked, attempt(26, 25, where), receipt(27, 25, 26, where)] if allow else [decision])
            data.deny(ref(21), "pending")
            data.rows[-1]["current"], data.rows[-2]["current"] = False, True
            if allow:
                self.assertEqual(Views(data.open(), accepted).pending, {"main"})
            else:
                with self.assertRaisesRegex(Incomplete, "stale"):
                    data.open()

    # guards: esc-46000c8692ce49f29ef15b6d7d815b05
    def test_a_helper_counts_once_under_a_public_parent_and_shows_when_pending(self):
        def helped():
            data = Example()
            data.add("helper", exchange(20, "blue", 5, 2), "llm-dlc-traces", [], kind="helper")
            data.rows[-1].update(session="old", access="ordinary", current=False, stream="child", generation=1)
            data.grants["helper"].update(id="old", url=None)
            return data

        data = helped()
        data.deny("old", "held")
        with self.assertRaises(Incomplete):
            data.open()
        data = helped()
        data.rows.append(dict(data.rows[-1], occurrence="again"))
        data.grants["again"], data.pages["again"] = data.grants["helper"], data.pages["helper"]
        with self.assertRaises(Incomplete):
            data.open()
        data = helped()
        self.assertFalse(Views(data.open(), accepted).partial)
        data.deny("helper", "pending")
        view = Views(data.open(), accepted)
        self.assertTrue(view.partial)
        self.assertEqual(view.read()["coverage"]["pendingHelpers"], 1)
        self.assertEqual(view.read()["aggregate"]["totals"]["input_tokens"], 27)

    def test_price_date_links_and_line_ends_decide_what_a_page_can_claim(self):
        data = Example()
        first = Views(data.open(), accepted)
        data.pricing["as_of"] = "2026-12-24"
        self.assertEqual(Views(data.open(), accepted, first).verify()["visible"], 3)
        # The earlier capture is no prefix of the current one. The link stays, without a place in the log.
        data.add("earlier", exchange(20, "blue", 4, 4), "changes-traces", [SECOND])
        data.rows[-1].update(session="old", current=False)
        data.rows.insert(0, data.rows.pop())
        data.grants["earlier"].update(id="old", url=None)
        rows = Views(data.open(), accepted).read()["sessions"]["old"]["metrics"]["commits"]
        self.assertEqual([(r["log_lines"], r["api_calls"]) for r in rows], [(None, 0), (2, 1)])
        cut = Example()
        cut.add("short", exchange(20, "blue", 8, 1)[:-1], "traces", [])
        cut.rows.insert(0, cut.rows.pop())
        with self.assertRaisesRegex(Incomplete, "unavailable"):
            Views(cut.open(), accepted)

    def test_a_failing_or_unclear_permission_allows_nothing(self):
        data = Example()
        page = Views(data.open(), accepted).read()["sessions"]["main"]
        for answer, state in ((OSError(), "unavailable"), (1, "unknown"), (None, "unknown")):
            def permit(sid, kind, raw):
                if isinstance(answer, Exception):
                    raise answer
                return answer

            with self.assertRaisesRegex(Incomplete, state):
                Views(data.open(), permit)
        data.pages[ref(11)].update(prior=dict(summary=page["summary"], source=page["source"]), note="New note")

        def without_prior(sid, kind, raw):
            return kind != "prior" and (kind != "summary" or b"New note" not in raw and b"not shown" not in raw)

        self.assertEqual(Views(data.open(), without_prior).read()["sessions"]["main"]["page"], "omitted")
