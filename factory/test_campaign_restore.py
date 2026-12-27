"""Only disposable repositories and invented records. A restore receives bytes and an independent pin."""
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import LINE, WriterError, encoded, key
from factory.landing.campaign_line import ref
from factory.rules import campaign_restore
from factory.services import campaign_restore as cold, campaign_restore_lab as lab, writer_recovery
from cost_tier import cost


def ordinary(repo):
    return writer_recovery.refs(SimpleNamespace(call=lambda *args: cold._git(repo, *args)))


def reseal(doc):
    """Also exercise inner checks when a copied set is incomplete *before* its digest is saved."""
    raw = encoded(doc).encode()
    return raw, sha256(raw).hexdigest()


class Decisions(unittest.TestCase):
    def test_no_receipt_is_not_permission_to_resend(self):
        a, b = key("a"), key("b")
        observed = [dict(trial=b, id=key("receipt"))]
        self.assertEqual(campaign_restore.reconcile([a, a], observed),
                         {a: dict(receipt=None, state="needs reconciliation", retry=False)})

    def test_duplicate_effect_cannot_be_hidden_by_a_later_receipt(self):
        trial = key("trial")
        with self.assertRaisesRegex(Problem, "duplicate"):
            campaign_restore.reconcile([trial], [dict(trial=trial, id=key(n)) for n in (1, 2)])


@cost("tool")
@unittest.skipUnless(shutil.which("itl") and shutil.which("jj"), "needs the local ITL and jj clients")
class Cold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One throwaway source. Keep only inert facts for comparison after the source is gone.
        cls.enterClassContext(patch.object(tempfile, "tempdir", None))
        with lab.source() as work:
            cls.origin = work.root.parent
            cls.line = work.base
            cls.refs = cold._refs(work.root, lab.NAME)
            cls.prefix = cold._cut(work, lab.NAME)
            cls.evidence = cold._bodies(work, cls.prefix)
            cls.objects = cold._objects(work.root, cls.refs)
            cls.authority = ordinary(work.root)
            # An intact pack containing only the ordinary line must be insufficient.
            cls.canonical = subprocess.run(["git", "pack-objects", "--stdout", "--revs"],
                input=(work.base + "\n").encode(), cwd=work.root, env=work.env,
                capture_output=True, check=True, timeout=5).stdout
            cls.copy = cold.capture(work, lab.NAME)
            cls.unchanged = (cls.refs == cold._refs(work.root, lab.NAME)
                             and cls.prefix == cold._cut(work, lab.NAME)
                             and cls.evidence == cold._bodies(work, cls.prefix)
                             and cls.authority == ordinary(work.root)
                             and (work.homes / "Birch-W/unfinished").read_text() == "uncommitted, excluded\n")

            # Keep the damaged ref local to this one failed capture.
            seat_ref = ref(lab.NAME, "seats")
            oid = cls.refs[seat_ref]
            seats = json.loads(cold._git(work.root, "cat-file", "blob", oid))
            del seats["workspaces"]["Birch-W"]
            incomplete = cold._git(work.root, "hash-object", "-w", "--stdin",
                                   data=encoded(seats).encode()).decode().strip()
            cold._git(work.root, "update-ref", seat_ref, incomplete, oid)
            try:
                cls.incomplete = cls.refusal(work)
            finally:
                cold._git(work.root, "update-ref", seat_ref, oid, incomplete)

            # A real hold lands between the opening check and the last read. Neither a
            # mixed capture nor the earlier consistent backup can stand in for this cut.
            git = cold._git

            def race(repo, command, *args, **kwargs):
                value = git(repo, command, *args, **kwargs)
                if command == "pack-objects":
                    desk = lab.Integration(work, lab.NAME).branch.campaigns
                    desk.change(lab.DESK, lab.NAME, cls.prefix["tips"][0]["value"], 1,
                                "hold", key("later"), item=key("later hold"))
                return value

            def wrong_parents(repo, command, *args, **kwargs):
                if command == "rev-list" and "--parents" in args:
                    return b""
                return git(repo, command, *args, **kwargs)

            with patch.object(cold, "_git", wrong_parents):
                cls.parents = cls.refusal(work)
            with patch.object(cold, "_git", race):
                cls.race = cls.refusal(work)
            cls.later = cold.capture(work, lab.NAME)
        cls.temporary_after_source = tempfile.tempdir
        cls.doc = json.loads(cls.copy.data)
        cls.first = cls.enterClassContext(cold.restore(cls.copy.data, cls.copy.pin))
        cls.again = cls.enterClassContext(cold.restore(cls.copy.data, cls.copy.pin))
        cls.newest = cls.enterClassContext(cold.restore(cls.later.data, cls.later.pin))

    @staticmethod
    def refusal(work):
        try:
            cold.capture(work, lab.NAME)
        except Problem as exc:
            return str(exc)
        return None

    # guards: esc-a98603701d9e4b94a445a15f230166af
    @cost("tool")
    def test_another_temporary_folder_after_source(self):
        self.assertIsNone(self.temporary_after_source)
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(Path(folder).is_dir())
            self.assertNotIn(self.origin, Path(folder).parents)

    # guards: esc-22ffddf2d7b54c178b9d8086f96df090
    @cost("tool")
    def test_capture_needs_all_retained_seats(self):
        self.assertEqual(self.incomplete, "workspace reservation evidence missing")
        self.assertEqual(self.later.pin, sha256(self.later.data).hexdigest())

    # guards: esc-22ffddf2d7b54c178b9d8086f96df090
    @cost("tool")
    def test_capture_needs_trial_parents(self):
        self.assertEqual(self.parents, "trial has different parents")
        self.assertEqual(self.again[1]["branch"], self.first[1]["branch"])

    def broken(self, change, reason):
        doc = deepcopy(self.doc)
        change(doc)
        with self.assertRaisesRegex(Problem, reason):
            with cold.restore(*reseal(doc)):
                self.fail("an incomplete copy became available")

    @cost("tool")
    def test_source_unchanged_and_original_writer_scope(self):
        self.assertTrue(self.unchanged)
        self.assertEqual(self.authority, {LINE: self.line})

    @cost("tool")
    def test_no_access_to_old_checkout_or_fallback_to_line(self):
        self.assertFalse(self.origin.exists())
        top, view, size = self.first
        repo = top / "repository"
        self.assertLess(size, cold.MAX_COPY)
        self.assertFalse((repo / "objects/info/alternates").exists())
        self.assertFalse(cold._git(repo, "remote"))
        self.assertEqual(ordinary(repo), {})
        self.assertEqual(cold._refs(repo, lab.NAME), self.refs)
        self.assertEqual(cold._objects(repo, self.refs), self.objects)
        head = view["branch"]["head"]
        self.assertNotEqual(head, self.line)
        self.assertEqual(head, self.refs[ref(lab.NAME)])
        rejected, = view["branch"]["kept"]
        self.assertEqual(self.refs[ref(lab.NAME, "pins/" + rejected)], rejected)
        history = cold._git(repo, "rev-list", head).decode().splitlines()
        self.assertIn(self.line, history)
        self.assertNotIn(rejected, history)
        self.assertNotIn(view["trials"][-1]["candidate"], history)
        self.assertIn(view["trials"][0]["source"], history)

    @cost("tool")
    def test_campaign_cannot_restore_the_writer(self):
        top, _, _ = self.first
        with self.assertRaisesRegex(WriterError, "missing writer backup"):
            writer_recovery.restore(None, top)

    @cost("tool")
    def test_exact_prefix_reports_and_custody_without_live_state(self):
        top, view, _ = self.first
        self.assertEqual(json.loads((top / "journal.json").read_bytes()), self.prefix)
        self.assertEqual({p.name: p.read_bytes() for p in (top / "evidence").iterdir()}, self.evidence)
        self.assertEqual({p.name for p in top.iterdir()},
                         {"repository", "journal.json", "evidence", "inventory.json"})
        self.assertEqual(json.loads((top / "inventory.json").read_bytes()), view)
        self.assertTrue(view["paused"])
        self.assertFalse(view["eligible"])
        self.assertEqual(view["editsOutsideBackup"], ["Birch-W"])
        self.assertIn(key("hold"), view["referenceOnly"])
        self.assertEqual(view["membership"]["holds"], [key("held")])
        self.assertEqual(view["membership"]["retained"], ["Ash", "Birch"])
        self.assertEqual(view["membership"]["members"], self.prefix["rows"][8]["event"]["data"]["members"])

    @cost("tool")
    def test_superseded_review_and_exact_held_correction(self):
        _, _, view = cold.verify(self.copy.data, self.copy.pin)
        reviews = [d for d in view["documents"].values() if d["action"] == "review"]
        self.assertEqual([r["positive"] for r in reviews], [False, True, True])
        self.assertEqual(reviews[0]["item"], reviews[1]["item"])
        self.assertEqual(reviews[0]["revision"], view["branch"]["kept"][0])
        self.assertNotEqual(reviews[0]["revision"], reviews[1]["revision"])
        passed, failed = view["trials"]
        self.assertEqual(passed["checks"]["named"], {lab.CARD: "passed", "whole": "passed"})
        self.assertEqual(failed["checks"]["named"], {lab.CARD: "passed", lab.COVER: "failed", "whole": "passed"})
        self.assertEqual(view["queue"]["required"], {t: key(["check", t]) for t in [lab.CARD, lab.COVER]})
        held = view["queue"]["tasks"][lab.COVER]["held"]
        self.assertEqual(held["work"], reviews[-1]["work"])
        self.assertEqual(held["work"]["team"], "Birch")
        self.assertEqual(len(held["corrections"]), 1)
        self.assertEqual(view["membership"]["outstanding"][held["work"]["item"]], "Birch")

    @cost("tool")
    def test_lost_reply_recovers_the_one_receipt_on_repeated_restore(self):
        self.assertNotEqual(self.first[0], self.again[0])
        for _, view, _ in (self.first, self.again):
            advance, = [d for d in view["documents"].values() if d["action"] == "advance"]
            self.assertEqual(view["effects"], {advance["trial"]: dict(
                state="recorded", receipt=advance["id"], retry=False)})
            self.assertEqual(view["queue"]["included"], [advance["receipt"]])

    @cost("tool")
    def test_capture_refuses_a_hold_during_packing(self):
        self.assertEqual(self.race, "campaign changed during capture")

    @cost("tool")
    def test_an_older_complete_copy_cannot_hide_the_later_hold(self):
        with self.assertRaisesRegex(Problem, "older"):
            cold.verify(self.copy.data, self.later.pin)
        _, view, _ = self.newest
        self.assertEqual(set(view["membership"]["holds"]), {key("held"), key("later hold")})

    @cost("tool")
    def test_missing_head_never_uses_canonical(self):
        self.broken(lambda d: d["refs"].pop(ref(lab.NAME)), "private refs")

    @cost("tool")
    def test_missing_unmerged_pin(self):
        rejected = next(r for r in self.refs if "/pins/" in r and self.refs[r] != self.refs[ref(lab.NAME)])
        self.broken(lambda d: d["refs"].pop(rejected), "private refs")

    @cost("tool")
    def test_mismatched_head_even_with_all_objects(self):
        self.broken(lambda d: d["refs"].update({ref(lab.NAME): self.line}), "private refs")

    @cost("tool")
    def test_missing_trial_pin(self):
        self.broken(lambda d: d["refs"].pop(next(r for r in self.refs if "/trials/" in r)), "private refs")

    @cost("tool")
    def test_missing_review_document(self):
        body = next(r["event"]["data"]["document"] for r in self.prefix["rows"]
                    if r["event"]["data"].get("action") == "review" and "document" in r["event"]["data"])
        self.broken(lambda d: d["evidence"].pop(body), "evidence")

    @cost("tool")
    def test_damaged_report_body(self):
        body = next(r["event"]["data"]["digest"] for r in self.prefix["rows"] if "report" in r["event"]["data"])
        self.broken(lambda d: d["evidence"].update({body: "YWJj"}), "evidence")

    @cost("tool")
    def test_missing_tail(self):
        self.broken(lambda d: d["cut"]["rows"].pop(), "journal prefix")

    @cost("tool")
    def test_tail_shortened_even_with_an_adjusted_count(self):
        def truncate(doc):
            doc["cut"]["rows"].pop()
            doc["cut"]["seq"] -= 1
        self.broken(truncate, "journal tail")

    @cost("tool")
    def test_missing_git_object(self):
        self.broken(lambda d: d["objects"].pop(self.line), "unretained child revision")

    @cost("tool")
    def test_ordinary_objects_alone_cannot_replace_the_private_history(self):
        self.broken(lambda d: d.update(pack=base64.b64encode(self.canonical).decode()), "Git objects")

    @cost("tool")
    def test_truncated_object_pack(self):
        self.broken(lambda d: d.update(pack=base64.b64encode(b"PACK").decode()), "Git objects")

    @cost("tool")
    def test_oversize_copy(self):
        with self.assertRaisesRegex(Problem, "damaged"):
            cold.verify(bytes(cold.MAX_COPY + 1), self.copy.pin)
