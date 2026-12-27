"""Q99. The only data here are invented and the reader opens only the supplied local bundle."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import session_parity_fixture as fixture
from factory.landing import session_parity as parity, session_work


class SessionParity(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve() / "bundle"
        self.docs, self.data = fixture.example()

    def rows(self, source):
        return self.docs[source]["batches"][0]["rows"]

    def audit(self, baseline=False):
        pin = fixture.write(self.root, self.docs, self.data)
        return parity.audit(self.root, pin, baseline=baseline)

    def test_inventory_before_the_receiver_exists(self):
        del self.docs["candidate"], self.docs["replacement"], self.docs["plan-replacement"]
        result = self.audit(baseline=True)
        self.assertEqual(result["status"], "baseline")
        expected = result["expected"]
        self.assertEqual((expected["occurrences"], expected["sessions"], expected["bindings"]), (13, 10, 3))
        self.assertEqual(expected["custody"], dict(verified=11, absent=1, excluded=1))
        self.assertEqual(expected["dispositions"], dict(public=3, withdrawn=2, pending=5, unpublished=1, withheld=1, resealed=1))
        self.assertEqual((expected["manifestOnlyWithdrawals"], expected["manifestOnlyOccurrences"]), (1, 4))
        self.assertEqual(expected["legacyWithoutCut"], 1)

    def test_equal_digests_and_segmented_delivery(self):
        result = self.audit()
        self.assertEqual(result["status"], "agrees")
        self.assertEqual(result["expectedStores"], dict(archive=6, private=5, legacy=3, replacement=3))
        self.assertEqual(result["stores"]["legacy"]["verified"], 3)
        receiver = result["stores"]["replacement"]
        self.assertEqual((receiver["parts"], receiver["verified"]), (4, 3))
        self.assertEqual(result["work"]["comparison"], "comparable")
        self.assertNotIn("alpha", json.dumps(result))

    def test_empty_store_is_a_measured_difference(self):
        fixture.empty_receiver(self.docs, self.data)
        result = self.audit()
        self.assertEqual(result["status"], "differs")
        self.assertEqual(result["differences"], {"replacement.missing-object": 4})

    def test_each_omission_stands_alone(self):
        # No loss from one client can be made up by another capture with the same bytes.
        rows = self.rows("candidate")
        for number, (selector, reason, count) in enumerate((
            ({"session": "old", "disposition": "withdrawn"}, "missing-decision", 1),
            ({"session": "mark", "disposition": "withdrawn"}, "missing-decision", 1),
            ({"kind": "helper"}, "missing-occurrence", 1),
            ({"kind": "uncommitted"}, "missing-occurrence", 1),
            ({"kind": "tail"}, "missing-occurrence", 1),
            ({"kind": "tool-output"}, "missing-occurrence", 1),
            ({"client": "agy"}, "missing-occurrence", 4),
            ({"source": "jobs"}, "missing-binding", 1),
        )):
            with self.subTest(selector=selector):
                self.root = self.root.parent / str(number)
                self.docs["candidate"] = fixture.journal([r for r in rows if not selector.items() <= r.items()])
                self.assertEqual(self.audit()["differences"], {reason: count})

    def test_extra_duplicate_invented_binding_and_changed_disposition(self):
        rows = self.rows("candidate")
        rows.extend([dict(rows[0], occurrence="other"), rows[1]])
        for row in rows:
            if row.get("occurrence") == "old":
                row.update(stream="invented", generation=0, cutId="d"*64)
            if row.get("disposition") == "unpublished":
                row.update(disposition="withdrawn")
        self.assertEqual(self.audit()["differences"], {"changed-occurrence": 1, "changed-decision": 1,
                                                      "extra-occurrence": 1, "duplicate-occurrence": 1})

    def test_losing_all_manifests_and_emptying_candidate_cannot_pass(self):
        for source in ("traces", "changes-traces", "llm-dlc-traces"):
            del self.docs[source]
        self.rows("candidate").clear()
        result = self.audit()
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("traces.missing", result["gaps"])
        self.assertEqual(result["differences"]["missing-occurrence"], 9)

    def test_a_missing_late_batch_or_workspace_invalidates_coverage(self):
        self.docs["facts"]["batches"].pop()
        self.docs["workspace-1"]["batches"].pop()
        del self.docs["workspace-0"]
        result = self.audit()
        self.assertIn("workspaces.missing", result["gaps"])
        self.assertIn("workspaces.invalid", result["gaps"])
        self.assertIn("facts.invalid", result["gaps"])

    def test_denials_hold_even_when_both_origins_are_wrong(self):
        self.rows("workspace-0").append(dict(session="alpha", sha256=fixture.digest(b"same bytes\n"), disposition="withdrawn"))
        result = self.audit()
        self.assertEqual(result["expected"]["dispositions"]["public"], 2)
        for key in ("legacy.forbidden-occurrence", "replacement.forbidden-occurrence", "conflicting-dispositions"):
            self.assertEqual(result["differences"][key], 1)

    def test_wrong_legacy_is_distinct_and_does_not_authorize_replacement(self):
        # The old store lists an actual denied object instead of a permitted one.
        denied = deepcopy(self.docs["private"]["pages"][3]["objects"][0])
        denied["receipt"].update(store="legacy", access="public")
        self.data["legacy", "mark"] = self.data["private", "mark"]
        del self.data["legacy", "alpha"]
        self.docs["legacy"]["pages"][0]["objects"][0] = denied
        self.docs["replacement"]["pages"][0]["objects"][0]["receipt"]["store"] = "legacy"
        result = self.audit()
        self.assertEqual(result["stores"]["legacy"]["objects"], 3)
        self.assertEqual(result["differences"], {"legacy.extra-object": 1, "legacy.missing-object": 1})
        self.assertEqual(result["gaps"], {"replacement.unverified-receipt": 1})

    def test_wrong_receipt_provenance_and_encoding(self):
        pages = self.docs["replacement"]["pages"]
        for page, change in zip(pages, [dict(source="cache"), dict(source="rehearsal"), dict(encoding="identity")]):
            page["objects"][0]["receipt"].update(change)
        result = self.audit()
        self.assertEqual(result["gaps"]["replacement.unverified-receipt"], 3)
        self.assertEqual(result["stores"]["replacement"]["verified"], 0)

    def test_swapping_in_denied_bytes_keeps_counts_but_fails(self):
        self.data["replacement", "alpha"] = self.data["private", "mark"]
        result = self.audit()
        self.assertEqual(result["stores"]["replacement"]["objects"], 4)
        self.assertEqual(result["gaps"], {"replacement.unverified-bytes": 1})

    def test_encoded_digest_agreement_still_needs_decoded_identity(self):
        for name in ("replacement", "legacy"):
            denied = b"wrong\n"
            spec = dict(sha256=fixture.digest(denied), bytes=len(denied))
            self.data[name, "alpha"] = denied
            obj = self.docs[name]["pages"][0]["objects"][0]
            obj.update(spec)
            obj["receipt"].update(spec, encoding="identity")
            plan = self.docs["plan-" + name]["items"][0]
            plan["encoding"] = "identity"
            plan["parts"][0].update(spec)
        self.assertEqual(self.audit()["gaps"], {"replacement.unverified-bytes": 1, "legacy.unverified-bytes": 1})

    def test_incomplete_listings_never_assert_absence(self):
        del self.docs["legacy"]["pages"][1]
        self.docs["replacement"]["pages"][1]["snapshot"] = "changed"
        self.docs["archive"]["reconciled"]["through"] -= 1
        self.docs["private"]["pages"][-1]["last"] = False
        result = self.audit()
        self.assertFalse(result["differences"])
        self.assertEqual(result["gaps"], {s + ".incomplete-listing": 1 for s in session_work.STORES})

    def test_duplicate_and_ambiguous_physical_objects(self):
        self.docs["private"]["pages"][0]["objects"] *= 2
        items = self.docs["plan-archive"]["items"]
        items[2]["parts"][0]["key"] = items[0]["parts"][0]["key"]
        self.data["replacement", "next-1"] = b"bad"
        result = self.audit()
        self.assertIn("private.duplicate-object", result["differences"])
        self.assertIn("archive.ambiguous-part", result["differences"])
        self.assertIn("replacement.unverified-bytes", result["gaps"])

    def test_local_only_and_safe_reasons(self):
        self.rows("jobs")[0]["file"] = "../sensitive-text"
        self.rows("providers")[1].pop("file")
        self.docs["replacement"]["pages"][0]["objects"][0]["file"] = "https://invalid.example/sensitive-text"
        result = self.audit()
        self.assertIn("unreadable", result["gaps"])
        self.assertIn("reference-only", result["gaps"])
        self.assertIn("replacement.unverified-file", result["gaps"])
        self.assertNotIn("sensitive-text", json.dumps(result))

    def test_input_pins_and_symlink_refusal(self):
        pin = fixture.write(self.root, self.docs, self.data)
        self.assertEqual(parity.audit(self.root, "0"*64)["status"], "incomplete")
        (self.root / "ordinary/alpha").unlink()
        (self.root / "ordinary/alpha").symlink_to("beta")
        (self.root / "fences.json").write_bytes(b"{}")
        result = parity.audit(self.root, pin)
        self.assertIn("fences.invalid", result["gaps"])
        self.assertIn("unreadable", result["gaps"])

    # guards: esc-8fdadc08e4cd4a08a05d7d4e4eb3f0f6
    def test_publication_then_withdrawal_replaces_the_earlier_fact(self):
        mark = self.docs["workspace-1"]["batches"][1]["rows"].pop()
        public = dict(mark, disposition="public")
        for n, (first, second, verdict) in enumerate(((public, mark, "agrees"), (mark, public, "differs"))):
            self.root = self.root.parent / str(n)
            batches = self.docs["facts"]["batches"]
            batches[0]["rows"][1:] = [first]
            batches[1]["rows"][1:] = [second]
            result = self.audit()
            self.assertEqual(result["status"], verdict)
            self.assertEqual(result["expected"]["dispositions"]["withdrawn"], 2)
            self.assertEqual(result["differences"].get("conflicting-dispositions", 0), n)

    # guards: esc-22967c24780341b9a1e12c070771dafe
    def test_conflicting_successors_never_lift_an_archive_denial(self):
        original = self.rows("attempts")[0]
        for source, successor in (("ledger", "a"*64), ("tags", "b"*64)):
            self.rows(source).append(dict(original, disposition="resealed", successor=successor))
        for n, disposition in enumerate(("withdrawn", "withheld")):
            self.root = self.root.parent / str(n)
            self.rows("facts")[1:] = [dict(original, disposition=disposition)]
            result = self.audit()
            self.assertEqual(result["expectedStores"]["archive"], 5)
            self.assertEqual(result["gaps"]["unresolved-publication"], 1)
            self.assertEqual(result["differences"]["conflicting-dispositions"], 1)
            self.assertEqual(result["expected"]["dispositions"][disposition], 3 - n)

    # guards: esc-76901d031f064e56a79cbe9693d75dba
    def test_different_store_workloads_are_incomparable_without_client_data(self):
        side = dict(inputs="a"*64, stores={"private": dict(classA=3)})
        work = dict(baseline=side, candidate=dict(side, inputs="b"*64))
        self.assertEqual(session_work.measure(work, {"codex"}, self.fail)["comparison"], "incomparable")
        del work["candidate"]["inputs"]
        self.assertEqual(session_work.measure(work, {"codex"}, self.fail)["comparison"], "unknown")

    def test_restricted_twin_needs_a_distinct_public_binding(self):
        beta = self.rows("changes-traces")[0]
        self.data["restricted", "twin"] = self.data["ordinary", "beta"]
        self.rows("raw").append(dict(beta, occurrence="twin", cutId="d"*64, stream="raw", access="restricted",
                                    file="twin"))
        del self.rows("raw")[-1]["address"]
        result = self.audit()
        self.assertEqual(result["gaps"]["public-without-eligible-bytes"], 1)
        self.assertEqual(result["expectedStores"]["replacement"], 2)

    def test_work_units_links_and_unknowns(self):
        disk = dict(device=1, inode=7, blocks=8)
        client = dict(files=[disk, disk], gzipPasses=2, sourceBytes={"modelled": 20})
        side = dict(inputs="a"*64, clients={"codex": client, "agy": client},
                    stores={"archive": dict(classA=1, classB=2, temporaryBytes=4)})
        work = dict(baseline=side, candidate=deepcopy(side))
        result = session_work.measure(work, {"codex", "agy"}, self.fail)
        self.assertEqual(result["baseline"]["physicalBlocks"]["value"], 8)
        self.assertEqual(result["baseline"]["stores"]["archive"]["classB"]["value"], 2)
        self.assertEqual(result["candidate"]["clients"]["agy"]["sourceBytes"]["basis"], "modelled")
        self.assertEqual(result["candidate"]["clients"]["agy"]["queueLagMs"]["basis"], "unknown")
        work["candidate"]["inputs"] = "b"*64
        self.assertEqual(session_work.measure(work, {"codex", "agy"}, self.fail)["comparison"], "incomparable")
