"""Quick, invented authority and staged readback controls. The standalone exercise also runs Node."""
from dataclasses import replace
import gzip
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.services import session_release_custody as custody, session_release_scale as scale
from factory.services.session_history import digest, encode
from factory.services.session_release_delivery import Blocked, approved, pack
from factory.session_release_scale_example import Example, FIRST, REPO, SID


class _Range:
    """The example supplies both commit trailers and the complete manifest."""
    def __init__(self):
        self.revisions, self.logs = [], set()

    def commit(self, parents=(), files=None, trailers=()):
        self.logs.update(trailers)
        for data in (files or {}).values():
            manifest = json.loads(data)
            for item in [manifest, *manifest["subagents"]]:
                self.logs.add((manifest["session_id"], item["log"]["sha256"]))
        self.revisions.append(f"{len(self.revisions)+1:040x}")
        return self.revisions[-1]

    def seed(self, base):
        self.base = self.head = base

    def refs(self):
        return self.base, self.head

    def checkpoint(self, base, head):
        self.head = head

    def range(self, base, head):
        return tuple(reversed(self.revisions[1:]))

    def inventory(self, base, head):
        return set(self.logs), set(), set()


class Approval(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(scratch("release-scale-")))
        self.enterContext(patch.dict(os.environ, TMPDIR=str(tmp)))
        self.archive = self.enterContext(custody.rehearsal(REPO, []))
        self.case = Example(tmp, _Range(), self.archive, "small")

    def test_helper_is_charged_to_one_budget_before_any_staging(self):
        case = self.case
        case.review = replace(case.review, approval_bytes=case.item.size)
        answer = case.rehearse()
        self.assertEqual(answer["reason"], "whole-session byte budget exceeded")
        self.assertTrue(answer["coverage"])
        self.assertFalse(answer["wholeSession"] or answer["served"] or answer["staged"] or case.disclosures)

    def test_exact_grant_and_review_both_required(self):
        case = self.case
        case.review.grants["earlier"]["sha256"] = case.item.sha256
        self.assertEqual(case.rehearse()["reason"], "wrong release version")
        case.review.grants["earlier"]["sha256"] = digest(FIRST)
        case.review = replace(case.review, permit=lambda sid, kind, raw: kind != "session")
        answer = case.rehearse()
        self.assertEqual(answer["reason"], "held")
        self.assertFalse(answer["staged"])

    def test_late_workspace_denial_after_readback_issues_no_service_or_cleanup(self):
        case = self.case

        def revoke(phase):
            self.assertEqual(phase, "before Worker")
            case.rights["workspaces"]["b"].add(case.item.key)

        with patch.object(scale, "_bridge", side_effect=AssertionError):
            answer = case.rehearse(progress=revoke)
        self.assertEqual(answer["reason"], "workspace denial")
        self.assertEqual(answer["direct"], 3)
        self.assertEqual(answer["historicalLinks"], 1)
        self.assertFalse(answer["served"] or case.service.delivery.effects)

    def test_generation_change_before_exposure_cannot_claim_a_read(self):
        case = self.case
        answer = case.rehearse(progress=lambda _: case.service.delivery.route("legacy", 2))
        self.assertEqual(answer["reason"], "new serving generation")
        self.assertFalse(answer["served"])

    def test_incomplete_copy_and_missing_private_receipt_stop_separately(self):
        case = self.case
        raw = case.review.path.read_bytes()
        case.review.path.write_bytes(raw[:-1])
        self.assertEqual(case.rehearse()["stage"], "whole-session")
        case.review.path.write_bytes(raw)
        self.archive.lose("earlier")
        answer = case.rehearse()
        self.assertEqual(answer["stage"], "custody")
        self.assertFalse(answer["direct"] or answer["served"])

    def test_retained_silent_and_shared_names_explain_their_own_refusals(self):
        for reason, edit in (("unbound or retained-only version", dict(commits=[])),
                             ("silent end", dict(kind="uncommitted", commits=[])),
                             ("shared or withheld name", None)):
            doc = json.loads(self.case.census)
            first = doc["occurrences"][0]
            if edit:
                first.update(edit)
            else:
                doc["occurrences"].append(dict(first, occurrence="held", visibility="private"))
            raw = encode(doc)
            with self.assertRaisesRegex(Blocked, reason):
                scale.eligibility(raw, digest(raw))

    def test_no_new_rights_from_equal_bodies_or_an_old_review(self):
        self.case.rights["eligible"].remove("earlier")
        answer = self.case.rehearse()
        self.assertEqual(answer["reason"], "held or denied")
        self.assertFalse(answer["served"])
        self.case.rights["eligible"].add("earlier")
        self.case.review = replace(self.case.review, current=lambda: None)
        self.assertFalse(self.case.rehearse()["eligibility"])


class Staged(unittest.TestCase):
    def test_exact_old_address_and_encoded_bytes(self):
        raw = FIRST * 5
        item = scale.representation(SID, raw)
        self.assertEqual(item, approved(SID, raw))
        target = BytesIO()
        scale._write(target, item, raw)
        self.assertEqual(target.getvalue(), pack(raw))
        scale._readback(target, item)

    def test_truncation_substitution_or_additional_member_is_not_complete(self):
        item = approved(SID, FIRST)
        body = pack(FIRST)
        changed = bytearray(body)
        changed[4] ^= 1
        for data in (body[:-1], changed, body + body, body + b"\x00"):
            with self.assertRaises(Blocked):
                scale._readback(BytesIO(data), item)
        for raw in (FIRST, gzip.compress(FIRST)[:-1], body + b"\x00"):
            with self.assertRaises(Blocked):
                scale._readback(BytesIO(raw), replace(item, compressed=len(raw), encoded=digest(raw)))

    def test_partial_write_and_unsupported_encoding_stop(self):
        class Partial(BytesIO):
            def write(self, data):
                return super().write(data[:-1])

        item = approved(SID, FIRST)
        with self.assertRaisesRegex(Blocked, "incomplete staged write"):
            scale._write(Partial(), item, FIRST)
        with self.assertRaisesRegex(Blocked, "unsupported encoded"):
            scale._write(BytesIO(), replace(item, encoded=digest(b"other")), FIRST)

    def test_encoded_and_decoded_limits_are_independent(self):
        item = approved(SID, FIRST)
        with self.assertRaisesRegex(Blocked, "unsupported encoded size"):
            scale._sizes(replace(item, compressed=scale.LIMIT + 1))
        with self.assertRaisesRegex(Blocked, "unsupported decoded size"):
            scale._sizes(replace(item, size=scale.LIMIT + 1))
        with self.assertRaisesRegex(Blocked, "decoded bytes"):
            scale._readback(BytesIO(pack(FIRST)), replace(item, size=len(FIRST)-1))
        with self.assertRaisesRegex(Blocked, "incorrect decoded readback"):
            scale._readback(BytesIO(pack(FIRST)), replace(item, sha256=digest(b"other")))
