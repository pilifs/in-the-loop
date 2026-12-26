"""Only a disposable lab's Git refs can release these made-up notes."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import LINE, key
from factory.rules import pair_dispatch as rules
from factory.services import dispatch_groups as groups, dispatch_line as line, dispatch_wait as watch
from factory.services.dispatch_delivery import Deliveries, SERVICE, Ticket
from factory.services.dispatch_lab import ADVISOR, rehearsal
from factory.services.dispatch_routes import offer, relay_offers


class Conditions(unittest.TestCase):
    def test_only_conjunctions_of_full_ids_are_conditions(self):
        sha = "a" * 40
        self.assertEqual(rules.landed({}), [])
        self.assertEqual(rules.landed({"after": {"landed": [sha]}}), [sha])
        for bad in [None, {}, True, {"time": 1}, {"landed": [sha], "test": True},
                    {"landed": sha}, {"landed": [sha, sha]}, {"landed": []}, {"landed": [None]},
                    {"landed": ["HEAD"]}, {"landed": [sha[:12]]}, {"landed": [sha + "\n"]}]:
            with self.assertRaises(Problem):
                rules.landed({"after": bad})

    # guards: esc-8717a24fca6c41b0b983c4108bc1b38a
    def test_chat_expiry_only_stops_unsent_notices(self):
        d = Mock()
        d.clock.return_value = 200
        d.work.value.return_value = (None, 0)
        desk = Deliveries(d)
        seat = dict(name="Birch-W", delivery=key("delivery"))
        doc = dict(draft=key("draft"), chat=dict(until=200), expires=500,
                   sections=[dict(members=["Birch-W"], after=dict(landed=["a" * 40]))])
        snapshot = dict(head=1, answers=[])
        actor = itl.agent("codex", "reader")
        with patch.object(line, "missing", return_value=[]), patch.object(line, "sender", return_value=snapshot):
            def ticket(state):
                ids, checks = line.gate(d, doc, seat, state in ("pending", "attempting"))
                return Ticket(key("batch"), doc, seat, actor, snapshot, state, tuple(checks), tuple(ids))

            with self.assertRaisesRegex(Problem, "permission"):
                desk.transition(ticket("pending"), "attempting", SERVICE)
            with self.assertRaisesRegex(Problem, "permission"):
                desk.transition(ticket("attempting"), "accepted", SERVICE)
            d.work.apply.assert_not_called()
            desk.transition(ticket("accepted"), "read", actor)
            desk.transition(ticket("read"), "acknowledged", actor)
            self.assertEqual(d.work.apply.call_count, 2)
            for write, before, result, state in zip(d.work.apply.call_args_list, ("accepted", "read"),
                                                    ("read", "acknowledged"), ("read", "completed"), strict=True):
                receipt, answer = write.args[-2:]
                self.assertEqual(receipt["record"]["actor"], actor)
                self.assertEqual(receipt["record"]["data"], dict(delivery=seat["delivery"], result=result))
                self.assertEqual(answer, itl.answer(seat["delivery"], state, receipt["record"]["id"], states=[before]))

    def test_unknown_and_moving_tips_never_suffice(self):
        ids = ["a" * 40, "b" * 40]
        with patch.object(line, "git", side_effect=[b"first", b"", b"", b"second"]):
            self.assertEqual(line.missing(None, ids), ids)
        with patch.object(line, "git", return_value=None):
            self.assertEqual(line.missing(None, ids), ids)
            with self.assertRaisesRegex(Problem, "try again"):
                line.check(None, ids)
        with patch.object(line, "git", side_effect=[b"first", b"", None, b"first"]):
            self.assertEqual(line.missing(None, ids), ids[1:])


@cost("tool")
class Landing(unittest.TestCase):
    def setUp(self):
        self.lab = self.enterContext(rehearsal(6))
        self.d = self.lab.dispatch
        self.d.clock = lambda: 100
        self.desk = Deliveries(self.d)
        self.who = self.lab.actors
        self.advisor = self.who[ADVISOR]
        self.tree = self.git("mktree")
        self.start = self.commit("start")
        self.a = self.commit("Leaf one", self.start)
        self.b = self.commit("Leaf two", self.start)
        self.both = self.commit("combined", self.a, self.b)
        self.git("update-ref", LINE, self.start)
        self.calls = []

    def git(self, *args):
        top = self.lab.packet.parent
        root = top / "git"
        self.assertTrue((root / ".git").is_dir())
        env = dict(PATH="/usr/bin:/bin", HOME=str(top), TMPDIR=str(top), GIT_CONFIG_NOSYSTEM="1",
                   GIT_AUTHOR_NAME="Lab", GIT_COMMITTER_NAME="Lab", GIT_AUTHOR_EMAIL="lab@example.org",
                   GIT_COMMITTER_EMAIL="lab@example.org")
        return subprocess.check_output(["git", "--git-dir", str(root / ".git"), *args],
                                       env=env, cwd=root, input=b"", timeout=4).decode().strip()

    def commit(self, title, *parents):
        return self.git("commit-tree", self.tree, *[part for p in parents for part in ("-p", p)], "-m", title)

    def approve(self, names, needs):
        packet = dict(message="Which leaf?", everybody="Say the color.", seats=names,
                      sections=[dict(members=names, text="Green.", after=dict(landed=needs))])
        self.lab.packet.write_bytes(rules.canonical(packet))
        ref = self.lab.draft()
        doc = self.d.proposal(ref)
        self.assertEqual(rules.deadline(doc["packet"]), 86500)
        data = self.d.review(ref, 86500)
        raw = rules.canonical(data)
        self.batch = self.d.release(raw, self.lab.sign(raw))
        self.ids = [entry["delivery"] for entry in data["recipients"]]

    def submit(self, argv):
        self.calls.append(argv[3])
        return True

    def check_wait(self):
        return watch.wait(self.desk, self.advisor, 0, submit=self.submit)

    @cost("tool")
    def test_merge_releases_all_required_commits_once_even_after_wait_stops(self):
        self.approve(["Birch-W", "Birch-R"], [self.a, self.b])
        self.git("update-ref", LINE, self.commit("Leaf one", self.start, self.b))
        with patch.dict(os.environ, GIT_DIR="/absent", GIT_OBJECT_DIRECTORY="/absent"):
            self.assertEqual(line.missing(self.d, [self.a, self.b]), [self.a])
        self.assertEqual(self.desk.inbox(self.who["Birch-W"]), [])
        with self.assertRaisesRegex(Problem, self.a[:12]):
            self.desk.read(self.ids[0], self.who["Birch-W"])
        self.assertTrue(self.check_wait()[1])
        self.assertEqual(self.calls, [])
        self.assertEqual(relay_offers(self.desk, self.advisor, self.batch), [])
        self.git("update-ref", LINE, self.both)
        self.assertEqual(watch.overview(self.desk, self.advisor)[0]["state"], "landed, not sent yet")
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: self.check_wait(), range(2)))
        self.assertEqual(self.calls, [self.who["Birch-W"]["id"]])
        self.assertEqual(len(relay_offers(self.desk, self.advisor, self.batch)), 1)
        self.assertFalse(relay_offers(self.desk, self.advisor, self.batch))
        self.git("update-ref", LINE, self.a)
        with self.assertRaisesRegex(Problem, self.b[:12]):
            self.desk.read(self.ids[0], self.who["Birch-W"])
        self.git("update-ref", LINE, self.both)
        text = self.desk.read(self.ids[0], self.who["Birch-W"])
        self.assertIn(self.a[:12], text)
        self.assertIn(self.b[:12], text)

    @cost("tool")
    def test_sections_are_signed_and_unknown_commits_get_no_number(self):
        packet = rules.packet(self.lab.packet.read_bytes())
        packet["sections"][1]["after"] = {"landed": [self.tree]}
        def submit():
            self.lab.packet.write_bytes(rules.canonical(dict(messages=[packet], windows={
                n: i for i, n in enumerate(packet["seats"])})))
            return groups.submit(self.d, self.advisor, self.lab.packet)
        with self.assertRaisesRegex(Problem, "existing commit"):
            submit()
        packet["sections"][1]["after"]["landed"] = [self.a]
        self.assertEqual(submit(), 1)
        listing = "\n".join(groups.listing(self.d, 1))
        self.assertIn(self.a[:12], listing)
        self.assertIn("Leaf one", listing)
        _, _, raw = groups.prepare(self.d, "1-all")
        signature = self.lab.sign(raw)
        with self.assertRaises(Problem):
            groups.release(self.d, "1-all", raw.replace(self.a.encode(), self.b.encode()), signature)
        batch = groups.release(self.d, "1-all", raw, signature)[0][1]
        self.assertEqual([r["availability"] for r in self.desk.status(batch)],
                         ["open"] * 2 + ["awaiting landing"] * 2 + ["open"] * 2)
        self.assertFalse(any(r.get("landed") for r in self.desk.status(batch)[:2]))

    @cost("tool")
    def test_withdrawal_races_the_first_attempt_and_leaves_sent_seats_alone(self):
        self.approve(["Birch-W", "Cedar-W"], [self.a])
        self.git("update-ref", LINE, self.a)
        saved = self.desk.ticket(self.ids[1])
        self.desk.queue(self.ids[0], lambda notice: True)
        with self.assertRaises(Problem):
            line.withdraw(self.desk, self.batch, 1, self.who["Birch-W"])
        self.assertEqual(line.withdraw(self.desk, self.batch, 1, self.advisor), (["Cedar-W"], ["Birch-W"]))
        with self.assertRaises(itl.WorkError):
            self.desk.transition(saved, "attempting", self.advisor)
        offer(self.desk, self.batch, self.submit)
        self.assertFalse(self.calls)
        self.assertIn("Green", self.desk.read(self.ids[0], self.who["Birch-W"]))
        self.assertFalse(self.desk.inbox(self.who["Cedar-W"]))

    @cost("tool")
    def test_a_move_can_end_and_a_close_is_safe_but_a_new_sender_is_not(self):
        self.approve(["Birch-W"], [self.a])
        work = self.d.work
        work.apply(itl.put("pairs/moving/Birch-W", "temporary", 0))
        self.assertEqual(self.desk.status(self.batch)[0]["availability"], "moving")
        ref, generation = work.value(pairing.active("Birch-W"))
        work.apply(itl.put("pairs/moving/Birch-W", None, 1),
                   itl.record(key(["closed", ref]), "PairHandoff", 1, "pairs/" + ref,
                              dict(member=ref, state="closed", phase="album"), actor=self.who["Birch-W"], inputs=[ref]),
                   itl.put(pairing.active("Birch-W"), None, generation))
        self.git("update-ref", LINE, self.a)
        self.assertEqual(self.desk.status(self.batch)[0]["availability"], "open")
        work.apply(itl.put("pairs/owner/" + ADVISOR, "another", 1))
        offer(self.desk, self.batch, self.submit)
        self.assertFalse(self.calls)
        self.assertEqual(watch.overview(self.desk, self.advisor)[0]["state"], "sender changed")
        self.assertFalse(self.desk.inbox(self.who["Birch-W"]))

    @cost("tool")
    def test_one_wait_finds_new_decisions_and_unavailable_windows_do_not_spin(self):
        self.approve(["Birch-R"], [self.a])
        first = self.batch
        changes = []

        def advance(_):
            changes.append(1)
            if len(changes) == 1:
                self.git("update-ref", LINE, self.a)
                self.approve(["Cedar-W"], [self.a])
            elif len(changes) == 2:
                self.git("update-ref", LINE, self.both)
            else:
                self.fail("the available window did not wake its advisor")

        with patch.object(watch, "sleep", side_effect=advance), \
                patch.object(watch, "reachable", side_effect=[False, True]):
            lines, more = watch.wait(self.desk, self.advisor, 30, submit=self.submit)
        self.assertEqual(len(changes), 2)
        self.assertEqual(self.calls, [self.who["Cedar-W"]["id"]])
        self.assertIn("relay " + first, "\n".join(lines))
        self.assertFalse(more)

    @cost("tool")
    def test_landing_wait_covers_later_terminal_approval_in_the_same_refresh(self):
        document = rules.packet(self.lab.packet.read_bytes())
        document["sections"][0]["after"] = {"landed": [self.a]}
        self.lab.packet.write_bytes(rules.canonical(dict(messages=[document, document], windows={
            n: i for i, n in enumerate(document["seats"])})))
        groups.submit(self.d, self.advisor, self.lab.packet)

        def approve(word):
            _, _, raw = groups.prepare(self.d, word)
            return groups.release(self.d, word, raw, self.lab.sign(raw))[0][1]

        first = approve("1-1")
        self.git("update-ref", LINE, self.a)
        offer(self.desk, first, self.submit)
        relay_offers(self.desk, self.advisor, first)
        self.assertTrue(self.check_wait()[1])
        second = approve("1-2")
        lines, more = self.check_wait()
        self.assertIn("relay " + second, "\n".join(lines))
        self.assertFalse(more)

    @cost("tool")
    def test_numbered_withdrawal_and_partial_changes_name_only_the_affected_seats(self):
        packet = rules.packet(self.lab.packet.read_bytes())
        packet["sections"][0]["after"] = {"landed": [self.a]}
        self.lab.packet.write_bytes(rules.canonical(dict(messages=[packet], windows={
            n: i for i, n in enumerate(packet["seats"])})))
        groups.submit(self.d, self.advisor, self.lab.packet)
        _, _, payload = groups.prepare(self.d, "1-all")
        batch = groups.release(self.d, "1-all", payload, self.lab.sign(payload))[0][1]
        instructions = groups.wait_group(self.desk, self.advisor, 1, 0)
        self.assertIn("wait --landings", "\n".join(instructions))
        self.d.work.apply(itl.put("pairs/owner/Birch-W", "new", 1))
        view = watch.overview(self.desk, self.advisor)
        self.assertEqual((view[0]["members"], view[0]["state"]), (["Birch-W"], "recipient changed"))
        self.assertTrue(any(row["members"] == ["Birch-R"] and row["state"] == "awaiting landing" for row in view))
        self.assertEqual(line.withdraw(self.desk, "1-1", 1, self.advisor)[0], ["Birch-W", "Birch-R"])
        self.assertEqual([r["availability"] for r in self.desk.status(batch)][:2], ["withdrawn"] * 2)

    @cost("tool")
    def test_expiry_stop_and_recipient_change_win_over_a_landing(self):
        self.approve(["Birch-W"], [self.a])
        self.desk.stop()
        self.git("update-ref", LINE, self.a)
        offer(self.desk, self.batch, self.submit)
        self.desk.stop(stopped=False)
        self.d.work.apply(itl.put("pairs/owner/Birch-W", "new", 1))
        self.assertEqual(watch.overview(self.desk, self.advisor)[0]["state"], "recipient changed")
        self.d.clock = lambda: 86500
        self.assertEqual(watch.overview(self.desk, self.advisor)[0]["state"], "expired")
        self.assertFalse(self.check_wait()[1])
        self.assertFalse(self.calls)
        self.assertFalse(self.desk.inbox(self.who["Birch-W"]))


if __name__ == "__main__":
    unittest.main()
