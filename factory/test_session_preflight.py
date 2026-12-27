"""Invented, immutable local exports. No running journal or destination needed."""
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.services import session_pages as pages, session_preflight as preflight
from factory.services.session_history import digest, encode, Incomplete
from factory.session_preflight_example import BODY, Example, HEAD, MAIN, REPO


class Preflight(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(scratch("preflight-test-")))
        self.enterContext(patch.dict(os.environ, TMPDIR=str(folder)))
        self.root = folder / "evidence"
        self.root.mkdir(mode=0o700)
        self.case = Example(self.root, pending=True)

    def test_small_reader_agrees_and_withheld_destinations_stay_separate(self):
        case = self.case
        existing = pages.read(self.root / "portable", case.receipt, lambda: case.selection, lambda *_: False)
        before = {p.name: (p.stat().st_mtime_ns, digest(p.read_bytes())) for p in self.root.iterdir()}
        result = case.compare()
        self.assertEqual(before, {p.name: (p.stat().st_mtime_ns, digest(p.read_bytes())) for p in self.root.iterdir()})
        stages = result["stages"]
        self.assertFalse(result["eligible"] or result["switch"] or result["authority"])
        self.assertEqual(stages["portable"]["occurrences"], existing["coverage"]["occurrences"])
        self.assertEqual(stages["journal"]["pending"], 1)
        self.assertEqual(stages["supplement"]["protectedOnly"], dict(retained=1, silent=1, tail=1))
        self.assertEqual(stages["supplement"]["archive"], dict(verified=1, unauthorized=3))
        self.assertEqual(stages["supplement"]["release"], dict(public=1, held=1, private=2))
        self.assertTrue(stages["joins"]["protected"])
        self.assertEqual({stages[r]["status"] for r in preflight.ROLES}, {"withheld"})
        self.assertNotIn(MAIN, json.dumps(result))
        self.assertNotIn(digest(BODY), json.dumps(result))

    def test_lost_frame_does_not_erase_independent_checks(self):
        path = self.root / "portable"
        original = path.read_bytes()
        path.write_bytes(original[:-128])
        stages = self.case.compare()["stages"]
        self.assertEqual(stages["portable"]["status"], "totals")
        self.assertEqual(stages["inventory"]["status"], "checked")
        self.assertEqual(stages["supplement"]["status"], "checked")
        self.assertEqual(stages["joins"]["status"], "dependency")

    def test_smaller_independent_total_cannot_ignore_final_denial(self):
        self.case.files["inventory"]["rows"] -= 1
        stages = self.case.compare()["stages"]
        self.assertEqual(stages["inventory"]["status"], "totals")
        self.assertEqual(stages["portable"]["status"], "checked")

    def test_newly_pinned_denial_disagrees_with_unchanged_pages(self):
        path = self.root / "inventory"
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        for kind, row in rows[1:]:
            if kind == "facts" and row["disposition"] == "public":
                row["disposition"] = "withheld"
        body = b"".join(encode(row) + b"\n" for row in rows)
        self.case.files["inventory"].update(bytes=len(body), sha256=digest(body))
        path.write_bytes(body)
        stages = self.case.compare()["stages"]
        self.assertEqual(stages["inventory"]["status"], "checked")
        self.assertEqual(stages["joins"]["status"], "denied")

    def test_equal_bytes_and_one_withheld_address_veto_the_grant(self):
        case = self.case
        case.rows[-1].update(session=case.rows[1]["session"], current=False, sha256=digest(BODY), bytes=len(BODY))
        pin = pages.pin(REPO, HEAD, case.selection.head, len(case.events), case.streams())
        with self.assertRaisesRegex(Incomplete, "held"):
            pages.produce(self.root / "second", pin, lambda: pin, case.streams(), lambda _: BytesIO(BODY))

    def test_late_authority_change_invalidates_all_stage_credit(self):
        pin = self.case.pin()
        current = [digest(pin)]

        def expire(stage):
            if stage == "replacement":
                current.clear()

        result = preflight.compare(self.root, pin, lambda: current[0], progress=expire)
        self.assertEqual(result["status"], "selection-changed")
        self.assertFalse(result["stages"])

    def test_restart_is_cold_and_bound_to_original_selection(self):
        def interrupt(stage):
            if stage == "journal":
                raise InterruptedError

        saved = digest(self.case.pin())
        self.assertEqual(self.case.compare(progress=interrupt)["status"], "interrupted")
        self.case.files["inventory"]["rows"] += 1
        self.assertEqual(self.case.compare(resume=saved)["status"], "selection-changed")
        self.case.files["inventory"]["rows"] -= 1
        self.assertEqual(self.case.compare(resume=saved)["stages"]["joins"]["status"], "checked")

    def test_forged_summary_or_empty_outcome_does_not_substitute_for_comparison(self):
        report = dict(status="verified", role="archive", boundary=7, generation=1, gaps={}, differences={}, excluded=0,
                      logical=dict(expected=1, verified=1), physical=dict(objects=1, bytes=1, parts=1, receipts=1))
        self.case.save("archive", [report])
        self.case.files["private"] = dict(rows=0, bytes=0, sha256=digest(b""))
        stages = self.case.compare()["stages"]
        self.assertEqual(stages["archive"]["status"], "totals")
        self.assertNotEqual(stages["private"]["status"], "checked")

    def test_missing_custody_breaks_supplement_independently(self):
        self.case.files["supplement"] = None
        stages = self.case.compare()["stages"]
        self.assertEqual(stages["supplement"]["status"], "withheld")
        self.assertEqual(stages["joins"], dict(status="checked", protected=False))
        self.assertEqual(stages["journal"]["status"], "checked")
        self.assertEqual(stages["inventory"]["status"], "checked")

    def test_wrong_generation_or_noncanonical_number_refuses(self):
        self.case.boundary["stores"]["sessions"][1] = True
        self.assertEqual(self.case.compare()["status"], "invalid-selection")

    def test_linked_input_is_ineligible(self):
        os.link(self.root / "journal", self.root / "alias")
        self.assertEqual(self.case.compare()["stages"]["journal"]["status"], "incompatible")
