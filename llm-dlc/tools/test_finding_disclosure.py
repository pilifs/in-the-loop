"""Small, isolated publication checks with the real finding selector and proposal validator."""
from __future__ import annotations

import copy
import contextlib
import io
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import sys

import finding_decisions
import finding_disclosure as disclosure
import finding_workflow
import project_pr
import project_review
import review_candidates
import review_findings
import review_preparation
import test_review_findings as claims
from project_evidence import load, write
from test_finding_confirmation import proposal

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def example(root, refuted=False, marker="fixture", pr=7):
    """Synthetic observations, with the same frozen receipts, bindings and renderer as the writer."""
    pair = {"url": f"https://github.com/acme/widgets/pull/{pr}", "kind": "landed",
            "before": claims.PARENT, "after": claims.FIX, "entry": f"fixture-{pr}",
            "submittedAt": "2026-12-07T00:00:00Z"}
    case = project_pr.folder(pair)
    job = f"20261207-000000-fixture-{pr}"
    member = Path("runs", job, "observations.json")
    review = claims.review(*copy.deepcopy([claims.REGRESSED if refuted else claims.INTENT, claims.CONTROL]))
    review.update(url=pair["url"], summary=marker)
    for claim in review["claims"]:
        for side in claim["sides"].values():
            side["receipt"] = str(member)
    review["claims"][0]["control"] = "q3"
    review["findings"] = review_findings.findings(review)
    plan = dict(schema="project-review-plan/v1", url=pair["url"], revisions=review["revisions"],
                claims=[{k: v for k, v in c.items() if k != "sides"} for c in review["claims"]])
    write(root / case / "comparison.json", pair)
    write(root / case / "plan.json", plan)
    write(root / f"verification/batches/fixture-{pr}-proof.json", {"rows": {"review": {"history": [{"job": job}]}}})
    result = root / "verification/results/2026/12/07" / job
    data = json.dumps({"observation": marker}).encode()
    output = result / "outputs" / case / member
    output.parent.mkdir(parents=True)
    output.write_bytes(data)
    write(result / "result.json", {"id": job, "status": "passed", "sourceCommit": pair["after"],
          "finishedAt": "2026-12-07T00:01:00Z", "job": {"path": "verification/jobs/sample.json", "spec": {}},
          "outputs": [{"path": str(case / member), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}]})
    with tempfile.TemporaryDirectory() as scratch:
        view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "collected"}}]}
        frozen = review_preparation.freeze(root, pair, view, Path(scratch) / "input")
        snapshot = load(frozen / "input.json")
    write(root / case / "review.json", review)
    (root / case / "review.md").write_text(project_review.render(review))
    (root / case / member).parent.mkdir(parents=True)
    (root / case / member).write_bytes(data)
    files = {str(p): review_preparation.sha(root / case / p) for p in ("review.json", "review.md", member)}
    manifest = dict(schema="prepared-project-review/v1", files=files, assessment=None,
                    inputSha256=snapshot["inputSha256"], planSha256=snapshot["plan"],
                    planRevision=snapshot["planRevision"], registration=snapshot["registration"],
                    receipts=snapshot["receipts"])
    request = None
    if refuted:
        doc = proposal(review["findings"][0]["id"], checks=[dict(target="Merge", result="reproduced",
                       detail="Original observation", evidence=str(case / member))])
        request, _ = finding_decisions.prepare(root, [doc])
    return case, manifest, snapshot, request


def answer(item, outcome="clear"):
    template = item.template()
    return dict(template, decision=outcome, reason="Considered both sides and the released material",
                checks=dict.fromkeys(item.triggers, "clear"))


class Disclosure(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_a_matched_prediction_still_needs_its_own_confirmation(self):
        claim = dict(id="q", role="Remaining defect",
                     sides={"fix": {"outcome": "matched", "observed": {"return": "rounded"}}})
        review = claims.review(claim)
        inputs = dict(files={}, externalInputs={}, receipts={}, inputSha256="fixture", batchSha256=None,
                      selectedJobs=[], view=dict(jobs=[]), pair={})
        with (patch.object(disclosure, "_outputs", return_value=({}, review, {"claims": [claim]})),
              patch.object(review_preparation, "input_identity", return_value="fixture")):
            args = self.root, "fixture", {"files": {}}, inputs
            item = disclosure.assess(*args)
            self.assertEqual(item.triggers, {"q": "matched-defect"})
            result = disclosure.assess(*args, answer(item))
            self.assertEqual(result.answers["fixture"], "clear")
            self.assertEqual(result.answers["fixture#qualification"], "clear")
            candidate = review_findings.candidate_id(review, "remaining-defect", "q")
            self.assertEqual(result.answers["fixture#" + candidate], "pending")

    def test_polarity_and_current_confirmation_are_both_needed(self):
        plain, disclosed = (example(self.root, n == 2, pr=n) for n in (1, 2))
        case, manifest, snap, request = disclosed
        normal = disclosure.assess(self.root, *plain[:3])
        self.assertEqual(normal.triggers, {})
        self.assertIn("pending", normal.answers.values())
        self.assertEqual(set(disclosure.assess(self.root, *plain[:3], answer(normal)).answers.values()), {"clear"})
        pending = disclosure.assess(self.root, case, manifest, snap)
        self.assertEqual(pending.triggers, {"q6": "matched-defect"})
        self.assertIn("pending", disclosure.assess(self.root, case, manifest, snap, answer(pending)).answers.values())
        self.assertIn("pending", disclosure.assess(self.root, case, manifest, snap, None, request).answers.values())
        reply = answer(pending)
        confirmed = disclosure.assess(self.root, case, manifest, snap, reply, request)
        self.assertEqual(set(confirmed.answers.values()), {"clear"})
        self.assertNotIn(reply["reason"].encode(), b"".join(confirmed.outputs.values()))
        self.assertTrue(any(p.endswith("observations.json") for p in confirmed.outputs))
        self.assertNotIn(review_candidates.DECISIONS, confirmed.outputs)
        path = self.root / case / "review.md"
        path.write_text("[Earlier work](../private.md)")
        manifest["files"]["review.md"] = review_preparation.sha(path)
        without_page = disclosure.assess(self.root, case, manifest, snap)
        self.assertNotIn(str(case / "review.md"), without_page.outputs)
        self.assertIn(str(case / "review.json"), without_page.outputs)
        reply = answer(without_page)
        changed = copy.deepcopy(request)
        changed["edits"][0]["proposal"]["review"] = "blocked"
        self.assertIn("pending", disclosure.assess(self.root, case, manifest, snap, reply, changed).answers.values())
        with self.assertRaisesRegex(ValueError, "exact materials"):
            disclosure.assess(self.root, case, manifest, snap, dict(reply, checks={}), request)

    def test_a_changed_member_control_or_dependency_needs_fresh_authorization(self):
        case, manifest, snap, request = example(self.root, True)
        solve = lambda reply=None: disclosure.assess(self.root, case, manifest, snap, reply, request)
        approved = answer(solve())
        path = self.root / case / "review.md"
        text = path.read_bytes()
        path.write_bytes(text[:-1] + b"!")
        with self.assertRaisesRegex(ValueError, "member changed"):
            solve(approved)
        manifest["files"]["review.md"] = review_preparation.sha(path)
        self.assertIn("pending", solve(approved).answers.values())
        self.assertEqual(set(solve(answer(solve())).answers.values()), {"clear"})
        approved = answer(solve())
        review = load(path.with_suffix(".json"))
        review["claims"][1]["sides"]["parent"]["conclusion"] = "open"
        write(path.with_suffix(".json"), review)
        manifest["files"]["review.json"] = review_preparation.sha(path.with_suffix(".json"))
        self.assertIn("pending", solve(approved).answers.values())
        self.assertIn("pending", solve(answer(solve())).answers.values())
        snap["selectedJobs"].append("20261207-000000-late")
        snap["inputSha256"] = manifest["inputSha256"] = review_preparation.input_identity(snap)
        late = solve(answer(solve(), "doubt"))
        self.assertIn("pending", late.answers.values())
        self.assertIn("doubt", late.answers.values())

    def test_parent_concern_needs_no_refutation_and_registered_withdrawal_wins(self):
        case, manifest, snap, request = example(self.root, True)
        pending = disclosure.assess(self.root, case, manifest, snap)
        decision = request["edits"][0]["proposal"]
        hidden, records = finding_decisions.prepare(self.root, [dict(decision, public=False)])
        item = disclosure.assess(self.root, case, manifest, snap, answer(pending), hidden)
        self.assertIn("pending", item.answers.values())
        self.assertIn("prohibited", item.reason)
        with self.assertRaisesRegex(ValueError, "confirmation preview"):
            disclosure.assess(self.root, case, manifest, snap, answer(pending), {"edits": []})
        (self.root / review_candidates.DECISIONS).write_text(review_candidates.encoded(self.root, records))
        item = disclosure.assess(self.root, case, manifest, snap, answer(pending), request)
        self.assertIn("prohibited", item.reason)
        self.assertIn("pending", item.answers.values())
        withdrawn = dict(decision, public=False, withdrawn=True)
        removal, records = finding_decisions.prepare(self.root, [withdrawn])
        with (patch("publication_guard.current") as current,
              patch("decisions_store.person_at_terminal", return_value=False)):
            with self.assertRaisesRegex(ValueError, "person"):
                disclosure.fence_prohibitions(SimpleNamespace(root=self.root), removal, "fixture")
            current.return_value.concern.assert_not_called()
        (self.root / review_candidates.DECISIONS).write_text(review_candidates.encoded(self.root, records))
        item = disclosure.assess(self.root, case, manifest, snap, answer(pending), request)
        self.assertIn("withdrawn", item.answers.values())
        case, manifest, snap, _ = example(self.root, pr=8)
        report = self.root / case / "review.json"
        doc = load(report)
        doc["claims"][0]["sides"]["parent"]["conclusion"] = "refuted"
        doc["primaryOutcome"] = "refuted"
        write(report, doc)
        manifest["files"]["review.json"] = review_preparation.sha(report)
        pending = disclosure.assess(self.root, case, manifest, snap)
        self.assertEqual(pending.triggers, {})
        self.assertIn("doubt", disclosure.assess(self.root, case, manifest, snap, answer(pending, "doubt")).answers.values())
        with patch("decisions_store.person_at_terminal", return_value=False), self.assertRaisesRegex(ValueError, "person"):
            finding_workflow.disclosure_inbox(self.root, False)

    def test_control_failure_checks_the_fixture_before_disclosure(self):
        case, manifest, snap, _ = example(self.root)
        report = self.root / case / "review.json"
        doc = load(report)
        doc["claims"][1]["sides"]["fix"]["kind"] = "qualified counterexample"
        write(report, doc)
        manifest["files"]["review.json"] = review_preparation.sha(report)
        item = disclosure.assess(self.root, case, manifest, snap)
        self.assertEqual(item.triggers, {"q3": "contradicted"})
        found, = review_findings.findings(doc)
        receipt = next(p for p in item.outputs if p.endswith("observations.json"))
        conclusion = proposal(found["id"], interpretation="artefact", checks=[
            dict(target="Merge", result="reproduced", detail="Fixture has wrong expected value", evidence=receipt)])
        request, _ = finding_decisions.prepare(self.root, [conclusion])
        current = disclosure.assess(self.root, case, manifest, snap, answer(item), request)
        self.assertIn("pending", current.answers.values())
        verified = dict(answer(item), checks={"q3": "fixture-checked"})
        current = disclosure.assess(self.root, case, manifest, snap, verified, request)
        self.assertEqual(set(current.answers.values()), {"clear"})
        doubtful = dict(answer(item), decision="doubt", reason="Fixture reveals sensitive edge case",
                        checks={"q3": "doubt"})
        held = disclosure.assess(self.root, case, manifest, snap, doubtful, request)
        self.assertEqual(set(held.answers.values()), {"clear", "doubt", "pending"})
        self.assertNotIn("confirmation/q3", held.inputs)
        self.assertEqual(held.reason, "Fixture reveals sensitive edge case")
        checked = disclosure.assess(self.root, case, manifest, snap, dict(doubtful, checks=verified["checks"]), request)
        self.assertEqual(set(checked.answers.values()), {"clear", "doubt"})
        self.assertIn("confirmation/q3", checked.inputs)
        self.assertEqual(checked.reason, doubtful["reason"])

    def test_an_unindexed_claim_can_use_the_typed_confirmation_producer(self):
        case, manifest, snap, _ = example(self.root)
        report = self.root / case / "review.json"
        doc = load(report)
        # The Viewer trims this observation but the legacy RC selector does not.
        doc["claims"][0]["sides"]["fix"]["conclusion"] = " violation "
        write(report, doc)
        manifest["files"]["review.json"] = review_preparation.sha(report)
        self.assertEqual(review_findings.findings(doc), [])
        item = disclosure.assess(self.root, case, manifest, snap)
        self.assertEqual(item.triggers, {"q1": "contradicted"})
        receipt = next(p for p in item.outputs if p.endswith("observations.json"))
        typed = proposal(None, checks=[dict(target="Merge", result="reproduced", detail="Observed", evidence=receipt)])
        typed.pop("id")
        support = "verification/control.txt"
        (self.root / support).write_text("Synthetic independent control")
        typed["inputs"] = [support]
        typed["source"] = {"path": str(case / "review.json"), "revision": claims.FIX, "claim": "q1"}
        with patch.object(finding_decisions, "verified_source", return_value=report.read_bytes()):
            request, records = finding_decisions.prepare(self.root, [typed])
            actual = disclosure.assess(self.root, case, manifest, snap, answer(item), request)
        self.assertEqual(set(actual.answers.values()), {"clear"})
        self.assertIn("confirmation/q1", actual.inputs)
        # Reused recorded typed-source confirmation should still match without --confirmation.
        (self.root / review_candidates.DECISIONS).write_text(review_candidates.encoded(self.root, records))
        pinned = [case / name for name in manifest["files"]]
        for preview in (None, request):
            self.assertEqual(disclosure._supporting_files(self.root, case, preview, pinned), {support})
        reused = disclosure.assess(self.root, case, manifest, snap, answer(item))
        self.assertEqual(set(reused.answers.values()), {"clear"})
        self.assertIn("confirmation/q1", reused.inputs)

    @cost("tool")
    def test_private_completion_accepts_an_open_result_then_wakes_on_the_same_turn_answer(self):
        from factory.older import sync
        from factory.landing import writer_effects
        import writer_reviews
        from publication_guard import rehearsal
        from factory.older.sync_commands.writer import submit
        from test_writer_workflows import Outage

        host = Outage(self, baseline_files={"fixture.txt": "Public fixture"})
        pair = {"url": "https://github.com/fixture/project/pull/1", "before": "a" * 40, "after": "b" * 40,
                "entry": "guard-fixture", "kind": "submitted", "compare": "synthetic comparison",
                "submittedHead": "b" * 40, "targetTip": "a" * 40, "submittedAt": "2026-12-07T00:00:00Z"}
        case = project_pr.folder(pair)
        job = "20261207-000000-synthetic"
        plan = {"schema": "project-review-plan/v1", "url": pair["url"], "summary": "Unobserved synthetic claim",
                "revisions": {"parent": pair["before"], "fix": pair["after"]},
                "claims": [{"id": "Q", "statement": "Observe the fixture", "role": "Control",
                            "basis": "Independent fixture", "domain": "one sample"}]}
        files = {str(case / "comparison.json"): pair, str(case / "plan.json"): plan,
                 "verification/batches/guard-fixture-proof.json": {"rows": {"review": {"history": [{"job": job}]}}},
                 f"verification/results/2026/12/07/{job}/result.json": {
                     "id": job, "sourceCommit": pair["after"], "status": "passed", "finishedAt": "2026-12-07T00:01:00Z",
                     "job": {"path": "verification/jobs/sample.json", "spec": {}}, "outputs": []}}
        services = sync.services()
        with rehearsal(host.authority, host.base) as guard:
            private = host.fixture.commit("Private observations", {p: json.dumps(d) for p, d in files.items()})
            self.assertEqual(submit(services, host.authority, "case", host.base, private)["state"], "accepted")
            view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "collected"}}]}
            doc = writer_reviews.publish(services, host.authority, pair, view)
            self.assertEqual(doc["state"], "reported")
            line = subprocess.check_output(["git", "-C", host.root, "rev-parse", "refs/itl/writer/v1/line"], text=True).strip()
            self.assertEqual(json.loads(host.authority.call("show", f"{line}:{case}/review.json")), doc)

            def consume():
                return writer_effects.consume(services, host.authority, "disclosure", 8)

            self.assertEqual(consume()[0]["state"], "done")
            item, = guard.worklist()
            self.assertEqual(item["state"], "pending")
            self.assertEqual(guard.project()["commit"], host.base)

            def run(*args):
                with (contextlib.redirect_stdout(io.StringIO()) as text,
                      patch("project_evidence.job_setup.queue_view", return_value=view),
                      patch.object(review_candidates, "who", return_value="Codex thread synthetic")):
                    self.assertEqual(review_candidates.main([*args, "--case", str(case)], root=host.root), 0)
                return json.loads(text.getvalue())

            response = run("worklist", "--prepare", "--json")["disclosure"]["answer"]
            self.assertEqual(response["checks"], {})
            path = self.root / "private-answer.json"
            write(path, dict(response, decision="clear", reason="Safe fixture"))
            first = run("disclose", str(path))
            self.assertEqual(first, run("disclose", str(path)))
            self.assertEqual(consume()[0]["state"], "done")
            self.assertEqual(consume(), [])
            item, = guard.worklist()
            self.assertEqual(item["state"], "clear", item)
            self.assertEqual(item["occurredAt"], "2026-12-07T00:01:00Z")
            self.assertTrue(disclosure.current_files(host.authority, line, item))
            dependency = "file/verification/batches/guard-fixture-proof.json"
            self.assertIn(dependency, item["inputs"])
            stale = dict(item, inputs={**item["inputs"], dependency: "0" * 64})
            self.assertFalse(disclosure.current_files(host.authority, line, stale))
            self.assertNotEqual(guard.project()["commit"], host.base)
            # Both answers arrive before delivery. A later clear cannot override the concern.
            for status in ("doubt", "clear"):
                write(path, dict(response, decision=status, reason="Second assessment"))
                run("disclose", str(path))
            self.assertFalse(guard.view()["active"])
            self.assertEqual([r["state"] for r in consume()], ["done", "done"])
            held, = guard.worklist()
            self.assertEqual(held["state"], "held")
            self.assertEqual(held["answers"][str(case)], "conflict")
            self.assertEqual(guard.project()["commit"], host.base)
            with patch("decisions_store.person_at_terminal", return_value=True):
                inbox = finding_workflow.disclosure_inbox(host.root, False)
            self.assertEqual(inbox["coverage"], guard.outstanding())
            self.assertEqual(inbox["human"], [held])
            self.assertEqual(inbox["machine"], [])
