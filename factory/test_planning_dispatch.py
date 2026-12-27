"""End-to-end planning dispatch on the actual isolated intake and grant paths. No sessions or transports."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE, key
from factory.rules import planning_dispatch as rule
from factory.rules.campaigns import DISPATCHER
from factory.rules.pair_dispatch import canonical, decode, digest
from factory.rules.planning_selection import reference
from factory.services import campaign_fixture as campaign, campaigns, dispatch_campaign as messages
from factory.services import dispatch_blanket as blanket, dispatch_groups as groups, dispatch_list as lists
from factory.services import dispatch_ready as ready, dispatch_standing as standing, dispatch_window as window
from factory.services import dispatch_pages as pages, dispatch_routes as routes, pair_moves, pairs
from factory.services import dispatch_sources as sources
from factory.services import planning_dispatch_lab as lab
from factory.services.dispatch_delivery import Deliveries
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def decision(team="Birch"):
    return dict(status="accepted", reason="distinct outcome", objective="labels", assignment=team)


def ordinary(t, text="Work on the unselected item."):
    return dict(seats=["Birch-W", "Birch-R"], message="Work", everybody="Together",
                sections=[dict(members=["Birch-W", "Birch-R"], text=text)], expires=t.packet()["expires"])


class Decisions(unittest.TestCase):
    def test_a_report_reference_cannot_cross_into_the_joint_page_store(self):
        from factory.services.dispatch_files import Vault
        from factory.services.pair_dispatch import Dispatch
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        work = pairing.ReservationJournal(root, by=itl.service("campaign-fixture"))
        d = Dispatch(work, Vault(root / "private"), key("page-trial"), SimpleNamespace(rehearsal=True))
        page = root / "report.md"
        page.write_bytes(b"First edition")
        packet = dict(message="Read report.md and future.txt", everybody="Details", seats=["Reader"], sections=[])
        fixed, missing = pages.freeze_pages(d, packet, root)
        self.assertEqual(d.vault.read(fixed["digest"]), b"First edition")
        self.assertIsNone(missing["digest"])
        work.intake_gate = SimpleNamespace(d=d)
        page.write_bytes(b"Unselected edition")
        with patch.object(pages, "read_file", side_effect=AssertionError("read an unbound reference")):
            with self.assertRaises(Problem):
                pages.freeze_pages(d, packet, root)
            with self.assertRaises(Problem):
                pages.snapshot(d, str(page), root, root)
        self.assertEqual([p.name for p in d.vault.folder.iterdir()], [fixed["digest"]])

    def test_capacity_does_not_promote_deferred_or_unknown_work(self):
        base = dict(verified=0, missing=False, busy=False, unresolved=False, remaining=2, expired=False, parked=3)
        self.assertEqual(rule.shortage(**base)["reasons"], ["need more agreed work"])
        for flag, message in (("missing", "evidence unavailable"), ("busy", "seats unavailable"),
                              ("unresolved", "delivery unresolved"), ("expired", "permission expired or inactive")):
            decision_ = rule.shortage(**dict(base, **{flag: True}))
            self.assertIn(message, decision_["reasons"])
            self.assertEqual(decision_["deferred"], 3)
        self.assertNotIn("need more agreed work", rule.shortage(**dict(base, missing=True))["reasons"])


@unittest.skipUnless(shutil.which("itl"), "needs local ITL")
class Routes(unittest.TestCase):
    def trial(self, **opts):
        t = self.enterContext(lab.rehearsal(**opts))
        root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=t.journal.root,
                                       env=t.journal.env, text=True)
        self.assertEqual(Path(root.strip()), t.journal.root)
        return t

    def start(self, t, team="Birch", queue="Q1", book="L1"):
        return standing.schedule(t.d, t.advisor, dict(list=book, team=team, kind="start", queue=queue))

    def join(self, t, seat, number):
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
            self.enterContext(patch.dict(os.environ)).pop(name, None)
        with patch.object(pairing, "location", side_effect=lambda p: p.name), patch.object(pair_moves, "ready"):
            room = pairs.Pairs(t.journal.root / seat, actor=t.actors[seat], work=t.journal)
            return room.join(seat, "worker" if seat.endswith("-W") else "reviewer", seat.split("-")[0], number)

    @cost("tool")
    def test_six_ready_files_supply_no_proposal_or_approval_route(self):
        t = self.trial()
        plan = t.selection
        names = ["factory/page-" + str(n) for n in range(6)]
        paths = [plan.page(name) for name in names]
        fake = [dict(queue=f"Q{75+i}", title=name, pages=[str(path)], pairs=["Birch"])
                for i, (name, path) in enumerate(zip(names, paths))]
        t.close("Birch-W", "Birch-R")
        cut = t.journal.ask({"status": {}})["head"]
        before = set(t.d.vault.folder.iterdir())
        with self.assertRaises(Problem):
            pages.snapshot(t.d, str(paths[0]), t.top, t.top)
        with self.assertRaises(Problem):
            pages.freeze_pages(t.d, ordinary(t, str(paths[0])), t.top)
        with self.assertRaises(Problem):
            sources.freeze(t.d, dict(packet=ordinary(t), group=dict(pages=[], requests=[{}])), None, None)
        with (patch.object(lists, "snapshot", side_effect=AssertionError("early list capture")),
              patch.object(groups, "freeze_pages", side_effect=AssertionError("early group capture"))):
            for teams in (["Birch"], "any"):
                file = t.file(dict(entries=[dict(row, pairs=teams) for row in fake]))
                with self.assertRaises(Problem):
                    lists.freeze(t.d, t.advisor, file)
                with self.assertRaises(Problem):
                    lists.proposal(t.d, file, preview=True)
            for path in paths:
                with self.assertRaises(Problem):
                    t.draft(ordinary(t, str(path)))
                with self.assertRaises(Problem):
                    t.group(ordinary(t, str(path)))
                with self.assertRaises(Problem):
                    t.gate.plan(dict(id=path.stem, receipt=key("invented")))
            with self.assertRaises(Problem):
                standing.alternative(t.d, t.advisor, dict(list="L3", kind="start", team="Birch", queue="Q75"), "missing")
            with self.assertRaises(Problem):
                groups.submit(t.d, t.advisor, t.file(dict(messages=[], windows={}, yours=["Use Q75"])))
            with self.assertRaises(Problem):
                self.join(t, "Birch-W", "Birch-q75")
        self.assertEqual(t.journal.ask({"status": {}})["head"], cut)
        self.assertEqual(set(t.d.vault.folder.iterdir()), before)
        self.assertFalse(list(plan._copies.folder.iterdir()))
        self.assertEqual(plan.desk.log.read()[0].number, 0)
        self.assertFalse(list(t.journal.events(kind="DispatchDelivery")))

    @cost("tool")
    def test_selected_two_only_one_admitted_personal_then_both_read_and_join(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R")
        v = t.selection
        selected = ["factory/one", "factory/two"]
        rid = v.operator.submit("\n".join("e1 " + str(v.page(n)) for n in selected))["receipts"][0]["receipt"]
        first, held = v.desk.decide(rid, {selected[0]: decision(), selected[1]: dict(status="hold", reason="uncertain")})
        ref = reference(first)
        with self.assertRaises(Problem):
            t.gate.plan(ref)
        v.desk.materialize(ref)
        with self.assertRaises(Problem):
            t.gate.plan(dict(ref, id=held["id"]))
        self.assertFalse(list(t.journal.events(kind="DispatchDelivery")))
        packet = t.packet(t.gate.plan(ref))
        draft = t.draft(packet)
        with self.assertRaises(Problem):
            t.d.review(draft, t.now + 7200, edit="More work")
        batch = t.release(draft)
        seats = t.desk.manifest(batch)["recipients"]
        for i, seat in enumerate(seats):
            text = t.desk.read(seat["delivery"], t.actors[seat["name"]])
            self.assertIn(selected[0], text)
            self.assertNotIn(selected[1], text)
            if not i:
                with self.assertRaises(Problem):
                    self.join(t, "Birch-W", "Birch-q1")
        for name in ("Birch-W", "Birch-R"):
            self.join(t, name, "Birch-q1")
        audit = t.gate.reconcile(rid)
        self.assertEqual({r["recipient"] for r in audit["deliveries"] if r["read"] and r["joined"]},
                         {"Birch-W", "Birch-R"})
        self.assertEqual([r["status"] for r in audit["dispositions"]], ["accepted", "hold"])

    @cost("tool")
    def test_no_free_text_attachments_mixed_sections_or_handwritten_queue(self):
        t = self.trial()
        handle = t.gate.plan(t.accepted())
        original = t.packet(handle)
        extra = "Also follow other.md"
        cover = t.file(dict(extra=extra), "other.md")
        second = t.gate.independent("agreed", key(lab.RECORDS[1]))
        mixed = t.packet(handle, second)
        mixed["sections"][1]["text"] += "\n" + extra
        section = original["sections"][0]
        before = t.journal.ask({"status": {}})["head"]
        with patch.object(groups, "freeze_pages", side_effect=AssertionError("read a page")):
            for item in (mixed, dict(original, everybody=extra), dict(original, message=extra),
                         dict(original, sections=[dict(section, text=extra + section["text"])])):
                with self.assertRaises(Problem):
                    t.group(original, item)
            for category in ("question", "answer", "close"):
                pkt = t.packet(t.gate.information(category, "Birch"))
                pkt["sections"][0]["text"] += extra
                with self.assertRaises(Problem):
                    t.group(pkt)
        row = t.gate.entry(handle)
        for changed in (dict(queue="Q76"), dict(title=extra), dict(pages=[str(cover)]), dict(pairs="any")):
            with self.assertRaises(Problem):
                lists.freeze(t.d, t.advisor, t.file(dict(entries=[dict(row, **changed)])))
        self.assertEqual(t.journal.ask({"status": {}})["head"], before)

    @cost("tool")
    def test_attended_chat_and_fresh_copy_check_at_release(self):
        t = self.trial()
        t.authorize("chat")
        ref = t.accepted()
        g = t.group(t.packet(t.gate.plan(ref)))
        selector = f"{g}-all"
        raw = groups.prepare(t.d, selector)[2]
        signed = lab.dispatch_permission.endorse(t.d, raw, t.advisor["id"], "test")
        t.selection.operator.withdraw(ref, "retired")
        with self.assertRaises(Problem):
            groups.release(t.d, selector, *signed)
        self.assertFalse(list(t.journal.events(kind="DispatchDelivery")))
        approved = t.gate.independent("direct", key(lab.RECORDS[0]))
        next_ = t.group(t.packet(approved))
        batch = t.approve(next_, chat=True)[0][1]
        seat = t.desk.manifest(batch)["recipients"][0]
        self.assertIn("album cover", t.desk.read(seat["delivery"], t.actors[seat["name"]]))

    @cost("tool")
    def test_standing_list_replacement_and_unchanged_prior_read(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("standing", book)
        batch = self.start(t)
        first, second = t.desk.manifest(batch)["recipients"]
        original = t.desk.read(first["delivery"], t.actors[first["name"]])
        self.assertIn("factory/labels", original)
        t.authorize("standing", book)
        with self.assertRaises(Problem):
            t.desk.read(second["delivery"], t.actors[second["name"]])
        self.assertEqual(t.desk.read(first["delivery"], t.actors[first["name"]]), original)

    @cost("tool")
    def test_one_window_allows_a_listed_round_and_an_independent_defect_but_no_late_addition(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R", "Cedar-W", "Cedar-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("blanket", book, collect=True, hold=True)
        grant, pin = blanket.current(t.d)
        self.assertTrue(any("Messages remaining" in line for line in window.summary(t.desk, t.advisor)))
        handle = t.gate.plan(ref, book=book)
        late = t.accepted("core/later", "Cedar")
        other = t.list(t.gate.plan(late))
        with self.assertRaises(Problem):
            t.group(t.packet(t.gate.plan(late, book=other)))
        req = dict(category="defect", reference=lab.DEFECT, sensitive="no", round="Cedar-color")
        repair = t.gate.followup("Cedar", req)
        forged = t.packet(repair)
        forged["sections"][0]["text"] += " Add a feature."
        with self.assertRaises(Problem):
            t.group(forged)
        with self.assertRaises(Problem):
            t.gate.followup("Cedar", dict(req, reference="esc-" + "b"*32))
        for source in (handle, repair):
            group = t.group(t.packet(source))
            doc = groups.frozen(t.d, group)[1][0]
            batch = blanket.release_one(t.d, t.advisor, doc, grant, pin)
            message = t.desk.manifest(batch)
            self.assertEqual(len(message["recipients"]), 2)
            if source == repair:
                recipient = message["recipients"][0]
                self.assertIn("wrong color", t.desk.read(recipient["delivery"], t.actors[recipient["name"]]))
        self.assertEqual(t.journal.value(blanket.GRANT)[0], pin)
        self.assertTrue(grant["collectDecisions"] and grant["hold"])

    @cost("tool")
    def test_no_personal_suggestion_when_a_window_loses_its_source(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("blanket", book)
        number = t.group(t.packet(t.gate.plan(ref, book=book)))
        t.selection.desk.hold(ref, "outstanding")
        lines, batches = blanket.release(t.desk, t.advisor, f"{number}-all")
        self.assertFalse(batches)
        self.assertNotIn("approval", " ".join(lines))
        with self.assertRaises(Problem):
            groups.prepare(t.d, f"{number}-all")
        display = "\n".join(groups.listing(t.d, number))
        self.assertIn(f"{number}-1 · held", display)
        self.assertNotIn("approval", display)
        self.assertNotIn("approve", display)
        self.assertFalse(list(t.journal.events(kind="DispatchDelivery")))

    @cost("tool")
    def test_unsigned_and_pretransition_signed_work_remain_inert_after_a_seal_and_rollback(self):
        t = self.trial(legacy=True)
        t.close("Birch-W", "Birch-R")
        page = t.file({"scope": "earlier task"}, "earlier.md")
        path = t.file(dict(entries=[dict(queue="Q75", title="Earlier", pages=[str(page)], pairs=["Birch"])]))
        number = lists.freeze(t.d, t.advisor, path)
        t.authorize("standing", number)
        t.authorize("blanket", number)
        pending = t.group(ordinary(t))
        old = t.group(ordinary(t), single=True)
        batch = t.approve(old)[0][1]
        first, second = t.desk.manifest(batch)["recipients"]
        original = t.desk.read(first["delivery"], t.actors[first["name"]])
        t.enroll()
        with self.assertRaises(Problem):
            self.start(t, queue="Q75")
        with self.assertRaises(Problem):
            t.gate.independent("direct", key(lab.RECORDS[0]))
        raw = b"old edition"
        historical = []
        for n in range(75, 82):
            item = dict(id=f"core/item-{n}", title=f"item {n}", edition=1, scope="ordinary",
                        assignment="Birch", requires={}, coverage={"whole": f"Q{n}"}, queues=[f"Q{n}"],
                        sha256=digest(raw), size=len(raw), status="completed" if n <= 80 else "accepted")
            historical.append((item, raw, {"reconcile": key(item)} if n <= 80 else None))
        sealed = t.selection.operator.seal(historical)
        state, _ = t.selection.desk.log.read()
        audit = state.receipts[sealed]["dispatch"]
        self.assertEqual(audit["books"], {number: key(lists.frozen(t.d, number))})
        self.assertTrue(audit["copies"])
        self.assertTrue({"pending", "read"} <= {row["state"] for row in audit["records"]})
        self.assertEqual([r["status"] for r in state.report(sealed)], ["completed"] * 6 + ["uncertain"])
        with self.assertRaises(Problem):
            self.start(t, queue="Q75")
        with self.assertRaises(Problem):
            t.approve(pending)
        with self.assertRaises(Problem):
            lists.describe(t.d, lists.frozen(t.d, number))
        self.assertNotIn("Q75", " ".join(ready.report(t.desk, t.advisor, number=number)))
        with self.assertRaises(Problem):
            t.desk.read(second["delivery"], t.actors[second["name"]])
        self.assertEqual(t.desk.read(first["delivery"], t.actors[first["name"]]), original)
        with self.assertRaises(Problem):
            t.selection.operator.seal(historical[:1])
        ref = t.accepted()
        self.assertEqual(ref["queues"], ["Q82"])
        draft = t.draft(t.packet(t.gate.plan(ref)))
        t.selection.operator.rollback()
        with self.assertRaises(Problem):
            t.release(draft)
        self.assertEqual(t.desk.read(first["delivery"], t.actors[first["name"]]), original)
        self.assertTrue(t.selection.desk.report(sealed)[0]["disabled"])

    @cost("tool")
    def test_legacy_original_only_one_specific_reconciliation_and_an_unavailable_reader(self):
        raw = b"Verify the original caption."
        item = dict(id="core/caption", title="caption", edition=1, scope="ordinary", assignment="Birch",
                    requires={}, coverage={"whole": "Q8"}, queues=["Q8"], sha256=digest(raw),
                    size=len(raw), status="accepted")
        t = self.trial(originals=[key(item)])
        for altered in (dict(item, edition=2), dict(item, queues=["Q8-Q20"], coverage={"whole": "Q8-Q20"})):
            with self.assertRaises(Problem):
                t.selection.operator.seal([(altered, raw, {"original": key(item)})])
        unsure = dict(item, id="core/other", coverage={"whole": "Q9"}, queues=["Q9"])
        sealed = t.selection.operator.seal([(item, raw, {"original": key(item)}), (unsure, raw, None)])
        first, second = t.selection.desk.report(sealed)
        self.assertEqual(second["status"], "uncertain")
        ref = reference(first)
        t.selection.desk.materialize(ref)
        packet = t.packet(t.gate.plan(ref))
        with patch.object(t.journal, "_intake", None), self.assertRaises(Problem):
            t.draft(packet)
        g = t.group(packet)
        t.approve(g)
        evidence = t.gate.reconcile(sealed)["deliveries"]
        self.assertEqual([r["group"] for r in evidence], [g, g])
        self.assertTrue(all(r["queue"] == "Q8" and not r["read"] for r in evidence))

    @cost("tool")
    def test_pending_landing_cannot_move_a_deadline_or_revive_a_replaced_window(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R")
        prior = sources.tip(t.d)
        change = (f"commit refs/heads/wait\ncommitter Trial <a@example.invalid> 3 +0000\n"
                  f"data 4\nwait\nfrom {prior}\n\ndone\n")
        def git(*cmd, data=b""):
            return subprocess.run(["git", *cmd], input=data, cwd=t.journal.root, env=t.journal.env,
                                  capture_output=True, timeout=5, check=True).stdout.decode().strip()
        git("fast-import", "--quiet", data=change.encode())
        revision = git("rev-parse", "refs/heads/wait")
        ref = t.accepted()
        number = t.list(t.gate.plan(ref))
        t.authorize("blanket", number)
        handle = t.gate.plan(ref, book=number)
        index = t.group(t.packet(handle, after=[revision]))
        doc = groups.frozen(t.d, index)[1][0]
        grant, pin = blanket.current(t.d)
        batch = blanket.release_one(t.d, t.advisor, doc, grant, pin)
        seat = t.desk.manifest(batch)["recipients"][0]
        with self.assertRaisesRegex(Problem, "landing"):
            t.desk.read(seat["delivery"], t.actors[seat["name"]])
        t.authorize("blanket", number)
        later = t.gate.independent("factory", key(lab.RECORDS[2]))
        other = t.release(t.draft(t.packet(later, after=[revision])))
        pending = t.desk.manifest(other)["recipients"][0]
        t.now += 7201
        git("update-ref", LINE, revision, prior)
        for person in (seat, pending):
            with self.assertRaises(Problem):
                t.desk.read(person["delivery"], t.actors[person["name"]])
        self.assertFalse(list(t.journal.events(kind="DispatchReceipt")))

    @cost("tool")
    def test_one_sided_close_still_requires_the_pair_review_and_landing(self):
        t = self.trial()
        book = t.list(t.gate.plan(t.accepted()))
        t.authorize("standing", book)
        req = dict(kind="close", team="Birch", round="previous", list=book)
        with self.assertRaises(Problem):
            standing.schedule(t.d, t.advisor, req)
        for name, state in (("Birch-W", "handoff"), ("Birch-R", "reviewed")):
            member = pairing.member(t.journal, name)
            event = key([member.id, state])
            facts = dict(member=member.id, state=state, phase="labels", base=t.journal.base, revision=sources.tip(t.d))
            t.journal.apply(itl.record(event, "PairHandoff", 1, "pairs/" + event, facts,
                                       actor=t.actors[name], inputs=[member.id]))
        t.close("Birch-W")
        batch = standing.schedule(t.d, t.advisor, req)
        first, last = t.desk.manifest(batch)["recipients"]
        with self.assertRaises(Problem):
            t.desk.read(first["delivery"], t.actors[first["name"]])
        self.assertIn("Close round", t.desk.read(last["delivery"], t.actors[last["name"]]))
        self.assertFalse(t.gate.reconcile(t.selection.desk.log.read()[0].current["factory/labels"]["receipt"])["deliveries"])

    @cost("tool")
    def test_shortage_keeps_decisions_separate_and_accepts_only_bound_information(self):
        t = self.trial()
        t.authorize("blanket", collect=True)
        summary = " ".join(window.summary(t.desk, t.advisor))
        self.assertIn("Messages remaining", summary)
        self.assertIn("need more agreed work", summary)
        with self.assertRaises(Problem):
            t.gate.independent("factory", key("unverified"))
        for category in ("question", "answer"):
            handle = t.gate.information(category, "Birch")
            batch = t.release(t.draft(t.packet(handle)))
            for recipient in t.desk.manifest(batch)["recipients"]:
                self.assertIn("Source ", t.desk.read(recipient["delivery"], t.actors[recipient["name"]]))
        t.close("Birch-W", "Birch-R")
        with self.assertRaises(Problem):
            self.join(t, "Birch-W", "Birch-next")
        ref = t.gate.independent("agreed", key(lab.RECORDS[1]))
        self.assertTrue(t.release(t.draft(t.packet(ref))))

    @cost("tool")
    def test_approval_race_and_retry_cannot_issue_a_second_assignment(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("blanket", book)
        group = t.group(t.packet(t.gate.plan(ref, book=book)))
        doc = groups.frozen(t.d, group)[1][0]
        grant, pin = blanket.current(t.d)
        selector = f"{group}-all"
        payload = groups.prepare(t.d, selector)[2]
        proof = t.signer.sign(payload)
        write, barrier = t.journal.apply, Barrier(2)

        def together(*args, **kw):
            barrier.wait(timeout=6)
            return write(*args, **kw)

        def attempt(personal):
            try:
                if personal:
                    return groups.release(t.d, selector, payload, proof)[0][1]
                return blanket.release_one(t.d, t.advisor, doc, grant, pin)
            except (itl.Refused, Problem):
                return None

        with patch.object(t.journal, "apply", side_effect=together), ThreadPoolExecutor(max_workers=2) as pool:
            winners = list(pool.map(attempt, [True, False]))
        self.assertEqual(winners.count(None), 1)
        self.assertFalse(attempt(True))
        self.assertFalse(attempt(False))
        self.assertEqual(len(list(t.journal.events(kind="DispatchDelivery"))), 2)

    @cost("tool")
    def test_hold_between_ticket_and_read_and_replacement_session(self):
        t = self.trial()
        ref = t.accepted()
        batch = t.release(t.draft(t.packet(t.gate.plan(ref))))
        a, b = t.desk.manifest(batch)["recipients"]
        ticket = t.desk.ticket(a["delivery"], t.actors[a["name"]])
        t.journal.apply(itl.put("pairs/owner/" + b["name"], "different", 1))
        with self.assertRaises(Problem):
            t.desk.read(b["delivery"], t.actors[b["name"]])
        t.selection.desk.hold(ref, "check")
        with self.assertRaises((Problem, itl.Refused)):
            t.desk.transition(ticket, "read", ticket.caller)
        with self.assertRaises(Problem):
            t.desk.begin(a["delivery"], "queue")
        self.assertFalse(list(t.journal.events(kind="DispatchReceipt")))

    @cost("tool")
    def test_lost_issue_reply_preflight_refusal_uncertain_relay_and_hold_after_first_read(self):
        t = self.trial()
        ref = t.accepted()
        draft = t.draft(t.packet(t.gate.plan(ref)))
        write = t.journal.apply

        def lost(*args, **kwargs):
            write(*args, **kwargs)
            raise itl.Unrecorded("reply missing")

        with patch.object(t.journal, "apply", side_effect=itl.Unrecorded("before issue")), self.assertRaises(itl.Unrecorded):
            t.release(draft)
        self.assertFalse(list(t.journal.events(kind="DispatchDelivery")))
        payload = canonical(t.d.review(draft, t.now + 7200))
        proof = t.signer.sign(payload)
        with patch.object(t.journal, "apply", side_effect=lost), self.assertRaises(itl.Unrecorded):
            t.d.release(payload, proof)
        t.desk = Deliveries(t.d)
        batch = t.d.release(payload, proof)
        first, other = t.desk.manifest(batch)["recipients"]
        self.assertEqual(first["route"], "queue")
        self.assertEqual(other["route"], "relay")
        from factory.services.dispatch_clients import NotStarted
        t.desk.queue(first["delivery"], lambda n: (_ for _ in ()).throw(NotStarted()))
        self.assertEqual(t.journal.show(first["delivery"])["command"]["state"], "pending")
        t.desk.queue(first["delivery"], lambda n: False)
        self.assertEqual(t.journal.show(first["delivery"])["command"]["state"], "unknown")
        self.assertIsNone(t.desk.begin(first["delivery"], "queue"))
        original = t.desk.read(first["delivery"], t.actors[first["name"]])
        offer, = routes.relay_offers(t.desk, t.advisor, batch)
        self.assertEqual(offer["delivery"], other["delivery"])
        t.selection.operator.withdraw(ref, "cancel")
        self.assertEqual(routes.relayed(t.desk, t.advisor, other["delivery"], "unknown"), "unknown")
        self.assertFalse(routes.relay_offers(t.desk, t.advisor, batch))
        with self.assertRaises(Problem):
            t.desk.read(other["delivery"], t.actors[other["name"]])
        self.assertEqual(t.desk.read(first["delivery"], t.actors[first["name"]]), original)
        self.assertEqual([r["read"] for r in t.gate.reconcile(ref["receipt"])["deliveries"]], [True, False])

    @cost("tool")
    def test_manual_paste_stops_on_supersession_and_a_fresh_selection_cannot_repair_it(self):
        t = self.trial()
        ref = t.accepted(team="Cedar")
        batch = t.release(t.draft(t.packet(t.gate.plan(ref))))
        seat = t.desk.manifest(batch)["recipients"][1]
        delivery = seat["delivery"]
        self.assertEqual(seat["route"], "paste")
        self.assertIsNotNone(t.desk.begin(delivery, "paste"))
        t.desk.finish(delivery, "offered")
        page = t.selection.page("factory/labels", edition=2, body="New task")
        change = dict(prior=ref, assignment="Cedar", delta="Update the labels")
        rid = t.selection.operator.submit(f"e2 {page}", amendment=change)["receipts"][0]["receipt"]
        row, = t.selection.desk.decide(rid, {ref["id"]: dict(status="accepted", reason="corrected", objective="labels")})
        t.selection.desk.materialize(reference(row))
        with self.assertRaises(Problem):
            t.desk.read(delivery, t.actors[seat["name"]])
        self.assertNotEqual(t.desk.status(batch)[1]["availability"], "open")

    @cost("tool")
    def test_changed_execution_copy_and_signed_approval_over_a_previous_generation(self):
        t = self.trial()
        ref = t.accepted()
        h = t.gate.plan(ref)
        row = t.gate.entry(h)
        path = Path(row["pages"][0])
        title = row["title"]
        g = t.group(t.packet(h))
        source = path.read_bytes()
        path.write_bytes(b"changed")
        with self.assertRaises(Problem):
            t.approve(g)
        with self.assertRaises(Problem):
            lists.freeze(t.d, t.advisor, t.file(dict(entries=[row])))
        path.write_bytes(source)
        row["title"] = "another task " + title
        with self.assertRaises(Problem):
            lists.freeze(t.d, t.advisor, t.file(dict(entries=[row])))
        t.desk.stop()
        t.desk.stop(stopped=False)
        with self.assertRaises(Problem):
            t.approve(g)

    @cost("tool")
    def test_later_finding_requires_the_actual_round_reads_review_and_bringing_merge(self):
        t = self.trial()
        t.close("Birch-W", "Birch-R", "Cedar-W", "Cedar-R")
        ref = t.accepted()
        book = t.list(t.gate.plan(ref))
        t.authorize("blanket", book)
        grant, pin = blanket.current(t.d)
        group = t.group(t.packet(t.gate.plan(ref, book=book)))
        doc = groups.frozen(t.d, group)[1][0]
        batch = blanket.release_one(t.d, t.advisor, doc, grant, pin)
        for seat in t.desk.manifest(batch)["recipients"]:
            t.desk.read(seat["delivery"], t.actors[seat["name"]])
        for name in ("Birch-W", "Birch-R"):
            self.join(t, name, "Birch-q1")
        head = sources.tip(t.d)
        content = "### VF-017 · Missing leaf\n- **Status**: open."
        body = f"M 100644 inline verification/findings.md\ndata {len(content.encode())}\n{content}\n"
        trial = "committer Trial <a@example.invalid> 3 +0000\ndata 4\nwork\n"
        change = (f"commit refs/heads/follow\nmark :1\n{trial}from {head}\n{body}\n"
                  f"commit {LINE}\n{trial}from {head}\nmerge :1\n{body}\ndone\n")
        subprocess.run(["git", "fast-import", "--quiet"], input=change.encode(), cwd=t.journal.root,
                       env=t.journal.env, capture_output=True, timeout=5, check=True)
        rev = sources.line.git(t.d, "rev-parse", "refs/heads/follow").decode()
        assignment = dict(team="Birch", round="Birch-q1", reviewer="Birch-R", revision=rev)
        task = dict(category="finding", reference="VF-017", sensitive="no", round="Cedar-leaf")
        for request in (task, dict(task, assignment=assignment)):
            with self.assertRaises(Problem):
                t.group(t.packet(t.gate.followup("Cedar", request)))
        for name, state in (("Birch-W", "handoff"), ("Birch-R", "reviewed")):
            m = pairing.member(t.journal, name)
            status = dict(member=m.id, phase="check", state=state, base=head, revision=rev)
            event = key(status)
            t.journal.apply(itl.record(event, "PairHandoff", 1, "pairs/" + event, status,
                                       actor=t.actors[name], inputs=[m.id]))
        packet = t.packet(t.gate.followup("Cedar", dict(task, assignment=assignment)))
        with self.assertRaises(Problem):
            t.group(dict(packet, everybody="Also copy an unrelated plan."))
        group = t.group(packet)
        doc = groups.frozen(t.d, group)[1][0]
        self.assertEqual(doc["group"]["checked"]["sections"][0]["authorizedBy"], batch)
        with self.assertRaises(Problem):
            t.approve(group)
        next_ = blanket.release_one(t.d, t.advisor, doc, grant, pin)
        checked = t.desk.manifest(next_)["group"]["checked"]["sections"][0]
        self.assertEqual(checked["authorizedBy"], batch)
        self.assertIn(b"Missing leaf", t.d.vault.read(checked["pages"][0]["digest"]))

    @cost("tool")
    def test_uncertain_attempt_does_not_make_a_new_assignment_after_expiry(self):
        t = self.trial()
        handle = t.gate.plan(t.accepted())
        batch = t.release(t.draft(t.packet(handle)))
        seat = t.desk.manifest(batch)["recipients"][0]
        t.desk.queue(seat["delivery"], lambda notice: False)
        self.assertEqual(t.journal.show(seat["delivery"])["command"]["state"], "unknown")
        t.now += 7201
        with self.assertRaisesRegex(Problem, "reconcile"):
            t.release(t.draft(t.packet(handle)))
        self.assertEqual(len(list(t.journal.events(kind="DispatchDelivery"))), 2)

    def campaign_trial(self):
        t = self.trial()
        t.d.programs = None
        service = campaigns.Campaigns(t.journal)
        proposal = campaign.proposal(t.journal, ("Oak", "Pine"), parent="Q1")
        with self.assertRaises(Problem):
            service.admit(DISPATCHER, proposal)
        v, name = t.selection, "campaign/atlas"
        rid = v.operator.submit(f"{name} e1 {v.parent()}",
                                constraints={name: dict(manager="atlas", readiness=key("trial"))})["receipts"][0]["receipt"]
        row, = v.desk.decide(rid, {name: decision("atlas")})
        ref = reference(row)
        v.desk.materialize(ref)
        with self.assertRaises(Problem):
            t.gate.plan(ref)
        proposal["frozen"] = ref["sha256"]
        initial = service.admit(DISPATCHER, proposal)
        t.journal.protect(service.inspect("atlas"))
        service.change(DISPATCHER, "atlas", initial, 1, "start", key("start"))
        dispatch = messages.CampaignDispatch(t.d)
        with self.assertRaises(Problem):
            t.campaign.assign("atlas", "Oak", "atlas/task/index", "Oak-7")
        return t, dispatch, ref

    @cost("tool")
    def test_planning_parent_needs_a_distinct_grant_and_cannot_expand_the_commitment(self):
        t, dispatch, ref = self.campaign_trial()
        v = t.selection
        raw = t.campaign.proposal()
        extra = dict(decode(raw), objective="Also make an unrelated change")
        with self.assertRaises(Problem):
            t.campaign.sign(canonical(extra))
        grant = t.campaign.sign(raw)
        actor = campaign.agent("atlas")
        item = t.campaign.assign("atlas", "Oak", "atlas/task/index", "Oak-7")
        draft = dispatch.draft(actor, grant, "start", item=item)
        batch = dispatch.issue(actor, draft)
        self.assertEqual(v.desk.log.read()[0].number, 1)
        delivery = messages.recipient_id(batch, campaign.member(t.journal, "Oak", "worker")["owner"])
        dispatch.offer(actor, delivery)
        v.desk.hold(ref, "check the parent")
        with self.assertRaises(Problem):
            dispatch.draft(actor, grant, "start", item=item)
        with self.assertRaises(Problem):
            dispatch.read(campaign.agent("Oak-W"), delivery)

    @cost("tool")
    def test_one_parent_contact_and_only_the_campaign_assignees_can_start_after_both_reads(self):
        t, dispatch, ref = self.campaign_trial()
        v = t.selection
        grant = t.campaign.sign(t.campaign.proposal())
        actor = campaign.agent("atlas")
        parent = dispatch.draft(t.advisor, grant, "parent")
        initial = dispatch.issue(t.advisor, parent)
        people = dispatch.manifest(initial)["recipients"]
        self.assertEqual(len(people), 1)
        self.assertEqual(people[0]["role"], "manager")
        contact = messages.recipient_id(initial, people[0]["owner"])
        dispatch.offer(t.advisor, contact)
        dispatch.read(actor, contact)
        item = t.campaign.assign("atlas", "Oak", "atlas/task/index", "Oak-7")
        batch = dispatch.issue(actor, dispatch.draft(actor, grant, "start", item=item))
        worker = dict(team="Oak", round="Oak-7", seat="Oak-W", role="worker")
        for role, name in (("worker", "Oak-W"), ("reviewer", "Oak-R")):
            with self.assertRaises(Problem):
                t.gate.join(campaign.agent("Oak-W"), worker, "atlas")
            delivery = messages.recipient_id(batch, campaign.member(t.journal, "Oak", role)["owner"])
            dispatch.offer(actor, delivery)
            dispatch.read(campaign.agent(name), delivery)
        self.assertTrue(t.gate.join(campaign.agent("Oak-W"), worker, "atlas"))
        with self.assertRaises(Problem):
            dispatch.draft(actor, grant, "question", item=item, seat="Oak-W", question="Which other plan is next?")
        self.assertTrue(dispatch.draft(actor, grant, "question", item=item, seat="Oak-W", question=rule.STATUS))
        v.desk.hold(ref, "check the parent")
        with self.assertRaises(Problem):
            dispatch.draft(actor, grant, "start", item=item)
        with self.assertRaises(Problem):
            t.gate.join(campaign.agent("Oak-W"), worker, "atlas")
        self.assertIn("Reread only", dispatch.read(campaign.agent("Oak-R"), delivery))

    @cost("tool")
    def test_valid_old_blanket_signature_on_six_items_cannot_authorize_a_new_read(self):
        t = self.trial(legacy=True)
        t.close("Birch-W", "Birch-R", "Cedar-W", "Cedar-R")
        rows, old = [], []
        for n in range(75, 81):
            path = t.file(dict(item=n), f"old-{n}.md")
            q, raw = f"Q{n}", path.read_bytes()
            rows.append(dict(queue=q, title="Old item", pairs=["Birch"], pages=[str(path)]))
            item = dict(id=f"core/old-{n}", title=str(n), edition=1, scope="ordinary", assignment="Birch",
                        requires={}, coverage={"whole": q}, queues=[q], sha256=digest(raw), size=len(raw),
                        status="completed")
            old.append((item, raw, {"reconcile": key(item)}))
        for proposed in (rows[:1], rows[:2], rows, [dict(r, pairs="any") for r in rows]):
            book = lists.freeze(t.d, t.advisor, t.file(dict(entries=proposed)))
        self.assertEqual(book, "L4")
        t.authorize("blanket", book)
        grant, pin = blanket.current(t.d)
        packet = ordinary(t, "Check the old item.")
        packet["sections"][0].update(category="queue", sensitive="no", reference="Q75", round="Birch-q75", list=book)
        signed = t.group(packet)
        doc = groups.frozen(t.d, signed)[1][0]
        batch = blanket.release_one(t.d, t.advisor, doc, grant, pin)
        recipient = t.desk.manifest(batch)["recipients"][0]
        t.enroll()
        seal = t.selection.operator.seal(old)
        self.assertEqual([r["status"] for r in t.selection.desk.report(seal)], ["completed"] * 6)
        before = t.journal.ask({"status": {}})["head"]
        with self.assertRaises(Problem):
            t.desk.read(recipient["delivery"], t.actors[recipient["name"]])
        with self.assertRaises(Problem):
            t.desk.begin(recipient["delivery"], "queue")
        with self.assertRaises(Problem):
            self.join(t, "Birch-W", "Birch-q75")
        self.assertEqual(t.journal.ask({"status": {}})["head"], before)
        self.assertFalse(list(t.journal.events(kind="DispatchReceipt")))

    # guards: esc-4eaaf9b9227a424ab904b2378b1f606b
    @cost("tool")
    def test_personal_and_chat_close_without_a_window(self):
        t = self.trial()
        for team in ("Birch", "Cedar"):
            packet = t.packet(t.gate.information("close", team))
            with self.assertRaises(Problem):
                t.group(packet)
            for suffix, state in (("-W", "handoff"), ("-R", "reviewed")):
                name = team + suffix
                member = pairing.member(t.journal, name)
                facts = dict(member=member.id, state=state, phase="notes", base=t.journal.base, revision=sources.tip(t.d))
                event = key(facts)
                t.journal.apply(itl.record(event, "PairHandoff", 1, "pairs/" + event, facts,
                                           actor=t.actors[name], inputs=[member.id]))
            t.close(team + "-W")
            group = t.group(packet)
            if team == "Cedar":
                t.authorize("chat")
            batch = t.approve(group, chat=team == "Cedar")[0][1]
            first, last = t.desk.manifest(batch)["recipients"]
            with self.assertRaises(Problem):
                t.desk.read(first["delivery"], t.actors[first["name"]])
            if team == "Cedar":
                self.assertIn("close this round", t.desk.read(last["delivery"], t.actors[last["name"]]))
            else:
                facts = dict(facts, state="working")
                event = key(facts)
                t.journal.apply(itl.record(event, "PairHandoff", 1, "pairs/" + event, facts,
                                           actor=t.actors[name], inputs=[member.id]))
                with self.assertRaises(Problem):
                    t.desk.read(last["delivery"], t.actors[last["name"]])
        self.assertIsNone(t.journal.value(blanket.GRANT)[0])

    # guards: esc-808bb4d6b0934541bd878225b9702e22
    @cost("tool")
    def test_held_message_does_not_hide_the_next_personal_selection(self):
        t = self.trial()
        first = t.accepted("factory/first")
        second = t.accepted("core/second", "Cedar")
        group = t.group(t.packet(t.gate.plan(first)), t.packet(t.gate.plan(second)))
        t.selection.desk.hold(first, "check first")
        with patch.object(t.gate, "contents", wraps=t.gate.contents) as contents:
            lines = groups.listing(t.d, group)
        self.assertEqual([call.args[1] for call in contents.call_args_list], ["Cedar-W"])
        self.assertTrue(any(f"{group}-1 · held" in line for line in lines))
        self.assertNotIn("factory/first", "\n".join(lines))
        self.assertIn("core/second", "\n".join(lines))
        self.assertEqual([line for line in lines if line.startswith("/dispatch-approve")],
                         [f"/dispatch-approve {group}-2"])
        with self.assertRaises(Problem):
            t.approve(group)
        selector = f"{group}-2"
        raw = groups.prepare(t.d, selector)[2]
        groups.release(t.d, selector, raw, t.signer.sign(raw))
        self.assertFalse(t.gate.reconcile(first["receipt"])["deliveries"])
        self.assertEqual(len(t.gate.reconcile(second["receipt"])["deliveries"]), 2)
