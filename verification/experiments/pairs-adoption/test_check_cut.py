"""Two readers can agree with one another and still disagree with the fixed list."""
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
import check_cut as cut
import reader_pins
from factory.base.refs import JOURNAL, LINE, key
from factory.rules import pairs
from factory.services import pair_evidence


class Reader:
    """Native ask pages of one item, including a final empty page."""

    def __init__(self):
        self.head = key("quiet")
        self.rows = {"DispatchDelivery": [], "DispatchReceipt": []}

    def ask(self, question):
        if "list" in question:
            query = question["list"]
            rows = self.rows[query["keys"]["kind"]]
            page = [r for r in rows if r["seq"] > query["after"]][:1]
            answer = dict(events=page, after=page[-1]["seq"] if page else None)
        else:
            answer = dict(paused=False)
        return dict(head=self.head, seq=10, answers=[answer])

    def issue(self, seq, name, state, steps):
        batch, delivery = key("approval"), key(name)
        actor = cut.itl.agent("codex", name)
        data = dict(batch=batch, owner=key(["codex", name]), route="queue")
        record = dict(id=delivery, inputs=[batch], kind="DispatchDelivery", data=data)
        latest = None
        for number, result in steps:
            latest = key(["receipt", delivery, result])
            receipt = dict(id=latest, kind="DispatchReceipt", actor=actor, inputs=[delivery],
                           data=dict(delivery=delivery, result=result))
            self.rows["DispatchReceipt"].append(dict(seq=number, event=receipt))
        command = dict(selected=True, state=state, answer=latest)
        self.rows["DispatchDelivery"].append(dict(seq=seq, event=record, command=command))
        return dict(data, delivery=delivery, state=state, receipts=[v for _, v in steps])


class Cut(unittest.TestCase):
    def setUp(self):
        left = self.left = Reader()
        left.issue(1, "prior", "completed", [(2, "read"), (3, "acknowledged")])
        held = left.issue(4, "oak", "pending", [])
        late = left.issue(5, "pine", "completed", [(6, "read"), (8, "acknowledged")])
        ready = left.issue(9, "elm", "read", [(10, "read")])
        self.right = deepcopy(left)
        self.hold = dict(batch=key("approval"), window="B1", team="Birch", round="Birch-q1")
        self.plan = dict(head=left.head, seq=10, after=7, lastReceipt=key(["receipt", key("elm"), "read"]),
                         artifacts={name: key(name) for name in ("user", "protected", "dispatch")},
                         deliveries=[ready, held, late], holds=[self.hold])
        self.scan = Mock(return_value=[self.hold])

    def check(self):
        return cut.compare(self.plan, (self.left, self.right), self.scan)

    def test_older_open_and_late_acknowledged_commands_survive_the_cut(self):
        result = self.check()
        self.assertTrue(result["matched"])
        self.assertIsNone(result["peers"])
        for name, count in (("deliveries", 3), ("receipts", 3), ("holds", 1)):
            self.assertEqual(result[name], dict(expected=count, observed=count, missing=0, extra=0))
        self.scan.assert_called_once_with()
        for text in ("pine", "elm", self.plan["lastReceipt"], "Birch", key("oak")):
            self.assertNotIn(text, json.dumps(result))
        self.plan["lastReceipt"] = key(["receipt", key("pine"), "acknowledged"])
        self.assertFalse(self.check()["matched"])
        self.plan["after"] = 10
        for reader in (self.left, self.right):
            reader.rows["DispatchDelivery"][1]["command"]["state"] = "withdrawn"
        self.assertEqual(self.check()["deliveries"]["observed"], 2)

    def test_equal_totals_cannot_hide_a_different_recipient_receipt_order_or_hold(self):
        _, held, late = self.plan["deliveries"]
        held["owner"], late["owner"] = late["owner"], held["owner"]
        late["receipts"].reverse()
        self.scan.return_value = [dict(self.hold, round="Birch-q2")]
        result = self.check()
        self.assertFalse(result["matched"])
        for name, n in (("deliveries", 2), ("receipts", 2), ("holds", 1)):
            self.assertEqual((result[name]["missing"], result[name]["extra"]), (n, n))
        self.assertEqual(result["deliveries"]["missingRows"], [1, 2])
        self.assertEqual(result["receipts"]["missingRows"], [[2, 0], [2, 1]])
        self.assertEqual(result["holds"]["missingRows"], [0])
        for text in (held["owner"], late["delivery"], self.hold["batch"], "Birch"):
            self.assertNotIn(text, json.dumps(result))
        self.scan.return_value = [self.hold, self.hold]
        holds = self.check()["holds"]
        self.assertEqual(holds["extra"], 1)
        self.assertNotIn("missingRows", holds)

    def test_a_wrong_reader_a_missing_answer_or_a_different_history_stops_comparison(self):
        for field, value in (("actor", cut.itl.agent("codex", "pine")), ("inputs", [key("pine")]),
                             ("id", key("other receipt"))):
            with self.subTest(field=field), self.assertRaises(cut.Problem):
                self.right = deepcopy(self.left)
                self.right.rows["DispatchReceipt"][-1]["event"][field] = value
                self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchReceipt"].pop()
        with self.assertRaises(cut.Problem):
            self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchReceipt"].pop(0)
        with self.assertRaisesRegex(cut.Problem, "missing read"):
            self.check()
        self.right = deepcopy(self.left)
        self.right.rows["DispatchDelivery"][0]["event"]["data"]["route"] = "paste"
        with self.assertRaisesRegex(cut.Problem, "readers disagree"):
            self.check()

    def test_movement_during_the_scan_or_a_lost_page_cannot_be_reported_as_a_match(self):
        def change():
            self.left.head = key("different head, same sequence")
            return [self.hold]

        self.scan.side_effect = change
        with self.assertRaisesRegex(cut.Problem, "moved"):
            self.check()
        self.scan.assert_called_once_with()
        self.left = deepcopy(self.right)
        with patch.object(self.left, "ask", return_value=dict(head=self.left.head, seq=10,
                                                              answers=[dict(events=[], after=7)])):
            with self.assertRaisesRegex(cut.Problem, "page"):
                self.check()
        self.scan.assert_called_once_with()

    def test_a_failed_protected_scan_never_counts_as_an_empty_list(self):
        self.plan["holds"] = []
        error = cut.subprocess.CalledProcessError(1, "private", stderr=b"private hold")
        with (patch.object(cut, "expected", return_value=self.plan),
              patch.object(cut, "installed", side_effect=lambda plan: self.check()),
              patch.object(sys, "argv", ["check_cut", "private", "--expect", key("plan")]),
              redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors):
            self.scan.side_effect = error
            self.assertEqual(cut.main(), 3)
            self.scan.assert_called_once_with()
            self.assertFalse(output.getvalue())
            self.assertNotIn("private", errors.getvalue())
            self.scan.side_effect = None
            self.assertEqual(cut.main(), 1)
            self.assertEqual(json.loads(output.getvalue())["holds"]["extra"], 1)
            self.scan.return_value = []
            self.assertEqual(cut.main(), 0)

    def test_the_fixed_list_and_binaries_are_checked_on_the_actual_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "list"
            raw = json.dumps(self.plan).encode()
            path.write_bytes(raw)
            path.chmod(0o600)
            self.assertEqual(cut.expected(path, cut.digest(raw)), self.plan)
            with self.assertRaises(cut.Problem):
                cut.expected(path, key("different"))
            for change in (raw.replace(b'{"head"', b'{"seq":10,"head"'),
                           json.dumps(dict(self.plan, deliveries=2*self.plan["deliveries"])).encode()):
                path.write_bytes(change)
                with self.assertRaises(cut.Problem):
                    cut.expected(path, cut.digest(change))
            files = {name: Path(tmp) / name for name in self.plan["artifacts"]}
            for name, file in files.items():
                file.write_bytes(json.dumps(name).encode())
            files["dispatch"].write_bytes(b"changed")
            with self.assertRaises(cut.Problem):
                cut.verify(self.plan, files, (self.left, self.right), self.scan)
            self.scan.assert_not_called()
            files["dispatch"].write_bytes(b'"dispatch"')
            def change():
                files["protected"].write_bytes(b"new ITL")
                return [self.hold]
            self.scan.side_effect = change
            with self.assertRaises(cut.Problem):
                cut.verify(self.plan, files, (self.left, self.right), self.scan)
            self.scan.assert_called_once_with()


class PeerReader:
    """Two open seats. One held note and one offered before the reviewer's last stop."""

    def __init__(self):
        from factory.services.pairs import slot
        self.head = key("quiet")
        self.alter_bindings = False
        self.rows, self.queues, self.values = {}, {}, {}
        w, r = (key(["assignment", role, "Oak", "labels"]) for role in ("worker", "reviewer"))

        def append(seq, kind, ident, who, inputs=(), **fields):
            actor = cut.itl.agent("codex", who)
            event = dict(id=ident, version=1, kind=kind, actor=actor, inputs=inputs, data=fields)
            self.rows.setdefault(kind, []).append(dict(event=event, seq=seq, recorded=dict(at=seq)))
            return event

        for seq, role, member in ((1, "worker", w), (2, "reviewer", r)):
            record = append(seq, "PairAssigned", member, role, seat=role, role=role, team="Oak", round="labels")
            owner = cut.pairing.session(record["actor"])
            self.values["pairs/active/"+role] = member
            self.values["pairs/owner/"+role] = owner
            self.values[owner] = role
        for seq, topic in ((3, "offered"), (6, "held")):
            note = append(seq, "PairAdvice", key(topic), "worker", [w, r], sender=w, recipient=r,
                          earliest="checkpoint", topic=topic)
            self.values[slot(note["data"])] = key(topic)
        append(4, "PairBoundary", key("edit"), "reviewer", point="checkpoint", member=r)
        append(5, "PairOffer", "offer-"+key("offered"), "reviewer", member=r, advice=key("offered"), boundary=key("edit"))
        self.queues["pairs/held/"+r] = [self.rows["PairAdvice"][1]]
        self.queues["pairs/inbox/"+r] = self.rows["PairOffer"]
        append(7, "PairHandoff", key("work"), "worker", member=w, state="handoff", phase="labels",
               report="not opened", base="a"*40, revision="b"*40)
        append(8, "PairBoundary", key("stop"), "reviewer", point="stop", member=r)
        append(9, "PairMove", key("move")[:32], "worker", member=w)
        self.values["pairs/moving/worker"] = key("move")[:32]

    def answer(self, question):
        if "status" in question:
            return dict(paused=False, events=10, consumers=[dict(consumer=k, outstanding=len(v)) for k, v in self.queues.items()])
        if "value" in question:
            name = question["value"]
            return dict(name=name, value=self.values.get(name), generation=1)
        query = question["list"]
        rows = self.queues[query["consumer"]] if "consumer" in query else self.rows.get(query["keys"]["kind"], [])
        return dict(events=sorted(rows, key=lambda r: r["seq"]), after=None)

    def ask(self, *questions):
        moved = self.alter_bindings and any("value" in q for q in questions)
        return dict(head=key("moved") if moved else self.head, seq=10, answers=[self.answer(q) for q in questions])


class Peers(unittest.TestCase):
    def setUp(self):
        self.readers = PeerReader(), PeerReader()
        self.scan = Mock(return_value=[])
        members = []
        for role in ("worker", "reviewer"):
            members.append(dict(assignment=key(["assignment", role, "Oak", "labels"]), role=role,
                                owner=key(["codex", role]), generation=1, progress=None, boundary=None, moving=None))
        worker, reviewer = members
        worker.update(progress=key("work"), moving=key("move")[:32])
        reviewer["boundary"] = key("stop")
        notes = [dict(advice=key(name), assignment=reviewer["assignment"], earliest="checkpoint", boundary=release)
                 for name, release in (("held", None), ("offered", key("edit")))]
        self.plan = dict(head=key("quiet"), seq=10, after=10, lastReceipt=None, deliveries=[], holds=[],
                         peers=dict(assignments=members, advice=notes),
                         artifacts={name: key(name) for name in ("user", "protected", "dispatch")})

    def test_matching_lists_still_show_a_pending_delivery_for_a_replaced_owner(self):
        worker = self.plan["peers"]["assignments"][0]
        original = worker["owner"]
        worker["owner"] = key(["codex", "replacement"])
        data = dict(owner=original, batch=key("batch"), route="queue")
        event = dict(kind="DispatchDelivery", id=key("delivery"), data=data, inputs=[data["batch"]])
        command = dict(state="pending", selected=True, answer=None)
        self.plan["deliveries"].append(dict(data, delivery=event["id"], state="pending", receipts=[]))
        for reader in self.readers:
            reader.rows["DispatchDelivery"] = [dict(seq=10, event=event, command=command)]
            reader.rows["PairHandoff"][0]["event"]["actor"] = cut.itl.agent("codex", "replacement")
            reader.values["pairs/owner/worker"] = "pairs/session/" + worker["owner"]
            reader.values["pairs/session/" + worker["owner"]] = "worker"
        result = cut.compare(self.plan, self.readers, self.scan)
        self.assertTrue(result["matched"])
        self.assertEqual(result["peers"]["ownerDifferences"], dict(active=1, closedEditors=0, unboundDeliveries=1))
        self.assertEqual(result["peers"]["ownerRows"], dict(assignments=[0], deliveries=[0]))
        for text in ("worker", original, worker["owner"]):
            self.assertNotIn(text, json.dumps(result))
        # The list alone supplies positions. An extra delivery has no row there.
        self.plan["peers"]["assignments"].reverse()
        self.plan["deliveries"].clear()
        changed = cut.compare(self.plan, self.readers, self.scan)
        self.assertFalse(changed["matched"])
        self.assertEqual(changed["deliveries"]["extra"], 1)
        self.assertEqual(changed["peers"]["ownerDifferences"], result["peers"]["ownerDifferences"])
        self.assertEqual(changed["peers"]["ownerRows"], dict(assignments=[1], deliveries=[]))
        # Both readers count one unbound command. Only the second lost the reverse binding.
        del self.readers[1].values["pairs/session/" + original]
        with self.assertRaisesRegex(cut.Problem, "readers disagree"):
            cut.compare(self.plan, self.readers, self.scan)

    def test_a_later_round_replaces_the_closed_seat_comparison_but_cannot_retire_a_command(self):
        old = pairs.Fact(1, "old", "PairAssigned", "old", seat="Oak", actor="first", role="worker")
        close = pairs.Fact(2, "close", "PairHandoff", "old", state="closed", actor="second")
        new = pairs.Fact(3, "new", "PairAssigned", "new", seat="Oak", actor="second", role="worker")
        history = pairs.Journal("repo", "head", 2, (old, close), (pairs.Binding("old", False),))
        rows = [dict(delivery=key(s), owner=key("earlier"), state=s) for s in ("attempting", "read", "completed", "withdrawn")]
        check = cut.FixedReader(self.readers[0], self.plan)
        changes, _ = cut.owner_differences(check, history, rows)
        self.assertEqual(changes, dict(active=set(), closedEditors={"old"}, unboundDeliveries={key("attempting"), key("read")}))
        plan = dict(self.plan, deliveries=list(reversed(rows)))
        report = cut.owner_report(plan, changes)
        self.assertEqual(report["ownerDifferences"], dict(active=0, closedEditors=1, unboundDeliveries=2))
        self.assertEqual(report["ownerRows"], dict(assignments=[], deliveries=[2, 3]))
        history = cut.replace(history, seq=3, events=(*history.events, new),
                              bindings=(*history.bindings, pairs.Binding("new", True, 3, "second")))
        changes, _ = cut.owner_differences(check, history, rows)
        self.assertEqual(changes, dict(active=set(), closedEditors=set(), unboundDeliveries={key("attempting"), key("read")}))

    def test_each_page_of_delivery_bindings_uses_the_fixed_head(self):
        reader = self.readers[0]
        rows = [dict(delivery=key(["delivery", i]), owner=key(i), state="unknown") for i in range(129)]
        for i, row in enumerate(rows):
            session = "pairs/session/" + row["owner"]
            seat = "Oak-" + str(i)
            reader.values[session] = seat
            reader.values["pairs/owner/" + seat] = session
        work = cut.FixedReader(reader, self.plan)
        history = pairs.Journal("repo", reader.head, 10)
        with patch.object(reader, "ask", wraps=reader.ask) as ask:
            changes, _ = cut.owner_differences(work, history, rows)
            self.assertFalse(changes["unboundDeliveries"])
            self.assertEqual([len(call.args) for call in ask.call_args_list], [128, 1, 128, 1])
        original = reader.ask
        def move(*questions):
            if len(questions) == 1 and questions[0]["value"].startswith("pairs/owner/"):
                reader.head = key("another head")
            return original(*questions)
        with patch.object(reader, "ask", side_effect=move), self.assertRaisesRegex(cut.Problem, "moved"):
            cut.owner_differences(work, history, rows)

    def test_open_peers_ignore_the_dispatch_cutoff_and_preserve_the_original_release(self):
        result = cut.compare(self.plan, self.readers, self.scan)
        self.assertTrue(result["matched"])
        self.assertIsNone(result["deskMatches"])
        for kind in ("assignments", "advice"):
            self.assertEqual(result["peers"][kind], dict(expected=2, observed=2, missing=0, extra=0))
        self.scan.assert_called_once_with()
        for text in ("reviewer", "not opened", key("held"), key("stop"), key("work"), key(["codex", "worker"])):
            self.assertNotIn(text, json.dumps(result))
        worker, reviewer = self.plan["peers"]["assignments"]
        for kind, field, value in (("assignments", "progress", key("previous head")),
                                   ("assignments", "owner", reviewer["owner"]), ("assignments", "moving", None),
                                   ("assignments", "generation", 2), ("advice", "assignment", worker["assignment"]),
                                   ("advice", "boundary", key("stop")), ("advice", "earliest", "handoff")):
            with self.subTest(field=field):
                plan = deepcopy(self.plan)
                plan["peers"][kind][0][field] = value
                result = cut.compare(plan, self.readers, self.scan)
                self.assertFalse(result["matched"])
                self.assertEqual(result["peers"][kind], dict(expected=2, observed=2, missing=1, extra=1, missingRows=[0]))
        self.plan["peers"]["advice"].clear()
        self.assertEqual(cut.compare(self.plan, self.readers, self.scan)["peers"]["advice"]["extra"], 2)

    def test_inconsistent_queues_stale_progress_or_moving_bindings_never_count_as_empty(self):
        for change in ("missing", "duplicate", "repeated sequence", "owner", "moved"):
            with self.subTest(change=change):
                reader = PeerReader()
                queue = next(iter(reader.queues))
                if change == "missing":
                    reader.queues[queue].clear()
                elif change == "duplicate":
                    reader.queues[queue].append(dict(reader.queues[queue][0], seq=10))
                elif change == "repeated sequence":
                    reader.queues[queue] *= 2
                elif change == "owner":
                    reader.values["pairs/owner/worker"] = "pairs/session/" + key("replacement")
                    reader.values["pairs/session/" + key("replacement")] = "worker"
                else:
                    reader.alter_bindings = True
                with self.assertRaises(ValueError if change == "repeated sequence" else cut.Problem):
                    cut.compare(self.plan, (reader, reader), self.scan)
        self.scan.assert_not_called()
        self.readers[1].rows["PairHandoff"][0]["event"]["data"]["revision"] = "c"*40
        with self.assertRaisesRegex(cut.Problem, "readers disagree"):
            cut.compare(self.plan, self.readers, self.scan)
        self.scan.assert_called_once_with()

    def test_require_peers_refuses_a_dispatch_only_or_ambiguous_list_before_any_observation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(cut, "installed") as installed:
            path = Path(tmp) / "expectations"
            raw = json.dumps(self.plan).encode()
            path.write_bytes(raw)
            path.chmod(0o600)
            self.assertEqual(cut.expected(path, cut.digest(raw)), self.plan)
            for change in ("missing", "generation", "repeated", "recipient"):
                plan = deepcopy(self.plan)
                if change == "missing":
                    del plan["peers"]
                elif change == "generation":
                    plan["peers"]["assignments"][0]["generation"] = True
                elif change == "repeated":
                    plan["peers"]["advice"] *= 2
                else:
                    plan["peers"]["advice"][1]["assignment"] = key("closed")
                raw = json.dumps(plan).encode()
                path.write_bytes(raw)
                with (self.subTest(change=change), redirect_stderr(io.StringIO()) as err,
                      patch.object(sys, "argv", ["check_cut", str(path), "--expect", cut.digest(raw), "--require-peers"])):
                    self.assertEqual(cut.main(), 3)
                    self.assertNotIn(str(path), err.getvalue())
            installed.assert_not_called()

    def save_desk(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = "e" * 32
        (root / "itl").mkdir()
        (root / "itl/repository").write_text(repository)
        self.enterContext(patch.object(cut.pairing, "common_dir", return_value=root))
        self.authority = self.enterContext(patch.object(pair_evidence, "LocalAuthority")).return_value
        line = "c"*40
        self.refs = {LINE: (line, None), JOURNAL: ("d"*40, dict(after=line))}
        self.authority.look.return_value = self.refs
        self.authority.mode.return_value = dict(ref=None)
        self.authority.receipt.return_value = None
        self.authority.ancestor.return_value = False
        journal = pair_evidence.journal(self.readers[0], repository)
        writer = pairs.Writer(line, "d"*40, (pairs.Inclusion("b"*40, "outside"),))
        self.desk = pairs.evaluate(journal, writer, 10, landing_hold=True)
        self.assertEqual(self.desk["rounds"][0]["review"]["state"], "unmatched")
        self.desk_path, self.fixed = root / "desk", root / "expected"
        data = json.dumps(self.desk).encode()
        self.desk_path.write_bytes(data)
        self.fixed.write_text(json.dumps(dict(self.plan, deskSha256=cut.digest(data))))
        for path in (self.desk_path, self.fixed):
            path.chmod(0o600)
        self.pin = cut.digest(self.fixed.read_bytes())
        return cut.expected(self.fixed, self.pin, self.desk_path)

    def replacement(self):
        plan = self.save_desk()
        root = self.fixed.parent
        self.files = {name: root / name for name in plan["artifacts"]}
        for name, path in self.files.items():
            path.write_bytes(json.dumps(name).encode())
            path.chmod(0o700)
        self.enterContext(patch.object(cut, "installed", side_effect=lambda p:
                                      cut.verify(p, self.files, self.readers, self.scan, root=root)))
        self.args = ["check_cut", str(self.fixed), "--expect", self.pin, "--desk", str(self.desk_path)]
        self.outgoing = self.invoke(0)
        self.scan.reset_mock()
        self.source = root / "CLAUDE.md"
        self.source.write_bytes(b"Shared procedure")
        self.enterContext(patch.object(reader_pins, "SOURCES", {self.source.name}))
        entry = ("100644", reader_pins.git_objects.git_blob_id(self.source.read_bytes(), 40))
        self.enterContext(patch.object(reader_pins, "committed", return_value={self.source.name: entry}))
        self.recovery = root / "recovery"
        for path in (self.recovery, self.files["dispatch"]):
            path.write_bytes(b"incoming reader")
            path.chmod(0o700)
        hashes = dict(user=key("user"), protected=key("protected"), previous=key("dispatch"),
                      recovery=cut.digest(b"incoming reader"), candidate=cut.digest(b"incoming reader"))
        self.inventory = reader_pins.inventory("c"*40, hashes, root=root)
        self.recheck = ["--incoming", reader_pins.inventory_digest(self.inventory),
                        cut.digest(self.outgoing.encode()), str(self.recovery)]

    def invoke(self, code, *options):
        with (patch.object(sys, "argv", [*self.args, *options]), redirect_stderr(io.StringIO()) as errors,
              redirect_stdout(io.StringIO()) as output):
            self.assertEqual(cut.main(), code, errors.getvalue())
        self.assertNotIn(str(self.fixed.parent), output.getvalue() + errors.getvalue())
        if code == 3:
            self.assertFalse(output.getvalue())
        return output.getvalue()

    def test_incoming_reproduces_the_original_answer_including_each_history_and_list_pin(self):
        self.replacement()
        self.invoke(3)  # The ordinary check still requires the outgoing executable.
        self.scan.assert_not_called()
        result = json.loads(self.invoke(0, *self.recheck))
        self.assertTrue(result["matched"] and result["outgoingMatches"])
        self.assertEqual(result["inventorySha256"], self.recheck[1])
        for field in ("dispatch", "peers", "list"):
            earlier = json.loads(self.outgoing)
            if field == "list":
                earlier["expectedSha256"] = key("another list")
            else:
                (earlier["peers"] if field == "peers" else earlier)["historySha256"] = key("other history")
            changed = cut.digest(cut.render(earlier).encode())
            result = json.loads(self.invoke(1, *self.recheck[:2], changed, str(self.recovery)))
            self.assertFalse(result["matched"] or result["outgoingMatches"])
            self.assertTrue(result["deskMatches"])
        self.scan.return_value = [dict(batch=key("new hold"))]
        result = json.loads(self.invoke(1, *self.recheck))
        self.assertEqual(result["holds"]["extra"], 1)
        self.assertFalse(result["matched"])

    def test_replacement_needs_the_reviewed_line_both_itls_and_a_distinct_recovery_file(self):
        self.replacement()
        with self.assertRaisesRegex(cut.Problem, "desk"):
            cut.incoming(self.plan, *self.recheck[1:])
        for change in (dict(revision="d"*40), dict(artifacts=dict(self.inventory["artifacts"], previous=key("old")))):
            pin = reader_pins.inventory_digest(dict(self.inventory, **change))
            self.invoke(3, "--incoming", pin, *self.recheck[2:])
        for path in (*self.files.values(), self.source, self.recovery):
            original = path.read_bytes()
            path.write_bytes(b"changed")
            self.invoke(3, *self.recheck)
            path.write_bytes(original)
        self.recovery.chmod(0o600)
        self.invoke(3, *self.recheck)
        self.recovery.unlink()
        self.invoke(3, *self.recheck)
        self.recovery.hardlink_to(self.files["dispatch"])
        self.invoke(3, *self.recheck)
        self.scan.assert_not_called()

    def test_drift_during_the_incoming_scan_withholds_an_otherwise_matching_result(self):
        self.replacement()
        for path in (self.source, self.recovery, self.files["dispatch"], self.files["user"]):
            original = path.read_bytes()
            def drift():
                path.write_bytes(b"changed")
                return []
            self.scan.side_effect = drift
            self.invoke(3, *self.recheck)
            self.scan.assert_called_once_with()
            self.scan.reset_mock()
            path.write_bytes(original)

    def test_the_desk_checks_the_reviewed_range_and_inclusion_even_at_identical_counts(self):
        plan = self.save_desk()
        result = cut.compare(plan, self.readers, self.scan, root=self.fixed.parent)
        self.assertTrue(result["matched"] and result["deskMatches"])
        self.authority.receipt.assert_called_once_with("land-candidate/" + "b"*40)
        for private in ("Oak", "labels", "b"*40, "e"*32, key("work")):
            self.assertNotIn(private, json.dumps(result))
        for change in ("phase", "revision", "base", "inclusion"):
            with self.subTest(change=change):
                readers = deepcopy(self.readers)
                if change == "inclusion":
                    self.authority.ancestor.return_value = True
                else:
                    for reader in readers:
                        reader.rows["PairHandoff"][0]["event"]["data"][change] = "f"*40
                moved = cut.compare(plan, readers, self.scan, root=self.fixed.parent)
                self.assertIs(moved["deskMatches"], False)
                self.assertFalse(moved["matched"])
                self.assertEqual(moved["peers"]["assignments"], result["peers"]["assignments"])

    def test_a_different_writer_line_journal_control_or_repository_stops_the_scan(self):
        plan = self.save_desk()
        for changed in ("line", "journal", "control", "repository"):
            def drift():
                line = "a"*40 if changed == "line" else "c"*40
                journal = "a"*40 if changed == "journal" else "d"*40
                self.authority.look.return_value = {LINE: (line, None), JOURNAL: (journal, dict(after=line))}
                if changed == "control":
                    self.authority.mode.return_value = dict(ref="a"*40)
                if changed == "repository":
                    (self.fixed.parent / "itl/repository").write_text("a"*32)
                return []
            self.authority.look.return_value = self.refs
            self.authority.mode.return_value = dict(ref=None)
            with self.subTest(changed=changed), self.assertRaisesRegex(cut.Problem, "saved desk"):
                cut.compare(plan, self.readers, drift, root=self.fixed.parent)
        with self.assertRaisesRegex(cut.Problem, "saved desk"):
            cut.compare(plan, self.readers, self.scan, root=self.fixed.parent)
        self.scan.assert_not_called()

    def test_incomplete_unpinned_or_stale_desks_stop_before_reading_installed_sources(self):
        self.save_desk()
        with patch.object(cut, "installed") as installed:
            for change in ("omitted", "unpinned", "private", "digest", "head", "incomplete"):
                data = deepcopy(self.desk)
                if change == "head":
                    data["cut"]["head"] = key("another stop")
                if change == "incomplete":
                    data["coverage"]["gaps"] = ["journal-paused"]
                raw = json.dumps(data).encode()
                self.desk_path.write_bytes(raw)
                self.desk_path.chmod(0o644 if change == "private" else 0o600)
                plan = dict(self.plan, deskSha256=key("changed") if change == "digest" else cut.digest(raw))
                if change == "unpinned":
                    del plan["deskSha256"]
                self.fixed.write_text(json.dumps(plan))
                args = ["check_cut", str(self.fixed), "--expect", cut.digest(self.fixed.read_bytes())]
                if change != "omitted":
                    args.extend(("--desk", str(self.desk_path)))
                with (self.subTest(change=change), patch.object(sys, "argv", args),
                      redirect_stderr(io.StringIO()) as errors):
                    self.assertEqual(cut.main(), 3)
                    self.assertNotIn(str(self.desk_path), errors.getvalue())
            installed.assert_not_called()
