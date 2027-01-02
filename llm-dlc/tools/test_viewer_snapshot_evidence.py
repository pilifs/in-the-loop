"""Small pinned documents exercise the production projection and candidate join together."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from viewer_snapshot import snapshot_evidence as evidence
from viewer_snapshot.snapshot_inventory import Audit
from viewer_export import disclosure, ledger_reader, readers, wire
import review_findings


class Pin:
    def __init__(self, docs):
        self.blobs = {p: wire.canonical_bytes(d) if not isinstance(d, str) else d.encode()
                      for p, d in docs.items()}

    def read_many(self, paths):
        return {p: self.blobs[p] for p in paths if p in self.blobs}

    def list_paths(self, prefix):
        return sorted(p for p in self.blobs if p.startswith(prefix + "/"))

    def read_text(self, path):
        return self.blobs[path].decode() if path in self.blobs else None

    def first_added(self, _):
        return {p: "2026-12-02T01:02:03.000Z" if "/again/" in p else "2026-12-01T01:02:03.000Z"
                for p in self.blobs}


def collect(docs):
    audit = Audit()
    evidence.collect(Pin(docs), audit)
    return audit


PR = "verification/projects/acme/demo/7/"
EX = "examples/001-demo"
KEY = "pr:github.com/acme/demo#7"


def review(**fields):
    return dict(url="https://github.com/Acme/Demo/pull/7", state="reported",
                schema="project-pr-review/v1", revisions={"parent": "a" * 40, "fix": "b" * 40},
                claims=[{"id": "one", "statement": "Bounded", "sides": {}}]) | fields


class Evidence(unittest.TestCase):
    # guards: esc-285cfe8e936846ffb09d7052e969d74d
    def test_reassessment_answers_stay_with_their_own_review_and_side(self):
        # A stale answer copied forward during file traversal is visible only
        # when the earlier review is read first.
        self.check_reassessment(PR + "01-first")
        self.check_reassessment(PR + "first")

    def check_reassessment(self, first):
        later = PR + "again"
        date = "2026-12-01T01:02:03.000Z"
        old = dict(parent="a" * 40, fix="b" * 40)
        new = dict(parent="c" * 40, fix="d" * 40)
        matched = dict(kind=None, conclusion="matched")
        sibling = dict(id="q2", role="Intent", statement="Same", sides={
            "fix": dict(kind="formal proof", conclusion="established")})
        original = dict(id="q1", role="Intent", statement="Earlier", sides=dict(parent=matched, fix=matched))
        before = dict(path=first, summary="First", revisions=old, claims=[original, sibling])
        for recorded, expected in [
            (dict(parent=dict(outcome="matched"), fix=dict(outcome="matched")), dict(parent=matched, fix=matched)),
            (dict(parent=dict(outcome="matched"), fix=dict(outcome="open")),
             dict(parent=matched, fix=dict(kind=None, conclusion="open"))),
            (dict(parent=dict(outcome="matched")), dict(parent=matched)),
            # Neither the earlier match nor the parent may fill a fix that was withheld later.
            (dict(parent=dict(outcome="matched"), fix=dict(outcome="withheld at routing")),
             dict(parent=matched, fix=dict(kind=None, conclusion=None))),
        ]:
            claim = dict(id="q1", role="Intent", statement="Later", sides=recorded, verdict="established")
            docs = {
                first + "/review.json": review(summary="First", revisions=old, claims=[original, sibling]),
                later + "/review.json": review(summary="Later", revisions=new, claims=[claim, sibling]),
                PR + "runs/copy/review.json": review(claims=[claim]),
                PR + "draft/review.json": review(state="submitted", claims=[claim]),
                evidence.INDEX: {"examples": []},
            }
            after = dict(path=later, summary="Later", revisions=new, claims=[
                dict(id="q1", role="Intent", statement="Later", sides=expected), sibling])
            with self.subTest(source="snapshot", first=first, sides=recorded):
                row = collect(docs).rows["change", KEY]["data"]
                self.assertEqual(row["verifiedAt"], date)
                self.assertEqual(row["reviews"], [before, after])
                wire.validator().validate_element("change", row, forbid_dev_only=True)

            with self.subTest(source="affected change", first=first, sides=recorded):
                pin = Pin(docs)
                paths = [later + "/review.json"]
                self.assertIn("change", ledger_reader.classify_changed_paths(paths))
                affected = readers.affected_change_ids_from_paths(pin, paths)
                self.assertEqual(affected, {KEY})
                rows, coverage, notes = readers.read_changes(pin, only_change_ids=affected,
                                                            existing_verified_at={KEY: date})
                self.assertEqual((coverage, notes), ("complete", []))
                (key, row), = rows
                self.assertEqual((key, row["verifiedAt"]), (KEY, date))
                self.assertEqual(row["reviews"], [before, after])
                wire.validator().validate_element("change", row, forbid_dev_only=True)

    # guards: esc-32b96e4b6b3d4820b95ed5f0f2d0555f
    def test_an_update_orders_and_names_a_change_like_a_full_scan(self):
        # The later review's folder sorts first, so path order gives the earlier answer the last word.
        pin = Pin({PR + "first/review.json": review(summary="First"), PR + "again/review.json": review(summary="Later")})
        for stored in ("2026-11-30T01:02:03.000Z", "2026-12-01T01:02:03.000Z"):
            known = {KEY: stored}
            full, update = (readers.read_changes(pin, only_change_ids=only, existing_verified_at=known, include_dev_only=True)
                            for only in (None, {KEY}))
            with self.subTest(stored=stored):
                self.assertEqual(update, full)
                (_, row), = update[0]
                self.assertEqual(([r["summary"] for r in row["reviews"]], row["title"]), (["First", "Later"], "Later"))
                self.assertEqual([r["addedAt"][:10] for r in row["reviews"]], ["2026-12-01", "2026-12-02"])
                self.assertEqual(row["verifiedAt"], stored)

    # guards: esc-285cfe8e936846ffb09d7052e969d74d
    def test_only_recognized_side_outcomes_can_supply_an_absent_conclusion(self):
        cases = [
            (dict(conclusion=None, outcome="matched"), None),
            (dict(conclusion="open", outcome="matched"), "open"),
            (dict(conclusion="matched", outcome="open"), "matched"),
            (dict(status="qualified"), None),
            (dict(status="matched"), None),
            (dict(outcome="withheld at routing", finiteVerdict="established"), None),
            (dict(outcome="withheld at admission"), None),
            (dict(outcome="unrecognized"), None),
            (dict(outcome={"status": "matched"}), None),
            (dict(outcome=None), None),
        ]
        cases += [(dict(outcome=word), word) for word in (
            "matched", "unexpected difference", "matched on every replayed input", "refuted by original JVM",
            "observed only", "established", "refuted", "open")]
        claims = [dict(id=str(i), sides=dict(fix=dict(side, receipt="private.json", observed="detail")),
                       outcome="matched", verdict="established") for i, (side, _) in enumerate(cases)]
        pin = Pin({PR + "review.json": review(primaryOutcome="matched", claims=claims)})
        rows, coverage, notes = readers.read_changes(pin)
        # A note about an odd answer would mark the whole snapshot of changes as partial.
        self.assertEqual((coverage, notes), ("complete", []))
        projected = dict(rows)[KEY]["reviews"][0]
        self.assertNotIn("primaryOutcome", projected)
        self.assertEqual([claim["sides"] for claim in projected["claims"]],
                         [dict(fix=dict(kind=None, conclusion=answer)) for _, answer in cases])

    def test_reader_edit_alone_leaves_stored_changes_out_of_incremental_selection(self):
        pin = Pin({PR + "review.json": review(claims=[dict(id="q1", sides=dict(fix=dict(outcome="matched")))])})
        for source in ("llm-dlc/tools", "build/publication/viewer"):
            paths = [source + "/viewer_export/readers.py"]
            self.assertNotIn("change", ledger_reader.classify_changed_paths(paths))
            self.assertEqual(readers.affected_change_ids_from_paths(pin, paths), set())
        # A full reconciliation reads the change even if its ID is already in the store.
        rows, _, _ = readers.read_changes(pin, existing_verified_at={KEY: "2026-12-01T01:02:03.000Z"})
        self.assertEqual(dict(rows)[KEY]["reviews"][0]["claims"][0]["sides"]["fix"]["conclusion"], "matched")

    def test_reassessment_reads_only_the_selected_tree_and_rechecks_disclosure(self):
        view = dict(active=True, boundary="c" * 40, commit="d" * 40, paths={})
        inputs = readers.SourceInputs(repo_root=Path("fixture"), git_sha=view["boundary"])
        claim = dict(id="q1", sides=dict(parent=dict(outcome="matched"), fix=dict(outcome="withheld at routing")),
                     priorRoutingEvidence=dict(sides=dict(fix=dict(outcome="matched"))))
        pin = Pin({PR + "review.json": review(claims=[claim])})
        pin.sha = view["commit"]

        def selected_tree(repo, sha):
            self.assertEqual((repo, sha), (inputs.repo_root, view["commit"]))
            return pin

        with (mock.patch.object(readers, "GitPinned", selected_tree), mock.patch.object(disclosure, "current") as guard):
            guard.return_value.view.side_effect = [view, view, view, dict(view, active=False)]
            bundle = readers.read_pinned_bundle(inputs, types=["change"])
            self.assertEqual(bundle.git_sha, view["boundary"])
            row, = bundle.rows
            self.assertEqual(row["data"]["reviews"][0]["claims"][0]["sides"], {
                "parent": dict(kind=None, conclusion="matched"), "fix": dict(kind=None, conclusion=None)})
            with self.assertRaises(wire.AuthorityPausedError):
                readers.read_pinned_bundle(inputs, types=["change"])

    def test_same_upstream_keeps_assessments_and_counts_claim_once(self):
        docs = {
            PR + "first/review.json": review(assessment="initial"),
            PR + "again/review.json": review(assessment="follow-up"),
            evidence.INDEX: {"examples": [
                {"id": "001", "path": EX, "origin": "real-world",
                 "source": "https://github.com/acme/demo/pull/7", "verdictLabel": "3/3 predictions matched"},
                {"id": "002", "path": "examples/002", "origin": "real-world",
                 "verdictLabel": "1/4 predictions matched"}]},
            EX + "/example.json": {"id": "001", "publicComparison": "comparison.json"},
            EX + "/comparison.json": {"schema": "public-comparison/v1", "questions": [{"id": "q"}]},
            "examples/002/example.json": {"id": "002"},
        }
        audit = collect(docs)
        report = audit.details["evidence"]
        self.assertEqual([row["id"] for row in report["assessments"][KEY]], ["initial", "follow-up"])
        self.assertEqual(report["rawReviewClaims"], 2)
        self.assertEqual(report["distinctReviewClaims"], 1)
        self.assertEqual(report["legacyViewerClaims"], 5)
        self.assertEqual(report["comparisonQuestions"][EX + "/comparison.json"]["ids"], ["q"])
        self.assertEqual(audit.rows["change", "example:002"]["data"]["reviews"], [])
        self.assertEqual(audit.coverage["site-copy"], "unavailable")

    def test_bad_receipt_unindexed_evidence_and_unknown_review_are_audited(self):
        docs = {
            PR + "review.json": {**review(), "schema": "project-pr-review/v999"},
            evidence.INDEX: {"examples": [{"id": "001", "path": EX,
                "target": {"receipts": {"t": {"path": "receipt.json", "attempt": "a", "status": None}}}}]},
            EX + "/example.json": {"id": "001", "target": "missing.json"},
            EX + "/receipt.json": {"claim": {"id": "unbound"}},
            "examples/002/result.json": {"verdict": "verified"},
        }
        audit = collect(docs)
        report = audit.details["evidence"]
        self.assertEqual(audit.coverage["change"], "partial")
        self.assertEqual(report["orphanEvidence"], ["examples/002/result.json"])
        self.assertEqual(report["unsupported"], [PR + "review.json"])
        self.assertEqual(report["receiptClaimIds"], {})
        self.assertEqual(len(report["sidecarProblems"]), 2)
        self.assertNotIn(("change", KEY), audit.rows)

    def test_real_register_citation_stale_decision_orphan_and_draft(self):
        doc = review(questions=["Is this expected?", "What is the limit?", "When?"])
        cited, stale, pending = [r["id"] for r in review_findings.findings(doc)]
        orphan = "RC-1234567890"
        docs = {
            PR + "review.json": doc, evidence.INDEX: {"examples": []},
            evidence.candidates.DECISIONS: {"schema": "review-candidates/v1", "decisions": {
                stale: {"classification": "regression", "observedSha256": "0" * 64},
                orphan: {"classification": "artefact"}}},
            evidence.candidates.REGISTER_PAGE: f"### VF-065 old\n#### Entries\n**1. Item** {cited}\n"
                                              f"### VF-066 unrelated\n**2. Item** {pending}\n",
            evidence.COPY: {"copy": [{"page": "home", "slot": "main", "text": "[edit] [doc](url) [check]",
                                     "draft": True}]},
        }
        audit = collect(docs)
        report = audit.details["findings"]
        self.assertEqual(report["confirmed"], [])
        self.assertEqual(report["legacy"], [])
        self.assertEqual(report["publicHistory"], [])
        self.assertEqual(report["citationsWithoutClassification"], [cited])
        self.assertEqual(report["stale"], [stale])
        import finding_confirmation
        with mock.patch.object(finding_confirmation, "PUBLIC_HISTORY", frozenset([stale])):
            historical = collect(docs).rows["issue", stale]["data"]
            self.assertIsNotNone(historical["pr"])
            self.assertEqual((historical["statement"], historical["why"], historical["publicStatus"]), ("", None, "stale"))
        self.assertEqual(report["orphanDecisions"], [orphan])
        self.assertEqual(audit.rows["issue", pending]["data"]["publicStatus"], "candidate")
        self.assertNotIn(("site-copy", "home.main"), audit.rows)
        self.assertEqual(audit.details["siteCopy"]["drafts"], ["home.main"])
        self.assertEqual(audit.details["siteCopy"]["placeholders"], {"home.main": 2})

    def test_register_mentions_and_unrelated_assessments_cannot_promote_unreviewed_claims(self):
        doc = review()
        doc["claims"] = [dict(id="q" + str(i), role="Remaining defect", statement="Hidden pending statement",
                              sides={s: {"observed": s, "conclusion": "matched"} for s in ("parent", "fix")})
                         for i in range(6)]
        ids = [r["id"] for r in review_findings.findings(doc)]
        classes = ("intended", "regression", "left-in-place", "artefact", "question")
        decisions = {k: {"classification": v, "why": "legacy interpretation"} for k, v in zip(ids, classes)}
        docs = {PR + "review.json": doc, PR + "comparison.json": {"submittedAt": "2026-12-01"},
                evidence.candidates.DECISIONS: {"schema": "review-candidates/v1", "decisions": decisions},
                evidence.candidates.REGISTER_PAGE: "### VF-065 register\n#### Entries\n**1. Cases** " + " ".join(ids)}
        audit = collect(docs)
        self.assertEqual(audit.details["findings"]["legacy"], sorted(ids[1:3]))
        self.assertEqual(audit.details["findings"]["confirmed"], [])
        self.assertNotIn("Hidden pending", wire.canonical_json(audit.rows["issue", ids[-1]]))
        self.assertEqual(audit.rows["issue", ids[0]]["data"]["statement"], "")
        docs[PR + "narrow/review.json"] = review()
        docs[PR + "narrow/comparison.json"] = {"submittedAt": "2026-12-02"}
        fresh = collect(docs).details["findings"]
        self.assertEqual((fresh["confirmed"], fresh["legacy"], fresh["superseded"]), ([], [], sorted(ids)))

    def test_evidence_is_relative_to_its_owner_and_requires_a_pinned_regular_file(self):
        doc = review()
        base = PR + "assessments/new/"
        sides = doc["claims"][0]["sides"]
        doc["claims"][0].update(role="Remaining defect")
        for side in ("parent", "fix"):
            sides[side] = {"receipt": "../../runs/shared.json", "observed": side, "conclusion": "matched"}
        docs = {base + "review.json": doc, PR + "runs/shared.json": {"a": 1}}
        def links():
            rows, _, notes = readers.read_issues(Pin(docs))
            return rows[0][1]["links"]["evidence"], notes
        self.assertEqual(links(), (PR + "runs/shared.json", []))
        sides["fix"]["receipt"] = "verification/experiments/result.json"
        docs[sides["fix"]["receipt"]] = {"ok": True}
        self.assertEqual(links(), ("verification/experiments/result.json", []))
        for bad in ("runs/missing.json", "../../../../../.state/file.json", "/host/receipt.json",
                    "https://example.org/receipt.json"):
            sides["fix"]["receipt"] = bad
            link, notes = links()
            self.assertEqual(link, PR + "runs/shared.json")
            self.assertEqual(len(notes), 1)
        del docs[PR + "runs/shared.json"]
        self.assertIsNone(links()[0])
        # Missing receipt downgrades an assessment and clears its positive summary.
        from viewer_export import finding_records
        sample_row = {
            "id": review_findings.findings(doc)[0]["id"],
            "review": base + "review.json",
            "evidence": {"parent": "../../runs/shared.json", "fix": "../../runs/shared.json"},
            "role": "Remaining defect",
            "kind": "remaining-defect",
            "polarity": "matched-defect",
            "expected": {},
            "choice": "pending",
            "confirmation": {
                "title": "t", "summary": "Positive claim", "scope": "s", "date": "2026-12-14",
                "lastTested": "2026-12-13", "review": "reviewed", "interpretation": "breach",
                "surface": "public-api", "impact": "demonstrated", "origin": "introduced",
                "upstream": "unchecked", "action": "hold", "obligation": "o", "control": "c",
                "issues": [], "fixes": [], "public": True,
                "checks": [{"target": "merge", "result": "reproduced", "detail": "d", "evidence": PR + "runs/shared.json"}],
            },
            "decision": {"assessments": [{"proposal": {"date": "2026-12-14", "summary": "Positive claim", "public": True}}]},
        }
        primary, other = sample_row["id"], "RC-1234567890"
        members = [primary, other]
        sample_row["confirmation"].update(primary=primary, members=members)
        downgraded = finding_records.public_assessment(
            sample_row, {"parent": None, "fix": None}, set(members), finding_records.Inputs(), None
        )
        self.assertEqual(downgraded["status"], "unresolved")
        self.assertEqual(downgraded["review"], "needs-review")
        self.assertEqual(downgraded["summary"], "Evidence changed. The earlier decision needs review.")
        # Both public witnesses must still agree about their group. The viewer
        # can count the surviving witness even when the primary lost its evidence.
        receipts = dict.fromkeys(("parent", "fix"), PR + "runs/other.json")
        sibling = dict(sample_row, id=other, evidence=receipts)
        active = finding_records.public_assessment(sibling, receipts, set(members), finding_records.Inputs(), None)
        self.assertEqual(active["status"], "external")
        for result in (downgraded, active):
            self.assertEqual((result["primary"], result["members"]), (primary, members))
        # Actual removal takes precedence over retaining the primary alias.
        private = finding_records.public_assessment(sibling, receipts, {other}, finding_records.Inputs(), None)
        self.assertEqual((private["primary"], private["members"], private["status"]),
                         (other, [other], "unresolved"))
        self.assertNotIn(primary, wire.canonical_json(private))

    def test_prefix_collision_stops_ambiguous_identity(self):
        docs = {PR + suffix + "/review.json": {**review(), "url": "https://github.com/acme/demo/commit/"
                                               + "a" * 12 + suffix * 28} for suffix in ("b", "c")}
        with self.assertRaisesRegex(wire.CollisionError, "different revisions"):
            collect(docs)


if __name__ == "__main__":
    unittest.main()
