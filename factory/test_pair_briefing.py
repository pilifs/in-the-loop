"""Synthetic source positions, review cuts and disclosure. No live reader or operator input."""
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import encoded
from factory.contracts.pairs_briefing_v1 import check as contract
from factory.rules import pair_briefing as rules
from factory.services import pair_briefing as service
from factory.services import pair_briefing_store as store

END = 80000


def slot(name, *links, sources=None, owner="first"):
    general = name == "general"
    seats = [] if general else [dict(role="worker", owner=owner, name=name.capitalize(), window=None),
                                dict(role="reviewer", owner="second", name="Reed", window=3)]
    return dict(kind="slot", key=name, ref="roster", until=END, seats=seats, dependsOn=list(links),
                sources=sources or (["watcher"] if general else ["journal"]))


def review(name, state="working"):
    return dict(kind="review", key=name, ref="private-proof", until=END, state=state, summary="Two tiles are ready.",
                waitingFor="A date." if state in ("decision", "waiting") else None)


def item(name, *owners, kind="recommendation", deps=None):
    return dict(kind=kind, key=name, ref="evidence", until=END, subjects=list(owners), dependsOn=deps or list(owners),
                title="Tile samples", body="A smaller sample would help.", gate=None, queueId=None)


def record(*changes, base=0, author="advisor"):
    return dict(op="record", base=base, changes=list(changes), author=author, audience="fixture")


def source(source, *events, base=0, after=0):
    return dict(op="observe", base=base, source=source, after=after,
                events=[dict(e, seq=after+i) for i, e in enumerate(events, 1)])


def event(name, kind="assignment", status="known", *, until=END, owner="first", active=True):
    d = dict(kind=kind, subject=name, status=status, ref="private-fact", until=until)
    if kind == "assignment" and status == "known":
        d["binding"] = dict(worker=owner, reviewer="second", round="first-round" if active else None)
    if kind in ("report", "advice"):
        d["role"] = "worker"
    return d


def scenario():
    return [
        source("journal", event("amber"), event("blue"), event("lime", active=False)),
        source("watcher", event("general", "watcher")),
        source("queue", event("blue", "queue")),
        record(slot("general"), slot("amber"), slot("blue", "amber", sources=["journal", "queue"]), slot("lime"),
               item("plan", "blue", kind="task", deps=["amber", "blue"]) | {"queueId": "Q37"},
               item("other", "lime"), review("amber"), review("blue", "waiting"),
               review("lime", "unassigned"), review("general", "other"))]


def quiet(row, test):
    test.assertEqual(row.get("state", "unknown"), "unknown")
    for f in ("summary", "waitingFor", "earlier", "body", "title", "gate", "group"):
        test.assertIsNone(row.get(f))


class Projection(unittest.TestCase):
    def setUp(self):
        self.state, self.revision, self.at = {}, 0, 100
        for batch in scenario():
            self.add(batch)

    def add(self, batch):
        self.revision += 1
        self.at += 1
        rules.apply(self.state, dict(batch, base=self.revision-1), self.revision, self.at)

    def read(self):
        view = rules.project(self.state, "1"*32, "2"*32, self.revision, self.at)
        return contract.validate("briefing", contract.encode(view), now=self.at)

    def test_same_content_is_a_new_arrival_and_reviews_do_not_spread(self):
        first = self.read()
        self.assertEqual(first["coverage"], "complete")
        self.assertEqual([s["state"] for s in first["subjects"]], ["working", "waiting", "other", "unassigned"])
        self.add(source("writer", dict(kind="heartbeat")))
        self.assertEqual(self.read()["subjects"], first["subjects"])
        report = event("amber", "report")
        self.add(source("journal", report, after=3))
        changed = self.read()
        a, b, general, idle = changed["subjects"]
        self.assertEqual((a["freshness"], b["freshness"]), ("changed", "changed"))
        self.assertEqual(a["reasons"], [dict(kind="report", subjectId=a["id"], seatId=a["seats"][0]["id"], atMs=self.at)])
        self.assertEqual(b["reasons"][0]["subjectId"], a["id"])
        self.assertEqual(changed["selectionRevision"], first["selectionRevision"])
        self.assertEqual(idle, first["subjects"][-1])
        self.assertEqual(changed["items"][0], first["items"][0])
        for row in (a, b, changed["items"][1]):
            quiet(row, self)
        self.add(record(review("amber")))
        selected = self.read()
        self.assertEqual(selected["subjects"][0]["freshness"], "current")
        self.assertEqual(selected["subjects"][1], b)
        self.assertEqual(selected["items"][1], changed["items"][1])
        self.add(record(review("blue")))
        self.assertEqual(self.read()["items"][1]["freshness"], "changed")
        self.add(record(dict(kind="confirm", key="plan", ref="new-check")))
        self.assertEqual(self.read()["items"][1]["freshness"], "current")
        self.add(source("journal", report, after=3))  # exact replay
        self.assertEqual(self.read()["subjects"][0], selected["subjects"][0])
        self.at -= 1
        self.add(source("journal", report, after=4))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")

    def test_missing_inputs_and_uncertain_assignment_suppress_text_and_expire(self):
        self.add(source("queue", event("blue", "queue", "missing"), after=1))
        doc = self.read()
        self.assertEqual(doc["coverage"], "partial")
        self.assertEqual(doc["subjects"][1]["freshness"], "unknown")
        for row in (doc["subjects"][1], doc["items"][1]):
            quiet(row, self)
        self.assertEqual(doc["subjects"][0]["state"], "working")
        self.add(source("journal", event("amber", owner="replacement"), after=3))
        owner = self.read()
        self.assertNotEqual(owner["selectionRevision"], doc["selectionRevision"])
        self.assertEqual([s["role"] for s in owner["subjects"][0]["seats"]], ["reviewer"])
        quiet(owner["subjects"][0], self)
        self.add(record(slot("amber", owner="replacement"), review("amber")))
        self.assertNotEqual(doc["subjects"][0]["seats"][0]["id"], self.read()["subjects"][0]["seats"][0]["id"])
        self.add(record(dict(review("amber"), until=150)))
        self.assertEqual(self.read()["expiresAtMs"], 150)
        self.at = 150
        self.assertEqual(self.read()["subjects"][0]["freshness"], "aged")
        self.at = END
        self.assertEqual((self.read()["subjects"], self.read()["coverage"]), ([], "partial"))

    def test_edges_are_retired_cycles_stop_and_older_evidence_never_becomes_current(self):
        self.add(record(slot("amber", "blue"), review("amber"), review("blue")))
        self.assertEqual([r["freshness"] for r in self.read()["subjects"][:2]], ["current", "current"])
        self.add(source("journal", event("blue", "report"), after=3))
        self.assertEqual([r["freshness"] for r in self.read()["subjects"][:2]], ["changed", "changed"])
        self.add(record(slot("amber")))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")
        self.add(record(review("amber"), review("blue")))
        amber = self.read()["subjects"][0]
        self.add(source("journal", event("blue", "report"), after=4))
        self.assertEqual(self.read()["subjects"][0], amber)
        self.add(source("queue", event("blue", "queue", "missing"), after=1))
        self.assertEqual(self.read()["subjects"][1]["freshness"], "unknown")
        self.add(source("queue", event("blue", "queue"), after=2))
        self.assertEqual(self.read()["subjects"][1]["freshness"], "changed")

    def test_questions_answers_holds_and_withdrawals_are_explicit(self):
        question = item("date", "amber", kind="question")
        self.add(record(question, author="actions"))
        self.assertEqual(self.read()["items"][0]["freshness"], "unreviewed")
        self.add(record(review("amber", "decision"), dict(kind="confirm", key="date", ref="date-check")))
        self.assertEqual(self.read()["items"][0]["area"], "action")
        self.add(record(dict(question, kind="answer", body="Friday would fit."), review("amber")))
        self.assertEqual(self.read()["items"][0]["area"], "note")
        self.add(record(dict(kind="withdraw", target="item", key="date", ref="removed")))
        doc = self.read()
        self.assertNotIn("Friday", encoded(doc))
        self.assertEqual(doc["subjects"][0]["freshness"], "changed")
        self.add(record(*(item(k, "amber", kind=k) for k in ("title", "later", "hold", "headline"))))
        self.assertEqual(len(self.read()["items"]), 6)
        self.add(source("journal", event("amber", status="withheld"), after=3))
        self.assertEqual(service.project(self.state, "1"*32, "2"*32, 2, self.at), store.WITHHELD)

    def test_false_claims_and_unknown_fields_cannot_confer_authority(self):
        self.add(record(review("amber", "unassigned")))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "unknown")
        for bad in [record(review("amber"), author="actions"), dict(record(review("amber")), audience="public"),
                    record(dict(review("amber"), ready=True)), record(dict(review("amber"), summary="File/tmp")),
                    record(dict(review("amber"), summary="Choose 12-1.")), record(dict(review("amber"), until=1)),
                    record(dict(slot("amber"), dependsOn=["no-slot"])), record(dict(slot("amber"), sources=[])),
                    record(item("fake", "amber", kind="answer")), record(dict(item("fake", "amber"), group=14))]:
            with self.assertRaises((ValueError, KeyError)):
                rules.apply(deepcopy(self.state), dict(bad, base=self.revision), self.revision+1, self.at)

    def test_source_doubt_is_scoped_but_disclosure_refusal_wins_globally(self):
        self.add(record(slot("amber", sources=["journal", "job"]), review("amber")))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "unknown")
        missing = dict(event("amber", "job", "missing"), ref="sample-a")
        good = dict(event("amber", "job"), ref="sample-b")
        self.add(source("job", missing, good))
        for row in self.read()["subjects"][:2]:
            self.assertEqual(row["freshness"], "unknown")
            quiet(row, self)
        self.add(source("job", dict(missing, status="known", until=200), after=2))
        self.add(record(review("amber"), review("blue")))
        self.assertEqual(self.read()["expiresAtMs"], 200)
        self.at = 200
        self.assertEqual(self.read()["subjects"][0]["freshness"], "unknown")
        self.add(source("job", dict(missing, status="withheld"), good, after=3))
        self.assertEqual(service.project(self.state, "1"*32, "2"*32, 1, self.at), store.WITHHELD)

    def test_an_unrelated_writer_change_does_not_review_or_dirty_a_pair(self):
        self.add(record(slot("amber", sources=["writer", "journal"])))
        self.add(source("writer", event("amber", "writer")))
        self.add(record(review("amber"), review("blue")))
        current = self.read()
        self.add(source("writer", event("elsewhere", "writer"), after=1))
        self.assertEqual(current["subjects"], self.read()["subjects"])
        self.add(source("writer", event("amber", "writer"), after=2))
        a, b = self.read()["subjects"][:2]
        self.assertEqual((a["reasons"][0]["kind"], b["reasons"][0]["kind"]), ("writer", "linked"))
        self.assertEqual(current["subjects"][0]["reviewedAtMs"], a["reviewedAtMs"])


    def test_distinct_warnings_survive_later_reports_and_owner_changes(self):
        self.add(source("journal", event("amber", owner="replaced"), after=3))
        self.add(record(slot("amber", owner="replaced")))
        self.add(source("journal", event("amber", "report"), after=4))
        self.add(source("journal", event("amber", "report"), after=5))
        row = self.read()["subjects"][0]
        self.assertEqual({r["kind"] for r in row["reasons"]}, {"assignment", "report"})
        self.assertEqual(len(row["reasons"]), 2)
        self.assertIsNone(row["earlier"])
        self.add(record(review("amber")))
        self.assertEqual(self.read()["subjects"][0]["reasons"], [])

    def test_a_side_note_can_age_without_losing_an_independent_review(self):
        self.add(record(dict(item("extra", "amber", kind="later"), until=120), review("amber")))
        before = self.read()
        self.at = 120
        doc = self.read()
        self.assertEqual(doc["coverage"], "complete")
        self.assertEqual(before["subjects"], doc["subjects"])
        self.assertEqual(doc["items"][0]["freshness"], "aged")
        quiet(doc["items"][0], self)
        self.add(record(dict(item("hold", "amber", kind="hold"), until=130), review("amber")))
        self.at = 130
        self.assertEqual(self.read()["subjects"][0]["freshness"], "unknown")

    def test_descriptive_context_never_outlives_eligibility_or_a_binding(self):
        entry = dict(review("amber"), summary="The pair compared sample labels.",
                     descriptive=True, reviewBy=150, until=200)
        self.add(record(entry))
        self.at = 150
        self.assertEqual(self.read()["subjects"][0]["earlier"], entry["summary"])
        self.add(source("journal", event("amber", "report"), after=3))
        row = self.read()["subjects"][0]
        self.assertEqual((row["freshness"], row["summary"], row["earlier"]), ("changed", None, entry["summary"]))
        self.add(source("journal", event("amber", owner="later"), after=4))
        self.add(record(slot("amber", owner="later")))
        self.assertIsNone(self.read()["subjects"][0]["earlier"])
        self.add(record(dict(entry, reviewBy=170)))
        self.at = 200
        self.assertIsNone(self.read()["subjects"][0]["earlier"])

    def test_renewal_keeps_reviews_and_selection_but_retirement_is_a_change(self):
        self.add(record(slot("amber", sources=["journal", "job"])))
        jobs = [dict(event("amber", "job"), ref=name) for name in ("first", "second")]
        self.add(source("job", *jobs))
        self.add(record(review("amber")))
        doc = self.read()
        self.add(source("job", dict(kind="renew", subject="amber", ref="second", until=END+200), after=2))
        self.add(source("journal", event("amber", until=END+100), after=3))
        self.assertEqual(self.read()["subjects"], doc["subjects"])
        self.assertEqual(self.read()["selectionRevision"], doc["selectionRevision"])
        self.add(source("job", dict(kind="retire", subject="amber", ref="first"), after=3))
        self.assertEqual(self.read()["subjects"][0]["freshness"], "changed")
    def test_an_expired_assignment_or_slot_ends_the_claim_even_when_a_later_report_is_valid(self):
        self.add(source("journal", event("amber", until=150), event("amber", "report"), after=3))
        self.add(record(slot("general"), review("amber"), dict(slot("lime"), until=150), review("lime", "unassigned")))
        self.assertEqual({self.read()["subjects"][i]["freshness"] for i in (0, 3)}, {"current"})
        self.at = 150
        for i in (0, 3):
            row = self.read()["subjects"][i]
            self.assertEqual((row["freshness"], row["seats"], row["reasons"][1]["kind"]), ("unknown", [], "assignment"))
            quiet(row, self)

    def test_a_headline_needs_every_subject_and_not_only_its_own(self):
        self.add(record(item("top", "amber", kind="headline"), review("amber")))
        self.assertEqual(self.read()["items"][-1]["title"], "Tile samples")
        self.add(source("queue", event("blue", "queue", "missing"), after=1))
        doc = self.read()
        self.assertEqual((doc["subjects"][0]["freshness"], doc["items"][-1]["freshness"]), ("current", "unknown"))
        quiet(doc["items"][-1], self)

    def test_earlier_words_and_reports_stop_at_a_link_and_at_a_new_owner(self):
        words = dict(review("blue"), descriptive=True, reviewBy=300)
        self.add(record(words, dict(words, key="amber")))
        self.assertEqual(self.read()["expiresAtMs"], 300)
        self.add(source("journal", event("amber", "report"), after=3))
        self.assertEqual([r["earlier"] for r in self.read()["subjects"][:2]], [words["summary"], None])
        self.add(source("journal", event("amber", owner="later"), after=4))
        self.add(record(slot("amber", owner="later")))
        self.assertEqual([r["kind"] for r in self.read()["subjects"][0]["reasons"]], ["assignment"])

    def test_assignment_and_group_come_first_among_at_most_eight_reasons(self):
        sources = ["journal", "writer", "job", "watcher", "queue", "group", "metric"]
        self.add(record(slot("amber", sources=sources), *(review(s) for s in ("amber", "blue"))))
        self.add(source("group", event("amber", "group")))
        self.add(source("journal", event("amber", active=False), *(dict(event("amber", k), role=r)
                 for k in ("report", "advice") for r in ("worker", "reviewer")), after=3))
        for name in ("writer", "job", "watcher", "queue", "metric"):
            self.add(source(name, event("amber", name), after=1 if name in ("watcher", "queue") else 0))
        kinds = [r["kind"] for r in self.read()["subjects"][0]["reasons"]]
        self.assertEqual((len(kinds), set(kinds[:2])), (8, {"assignment", "group"}))

    def test_actions_only_contribute_and_a_withdrawn_slot_takes_its_review_along(self):
        def refused(*changes, author="actions"):
            with self.assertRaises(ValueError):
                rules.apply(deepcopy(self.state), record(*changes, base=self.revision, author=author), self.revision+1, self.at)

        refused(item("extra", "amber"))
        refused(item("other", "lime", kind="hold"))
        refused(dict(kind="withdraw", target="item", key="other", ref="removed"))
        self.add(record(dict(item("side", "amber", kind="note"), until=150)))
        self.at = 150
        refused(dict(kind="confirm", key="side", ref="again"), author="advisor")
        self.add(record(*(dict(kind="withdraw", target=t, key=k, ref="removed") for t, k in (("item", "other"), ("slot", "lime")))))
        self.assertEqual(len(self.read()["subjects"]), 3)

    def test_nothing_leaves_without_the_contract_or_with_a_claimed_capability(self):
        view = rules.project(self.state, "1"*32, "2"*32, self.revision, self.at)
        self.assertEqual(service.checked(view, self.at), view)
        for bad in (dict(view, canRefresh=True), dict(view, note="More."),
                    dict(view, interpreter=dict(view["interpreter"], state="ready"))):
            self.assertRaises(ValueError, service.checked, bad, self.at)


class Rehearsal(unittest.TestCase):
    def test_inputs_do_not_open_any_real_source_and_reads_never_publish(self):
        from factory import run
        from factory import commands  # noqa: F401  Register the CLI for this in-process exercise.

        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home))
        self.enterContext(patch("factory.services.pairs.Pairs", side_effect=AssertionError))
        self.enterContext(patch.object(store.database, "config", side_effect=AssertionError))

        def call(operation, batch=None, code=0):
            data = batch if isinstance(batch, bytes) else encoded(batch).encode()
            output = []
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(data))):
                result = run.run(["pairs", "briefing", operation, "clay", "--json"], out=output.append)
            self.assertEqual(result, code, output)
            return json.loads(output[0])

        def send(batch, base):
            def extend(value):
                if isinstance(value, list):
                    return [extend(item) for item in value]
                if isinstance(value, dict):
                    return {k: 4102444800000 if k == "until" else extend(v) for k, v in value.items()}
                return value
            return call(batch["op"], dict(extend(batch), base=base))

        created = call("init")
        self.assertEqual(call("read", code=3), store.UNAVAILABLE)
        self.assertEqual(call("record", b'{"base":0,"base":0}', code=2)["state"], "invalid-input")
        for n, batch in enumerate(scenario()):
            send(batch, n)
        doc = call("read")
        self.assertEqual(doc["scope"], created["scope"])
        self.assertFalse(doc["canRefresh"])
        self.assertEqual(doc["interpreter"]["state"], "unknown")
        self.assertNotIn("private-", encoded(doc))
        self.assertEqual(call("read"), doc)
        self.assertEqual(call("status")["revision"], 4)
        call("ingest")
        self.assertEqual(call("read")["subjects"], doc["subjects"])
        call("rebuild")
        restored = call("read")
        self.assertNotEqual(restored["epoch"], doc["epoch"])
        self.assertEqual([s["summary"] for s in doc["subjects"]], [s["summary"] for s in restored["subjects"]])
        send(source("journal", event("amber", status="withheld"), after=3), 4)
        self.assertEqual(call("read", code=3), store.WITHHELD)
        self.assertNotEqual(call("status")["epoch"], restored["epoch"])
        call("rebuild")
        self.assertEqual(call("read", code=3), store.WITHHELD)

    # guards: esc-cfdd1750ae5b40408a11f91f81066270
    def test_the_printed_advice_reopens_an_interrupted_register_on_both_sides_of_commit(self):
        from factory import run
        from factory import commands  # noqa: F401  Register the CLI for this in-process exercise.

        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home))
        batch = record(dict(slot("general"), until=4102444800000), base=0)
        seal = store._seal

        def say(operation, name):
            output = []
            with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(encoded(batch).encode()))):
                run.run(["pairs", "briefing", operation, name], out=output.append)
            return " ".join(output)

        def stop(path, value):
            if len(value) == 64:
                raise OSError()
            seal(path, value)

        for name, committed, kill in (("before", False, dict(_publish=OSError)), ("after", True, dict(_seal=stop))):
            say("init", name)
            with patch.multiple(store, **{k: Mock(side_effect=v) for k, v in kill.items()}):
                say("record", name)
            advice = say("status", name)
            self.assertLess(advice.index("ingest"), advice.index("repeat"))
            first = say("ingest", name)
            self.assertEqual("Interrupted" in first, not committed, first)
            self.assertIn("conflict" if committed else "revision 1", say("record", name))
            self.assertIn("revision 1", say("status", name))
