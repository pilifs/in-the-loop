"""In-memory assembly collections, including ambiguity and partial disclosure."""
import json
from random import Random
import unittest
from unittest.mock import patch

from loop_review import capture, digest, encode, inbox_capture, native
from test_viewer_snapshot_jobs import fixture
import immutable

PREFIX = inbox_capture.PREFIX
ATTEMPT = "verification/assembly/attempts"
SCOPE = dict(case="verification/projects/org/repo/1/base", generation="a" * 64, producer="worker")
NOTICE = f"{PREFIX}/worker/attempt.json"


def collection(key="one", attempt="attempt", attention=None, conflicts=None, number=1):
    alerts = attention if attention is not None else ["took 4× the estimate"]
    labels = {"proof-" + ("line" if k == "case" else k): [v] for k, v in SCOPE.items()}
    tree = fixture(key, spec=dict(labels=labels, steps=[]),
                   receipt=dict(sourceCommit="1" * 40, outputs=[dict(path="a", sha256="b" * 64)],
                                attempt=dict(id=attempt, number=number), attention=alerts,
                                estimate=dict(durationSeconds=1), limits=dict(timeoutSeconds=10), steps=[]))
    tree.sha = "f" * 40
    source = f"verification/results/{key}/result.json"
    job = json.loads(tree[f"verification/jobs/{key}.json"])
    base = f"{ATTEMPT}/{key}/{attempt}"
    tree[base + "/spec.json"] = immutable.encoded(job)
    original = tree[base + "/receipt.json"] = tree[source]
    manifest = dict(SCOPE, schema="proof-line-attempt/v1", job=key, status="passed", source="1" * 40,
                    attempt=attempt, number=number, receiptSha256=digest(original),
                    specSha256=digest(immutable.encoded(job)),
                    outputs=[dict(path="a", baseSha256=None, sha256="b" * 64)])
    tree[base + "/manifest.json"] = immutable.encoded(manifest)
    result = json.loads(original)
    result["collected"] = dict(conflicts=conflicts or [], staged=digest(original))
    if conflicts:
        result["attention"].append("A conflicting file")
    tree.add(source, result)
    tree[f"{PREFIX}/worker/{attempt}.json"] = immutable.encoded(
        dict(manifest, attention=result["attention"], integration=conflicts or []))
    return tree


def read(tree):
    with patch.object(capture, "tree", return_value=tree):
        return inbox_capture.at(tree.sha)


class InboxCapture(unittest.TestCase):
    def test_one_reconciliation_includes_current_files_and_accounts_for_older_claims(self):
        tree = collection(conflicts=["a"])
        previous = collection(attempt="prior")
        tree.update({p: data for p, data in previous.items() if p.startswith((PREFIX, ATTEMPT))})
        seen = set()
        original = tree.read_many

        def once(paths):
            self.assertTrue(seen.isdisjoint(paths))
            seen.update(paths)
            return original(paths)

        baseline = capture.capture(tree)
        with patch.object(tree, "read_many", once):
            history, facts, report = read(tree)
        self.assertEqual(history, baseline)
        self.assertEqual(report["historySha256"], digest(encode(history)))
        self.assertEqual(report["inboxSha256"], digest(encode(facts)))
        self.assertEqual(report["summary"]["byReason"], {"EarlierAttemptClaim": 1})
        self.assertEqual(report["summary"]["byJob"], {"Matched": 1})
        self.assertEqual(facts["one"]["conflicts"], 1)
        self.assertEqual(facts["one"]["otherAttention"], 1)
        self.assertEqual(facts["one"]["notificationSha256"], digest(tree[NOTICE]))
        tree[f"{PREFIX}/worker/prior.json"] = b'{"job":"one"}'
        self.assertEqual(read(tree)[2]["summary"]["byReason"], {"Unexpected": 1})

    def test_missing_unverified_and_conflicting_are_different_gaps(self):
        tree = collection()
        raw = tree.pop(NOTICE)
        tree[f"{PREFIX}/wrong/attempt.json"] = raw
        tree[f"{PREFIX}/extra"] = raw
        tree[f"{PREFIX}/worker/empty.json"] = b""
        tree[f"{PREFIX}/worker/broken.json"] = b'{"job":"\\ud800"}'
        _, facts, report = read(tree)
        self.assertFalse(facts)
        self.assertEqual(report["absent"], ["one"])
        self.assertEqual(report["gaps"], {"one": "Missing"})
        self.assertEqual(report["summary"]["byReason"], {"Unexpected": 1, "Unreadable": 3})
        self.assertIn(digest(b""), [r["sha256"] for r in report["rejected"]])
        for new, reason in ((raw + b" ", "Conflict"), (immutable.encoded(dict(json.loads(raw), job="two")),
                                                        "WrongSubject"), (b"{", "Unreadable")):
            tree[NOTICE] = new
            history, facts, report = read(tree)
            self.assertFalse(facts)
            self.assertFalse(report["absent"])
            self.assertEqual(report["gaps"], {"one": reason})
            self.assertEqual(report["summary"]["files"], report["summary"]["rejected"])
            self.assertEqual(history["sourceGaps"], 0)
        tree[NOTICE] = raw
        tree[f"{ATTEMPT}/one/attempt/receipt.json"] += b" "
        history, facts, report = read(tree)
        self.assertFalse(facts)
        self.assertEqual(report["gaps"], {"one": "Unbound"})
        self.assertEqual(history["sourceGaps"], 1)

    def test_ambiguous_destination_rejects_both_jobs_without_hiding_unrelated_notices(self):
        tree = collection()
        for key, attempt in (("two", "attempt"), ("three", "another")):
            extra = collection(key, attempt)
            index = "verification/results/index.json"
            combined = json.loads(tree[index])["results"] + json.loads(extra.pop(index))["results"]
            tree.add(index, dict(schema="verification-results-index/v1", results=combined))
            tree.update(extra)
        _, facts, report = read(tree)
        self.assertEqual(list(facts), ["three"])
        self.assertEqual(report["gaps"], {"one": "Ambiguous", "two": "Ambiguous"})
        self.assertEqual(report["summary"]["byReason"], {"Ambiguous": 1})

    def test_a_matching_notice_cannot_cover_a_retyped_attempt_or_lost_alert(self):
        result = "verification/results/one/result.json"
        for edit in ("number", "order", "count"):
            tree = collection(attention=["x", "y", "x"])
            row = json.loads(tree[result])
            if edit == "number":
                row["attempt"]["number"] = True
            else:
                row["attention"] = ["x", "x", "y"] if edit == "order" else ["x", "y"]
            tree.add(result, row)
            tree[NOTICE] = immutable.encoded(dict(json.loads(tree[NOTICE]), attention=row["attention"]))
            _, facts, report = read(tree)
            self.assertFalse(facts)
            self.assertEqual(report["gaps"], {"one": "Unbound"})

    def test_unbound_sources_and_fabricated_conflicts_cannot_change_the_flag(self):
        for path in ("other", "a"):
            tree = collection(conflicts=[path])
            if path == "a":
                base = f"{ATTEMPT}/one/attempt"
                record = json.loads(tree[base + "/manifest.json"])
                record.pop("source")
                result = json.loads(tree[base + "/receipt.json"])
                result.pop("sourceCommit")
                raw = tree[base + "/receipt.json"] = immutable.encoded(result)
                record["receiptSha256"] = digest(raw)
                tree[base + "/manifest.json"] = immutable.encoded(record)
                collected = json.loads(tree["verification/results/one/result.json"])
                collected.pop("sourceCommit")
                collected["collected"]["staged"] = digest(raw)
                tree.add("verification/results/one/result.json", collected)
                tree[NOTICE] = immutable.encoded(dict(record, attention=collected["attention"], integration=[path]))
            history, facts, report = read(tree)
            self.assertEqual(history["sourceGaps"], 0)
            self.assertFalse(facts)
            self.assertEqual(report["gaps"], {"one": "Unbound"})

    def test_inventory_dispositions_match_the_source_reader(self):
        rng = Random(703)
        for _ in range(100):
            def rows():
                return [(str(rng.randrange(12)), rng.choice(["one", "two", ""]), rng.choice(["x", "y", None]))
                        for _ in range(rng.randrange(18))]
            left, right = rows(), rows()
            actual = inbox_capture._check(left, right)
            with patch.object(native, "library", return_value=None):
                self.assertEqual(inbox_capture._check(left, right), actual)

class ReplayInbox(unittest.TestCase):
    def test_all_cuts_are_independent_of_order_and_edits_to_previous_answers(self):
        from loop_review import outbox
        report = outbox._generated()
        report["rows"][0]["id"] = "donnée-α"
        replay = outbox.Replay(report, 16)
        with patch.object(native, "library", return_value=None):
            reference = outbox.Replay(report, 16)
        journal = outbox.Journal(replay.plan, reference=True)
        outputs = {}
        packets = [journal.packet(outputs)]
        while journal.done < len(report["rows"]):
            journal.apply(journal.proposal())
            packets.append(journal.packet(outputs))
            outputs.update(journal.expected())
            packets.append(journal.packet(outputs))
            journal.apply(journal.proposal(journal.expected()))
            packets.append(journal.packet(outputs))
        report.clear()
        replay.plan["requests"].clear()
        for packet in reversed(packets):
            answer = replay.verify(packet)
            self.assertEqual(answer, reference.verify(packet))
            self.assertEqual(answer["journalSha256"], digest(encode(packet)))
            for row in answer["rows"]:
                self.assertEqual(row["sha256"], packet["outputs"].get(row["effect"]))
            answer["rows"][0].clear()
        self.assertEqual(replay.verify(packets[-1]), reference.verify(packets[-1]))

    def test_a_matching_tip_cannot_hide_a_retyped_or_reordered_prefix(self):
        from copy import deepcopy
        from loop_review import outbox
        replay = outbox.Replay(outbox._generated(), 2)
        writer = outbox.Journal(replay.plan, reference=True)
        writer.apply(writer.proposal())
        inventory = writer.expected()
        writer.apply(writer.proposal(inventory))
        packet = writer.packet(inventory)
        first, second = packet["events"]
        for changed in [dict(first, position=1.0), dict(first, position=True),
                        dict(first, acknowledge=None), dict(first, requests=first["requests"][::-1]),
                        dict(first, requests=[dict(r, flagged=int(r["flagged"])) for r in first["requests"]])]:
            with self.assertRaises(ValueError):
                replay.verify(dict(packet, events=[changed, second]))
        for edit in [dict(packet, events=[second]), dict(packet, head=first["previous"]),
                     dict(packet, extra=1), dict(packet, reviewSha256="a" * 64), dict(packet, schema="v2"), dict(packet, batch=True),
                     dict(packet, outputs={})]:
            with self.assertRaises(ValueError):
                replay.verify(edit)
        # Even a complete, internally consistent rehash must agree with
        # the requests of the original review.
        other = deepcopy(packet)
        first, second = other["events"]
        first["requests"][0]["job"] = "different"
        second["previous"] = digest(encode(first))
        other["outputs"] = second["acknowledge"] = dict(outbox.items(first["requests"]))
        other["head"] = digest(encode(second))
        with self.assertRaisesRegex(ValueError, "unexpected event"):
            replay.verify(other)
        self.assertEqual(replay.verify(packet)["acknowledged"], 2)

    def test_fenced_suffix_and_output_errors_never_partially_advance_the_journal(self):
        from loop_review import outbox

        plan = outbox.plan(outbox._generated(), 3)
        for reference in (True, False):
            journal = outbox.Journal(plan, reference=reference)
            initial = journal.position
            issue = journal.proposal()
            first = 1, digest(encode(issue))
            visible = dict(outbox.items(issue["requests"][1:2]))
            wrong = dict(issue, position=True)
            self.assertFalse(journal.resolve(issue, [], initial, {}))
            for attempt, events, end, outputs in [
                    (None, [issue], first, visible), (wrong, [], initial, {}),
                    (issue, [wrong], first, visible), (issue, [issue] * 2, first, visible),
                    (issue, [issue], (True, first[1]), visible), (issue, [issue], initial, {}),
                    (issue, [issue], (2, first[1]), visible), (issue, [], first, {}),
                    (issue, [], initial, visible), (issue, [issue], first, {"extra": "hash"}),
                    (issue, [issue], (1, initial[1]), visible)]:
                with self.assertRaises(ValueError):
                    journal.resolve(attempt, events, end, outputs)
                self.assertEqual((journal.position, journal.pending, journal.events), (initial, [], []))

            self.assertTrue(journal.resolve(issue, [issue], first, visible))
            self.assertFalse(journal.resolve(None, [], first, visible))
            missing = journal.missing(visible)
            self.assertEqual(missing, issue["requests"][::2])
            missing[0].clear()
            self.assertEqual(journal.pending, issue["requests"])
            batch = journal.expected()
            ack = journal.proposal(batch)
            last = 2, digest(encode(ack))
            prior = journal.packet(visible)
            with self.assertRaisesRegex(ValueError, "conflicting"):
                journal.resolve(ack, [ack], last, visible)
            self.assertEqual(journal.packet(visible), prior)
            self.assertFalse(journal.resolve(ack, [], first, batch))
            self.assertEqual(journal.missing(batch), [])
            self.assertTrue(journal.resolve(ack, [ack], last, batch))
            self.assertEqual(journal.done, 3)
            self.assertEqual(journal.events, [issue, ack])
            self.assertEqual(journal.packet(batch), outbox.Journal(plan, [issue, ack], reference=True).packet(batch))

    def test_replicated_delivery_checks_the_commit_and_inventory_before_releasing_a_batch(self):
        from io import BytesIO
        from loop_review import outbox
        from loop_review.quorum.partition import Partition

        report = outbox._generated()
        report["rows"] = report["rows"][:7]
        report["rows"][0]["id"] = "échantillon"
        plan = outbox.plan(report, 3)
        state = Partition(plan)
        initial = state.position
        self.assertEqual(initial, (0, digest(outbox.header(plan))))
        issue = state.proposal()
        first = 1, digest(issue.frame)
        visible = dict(outbox.items(plan["requests"][1:2]))
        self.assertFalse(state.resolve(issue, [], initial, {}))
        with self.assertRaises(ValueError):
            state.proposal()
        with self.assertRaises(ValueError):
            state.confirm(issue._replace(frame=issue.frame + b"!"))
        for suffix, end, inventory in (
                ([], initial, visible), ([], first, {}), ([issue.frame], initial, {}),
                ([issue.frame], (True, first[1]), {}), ([issue.frame], (1, initial[1]), {}),
                ([issue.frame[:-1]], first, {}), ([issue.frame, issue.frame], first, {}),
                ([issue.frame], first, {"other": "wrong"})):
            with self.assertRaises(ValueError):
                state.resolve(issue, suffix, end, inventory)
            self.assertEqual((state.position, state.pending), (initial, []))
        self.assertTrue(state.resolve(issue, [issue.frame], first, visible))
        self.assertEqual(state.missing(visible), plan["requests"][:3:2])
        with self.assertRaises(ValueError):
            state.confirm(issue)
        with self.assertRaises(ValueError):
            state.proposal(visible)
        outputs = dict(outbox.items(plan["requests"][:3]))
        ack = state.proposal(outputs)
        second = 2, digest(ack.frame)
        with self.assertRaises(ValueError):
            state.resolve(ack, [ack.frame], second, visible)
        self.assertEqual(state.position, first)
        self.assertEqual(state.pending, plan["requests"][:3])
        prefix = state.packet(visible)
        self.assertEqual(outbox.verify(report, prefix)["pending"], 3)
        state.confirm(ack)
        records = [issue.frame, ack.frame]
        cold = Partition.recover(plan, records, second, outputs)
        self.assertEqual(cold.packet(outputs), state.packet(outputs))
        self.assertEqual(cold.proposal(), state.proposal())
        self.assertEqual(cold.done, 3)
        for candidate, end, inventory in (
                (records, first, outputs), (records, second, visible),
                ([issue.frame[:-1], ack.frame], second, outputs),
                ([issue.frame + ack.frame[:1], ack.frame[1:]], (2, digest(ack.frame[1:])), outputs),
                ([ack.frame, issue.frame], (2, first[1]), outputs)):
            with self.assertRaises(ValueError):
                Partition.recover(plan, candidate, end, inventory)

        events = cold.packet(outputs)["events"]
        raw = b"".join([state.header, *records])
        self.assertEqual(outbox.check_frames(BytesIO(raw), plan, events), digest(raw))
        for wrong in (raw[:-1], raw + b"!", raw[:20] + b"?" + raw[21:]):
            with self.assertRaises(ValueError):
                outbox.check_frames(BytesIO(wrong), plan, events)

    def test_rehearsed_journal_and_interrupted_simulations_share_the_exact_delivery_frames(self):
        from io import BytesIO
        from unittest.mock import Mock
        from loop_review import outbox
        from loop_review.quorum.partition import Partition

        report = outbox._generated()
        for width in (1, 16, 64):
            plan = outbox.plan(report, width)
            state = Partition(plan)
            outputs, frames = {}, [state.header]
            while state.done < len(plan["requests"]):
                issue = state.proposal()
                frames.append(issue.frame)
                state.confirm(issue)
                visible = dict(outbox.items(state.pending))
                outputs.update(visible)
                ack = state.proposal(visible)
                frames.append(ack.frame)
                state.confirm(ack)
            raw = b"".join(frames)
            packet = state.packet(outputs)
            self.assertEqual(list(outbox.frames(plan, packet["events"])), frames)
            if native.library():
                source = Mock()
                source.open.side_effect = lambda mode: BytesIO(raw)
                result, _, final = outbox.simulate(report, 42, 3, width, engine_journal=source)
                self.assertEqual(result["engineHead"]["sha256"], raw[-64:].decode("ascii"))
                self.assertEqual(result["engineJournalSha256"], digest(raw))
                self.assertEqual(final, packet)
                source.open.side_effect = lambda mode: BytesIO(raw[:-1])
                with self.assertRaisesRegex(ValueError, "delivery control"):
                    outbox.simulate(report, 42, 1, width, engine_journal=source)

    def test_every_batch_recovers_an_interrupted_repair_before_the_next_delivery(self):
        from loop_review import outbox

        report = outbox._generated()
        if not native.library():
            with self.assertRaisesRegex(ValueError, "compiled engine"):
                outbox.simulate(report, 42, 1, 16, every_batch=True)
            return
        with self.assertRaisesRegex(ValueError, "Boolean"):
            outbox.simulate(report, 42, 1, 16, every_batch=1)
        for width in (1, 16, 64):
            once, cut, end = outbox.simulate(report, 42, 1, width)
            info, before, repair, after = outbox.interruptions(report, 42, 4, width)
            self.assertEqual((before, after), (cut, end))
            self.assertEqual(info, outbox.simulate(report, 42, 4, width, every_batch=True)[0])
            self.assertEqual(repair["events"], before["events"])
            self.assertEqual(repair["head"], before["head"])
            self.assertEqual(outbox.verify(report, repair)["outputs"], 38 + (width != 1))
            self.assertEqual(info["engineHead"], once["engineHead"])
            self.assertEqual(info["schema"], "factory-delivery-simulation/v3")
            self.assertTrue(info["everyBatch"])
            self.assertEqual(info["batches"], [4] * ((81 + width - 1) // width))
            counts, repairs = info["counts"], info["repairs"]
            self.assertEqual(counts["reused"] + counts["missing"], 4 * 81)
            self.assertEqual(repairs["restored"] + repairs["remaining"], counts["missing"])
            if width == 1:
                self.assertEqual(repairs["complete"], 4 * 81)
                self.assertEqual(repairs["remaining"], 0)

    def test_pending_checkpoint_recovers_only_after_the_fence_and_fresh_inventory(self):
        from loop_review import journal, outbox
        from loop_review.quorum.partition import Partition

        plan = outbox.plan(outbox._generated(), 3)
        live = Partition(plan)
        size = len(live.header)
        outputs = {}

        def commit(observed=None):
            nonlocal size
            event = live.proposal(observed)
            with self.assertRaises(ValueError):
                live.checkpoint()
            live.confirm(event)
            size += len(event.frame)
            return event.frame

        commit()
        outputs.update(outbox.items(live.pending))
        commit(outputs)
        issue = commit()
        partial = outputs | dict(outbox.items(live.pending[1:]))
        cut = live.position
        snapshot = live.checkpoint()
        args = dict(checkpoint=snapshot, pin=digest(snapshot))
        self.assertEqual(snapshot, journal.delivery_checkpoint(
            live.header, size, cut, issue[-64:].decode(), 3, outbox.items(live.pending)))

        def stream(*frames, end=cut):
            def read(after, head, accept):
                self.assertEqual((after, head), cut)
                for frame in frames:
                    accept(frame)
                return end
            return read

        resumed = Partition.restart(plan, stream(), lambda: partial, **args)
        self.assertEqual(resumed.missing(partial), live.pending[:1])
        self.assertEqual(resumed.checkpoint(), snapshot)
        observed = dict(outbox.items(live.pending))
        outputs.update(observed)
        ack = commit(observed)
        self.assertEqual(resumed.proposal(observed).frame, ack)
        later = commit()
        end = live.position
        after = Partition.restart(plan, stream(ack, later, end=end), lambda: outputs, **args)
        self.assertEqual(after.checkpoint(), live.checkpoint())
        self.assertEqual(after.packet(outputs), live.packet(outputs))
        for read, inventory in (
                (stream(), {}), (stream(), partial | {"other": "wrong"}),
                (stream(end=(3, end[1])), partial), (stream(end=end), outputs),
                (stream(ack, later, end=end), partial), (stream(ack, end=end), outputs),
                (stream(ack, later), outputs), (stream(ack + later, end=end), outputs),
                (stream(ack[:-1], ack[-1:] + later, end=end), outputs)):
            with self.assertRaises(ValueError):
                Partition.restart(plan, read, lambda: inventory, **args)
        for wrong, pin in [(snapshot, None), (snapshot, digest(ack)), (snapshot[:-1], digest(snapshot))]:
            with self.assertRaises(ValueError):
                Partition.restart(plan, stream(), lambda: partial, checkpoint=wrong, pin=pin)
        with self.assertRaises(ValueError):
            Partition.restart(dict(plan, batch=2), stream(), lambda: partial, **args)

    def test_packet_rechecks_a_repinned_checkpoint_against_the_complete_delivery(self):
        from loop_review import journal, outbox
        from loop_review.quorum.partition import Partition

        plan = outbox.plan(outbox._generated(), 2)
        live = Partition(plan)
        inventory = {}
        for _ in range(2):
            event = live.proposal(dict(outbox.items(live.pending)) if live.pending else None)
            live.confirm(event)
            inventory.update(outbox.items(live.pending))
            snapshot = live.checkpoint()
            before = live.packet(inventory)
            self.assertEqual(before, outbox.Journal(plan, before["events"], reference=True).packet(inventory))
            for field in ("remote", "payload", "length", "request"):
                outer, data = snapshot.split(b"\n", 1)
                envelope = json.loads(outer)
                at = envelope[3]["index_offset"]
                index = json.loads(data[at:])
                pages = data[:at]
                # Recompute the internal and external pins deliberately. A
                # stale pin would stop before reaching the consistency check.
                if field == "remote":
                    envelope[1]["sha256"] = "e" * 64
                elif field == "payload":
                    envelope[2] = index["head"]["sha256"] = "e" * 64
                elif field == "length":
                    index["journal_end"] += 1
                elif live.pending:
                    offset = index["pages"][0][0]
                    pending = json.loads(pages[offset:])
                    pending["batch"] = "e" * 64
                    pages = pages[:offset] + journal.wire(pending)
                    index["pages"][1][1] = digest(pages[offset:])
                else:
                    continue
                envelope[3]["sha256"] = digest(journal.wire(index))
                changed = journal.wire(envelope) + b"\n" + pages + journal.wire(index)
                with self.subTest(field=field, pending=bool(live.pending)), self.assertRaises(ValueError):
                    restored = Partition.restart(plan, lambda n, sha, accept: (n, sha), lambda: inventory,
                                                 checkpoint=changed, pin=digest(changed))
                    restored.packet(inventory)
            self.assertEqual(live.packet(inventory), before)

    def test_an_interrupted_or_retained_frame_callback_cannot_release_or_advance_a_writer(self):
        from loop_review import outbox
        from loop_review.quorum.partition import Partition

        plan = outbox.plan(outbox._generated(), 2)
        frame = Partition(plan).proposal().frame
        callbacks = []

        def read(after, head, accept):
            callbacks.append(accept)
            return after, head

        state = Partition.restart(plan, read, dict)
        with self.assertRaises(ValueError):
            callbacks.pop()(frame)
        self.assertEqual(state.pending, [])
        self.assertEqual(state.position[0], 0)

        def stopped(after, head, accept):
            accept(frame)
            raise OSError("missing end of read")

        with self.assertRaises(OSError):
            Partition.restart(plan, stopped, lambda: self.fail("checked inventory before fence"))

        def masked(after, head, accept):
            with self.assertRaises(ValueError):
                accept(b"broken")
            return after, head

        with self.assertRaises(ValueError):
            Partition.restart(plan, masked, dict)
