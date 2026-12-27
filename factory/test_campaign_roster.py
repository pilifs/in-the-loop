"""Who may join a campaign and return. Invented pairs, messages, keys and journals only."""
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import campaign_roster as rules, campaigns as membership
from factory.rules.pair_dispatch import canonical, decode, digest
from factory.services import (campaign_fixture as lab, campaign_roster as roster, campaign_workspaces, campaigns, dispatch_campaign_lab,
                              dispatch_groups, dispatch_permission, pair_moves, pairs)
from factory.services.dispatch_delivery import Deliveries
from factory.services.pair_dispatch import slot
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

DESK, MANAGER, WHY = membership.DISPATCHER, lab.agent("atlas"), key("evidence")
FINDING = dict(category="finding", reference="VF-801", sensitive="no")
SEATS = {"Ash": ("Ash-W", "Ash-R"), "Birch": ("Birch-W", "Birch-R"), "Yew": ("Yew-W", "Yew-R")}


def message(names, request, *, round_="one", assignments=None, **more):
    """The parts of a signed message that the settlement reads."""
    recipients = [dict(name=n, team=n.split("-")[0], role="worker" if n.endswith("-W") else "reviewer", round=round_, owner=membership.owner(lab.agent(n)), delivery=key([more.get("draft"), n]),
                       assignment=(assignments or {}).get(n)) for n in names]
    return dict(dict(recipients=recipients, sections=[dict(members=list(names), text="Look at the album.")], group=dict(requests=[request])), **more)


class Asked(unittest.TestCase):
    def ask(self, doc, name="Ash-W", people=("Ash-W", "Ash-R")):
        found = rules.asked(doc, next(s["delivery"] for s in doc["recipients"] if s["name"] == name))
        if found:
            self.assertEqual(found[3], {s["name"]: (s["owner"], s["role"]) for s in doc["recipients"] if s["name"] in people})
        return found and found[:3]

    def test_each_kind_of_message_names_the_round_that_finishes_it(self):
        pair = SEATS["Ash"]
        for category in ("queue", "defect", "finding", "review"):
            self.assertEqual(self.ask(message(pair, dict(category=category, round="two"))), ("start", "Ash", "two"))
        for category in ("close", "answer"):
            self.assertEqual(self.ask(message(pair, dict(category=category))), (category, "Ash", "one"))
        def standing(**request):
            return self.ask(message(pair, {}, standing=dict(request=dict(list="L1", team="Ash", **request))))
        self.assertEqual(standing(kind="start", queue="Q7"), ("start", "Ash", "Ash-q7"))
        self.assertEqual(standing(kind="close", round="one"), ("close", "Ash", "one"))
        self.assertEqual(standing(kind="ask", round="one", seat="Ash-W", question="Is it done?"), ("answer", "Ash", "one"))
        # Each recipient has the request of its own section.
        both = message((*pair, "Birch-W"), {}, sections=[dict(members=["Birch-W"]), dict(members=list(pair))],
                       group=dict(requests=[dict(category="finding", round="two"), dict(category="close")]))
        self.assertEqual((self.ask(both), self.ask(both, "Birch-W", ["Birch-W"])), (("close", "Ash", "one"), ("start", "Birch", "two")))

    def test_words_alone_name_no_round(self):
        pair = SEATS["Ash"]
        for doc in (message(pair, {}), message(pair, dict(category="finding")), message(pair, dict(category="other", round="two")),
                    message(pair, {}, group={}), message(pair, {}, group=dict(requests=[dict(category="close")] * 2))):
            self.assertIsNone(self.ask(doc))

    def test_only_a_finished_round_or_a_message_nobody_can_open_settles(self):
        start, close, answer = (("start", "Ash", "two", {}), ("close", "Ash", "one", {}), ("answer", "Ash", "one", {}))
        def settled(state, **facts):
            return rules.owed(state, **dict(dict(void=False, request=start, finished=False), **facts)) is None
        self.assertTrue(settled("withdrawn", request=None))
        for state in rules.UNREAD:
            self.assertTrue(settled(state, void=True, request=None))
            self.assertTrue(settled(state, request=close, finished=True))
            for request in (start, answer, None):
                self.assertFalse(settled(state, request=request, finished=True), state)
            self.assertFalse(settled(state, request=close))
        for state in rules.READ:  # A confirmation adds nothing.
            for request in (start, close, answer):
                self.assertTrue(settled(state, request=request, finished=True))
                self.assertFalse(settled(state, request=request, void=True), state)
            self.assertFalse(settled(state, request=None, finished=True))
        self.assertFalse(settled("expired", void=True, finished=True))

    def test_containment_starts_nothing_and_gives_no_changed_seat_away(self):
        def allowed(phase, teams=("Ash",)):
            return {a + ("" if t is None else " " + t) for a, t in (*((a, None) for a in ("start", "pause", "replace", "resume", "open", "settle", "hold",
                    "clear", "consolidate", "reopen", "close", "abandon")), ("release", "Ash"), ("release", "Birch"))
                    if membership.contained(dict(state=phase), dict(action=a, team=t), teams)}
        stop = {"pause", "hold", "abandon"}
        for phase in ("admitted", "active", "consolidating"):
            self.assertEqual(allowed(phase), stop)
        self.assertEqual(allowed("paused"), stop | {"settle"})
        for phase in membership.TERMINAL:
            self.assertEqual(allowed(phase), stop | {"settle", "clear", "release Birch"})
            self.assertEqual(allowed(phase, (None,)), stop | {"settle", "clear", "release Ash", "release Birch"})


class Book:
    """An invented journal in memory. It answers only what the roster check asks."""
    def __init__(self, teams=("Ash", "Birch")):
        self.rows, self.names, self.texts, self.messages = [], {}, {}, self
        self.refs = {}
        for team in teams:
            for name in SEATS[team]:
                session = pairing.session(lab.agent(name))
                self.put(**{"pairs/owner/" + name: session, session: name, "pairs/home/" + name: key("folder of " + name),
                            "pairs/workspace/" + name: name})
            self.join(team, "one")
            self.close(team, "one")

    def put(self, **names):
        for name, value in names.items():
            self.names[name] = (value, self.names.get(name, (None, 0))[1] + 1)

    def add(self, kind, ref, data, actor=None, inputs=(), **row):
        self.rows.append(dict(row, seq=len(self.rows) + 1, event=dict(id=ref, kind=kind, data=data, actor=actor, inputs=list(inputs))))

    def join(self, team, round_, names=None, actor=None):
        for name in names or SEATS[team]:
            ref = self.refs[name] = key(["assignment", name, team, round_])
            self.add("PairAssigned", ref, dict(seat=name, team=team, round=round_, role="worker" if name.endswith("-W") else "reviewer",
                                               workspace=name, folder=key("folder of " + name)), actor or lab.agent(name))
            self.put(**{pairing.active(name): ref})

    def close(self, team, round_, names=None, actor=None):
        for name in names or SEATS[team]:
            ref = key(["assignment", name, team, round_])
            self.add("PairHandoff", key(["closed", ref]), dict(member=ref, state="closed", phase=round_), actor or lab.agent(name), [ref])
            self.put(**{pairing.active(name): None})

    def send(self, team, request, state="completed", *, names=None, reader=None, text=None):
        names, draft = names or SEATS[team], key(["draft", len(self.rows)])
        round_ = next(r["event"]["data"]["round"] for r in reversed(self.rows) if r["event"]["id"] == self.refs[names[0]])
        doc = message(names, request, round_=round_, assignments=self.refs, draft=draft)
        for seat in doc["recipients"]:
            seat["owner"] = membership.owner(reader) if reader else seat["owner"]
        pin = digest(canonical(doc)) if text is None else text
        batch = key(["approval", draft, pin])
        self.texts[pin] = canonical(doc)
        self.add("DispatchApproval", batch, dict(draft=draft, manifest=pin))
        self.put(**{slot(draft): "open"})
        self.put(**{slot(draft): batch})
        for seat in doc["recipients"]:
            self.add("DispatchDelivery", seat["delivery"], dict(batch=batch, owner=seat["owner"], manifest=pin), command=dict(state=state))
            if state in rules.READ:
                self.open(seat["delivery"], reader or lab.agent(seat["name"]))
        return draft

    def open(self, delivery, reader):
        self.show(delivery)["command"]["state"] = "completed"
        self.add("DispatchReceipt", key(["receipt", delivery, "read"]), dict(delivery=delivery, result="read"), reader, [delivery])

    def read(self, ref):
        if ref not in self.texts:
            raise Problem("not here")
        return self.texts[ref]

    def events(self, *, kind, after=0, **keys):
        return [r for r in self.rows if r["event"]["kind"] == kind and r["seq"] > after and all(r["event"]["data"].get(k) == v for k, v in keys.items())]

    def ask(self, *questions):
        return dict(answers=[dict(name=q["value"], value=self.value(q["value"])[0], generation=self.value(q["value"])[1]) for q in questions])

    def value(self, name):
        return self.names.get(name, (None, 0))

    def show(self, ref):
        return next((r for r in self.rows if r["event"]["id"] == ref), None)

    def member(self, name):
        data = self.show(self.refs[name])["event"]["data"]
        return dict({k: data[k] for k in ("seat", "team", "role", "workspace", "folder")}, owner=membership.owner(lab.agent(name)), assignment=self.refs[name])

    def observe(self, *teams, since=0, **changes):
        teams = teams or ("Ash", "Birch")
        state = dict(campaign="atlas", parent="Q801", manager=membership.owner(MANAGER), retained=list(teams),
                     members=[dict(self.member(n), **changes.get(n.replace("-", "_"), {})) for t in teams for n in SEATS[t]])
        return roster.observe(self, state, since=since)

    def blocked(self, *teams, **options):
        open_, changed = self.observe(*teams, **options)
        return sorted({str(team) for team, _ in changed}), " | ".join(why for _, why in changed)


class Roster(unittest.TestCase):
    """The same finished pairs each time, with one fact changed."""
    def settled(self):
        """Ash and Birch got a start, did it, got a request to close and closed."""
        book = Book()
        for team in ("Ash", "Birch"):
            book.send(team, dict(FINDING, round="two"))
            book.join(team, "two")
            book.send(team, dict(category="close"))
            book.close(team, "two")
        return book

    def blocks_only(self, team, book, why):
        teams, said = book.blocked()
        self.assertEqual(teams, [team], said)
        self.assertRegex(said, why)
        self.assertEqual(book.blocked("Birch" if team == "Ash" else "Ash")[0], [])

    def test_finished_ordinary_work_is_settled(self):
        self.assertEqual(self.settled().observe(), ({}, []))
        book = self.settled()
        book.join("Ash", "three")
        self.assertEqual(book.blocked()[0], ["Ash"])
        book.close("Ash", "three")  # Its answers were for a round that is over.
        self.assertEqual(book.blocked()[0], [])

    def test_a_read_start_binds_until_both_partners_closed_that_round(self):
        for confirmed in rules.READ:
            book = self.settled()
            book.send("Ash", dict(FINDING, round="three"), confirmed)
            self.blocks_only("Ash", book, "Ash/three")
            book.join("Ash", "four")
            book.close("Ash", "four")
            self.blocks_only("Ash", book, "Ash/three")  # Other work doesn't answer it, nor does time.
            book.join("Ash", "three", ["Ash-W"])
            book.close("Ash", "three", ["Ash-W"])
            self.blocks_only("Ash", book, "Ash/three")  # The reviewer never came.
            book.join("Ash", "three", ["Ash-R"])
            self.blocks_only("Ash", book, "Ash/three")
            book.close("Ash", "three", ["Ash-R"])
            self.assertEqual(book.blocked()[0], [])

    def test_a_round_that_had_ended_before_the_message_does_not_answer_it(self):
        book = self.settled()
        book.send("Ash", dict(FINDING, round="two"))
        self.blocks_only("Ash", book, "Ash/two")

    def test_the_close_must_come_after_the_reading(self):
        for request, done in ((dict(category="answer"), "one"), (dict(FINDING, round="two"), "two")):
            book = Book(("Birch",))
            for name in SEATS["Ash"]:
                session = pairing.session(lab.agent(name))
                book.put(**{"pairs/owner/" + name: session, session: name, "pairs/home/" + name: key("folder of " + name), "pairs/workspace/" + name: name})
            book.join("Ash", "one")
            book.send("Ash", request, "offered")
            if done == "two":
                book.close("Ash", "one")
                book.join("Ash", "two")
            book.close("Ash", done)
            for row in book.events(kind="DispatchDelivery"):
                book.open(row["event"]["id"], next(lab.agent(n) for n in SEATS["Ash"] if membership.owner(lab.agent(n)) == row["event"]["data"]["owner"]))
            self.blocks_only("Ash", book, "Ash/" + done)

    def test_each_recipient_closes_after_its_own_reading(self):
        for late, team in (("Ash-W", ["Ash"]), (None, [])):
            book = self.settled()
            book.join("Ash", "three")
            book.send("Ash", dict(category="answer"), "offered")
            for name, sent in zip(SEATS["Ash"], book.events(kind="DispatchDelivery")[-2:]):
                if name == late:
                    book.close("Ash", "three", [name])
                book.open(sent["event"]["id"], lab.agent(name))
                if name != late:
                    book.close("Ash", "three", [name])
            self.assertEqual(book.blocked()[0], team)

    def test_a_reading_without_its_exact_record_settles_nothing(self):
        for change in (dict(kind="DispatchDraft"), dict(inputs=[]), dict(data=dict(result="acknowledged")), dict(actor=lab.agent("other")), dict(id=key("lost"))):
            with self.subTest(change):
                book = self.settled()
                [row, *_] = book.events(kind="DispatchReceipt")
                row["event"].update(change)
                self.blocks_only("Ash", book, "Ash/two")

    def test_the_round_counts_only_with_the_pair_that_was_asked(self):
        book = Book(("Ash", "Birch", "Yew"))
        book.send("Ash", dict(FINDING, round="two"))
        book.join("Ash", "two", ["Ash-W", "Yew-R"])
        book.close("Ash", "two", ["Ash-W", "Yew-R"])
        self.assertIn("Ash/two", book.blocked("Ash", Ash_R=dict(book.member("Yew-R"), team="Ash"))[1])  # Ash-R was asked and never came.
        # A message to one seat asks nothing of its partner.
        book = Book()
        book.send("Ash", dict(FINDING, round="two"), names=["Ash-W"])
        book.join("Ash", "two")
        book.close("Ash", "two")
        self.assertEqual(book.blocked()[0], [])

    def test_an_unread_message_binds_while_somebody_can_still_open_it(self):
        for state in rules.UNREAD:
            with self.subTest(state):
                book = self.settled()
                draft = book.send("Birch", dict(FINDING, round="three"), state)
                self.blocks_only("Birch", book, "nobody has opened")
                for other in ("open", "superseded", None):  # Only the recorded cancellation counts.
                    book.put(**{slot(draft): other})
                    self.blocks_only("Birch", book, "nobody has opened")
                book.put(**{slot(draft): "cancelled"})
                self.assertEqual(book.blocked()[0], [])
                # Or the pair went on. Then the old message lapsed for good.
                book = self.settled()
                book.send("Birch", dict(FINDING, round="three"), state)
                book.join("Birch", "four")
                book.close("Birch", "four")
                self.assertEqual(book.blocked()[0], [])

    def test_an_unread_request_to_close_is_answered_by_the_close(self):
        book = Book()
        book.join("Ash", "two")
        book.send("Ash", dict(category="close"), "unknown")
        self.blocks_only("Ash", book, "nobody has opened")
        book.close("Ash", "two", ["Ash-W"])
        self.blocks_only("Ash", book, "nobody has opened")
        book.close("Ash", "two", ["Ash-R"])
        self.assertEqual(book.blocked()[0], [])

    def test_a_message_that_names_no_round_or_cannot_be_read_needs_a_person(self):
        book = self.settled()
        book.send("Ash", {})
        self.blocks_only("Ash", book, "names no round")
        for lost in ("texts", "store", "another", "owner", "draft"):
            book = self.settled()
            self.assertEqual(book.blocked("Ash")[0], [])
            if lost == "texts":
                book.texts.clear()
            elif lost == "store":
                book.messages = None
            else:  # The text of another message, or one that was signed for somebody else.
                [pin, *_] = [r["event"]["data"]["manifest"] for r in book.events(kind="DispatchDelivery") if r["event"]["data"]["owner"] == book.member("Ash-W")["owner"]]
                doc = decode(book.texts[pin])
                if lost == "another":
                    doc = message(SEATS["Ash"], dict(category="close"), draft=key("other"))
                elif lost == "owner":
                    doc["recipients"][0]["owner"] = key("other")
                else:
                    doc["draft"] = key("other")
                book.texts[pin] = canonical(doc)
            self.assertIn("names no round", book.blocked("Ash")[1])
        # Unread and cancelled is enough even then.
        book = Book()
        draft = book.send("Ash", dict(FINDING, round="two"), "offered")
        book.texts.clear()
        self.blocks_only("Ash", book, "nobody has opened")
        book.put(**{slot(draft): "cancelled"})
        self.assertEqual(book.blocked()[0], [])

    def test_work_of_an_earlier_session_of_the_seat_still_counts(self):
        book = Book()
        before = lab.agent("before")
        book.join("Ash", "old", ["Ash-W"], actor=before)
        book.close("Ash", "old", ["Ash-W"], actor=before)
        book.join("Ash", "two")
        book.close("Ash", "two")
        self.assertEqual(book.blocked()[0], [])
        book.send("Ash", dict(FINDING, round="lost"), names=["Ash-W"], reader=before)
        self.blocks_only("Ash", book, "Ash/lost")
        # It was the other session that read it. That this one has done such a round doesn't show whether it is the same work.
        book.join("Ash", "lost")
        book.close("Ash", "lost")
        self.blocks_only("Ash", book, "Ash/lost")

    def test_one_changed_fact_stops_only_its_own_pair(self):
        other = lab.agent("other")
        def ref(book, name="Ash-W"):
            return book.refs[name]
        facts = {
            "Ash-W: no confirmed close": lambda b: b.rows.remove(b.show(key(["closed", ref(b)]))),
            "W: no confirmed close": lambda b: b.show(key(["closed", ref(b)]))["event"].update(actor=other),
            ": no confirmed close": lambda b: b.show(key(["closed", ref(b)]))["event"].update(id=key("close")),
            "no confirmed close": lambda b: b.show(key(["closed", ref(b)]))["event"].update(inputs=[ref(b, "Ash-R")]),
            "confirmed close": lambda b: b.show(key(["closed", ref(b)]))["event"]["data"].update(state="blocked"),
            "missing assignment history": lambda b: b.names.pop(pairing.active("Ash-R")),
            "ambiguous previous pair": lambda b: b.show(ref(b))["event"]["data"].update(role="reviewer"),
            "active/Ash-R": lambda b: b.join("Ash", "three", ["Ash-R"]),
            "owner/Ash-W": lambda b: b.put(**{"pairs/owner/Ash-W": pairing.session(other)}),
            "session/": lambda b: b.put(**{pairing.session(lab.agent("Ash-R")): None}),
            "workspace/Ash-W": lambda b: b.put(**{"pairs/workspace/Ash-W": "Oak-W"}),
            "home/Ash-R": lambda b: b.put(**{"pairs/home/Ash-R": key("elsewhere")}),
            "moving/Ash-W": lambda b: b.put(**{"pairs/moving/Ash-W": key("move")}),
            "standing/start/": lambda b: b.put(**{"dispatch/standing/start/" + key({n: ref(b, n) for n in SEATS["Ash"]}): key("batch")}),
            "changed assignment": lambda b: (b.join("Ash", "three"), b.refs.update(Ash=None), b.close("Ash", "three"),
                                             b.refs.update({n: key(["assignment", n, "Ash", "two"]) for n in SEATS["Ash"]}))}
        for why, change in facts.items():
            with self.subTest(why):
                book = self.settled()
                change(book)
                self.blocks_only("Ash", book, why)

    def test_a_proposal_must_name_the_recorded_assignment(self):
        book = self.settled()
        for wrong in (dict(assignment=key("unknown")), dict(assignment=book.refs["Ash-R"]), dict(owner=key("other")), dict(role="reviewer"),
                      dict(workspace="Oak-W"), dict(folder=key("elsewhere"))):
            with self.subTest(wrong):
                teams, said = book.blocked(Ash_W=wrong)
                self.assertEqual((teams, "Ash-W: changed assignment or workspace" in said), (["Ash"], True))

    def test_somebody_else_in_the_same_team_must_have_finished(self):
        book = self.settled()
        for name in SEATS["Yew"]:
            book.put(**{"pairs/owner/" + name: pairing.session(lab.agent(name))})
        book.join("Ash", "other", ["Yew-R"])
        self.blocks_only("Ash", book, "active/Yew-R")

    def test_somebody_at_a_desk_is_no_partner(self):
        book = self.settled()
        book.add("PairAssigned", key("desk"), dict(seat="Log", team="Ash", round="two", role="log"), lab.agent("log"))
        book.put(**{pairing.active("Log"): None})
        self.assertEqual(book.blocked()[0], [])

    def test_a_round_that_begins_and_ends_during_the_reading_counts_for_nothing(self):
        book, read = self.settled(), Book.events
        def events(kind, **options):
            found = read(book, kind=kind, **options)
            if kind == "PairAssigned" and "Yew-W" not in book.refs:
                book.join("Yew", "one")
                book.close("Yew", "one")
            return found
        with patch.object(book, "events", side_effect=events):
            self.assertEqual(book.observe(), ({}, []))
        self.assertIn("Yew-W", book.refs)

    def test_after_the_last_release_everybody_is_free(self):
        book = self.settled()
        book.put(**{"pairs/session/" + membership.owner(MANAGER): "Oak-W"})
        state = dict(campaign="atlas", parent="Q801", manager=membership.owner(MANAGER), retained=[], members=[book.member("Ash-W")])
        self.assertEqual(roster.observe(book, state), ({}, []))

    def test_a_regrouped_partner_brings_the_earlier_pair_along(self):
        book = Book(("Ash", "Birch", "Yew"))
        moved = dict(Yew_R=dict(book.member("Ash-R"), team="Yew"))
        self.assertEqual(book.blocked("Yew", **moved)[0], [])
        book.join("Ash", "two", ["Ash-W"])  # The one left behind has started again with the old pair's name.
        book.rows[-1]["event"]["data"]["round"] = "one"
        self.assertEqual(book.blocked("Yew", **moved)[0], ["Yew"])
        book = Book(("Ash", "Birch", "Yew"))
        book.put(**{pairing.active("Ash-W"): key("open")})  # The close is recorded and the marker says something else.
        self.assertIn("active/Ash-W", book.blocked("Yew", **moved)[1])
        book = Book(("Ash", "Birch", "Yew"))
        book.rows.remove(book.show(key(["closed", book.refs["Ash-W"]])))  # Its marker says closed, and no record of its own does.
        self.assertIn("Ash-W: no confirmed close", book.blocked("Yew", **moved)[1])
        self.assertEqual(book.blocked("Birch")[0], [])

    def test_an_earlier_round_binds_every_team_that_relies_on_it(self):
        def regrouped(**close):
            """Ash-W comes from the old round, Ash-R from a newer one with Yew-W. Both are in the proposal, in different teams."""
            book = Book(("Ash", "Birch", "Yew"))
            old = book.refs["Ash-R"]
            book.join("Yew", "two", ["Yew-W", "Ash-R"])
            book.close("Yew", "two", ["Yew-W", "Ash-R"])
            book.show(key(["closed", old]))["event"].update(close)
            teams = dict(Yew_R=dict(book.member("Ash-R"), team="Yew"), Ash_R=dict(book.member("Yew-R"), team="Ash"))
            return book, teams
        book, teams = regrouped()
        self.assertEqual(book.blocked("Ash", "Yew", **teams)[0], [])
        book, teams = regrouped(actor=lab.agent("substitute"))
        self.assertEqual(book.blocked("Ash", "Yew", **teams)[0], ["Ash"])  # Only Ash-W still relies on that round.
        self.assertEqual(book.blocked("Birch")[0], [])
        # Two teams, each with one of the old partners.
        book = Book(("Ash", "Birch", "Yew"))
        split = dict(Ash_R=dict(book.member("Yew-R"), team="Ash"), Yew_R=dict(book.member("Ash-R"), team="Yew"))
        self.assertEqual(book.blocked("Ash", "Yew", **split)[0], [])
        source = key({n: book.refs[n] for n in SEATS["Ash"]})
        book.put(**{"dispatch/standing/start/" + source: key("batch")})
        self.assertEqual(book.blocked("Ash", "Yew", **split)[0], ["Ash", "Yew"])

    def test_the_campaign_itself_can_be_what_changed(self):
        for name in ("pairs/session/" + membership.owner(MANAGER), "dispatch/standing/entry/Q801"):
            book = self.settled()
            book.put(**{name: "taken"})
            self.assertEqual(book.blocked()[0], ["None"])

    def test_the_admission_settled_what_came_before_it(self):
        book = self.settled()
        book.send("Ash", {})
        self.assertEqual(book.blocked()[0], ["Ash"])
        admitted = len(book.rows)
        self.assertEqual(book.blocked(since=admitted)[0], [])
        book.send("Ash", dict(category="close"), "pending")
        self.assertEqual(book.blocked(since=admitted)[0], [])  # The round is closed, nothing is left to do.
        book.send("Ash", dict(FINDING, round="three"), "pending")
        self.assertEqual(book.blocked(since=admitted)[0], ["Ash"])

    def test_an_open_campaign_round_is_part_of_the_roster(self):
        book = self.settled()
        state = {n.replace("-", "_"): book.member(n) for n in SEATS["Ash"]}
        book.join("Ash", "private")
        self.assertEqual(book.blocked(**state)[0], ["Ash"])
        for name in SEATS["Ash"]:
            book.add("CampaignRound", key(["round", name]), dict(campaign="atlas", member=book.refs[name]))
        self.assertEqual(book.observe(**state), ({n: book.refs[n] for n in SEATS["Ash"]}, []))
        book.put(**{"pairs/moving/Ash-W": key("move")})
        self.assertEqual(book.observe(**state)[1], [])
        latest = book.show(book.refs["Ash-W"])["event"]
        for change in (dict(actor=lab.agent("other")), dict(data=dict(latest["data"], folder=key("elsewhere"))), dict(data=dict(latest["data"], team="Oak"))):
            with patch.dict(latest, change):
                self.assertIn("Ash-W: changed assignment or workspace", book.blocked(**state)[1])
        book.put(**{"pairs/moving/Ash-W": None})
        book.close("Ash", "private")
        self.assertEqual(book.observe(**state), ({}, []))


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the local ITL client and jj")
class Workshop(unittest.TestCase):
    """The ordinary dispatcher and the campaign in one disposable journal."""
    def begin(self, teams, *, workspaces=False):
        self.enterContext(patch.object(pair_moves.run_common, "loops_in", return_value=[]))
        if workspaces:
            self.enterContext(patch.object(lab, "rehearsal", lab.workshop))
        self.t = self.enterContext(dispatch_campaign_lab.rehearsal(teams))
        self.j = self.t.d.work
        located = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=self.j.root, text=True, env=self.j.env).strip()
        self.assertEqual(located, str(self.j.root))  # Never the checkout under test.
        if not workspaces:
            self.enterContext(patch.object(pairing, "location", side_effect=lambda path: path.name))
            self.enterContext(patch.object(pair_moves, "ready"))
        self.c = campaigns.Campaigns(self.j)

    def room(self, name, actor=None):
        return pairs.Pairs(self.j.homes / name, work=self.j, actor=actor or lab.agent(name))

    def join(self, team, round_, **options):
        for name, role in zip(SEATS[team], pairing.EDITORS):
            self.room(name).join(name, role, team, round_, **options)

    def close(self, team):
        for name in SEATS[team]:
            self.room(name).close()

    def send(self, **requests):
        """One numbered message with a section for each team, signed by the invented operator. Returns the deliveries by seat."""
        names = [name for team in requests for name in SEATS[team]]
        packet = dict(seats=names, message="Please look at the album.", everybody="Use your own folder.",
                      expires=dispatch_permission.utc(self.t.now + 7200).replace(" ", "T", 1).replace(" UTC", "Z"),
                      sections=[dict(members=list(SEATS[team]), text="See the page.", **request) for team, request in requests.items()])
        path = self.j.root.parent / "packet.json"
        path.write_bytes(canonical(dict(messages=[packet], windows={n: i for i, n in enumerate(names)})))
        path.chmod(0o600)
        dispatch_groups.submit(self.t.d, self.t.advisor, path)
        selector = f"{self.j.value(dispatch_groups.COUNTER)[0]}-all"
        _, _, raw = dispatch_groups.prepare(self.t.d, selector)
        dispatch_groups.release(self.t.d, selector, raw, self.t.operator.sign(raw))
        owners = {membership.owner(lab.agent(n)): n for n in names}
        sent = {}
        for row in self.j.events(kind="DispatchDelivery"):  # The last one for each seat.
            if name := owners.get(row["event"]["data"]["owner"]):
                sent[name] = row["event"]["id"]
        return sent

    def take(self, sent):
        desk = Deliveries(self.t.d)
        for name, delivery in sent.items():
            desk.queue(delivery, lambda notice: True)
            desk.read(delivery, lab.agent(name))
            desk.read(delivery, lab.agent(name), acknowledge=True)

    def ordinary(self, round_, *teams):
        """A whole ordinary round for these pairs, with a real start and a real request to close."""
        self.take(self.send(**{team: dict(FINDING, round=round_) for team in teams}))
        for team in teams:
            self.join(team, round_)
        self.take(self.send(**{team: dict(category="close", reference=dict(team=team, round=round_), sensitive="no") for team in teams}))
        for team in teams:
            self.close(team)

    def proposal(self, *teams, campaign="atlas", parent="Q801"):
        doc = lab.proposal(self.j, teams, campaign=campaign, parent=parent)
        latest = {row["event"]["data"]["seat"]: row["event"]["id"] for row in self.j.events(kind="PairAssigned")}
        return dict(doc, members=[dict(m, assignment=latest[m["seat"]]) for m in doc["members"]])

    def change(self, action, campaign="atlas", *, changed=False, actor=DESK, **fields):
        view = self.c.inspect(campaign, changed=changed)
        return self.c.change(actor, campaign, view["head"], view["generation"], action, WHY, **fields)


class RoundTrip(Workshop):
    @cost("tool")
    def test_two_busy_pairs_join_a_campaign_and_return_to_ordinary_work(self):
        self.begin(("Ash", "Birch"), workspaces=True)
        self.ordinary("two", "Ash", "Birch")
        self.assertEqual({r["command"]["state"] for r in self.j.events(kind="DispatchDelivery")}, {"completed"})
        self.c.admit(DESK, self.proposal("Ash", "Birch"))
        branches = campaign_workspaces.Branches(self.j)
        branches.open(MANAGER, "atlas", "atlas-merge", WHY)
        self.j.protect(self.c.inspect("atlas"))
        self.change("start")
        self.change("open", actor=MANAGER, team="Ash", item=WHY)
        self.join("Ash", "private", campaign="atlas")
        self.assertEqual(self.c.inspect("atlas")["rounds"].keys(), {*SEATS["Ash"]})
        with self.assertRaisesRegex(Problem, "reserved"):
            self.send(Birch=dict(FINDING, round="three"))
        self.close("Ash")
        self.change("abandon")
        with self.assertRaisesRegex(Problem, "reconcile"):
            self.change("release", team="Ash")
        self.change("settle", item=WHY)
        for team in ("Ash", "Birch"):
            self.change("release", team=team)
        # Everything is opened again, as after a restart, and the same pairs go round once more.
        self.c = campaigns.Campaigns(self.j)
        self.join("Ash", "three")
        with self.assertRaisesRegex(Problem, "Ash"):
            self.c.admit(DESK, self.proposal("Ash", "Birch", campaign="later", parent="Q802"))
        self.close("Ash")
        self.c.admit(DESK, self.proposal("Ash", "Birch", campaign="later", parent="Q802"))
        self.assertEqual((self.c.inspect("later")["retained"], self.c.inspect("atlas")["retained"]), (["Ash", "Birch"], []))


class Uncertain(Workshop):
    @cost("tool")
    def test_an_open_message_stops_only_the_pair_that_has_it(self):
        self.begin(("Ash", "Birch", "Yew"))
        sent = self.send(Birch=dict(FINDING, round="two"))
        wanted = self.proposal("Ash", "Birch")
        with self.assertRaisesRegex(Problem, "Birch-[RW] has a message that nobody has opened"):
            self.c.admit(DESK, wanted)
        self.take(sent)
        with self.assertRaisesRegex(Problem, "Birch/two"):  # Read and acknowledged, but nobody has started.
            self.c.admit(DESK, wanted)
        self.assertFalse(list(self.j.events(kind="CampaignAdmitted")))
        self.assertEqual(self.j.value(pairing.reservation("team", "Ash")), (None, 0))
        self.c.admit(DESK, self.proposal("Ash", "Yew"))  # The others don't wait for Birch.
        self.join("Birch", "two")
        self.close("Birch")
        again = self.send(Birch=dict(FINDING, round="three"))
        [batch] = {self.j.show(d)["event"]["data"]["batch"] for d in again.values()}
        self.t.d.close(decode(self.t.d.vault.read(self.j.show(batch)["event"]["data"]["manifest"]))["draft"])
        with self.assertRaisesRegex(Problem, "cancelled"):
            Deliveries(self.t.d).read(again["Birch-W"], lab.agent("Birch-W"))
        history = roster.History(self.j)
        self.assertEqual(roster.outstanding(self.j, history, {membership.owner(lab.agent(n)) for n in SEATS["Birch"]}), [])


class ChangedSeat(Workshop):
    @cost("tool")
    def test_the_dispatcher_can_contain_a_campaign_whose_seat_has_changed(self):
        self.begin(("Ash", "Birch", "Yew"))
        self.c.admit(DESK, self.proposal("Ash", "Birch"))
        self.j.protect(self.c.inspect("atlas"))
        self.change("start")
        self.change("open", actor=MANAGER, team="Ash", item=WHY)
        owner, stranger = "pairs/owner/Ash-W", lab.agent("stranger")
        self.j.apply(itl.put(owner, pairing.session(stranger), self.j.value(owner)[1]))
        for ask in (lambda: self.c.inspect("atlas"), lambda: self.c.lookup("seat", "Birch-W")):
            with self.assertRaisesRegex(Problem, "owner"):
                ask()
        view = self.c.inspect("atlas", changed=True)
        self.assertEqual(({row["team"] for row in view["changed"]}, view["eligible"], view["protected"], view["state"]), ({"Ash"}, False, False, "active"))
        def refused(action, actor=DESK, **fields):
            with self.subTest(action, actor=actor["id"]), self.assertRaises(Problem):
                self.change(action, changed=True, actor=actor, **fields)
        refused("pause", MANAGER)  # Its own manager may be the one that is out of date.
        refused("settle", item=WHY)
        self.change("pause", changed=True)
        self.change("hold", changed=True, item=key("hold"))
        for action in ("resume", "clear"):
            refused(action, **(dict(item=key("hold")) if action == "clear" else {}))
        refused("replace", replacement=membership.owner(lab.agent("next")))
        self.change("abandon", changed=True)
        refused("release", team="Birch")  # The hold still stands.
        self.change("settle", changed=True, item=WHY)
        self.change("clear", changed=True, item=key("hold"))
        refused("release", team="Ash")
        self.change("release", changed=True, team="Birch")
        self.join("Birch", "two")
        # Nobody gets the changed seat, neither session, no message and no other campaign.
        for actor in (lab.agent("Ash-W"), stranger):
            with self.subTest(actor["id"]), self.assertRaisesRegex(Problem, "reserved"):
                self.room("Ash-W", actor).join("Ash-W", "worker", "Ash", "two")
        with self.assertRaisesRegex(Problem, "reserved"):
            self.j.offer(lab.member(self.j, "Ash", "worker"))
        with self.assertRaisesRegex(Problem, "Ash|reserved"):
            self.c.admit(DESK, self.proposal("Ash", "Yew", campaign="later", parent="Q802"))
        self.assertEqual(self.c.inspect("atlas", changed=True)["retained"], ["Ash"])
        # Once the records agree again, the ordinary release works.
        self.j.apply(itl.put(owner, pairing.session(lab.agent("Ash-W")), self.j.value(owner)[1]))
        self.change("release", team="Ash")
        self.assertEqual((self.c.inspect("atlas")["changed"], self.c.inspect("atlas")["retained"]), ([], []))


if __name__ == "__main__":
    unittest.main()
