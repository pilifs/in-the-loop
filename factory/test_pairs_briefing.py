"""Independent pin, closed exchanges and the existing GET-only boundary. Invented data only."""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT
from build.observability.test_pairs_wire import check_bundle
from factory.services import pairs_provider

BUNDLE = ROOT / "factory/contracts/pairs_briefing_v1"
PIN = "b9ac7235d0ecc2026546261adefd66017265c944be04c58284b05aaf0726c1a7"


@cache
def checker():
    # Check against the consumer's copy of the pin before running the reference.
    manifest = BUNDLE / "SHA256SUMS"
    if manifest.is_symlink() or sha256(manifest.read_bytes()).hexdigest() != PIN:
        raise ValueError("unexpected briefing release")
    for row in manifest.read_text().splitlines():
        digest, name = row.split("  ")
        path = BUNDLE / name
        if path.is_symlink() or not path.is_file() or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("changed briefing file")
    return runpy.run_path(str(BUNDLE / "check.py"))


def sample(name):
    return json.loads((BUNDLE / "examples" / (name + ".json")).read_bytes())


class Briefing(unittest.TestCase):
    def test_only_the_pinned_release_and_its_vectors_agree(self):
        pin = f"{PIN}  factory/contracts/pairs_briefing_v1/SHA256SUMS\n"
        self.assertEqual(BUNDLE.with_suffix(".sha256").read_text(), pin)
        self.assertEqual(checker()["check"](PIN), PIN)

    def test_extra_changed_or_linked_files_cannot_replace_the_pinned_release(self):
        inventory = checker()["inventory"]
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "bundle"
            shutil.copytree(BUNDLE, base, ignore=shutil.ignore_patterns("__pycache__"))
            self.assertEqual(inventory(base, PIN), PIN)
            extra = base / "extra"
            extra.touch()
            self.assertRaises(ValueError, inventory, base, PIN)
            extra.unlink()
            target = base / "examples/02-refresh-selected.json"
            copy = Path(folder) / "other"
            target.rename(copy)
            target.symlink_to(copy)
            self.assertRaises(ValueError, inventory, base, PIN)
            target.unlink()
            target.write_bytes(copy.read_bytes() + b" ")
            self.assertRaises(ValueError, inventory, base, PIN)
            self.assertRaises(ValueError, inventory, base, "0" * 64)

    def test_the_board_only_accepts_its_original_read(self):
        check_bundle()
        def accepted(request):
            client = Mock()
            client.recv.return_value = request + b" HTTP/1.1\r\nHost: pairs\r\n\r\n"
            return pairs_provider._request(client, time.monotonic()+1)

        self.assertTrue(accepted(b"GET /v2/pairs"))
        self.assertFalse(accepted(b"POST /v2/pairs"))
        for method, path in checker()["OPERATIONS"]:
            self.assertFalse(accepted(f"{method} {path}".encode()))

    def test_only_pair_ids_in_the_same_selection_can_request_interpretation(self):
        ref = checker()
        view = sample("01-briefing")
        request, receipt = sample("02-refresh-selected"), sample("03-queued")
        ref["match"](view, request, receipt)
        for field in ("message", "command", "target", "window", "approval", "recipient", "actor", "revision"):
            self.assertRaises(ValueError, ref["validate"], "refresh", ref["encode"](dict(request, **{field: "Example"})))
        for name in ("owner-replaced", "missing-owner", "missing-roster", "read-only", "busy"):
            self.assertRaises(ValueError, ref["match"], sample(name), request, receipt)
        all_request, frozen = sample("04-refresh-all"), sample("all-queued")
        idle = next(s["id"] for s in view["subjects"] if s["state"] == "unassigned")
        targets = [t for t in frozen["targets"] if t != idle]
        self.assertRaises(ValueError, ref["match"], view, all_request, dict(frozen, targets=targets))

    def test_review_is_local_and_unavailable_facts_do_not_make_a_claim(self):
        base, changed, reviewed = map(sample, ("01-briefing", "06-linked-change", "07-selected-only"))
        self.assertEqual(reviewed["subjects"][0]["summary"], base["subjects"][0]["summary"])
        self.assertEqual(reviewed["subjects"][1:], changed["subjects"][1:])
        self.assertEqual(reviewed["items"], changed["items"])
        self.assertEqual(changed["items"][2:], base["items"][2:])
        self.assertEqual([i["freshness"] for i in reviewed["items"][:2]], ["changed", "changed"])
        # Older words have their own field and never pass for the present state.
        for name, first in (("06-linked-change", base["subjects"][0]["summary"]), ("07-selected-only", None),
                            ("owner-replaced", None), ("missing-owner", None), ("source-missing", None)):
            self.assertEqual(sample(name)["subjects"][0]["earlier"], first, name)
        # A source that can't be read is visible even when every pair is up to date.
        self.assertEqual([s["freshness"] for s in sample("source-missing")["subjects"]], ["current"]*3 + ["unknown"])
        for name in ("no-advisor", "missing-owner", "withdrawn-group", "during-review", "expired-metric"):
            doc = sample(name)
            for row in doc["subjects"] + doc["items"]:
                if row["freshness"] != "current":
                    for field in ("summary", "waitingFor", "gate", "title", "body"):
                        self.assertIsNone(row.get(field))
        self.assertEqual(sample("missing-roster")["coverage"], "partial")
        self.assertEqual(sample("no-pairs")["coverage"], "complete")
        self.assertEqual(sample("heartbeat")["subjects"], base["subjects"])
        self.assertEqual(sample("dependency-removed")["items"][1], sample("after-removal")["items"][1])

    # guards: esc-208a27bee6844cdc8e09517d8848d2ca
    def test_a_partial_briefing_must_explain_the_missing_evidence(self):
        ref = checker()
        missing = dict(sample("01-briefing"), coverage="partial", canRefresh=False, items=[])
        self.assertRaises(ValueError, ref["validate"], "briefing", ref["encode"](missing))
        empty = sample("missing-roster")
        self.assertEqual(ref["validate"]("briefing", ref["encode"](empty)), empty)

    # guards: esc-16fa24637aab4e378760a512f0acec7e
    def test_a_report_cannot_be_newer_than_its_evidence_clock(self):
        ref = checker()
        doc = sample("06-linked-change")
        row = doc["subjects"][0]
        ref["validate"]("briefing", ref["encode"](doc))
        row["reasons"][0]["atMs"] = row["evidenceAtMs"] + 1
        self.assertRaises(ValueError, ref["validate"], "briefing", ref["encode"](doc))

    # guards: esc-b7b06dae5de049e284bb61edf0ee946b
    def test_a_repeated_report_keeps_one_reason_with_the_latest_time(self):
        ref = checker()
        doc = sample("06-linked-change")
        reasons = doc["subjects"][0]["reasons"]
        reasons.append(dict(reasons[0], atMs=reasons[0]["atMs"]-1))
        self.assertRaises(ValueError, ref["validate"], "briefing", ref["encode"](doc))
        reasons[-1]["kind"] = "writer"
        ref["validate"]("briefing", ref["encode"](doc))

    # guards: esc-332e94e3147b4549a522ee93bbfac043
    def test_a_vector_can_replace_a_single_array_member(self):
        vectors = json.loads((BUNDLE / "vectors.json").read_bytes())
        vectors.update(mutations=[dict(base="02-refresh-selected", path=["targets", "0"], value="invalid")],
                       comparisons=[])
        values = checker()["examples"](vectors)
        self.assertEqual(values["02-refresh-selected"], sample("02-refresh-selected"))

    # guards: esc-40b10433b84e8ec0cb1289cdb5a72bc1
    def test_a_gap_in_one_place_never_blocks_the_review_of_the_others(self):
        ref = checker()
        view, request, receipt = map(sample, ("source-missing", "02-refresh-selected", "03-queued"))
        self.assertEqual((view["coverage"], view["canRefresh"]), ("partial", True))
        ref["match"](ref["validate"]("briefing", ref["encode"](view)), request, receipt)
        # Without a roster nobody knows what would be reviewed.
        unknown = dict(sample("missing-roster"), canRefresh=True, interpreter=dict(label="Advisor", state="ready"))
        self.assertRaises(ValueError, ref["validate"], "briefing", ref["encode"](unknown))

    # guards: esc-cc055e06c92d58c3a996f1ec6f43f165
    def test_only_a_copyable_approval_is_refused_and_not_an_ordinary_word(self):
        ref = checker()
        doc = sample("01-briefing")
        for text, fits in (("Fixing the paste step.", True), ("Decide on group 16 and send your priorities.", True),
                           ("Rounds 2 to 3 are done.", True), ("Rounds 2-3 are done.", False),
                           ("Choose 16-2.", False), ("Choose 16-all.", False), ("Choose 16-1,2 now.", False),
                           ("Then dispatch-approve it.", False)):
            doc["items"][2]["body"] = text
            with self.subTest(text):
                if fits:
                    ref["validate"]("briefing", ref["encode"](doc))
                else:
                    self.assertRaises(ValueError, ref["validate"], "briefing", ref["encode"](doc))
