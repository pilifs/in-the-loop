"""Native Q101 objects, older Q99 scope and both isolated Q105 destinations."""
from dataclasses import replace
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.landing import session_stores
from factory.services import session_archive, session_events, session_journal, session_other_stores as other
from factory.services import session_store_parity as parity
from factory.services.session_archive_store import digest, encode, rehearsal
from factory.services.session_store_plan import Plan
from factory.session_store_fixture import A, B, C, CUTOFF, LAYOUT, origins, originals, ref, trial
from cost_tier import cost


class Native(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(scratch("native-parity-")))
        self.enterContext(patch.dict(os.environ, session_journal._environment(folder), clear=True))
        self.t = self.enterContext(trial(lost=True))
        self.root = self.t.origin._bucket.root
        self.plan = Plan(self.t.history, self.t.pin)

    def path(self, kind, index):
        req = self.t.requests[index]
        return self.root / self.plan.links[req][0 if kind == "cuts" else 1]

    def start(self, **options):
        t = self.t
        return parity.Comparison(t.history, t.pin, t.directory, t.current, **options)

    def test_read_actual_parts_once_and_resume_after_lost_reply(self):
        t, reads = self.t, []
        self.assertTrue(t.lost)
        original = t.directory.read

        def count(name, stamp):
            reads.append(name)
            return original(name, stamp)
        with patch.object(t.directory, "read", count):
            first = self.start()
            self.assertEqual(first.advance(2)["status"], "progress")
            saved = first.checkpoint()
            resumed = self.start(resume=saved.document, resume_pin=saved.pin)
            summary = resumed.report()
            while not summary["progress"]["done"]:
                summary = resumed.advance(2)
        self.assertEqual(summary["status"], "verified")
        self.assertEqual(summary["logical"], dict(expected=4, verified=4, denied=0))
        self.assertEqual(len(reads), len(set(reads)))
        self.assertEqual((len(reads), sum(k.startswith("parts-") for k in reads)), (13, 3))
        self.assertEqual(summary["physical"]["verifiedPointers"], 2)
        self.assertEqual(resumed.outcomes, dict.fromkeys(t.requests, "verified"))
        self.assertFalse(any(name in json.dumps(summary) for name in (*reads, *t.requests)))
        # Independent cross-check of the observer. The production reader is never its input.
        reader = session_archive.Reader(LAYOUT, t.origin, t.origin.reader, t.current)
        for req, body in zip(t.requests, (A, A+B, A, C), strict=True):
            out = BytesIO()
            reader.restore(req, out)
            self.assertEqual(out.getvalue(), body)

    def test_missing_shared_part_affects_only_versions_using_it(self):
        part = self.root / self.plan.parts[self.t.requests[0]][0]
        part.unlink()
        states = {}
        result = self.t.compare(outcomes=states)
        self.assertEqual(result["differences"]["missing-parts"], 1)
        self.assertEqual([states[r] for r in self.t.requests], ["unverified-chain"]*3 + ["verified"])
        part.write_bytes(b"Z\n")
        damaged = self.t.compare()
        self.assertEqual(damaged["differences"]["wrong-parts"], 1)
        self.assertEqual(damaged["logical"]["verified"], 1)

    def test_overlapping_offset_wrong_generation_and_wrong_parent(self):
        p = self.path("cuts", 1)
        source = p.read_bytes()
        for field in ("offset", "generation", "parent", "encoding"):
            doc = json.loads(source)
            if field == "offset":
                doc["parts"][0]["offset"] = len(A) - 1
            elif field == "generation":
                doc["occurrence"]["generation"] += 1
            elif field == "parent":
                doc["parent"]["request"] = self.t.requests[2]
            else:
                doc["target"]["encoding"] = "protected"
            p.write_bytes(encode(doc))
            result = self.t.compare()
            self.assertEqual(result["differences"]["wrong-cuts"], 1)
            self.assertEqual(result["logical"]["verified"], 3)

    def test_swapped_receipt_and_pointer_without_receipt(self):
        self.path("receipts", 0).write_bytes(self.path("receipts", 2).read_bytes())
        self.path("receipts", 3).unlink()
        result = self.t.compare()
        self.assertEqual(result["logical"]["verified"], 1)
        self.assertEqual(result["physical"]["verifiedPointers"], 2)
        self.assertEqual(result["differences"], {"wrong-receipts": 1, "missing-receipts": 1})
        self.assertEqual(result["status"], "incomplete")

    def test_stale_pointer_even_with_a_consistent_version_token(self):
        key = self.plan.key("current", [ref(10), "rendered"])
        p = self.root / key
        doc = json.loads(p.read_bytes())
        self.assertEqual(doc["generation"], 3)
        doc["generation"] = 2  # This is the source generation, not the pointer generation.
        p.write_bytes(encode(doc))
        self.t.origin._versions[key] = digest(p.read_bytes())
        report = self.t.compare()
        self.assertEqual(report["differences"], {"wrong-current": 1})
        self.assertEqual(report["logical"]["verified"], 4)
        self.assertEqual(report["status"], "differs")

    # guards: esc-885b974c386a4c9ba03833459900c61c
    def test_incomplete_git_evidence_cannot_shrink_the_plan(self):
        t = self.t
        rows = list(t.view.events.values())
        extra = "f"*40
        for revision in (extra, t.history.commits[0]):
            for kind, data in (
                ("CutGitObserved", dict(outcome="accepted", landing=revision, line=revision)),
                ("CutBindingPrepared", dict(change=ref(930), pins=[
                    dict(cut=t.versions[0].cut, activity=ref(931), authors=[], basis="unknown")])),
            ):
                with self.subTest(revision=revision, kind=kind):
                    t.view = session_events.replay(t.history.repo, rows)
                    t.emit(950, kind, attempt=ref(951), revision=revision, **data)
                    prefix = session_journal.Prefix("test", len(t.view.events), t.view)
                    commits = t.history.commits if revision in t.history.commits else (*t.history.commits, revision)
                    selected = replace(t.history, commits=commits, event_head=prefix.head, prefix=prefix.export())
                    result = parity.compare(selected, selected.pin(), t.directory, t.current)
                    self.assertEqual(result["status"], "incomplete")

    # guards: esc-51c0a89837a14010b1e3f55f5e295472
    def test_empty_directory_resumes_before_the_first_page(self):
        t = self.t
        with rehearsal(LAYOUT) as empty:
            directory = parity.Directory(empty, empty.reader)
            saved = parity.Comparison(t.history, t.pin, directory, t.current).checkpoint()
            resumed = parity.Comparison(t.history, t.pin, directory, t.current,
                                        resume=saved.document, resume_pin=saved.pin)
            self.assertEqual(resumed.report()["status"], "progress")
            result = resumed.advance(1)
            self.assertEqual(result, parity.compare(t.history, t.pin, directory, t.current))
            self.assertEqual(result["differences"]["missing-receipts"], 4)
            self.assertEqual(result["logical"]["verified"], 0)
            self.assertNotEqual(result["status"], "verified")

    # guards: esc-0548846e9d424327b7cf8720f2e7a8f7
    def test_pending_and_invalidated_events_do_not_grant_readback(self):
        with trial(pending=True) as pending:
            result = pending.compare()
            self.assertEqual(result["gaps"]["pending-verification"], 1)
            self.assertEqual(result["logical"]["verified"], 3)
        modified = self.t.history
        versions = list(modified.versions)
        versions[2] = replace(versions[2], receipt=versions[0].receipt)
        stale = replace(modified, versions=tuple(versions))
        report = parity.compare(stale, stale.pin(), self.t.directory, self.t.current)
        self.assertEqual(report["gaps"]["stale-receipt"], 1)
        self.t.emit(850, "CutCorrected", receipt=self.t.versions[0].receipt, reason="invalid-proof")
        report = self.t.compare()
        self.assertEqual(report["logical"]["verified"], 3)
        self.assertEqual(report["gaps"], {"stale-receipt": 1})

    def test_scope_of_cut_and_digest_denial(self):
        t = self.t
        t.withdraw(0)
        states = {}
        result = t.compare(outcomes=states)
        self.assertEqual(result["logical"]["denied"], 1)
        self.assertEqual(states[t.requests[2]], "verified")
        t.legacy_closed.add(digest(A))
        result = t.compare(outcomes=states)
        self.assertEqual(result["differences"]["digest-closed"], 2)
        self.assertEqual(states[t.requests[2]], "digest-closed")
        self.assertEqual(states[t.requests[3]], "verified")

    def test_late_denial_and_missing_classification(self):
        t = self.t
        scan = self.start()
        scan.advance(2)
        t.withdraw(1)
        self.assertEqual(scan.advance(2)["gaps"], {"decision-changed": 1})
        self.assertFalse(scan.outcomes)
        t.classes.clear()
        self.assertEqual(t.compare()["status"], "incomplete")

    def test_changed_or_incomplete_inventory_cannot_assert_absence(self):
        t = self.t
        scan = self.start()
        scan.advance(3)
        with patch.object(t.directory, "page", return_value=([], True)):
            result = scan.advance(3)
        self.assertFalse(result["differences"])
        self.assertEqual(result["gaps"], {"incomplete-listing": 1})
        t.origin.listed = False
        self.assertEqual(t.compare()["status"], "incomplete")
        t.origin.listed = True
        scan = self.start()
        scan.advance(3)
        saved = scan.checkpoint()
        (self.root / ".interrupted").write_bytes(b"partial")
        self.assertEqual(scan.advance(3)["status"], "incomplete")
        self.assertEqual(self.start(resume=saved.document, resume_pin=saved.pin).report()["status"], "incomplete")
        self.assertEqual(t.compare()["differences"], {"extra-object": 1})

    def test_untrusted_checkpoint_or_incomplete_history(self):
        t = self.t
        scan = self.start()
        scan.advance(2)
        saved = scan.checkpoint()
        self.assertEqual(self.start(resume=saved.document[:-1], resume_pin=saved.pin).report()["status"], "incomplete")
        h = t.history
        for replacement in (dict(versions=()), dict(versions=h.versions[1:]), dict(protection=h.protection[:-1]),
                            dict(pointers=()), dict(location=replace(h.location, generation=2))):
            changed = replace(h, **replacement)
            self.assertEqual(parity.compare(changed, changed.pin(), t.directory, t.current)["status"], "incomplete")
        self.assertEqual(parity.compare(h, "0"*64, t.directory, t.current)["status"], "incomplete")


class Compatibility(unittest.TestCase):
    def test_q99_part_identity_excludes_whole_digest_but_preserves_physical_scope(self):
        parts = [dict(key=k, sha256=digest(data), bytes=len(data)) for k, data in (("a", A), ("b", B))]
        flat = dict(store="archive", cutoff=CUTOFF)
        allowed = {k: dict(occurrence=k, sha256=digest(body), bytes=len(body), access="ordinary",
                           cutId=None, stream=k, generation=1) for k, body in (("one", A), ("two", A+B))}
        items = [dict(row, parts=parts[:n], encoding="identity") for n, row in enumerate(allowed.values(), 1)]
        objects = [dict(p, file=p["key"], receipt=dict(p, generation=1, source="origin", store="archive",
                                                       access="ordinary", encoding="identity")) for p in parts]
        listing = dict(flat, snapshot="fixed", source="origin", pages=[
            dict(page=1, snapshot="fixed", last=True, objects=objects)],
            reconciled=dict(snapshot="fixed", through=CUTOFF, objects=2))
        issues = []

        def check():
            return session_stores.check_store("archive", CUTOFF, allowed, dict(flat, items=items), listing,
                                              lambda key: BytesIO({"a": A, "b": B}[key]), issues.append)
        self.assertEqual(check()["verified"], 2)
        self.assertFalse(issues)
        items[1]["parts"] = [dict(parts[0], sha256=digest(C)), parts[1]]
        self.assertEqual(check()["verified"], 0)
        self.assertIn("ambiguous-part", issues)

    def test_scope_must_account_for_mixed_originals(self):
        with scratch("parity-originals-") as area:
            bundle, expected, unrelated = originals(Path(area) / "bundle")
            old = ("archive", CUTOFF, 1, bundle, expected["archive"])
            job = Path(area) / "bundle/archive/other"
            prior = job.read_bytes()
            good = other.original(*old, unrelated, observed_generation=1)
            self.assertEqual((good["status"], good["excluded"]), ("verified", 1))
            self.assertEqual(job.read_bytes(), prior)
            self.assertEqual(other.original(*old, None, observed_generation=1)["status"], "incomplete")
            self.assertEqual(other.original(*old, {}, observed_generation=1)["status"], "differs")
            self.assertEqual(other.original(*old, unrelated, observed_generation=2)["status"], "incomplete")
            self.assertEqual(other.original("private", CUTOFF, 1, bundle, expected["private"], {},
                                            observed_generation=1)["status"], "verified")

    @cost("tool")
    def test_public_dissemination_and_private_readback_are_independent(self):
        root = Path(self.enterContext(scratch("store-origins-")))
        env = session_journal._environment(root)
        env["PATH"] += os.pathsep + str(Path(shutil.which("node")).parent)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        script = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        self.assertEqual(json.loads(subprocess.check_output(
            [sys.executable, str(script), "list", "--offline", "--json"], cwd=root, timeout=5)), [])
        delivery, members, data = origins()
        with trial() as t:
            def reports():
                reports = {r: other.public(r, CUTOFF, 1, delivery, members, data) for r in ("legacy", "replacement")}
                reports["sessions"] = t.compare()
                return parity.report(CUTOFF, reports)["destinations"]

            good = reports()
            self.assertEqual(good["legacy"]["served"], 2)
            self.assertEqual((good["replacement"]["served"], good["replacement"]["staged"]), (0, 2))
            self.assertEqual(good["archive"]["status"], "incomplete")
            replacement = delivery.origins["replacement"]
            part = replacement.objects[members[1].item.key][-1]
            before = replacement.work.copy()
            with patch.dict(replacement.parts, {part: b"damaged"}):
                result = reports()
                self.assertEqual(result["replacement"]["status"], "differs")
                self.assertEqual(result["replacement"]["logical"]["verified"], 1)
                self.assertEqual(replacement.work, before)
                self.assertEqual(result["legacy"]["status"], "verified")
                self.assertEqual(result["sessions"]["status"], "verified")
            t.origin.listed = False
            inverse = reports()
            self.assertEqual(inverse["sessions"]["status"], "incomplete")
            self.assertEqual(inverse["replacement"]["status"], "verified")
            self.assertEqual(other.public("replacement", CUTOFF, 2, delivery, members, data)["status"], "incomplete")
            self.assertEqual(other.public("legacy", CUTOFF, 1, delivery, [], data)["status"], "incomplete")
            delivery.denied[members[0].item.key] = "withdrawn"
            self.assertNotEqual(reports()["legacy"]["status"], "verified")
