"""Small controls for the disposable snapshot. The real writer exercise is opt-in."""
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import Mock, patch

from factory.base.refs import BASE, CONTROL, LINE, WriterError, key
from factory.landing import landing_relay
from factory.services import inventory_snapshot as snap


def landing(number, *, generated=False):
    submission = ("inventory-snapshot/" if generated else "caller/") + str(number)
    return dict(seq=number, recorded=dict(by=landing_relay.RECORDER),
                event=dict(id=snap.FEED + str(number), kind="CommitLanded", data=dict(submission=submission)))


class Selection(unittest.TestCase):
    def test_late_arrivals_stay_outside_the_selected_prefix(self):
        start = landing(1)
        request = dict(seq=2, recorded=dict(by=snap.ACTOR), event=dict(id="other", kind=snap.REQUEST))
        end = landing(3)
        original = snap._interval([start, request, end], 3, 1)
        self.assertEqual(original[0], end["event"])
        self.assertEqual(snap._interval([start, request, end, landing(4)], 3, 1), original)
        request["event"]["id"] = "changed"
        self.assertNotEqual(snap._interval([start, request, end], 3, 1)[1], original[1])

    def test_a_missing_boundary_is_not_an_empty_interval(self):
        rows = [landing(1), landing(2, generated=True)]
        for after, through, expected in ((1, 1, snap.Empty), (1, 2, snap.Empty), (1, 3, snap.Incomplete),
                                         (2, 1, snap.Refused), (False, 1, snap.Refused)):
            with self.assertRaises(expected):
                snap._interval(rows, through, after)
        with self.assertRaises(snap.Incomplete):
            snap._interval(rows[1:], 2, 1)

    def test_the_feed_needs_every_record_and_the_right_recorder(self):
        data = dict(landing="seed", line="start")
        record = dict(id="begin", kind="LandingRecordStarted", version=1, inputs=[], data=data)
        event = dict(seq=1, recorded=dict(by=landing_relay.RECORDER), event={**record, "id": snap.FEED + "begin"})
        self.assertEqual(snap._feed([record], [event], "begin"), [event])
        for invalid in ([], [dict(event, seq=2)], [dict(event, recorded=dict(by=snap.ACTOR))],
                        [dict(event, event=dict(event["event"], data=dict(data, line="different")))]):
            with self.assertRaises(snap.Incomplete):
                snap._feed([record], invalid, "begin")
        with self.assertRaises(snap.Incomplete):
            snap._feed([record], [event], "elsewhere")

    def test_only_a_disposable_owner_can_open_this_operation(self):
        with self.assertRaises(snap.Refused):
            snap._Snapshots(object())


class Pair(unittest.TestCase):
    def setUp(self):
        self.files = dict(zip(snap.PATHS, (b"{}\n", b"page\n")))
        self.pin = dict(source="a" * 40, parent="a" * 40, files=snap.digests(self.files), renderer=key("render"),
                        classifier=key("classify"), baseline="b" * 40, control="c" * 40)

    def test_both_regular_outputs_are_required(self):
        one, two = snap.PATHS
        self.assertEqual(self.pin["files"][two], sha256(b"page\n").hexdigest())
        for files in ({one: b"{}"}, {**self.files, "extra": b"x"}, {**self.files, two: None}):
            with self.assertRaises(snap.Refused):
                snap.digests(files)
        writer = Mock()
        writer.call.return_value = b"120000 blob link"
        with self.assertRaises(snap.Refused):
            snap._read_pair(writer, self.pin["source"])

    def test_missing_or_nonregular_renderer_is_refused_before_render(self):
        import script_inventory
        with patch.object(script_inventory, "inventory_at", create=True) as render:
            for entry in (b"", b"120000 blob link", b"040000 tree folder"):
                op = Mock()
                op._check.return_value.call.return_value = entry
                with self.assertRaises(snap.Refused):
                    snap._Snapshots._render(op, self.pin)
                op._check.return_value.call.assert_called_once_with("ls-tree", self.pin["source"], "--", snap.RENDERER)
            render.assert_not_called()

    def test_admission_checks_the_actual_parent_delta_and_blobs(self):
        writer = Mock()
        old = self.pin["source"]
        new = "d" * 40
        writer.call.return_value = (old + "\n" + snap.message(self.pin) + "\n").encode()
        writer.changes.return_value = list(snap.PATHS)
        with patch.object(snap, "_read_pair", side_effect=lambda _, rev: self.files if rev == new else {}):
            self.assertEqual(snap._check_candidate(writer, self.pin, new), "committed")
            writer.changes.return_value = [*snap.PATHS, "unrelated"]
            with self.assertRaises(snap.Refused):
                snap._check_candidate(writer, self.pin, new)
            writer.changes.return_value = list(snap.PATHS)
            writer.call.return_value = (new + "\n" + snap.message(self.pin)).encode()
            with self.assertRaises(snap.Refused):
                snap._check_candidate(writer, self.pin, new)
        with patch.object(snap, "_read_pair", return_value=self.files):
            self.assertEqual(snap._check_candidate(writer, self.pin, old), "unchanged")
            self.files[snap.PATHS[0]] += b" "
            with self.assertRaises(snap.Refused):
                snap._check_candidate(writer, self.pin, old)

    def test_replacement_is_stale_even_if_the_tip_matches(self):
        writer = Mock()
        refs = {BASE: self.pin["baseline"], LINE: self.pin["source"], CONTROL: self.pin["control"]}
        writer.ref.side_effect = refs.get
        op = Mock()
        op._check.return_value = writer
        self.assertFalse(snap._Snapshots._moved(op, self.pin))
        for ref in refs:
            with patch.dict(refs, {ref: "f" * 40}):
                self.assertTrue(snap._Snapshots._moved(op, self.pin))

    def test_recovery_settles_the_interrupted_step_before_reading_the_receipt(self):
        writer = Mock()
        writer.receipt.return_value = None

        def finish():
            writer.receipt.return_value = {"state": "accepted"}

        writer.settle_before_retry.side_effect = finish
        self.assertEqual(snap._receipt(writer, "prior"), {"state": "accepted"})
        writer.receipt.assert_called_once_with("prior")
        writer.settle_before_retry.side_effect = WriterError("interrupted step cannot settle")
        with self.assertRaises(WriterError):
            snap._receipt(writer, "other")
        writer.receipt.assert_called_once_with("prior")

    def test_public_provenance_excludes_request_metadata(self):
        pin = deepcopy(self.pin)
        pin.update(repository="private", mode="daily", prefix=key("private prefix"), through=17)
        self.assertEqual(snap.message(pin), snap.message(self.pin))
        self.assertEqual(snap.message(pin).splitlines()[2:], [
            "ITL-Input: " + pin["source"], "ITL-Renderer: " + pin["renderer"], "ITL-Classifier: " + pin["classifier"]])
