import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

from factory.landing.commit_writer import LINE, key
import project_pr
import project_review
from factory.landing import review_history
from factory.older import sync
from factory.older.sync_commands.writer import submit
from test_writer_workflows import Outage
from factory.landing import writer_effects
from factory.landing import writer_outputs
import writer_projections
import writer_reviews

sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def widget_baseline(root):
    """Checkpoint the two predicted defects with the plan that answered for them."""
    import test_review_candidates as sample

    claims = [{"id": claim["id"], "role": claim["role"], "attack": "no: the example only counts synthetic widgets"}
              for claim in (sample.REGRESSED, sample.LEFT)]
    (root / sample.CASE / "plan.json").write_text(json.dumps({"claims": claims}))
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class PublishedReviews(unittest.TestCase):
    def test_selector_implementation_changes_only_the_boolean_command_identity(self):
        ordinary = dict(route=dict(formalAttempt={"claim": "old"}))
        selector = dict(route=dict(formalAttempt={"claim": "new", "selectors": [1, 2]}))
        self.assertIsNone(writer_reviews.selector_version({}))
        self.assertIsNone(writer_reviews.selector_version(ordinary))
        version = writer_reviews.selector_version(selector)
        self.assertEqual(version, writer_reviews.selector_version(selector))
        with mock.patch.object(writer_reviews, "HANDLER", "another-version"):
            self.assertNotEqual(version, writer_reviews.selector_version(selector))
            self.assertIsNone(writer_reviews.selector_version(ordinary))

    def test_policy_branch_receipts_never_schedule_a_project_review(self):
        host = mock.MagicMock()
        host.call.return_value = b""
        case = "verification/projects/fixture/library/1/pair"
        job = "20261216-010203-loop-test-branch"
        folder = f"verification/results/2026/12/16/{job}/"
        output = f"{case}/runs/{job}/observations.json"
        paths = [folder + "result.json", folder + "outputs/" + output, output]
        event = {"repository": "fixture", "id": "event", "after": "tip", "evidence": {"changedPaths": paths}}
        labels = {"capability": ["factory-policy-review", "public:jvm"]}
        receipt = {"id": job, "job": {"spec": {"labels": labels}}, "outputs": [{"path": output}]}

        def schedule():
            host.command.return_value = SimpleNamespace(returncode=0, stdout=json.dumps(receipt).encode())
            return writer_projections.schedule(host, event)["reviews"]

        self.assertEqual(schedule(), [])
        labels["proof-case"] = [case]
        self.assertEqual(schedule(), [])
        facts = host.ledger.return_value.__enter__.return_value.fact
        self.assertNotIn("ReviewEvidenceAvailable", [c.args[1] for c in facts.call_args_list])
        labels["capability"].remove("factory-policy-review")
        self.assertEqual([r["case"] for r in schedule()], [case])

    def test_schedule_reads_only_job_receipts_and_rejects_a_mismatched_id(self):
        root = "verification/results/"
        folder = root + "2026/12/07/20261207-early/"
        nested = folder + "outputs/verification/projects/p/runs/job/result.json"
        paths = [nested, folder + "result.json", root + "flat/result.json", root + "removed/result.json"]
        event = {"repository": "fixture", "id": "event", "after": "tip", "evidence": {"changedPaths": paths}}
        host = mock.MagicMock()
        case = "verification/projects/p"

        def receipt(job):
            raw = json.dumps({"id": job, "outputs": [{"path": case + "/runs/job/details"}]}).encode()
            return SimpleNamespace(returncode=0, stdout=raw)

        host.command.side_effect = [receipt("20261207-early"), receipt("flat"), SimpleNamespace(returncode=1)]
        host.call.return_value = b""
        result = writer_projections.schedule(host, event)
        self.assertEqual([r["job"] for r in result["reviews"]], ["20261207-early", "flat"])
        self.assertEqual(host.command.call_args_list, [mock.call("cat-file", "blob", "tip:" + p) for p in paths[1:]])
        host.command.side_effect = [receipt("wrong")]
        with self.assertRaisesRegex(ValueError, "different jobs"):
            writer_projections.schedule(host, event)

    def test_leases_group_only_due_cases_of_one_brief_and_isolate_legacy_commands(self):
        import tempfile
        from factory.landing.writer_ledger import Ledger
        with tempfile.TemporaryDirectory() as tmp, Ledger(Path(tmp) / "events") as ledger:
            for n, brief in enumerate(["a", "b", "a", None, "a", None]):
                ledger.issue("repo", str(n), "PrepareReview", "review/" + str(n),
                             {"brief": brief} if brief else {}, ["review"])
            held = ledger.claim("review", event=ledger.lookup(command="4")[0]["id"], now=100)
            def group(now=100):
                return [lease["event"]["command"] for lease in ledger.claim_reviews(300, now=now)]
            self.assertEqual(group(), ["0", "2"])
            self.assertEqual(group(), ["1"])
            self.assertEqual(group(), ["3"])
            self.assertEqual(group(), ["5"])
            self.assertEqual(group(), [])
            self.assertTrue(ledger.settle(held, "retry", {}, delay=10, now=101))
            self.assertEqual(group(110), [])
            self.assertEqual(group(111), ["4"])
            # Explicit event targeting must still lease only that event even when group_reviews=True.
            first_ev = ledger.issue("repo", "6", "PrepareReview", "review/6", {"brief": "c"}, ["review"])
            second_ev = ledger.issue("repo", "7", "PrepareReview", "review/7", {"brief": "c"}, ["review"])
            target = ledger.lookup(command=second_ev["id"])[0]["id"]
            host = mock.Mock()
            host.effect_lock.side_effect = lambda: contextlib.nullcontext()
            host.ledger.side_effect = lambda: contextlib.nullcontext(ledger)
            host.mode.return_value = {"mode": "active", "generation": 1}
            seen = []
            def handle_one(events):
                seen.append([e["command"] for e in events])
                return {e["id"]: {"ok": True} for e in events}
            done = writer_effects.work(host, "review", handle_one, limit=1, event=target, group_reviews=True)
            self.assertEqual(seen, [[second_ev["id"]]])
            self.assertEqual([r["state"] for r in done], ["done"])
            self.assertEqual(group(200), [first_ev["id"]])

    @cost("tool")
    def test_review_batch_recovers_each_receipt_after_lost_ack_and_keeps_failures_separate(self):
        from factory.services import writer_gc
        from factory.services import writer_recovery
        files, pairs = {}, []
        for i in (1, 2, 3):
            pair = {"url": f"https://github.com/fixture/project/pull/{i}", "before": "a" * 40,
                    "after": "b" * 40, "entry": f"case-{i}", "kind": "submitted", "compare": "fixture",
                    "submittedHead": "b" * 40, "targetTip": "a" * 40, "submittedAt": "2026-12-07T00:00:00Z"}
            pairs.append(pair)
            case = str(project_pr.folder(pair))
            plan = {"schema": "project-review-plan/v1", "url": pair["url"], "summary": "One claim",
                    "brief": "llm-dlc/loops/one-brief.md", "revisions": {"parent": "a" * 40, "fix": "b" * 40},
                    "claims": [{"id": "Q", "role": "Control", "statement": "Observe the fixture",
                                "basis": "Receipt", "domain": "one sample"}]}
            files[case + "/plan.json"] = json.dumps(plan)
            files[case + "/comparison.json"] = json.dumps(pair)
        host = Outage(self, baseline_files=files, checkpoint_baseline=False)
        writer = host.authority
        commands = [writer_reviews.register(writer, pair, {}) for pair in pairs]
        original, publish = writer_reviews._prepare, writer_outputs.publish

        def one_bad_case(authority, ledger, event, before):
            if event["command"] == commands[-1]["id"]:
                raise ValueError("fixture preparation failed")
            return original(authority, ledger, event, before)

        def interrupted(*args, **kwargs):
            publish(*args, **kwargs)
            raise RuntimeError("lost batch acknowledgement")

        with (mock.patch.object(writer_reviews, "_prepare", side_effect=one_bad_case),
              mock.patch.object(writer_outputs, "publish", side_effect=interrupted) as calls):
            results = writer_effects.consume(sync.services(), writer, "review", 1)
        self.assertEqual([r["result"]["reason"] for r in results],
                         ["lost batch acknowledgement"] * 2 + ["fixture preparation failed"])
        calls.assert_called_once()
        tip = writer.ref(LINE)
        count = subprocess.check_output(["git", "rev-list", "--count", host.base + ".." + tip], cwd=host.root)
        self.assertEqual(count.strip(), b"1")
        self.assertIn(b"Publish 2 reviews for one-brief", writer.call("log", "-1", "--format=%s", tip))
        receipts = [writer.receipt("review/" + cmd["id"]) for cmd in commands]
        self.assertIsNone(receipts[-1])
        self.assertEqual(receipts[0]["descriptor"], receipts[1]["descriptor"])
        self.assertNotEqual(receipts[0]["evidence"]["preparedManifest"], receipts[1]["evidence"]["preparedManifest"])
        writer_gc.descriptors(writer, writer_recovery.refs(writer))
        with writer.ledger() as ledger:
            for row in results[:2]:
                ledger.retry(row["event"], "review")
        with mock.patch.object(writer_outputs, "publish", side_effect=AssertionError("duplicate commit")):
            replies = writer_effects.consume(sync.services(), writer, "review", 1)
        self.assertEqual([r["state"] for r in replies], ["done", "done"], replies)
        with writer.ledger() as ledger:
            for cmd, pair in zip(commands, pairs[:2]):
                answer = ledger.command(cmd["id"])["answer"]
                self.assertEqual(answer["revision"], tip)
                raw = writer.call("cat-file", "blob", f"{tip}:{project_pr.folder(pair)}/review.json")
                self.assertEqual(hashlib.sha256(raw).hexdigest(), answer["files"]["review.json"])
        # Admitting a batch containing a member whose individual receipt already exists blocks cleanly as stale.
        from factory.landing.commit_writer import key as writer_key
        overlap = {
            "review/" + commands[0]["id"]: receipts[0]["evidence"]["preparedManifest"],
            "review/" + commands[2]["id"]: "f" * 64,
        }
        collision = writer.request("review-batch/" + writer_key(sorted(overlap)), tip, tip, paths=[])
        blocked = writer.admit(collision["attempt"], lambda _req, _sat: {"preparedReviews": overlap})
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("stale review batch member already published", blocked["reason"])

    @cost("tool")
    def test_receipt_before_registration_waits_and_a_late_assessment_preserves_the_newer_review(self):
        host = Outage(self)
        pair = {
            "url": "https://github.com/fixture/project/pull/4",
            "before": "a" * 40,
            "after": "b" * 40,
            "entry": "early-receipt",
            "kind": "submitted",
            "compare": "fixture",
            "submittedHead": "b" * 40,
            "targetTip": "a" * 40,
            "submittedAt": "2026-12-07T00:00:00Z",
        }
        case = str(project_pr.folder(pair))
        job = "20261207-000007-early"
        path = "verification/results/2026/12/07/" + job + "/result.json"
        receipt = {
            "id": job,
            "status": "passed",
            "sourceCommit": pair["after"],
            "finishedAt": "2026-12-07T00:01:01Z",
            "job": {"path": "verification/jobs/early.json", "spec": {"labels": {"proof-case": [case]}}},
            "outputs": [],
        }
        first = host.fixture.commit("Collect proof before case registration", {path: json.dumps(receipt)})
        self.assertEqual(submit(sync.services(), host.authority, "early", host.base, first)["state"], "accepted")

        def dispatch(consumer, handler):
            return writer_effects.work(host.authority, consumer, lambda event: handler(host.authority, event), limit=8)

        first_tick = writer_effects.maintenance(sync.services(), host.authority)
        (pending,) = [r for r in first_tick if r["consumer"] == "review-intake"]
        self.assertEqual(pending["state"], "waiting")
        self.assertIn("awaiting canonical case", pending["result"]["reason"])
        self.assertEqual(dispatch("review-intake", writer_reviews.intake), [])
        plan = {
            "schema": "project-review-plan/v1",
            "url": pair["url"],
            "summary": "The first assessment",
            "revisions": {"parent": pair["before"], "fix": pair["after"]},
            "claims": [
                {
                    "id": "Q",
                    "role": "Control",
                    "statement": "Observe the fixture",
                    "basis": "Receipt",
                    "domain": "one sample",
                }
            ],
        }
        files = {
            case + "/plan.json": json.dumps(plan),
            case + "/comparison.json": json.dumps(pair),
            "verification/batches/early-receipt-proof.json": json.dumps(
                {"rows": {"review": {"history": [{"job": job}]}}}
            ),
        }
        second = host.fixture.commit("Admit case registration", files)
        self.assertEqual(submit(sync.services(), host.authority, "case", first, second)["state"], "accepted")
        dispatch("projections", writer_projections.schedule)
        intake = dispatch("review-intake", writer_reviews.intake)
        self.assertTrue(all(row["state"] == "done" for row in intake), intake)
        with host.authority.ledger() as ledger:
            old = ledger.command(intake[0]["result"]["reviewCommand"])
            event = ledger.lookup(command=old["id"])[0]
        plan["summary"] = "The next assessment"
        next_sha = host.fixture.commit("Admit changed assessment", {case + "/plan.json": json.dumps(plan)})
        self.assertEqual(
            submit(sync.services(), host.authority, "new-assessment", second, next_sha)["state"], "accepted"
        )
        tick = writer_effects.maintenance(sync.services(), host.authority)
        self.assertIn("review-intake", [row["consumer"] for row in tick])
        self.assertEqual(writer_reviews.apply(sync.services(), host.authority, event)["state"], "superseded")
        finished = [row for row in tick if row["consumer"] == "review"]
        with host.authority.ledger() as ledger:
            self.assertEqual(ledger.db.execute("SELECT count(*) FROM commands WHERE state='recorded'").fetchone()[0], 0)
            for consumer in ("review", "review-intake"):
                self.assertEqual(ledger.consumer_progress(consumer)[0]["outstanding"], 0)
        visible = [item["result"] for item in finished if item["state"] == "done" and "revision" in item["result"]]
        self.assertEqual(len(visible), 1, finished)
        review = json.loads(
            subprocess.check_output(
                ["git", "-C", str(host.root), "show", visible[0]["revision"] + ":" + case + "/review.json"]
            )
        )
        self.assertEqual(
            review["attempts"][0]["receiptSha256"], hashlib.sha256(json.dumps(receipt).encode()).hexdigest()
        )
        self.assertEqual(dispatch("review-intake", writer_reviews.intake), [])
        self.assertEqual(host.authority.call("ls-tree", "-r", visible[0]["revision"], "--", "verification/jobs"), b"")

    @cost("tool")
    def test_independent_classifications_merge_and_a_stale_row_preserves_the_attempt(self):
        import review_candidates
        import test_review_candidates as sample

        fixture = sample.Checkout()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.publish(sample.review(sample.INTENT, sample.REGRESSED, sample.LEFT))
        run = Outage(self, baseline_files=widget_baseline(fixture.root))
        before = run.authority.ref(LINE)
        ids = [r["id"] for r in review_candidates.candidates(fixture.root)]
        self.assertEqual(len(ids), 2)
        # The renderer must bind its input to the admitted revision even while another reader edits the checkout.
        dirty = run.root / sample.CASE / "review.json"
        dirty.write_text("{}")

        def classify(ident, reason):
            args = SimpleNamespace(
                ids=[ident],
                kind="left-in-place",
                why=reason,
                by="fixture operator",
                evidence=None,
                entry=None,
                at="2026-12-09",
            )
            return writer_projections.classify(sync.services(), run.authority, args, expected=before)

        classify(ids[0], "First independent decision")
        classify(ids[1], "Second independent decision")
        visible = run.authority.ref(LINE)
        raw = subprocess.check_output(["git", "-C", str(run.root), "show", visible + ":" + review_candidates.DECISIONS])
        self.assertEqual(set(json.loads(raw)["decisions"]), set(ids))
        self.assertEqual(dirty.read_text(), "{}")
        with self.assertRaisesRegex(review_candidates.Problem, "conflicting classification"):
            classify(ids[0], "A competing decision on the old row")
        self.assertEqual(run.authority.ref(LINE), visible)

    @cost("tool")
    def test_confirmation_redelivery_recovers_the_original_receipt_and_preserves_parallel_work(self):
        import finding_decisions
        import review_candidates
        import test_finding_confirmation as sample
        from factory.landing import writer_ledger

        case = sample.Investigation()
        case.setUp()
        self.addCleanup(case.doCleanups)
        root = case.root
        host = Outage(self, baseline_files=widget_baseline(root))
        authority = host.authority
        prepare = lambda d: finding_decisions.prepare(root, [d])[0]
        first = prepare(sample.proposal(case.a))
        second = prepare(sample.proposal(case.b))
        conflict = prepare(sample.proposal(case.a, interpretation="intended"))
        def record(request):
            return writer_projections.confirm(sync.services(), authority, request)
        with mock.patch.object(writer_ledger.Ledger, "answer", side_effect=RuntimeError("lost confirmation")):
            with self.assertRaisesRegex(review_candidates.Problem, "lost confirmation"):
                record(first)
        original = authority.ref(LINE)
        self.assertEqual(record(first)["revision"], original)
        visible = record(second)["revision"]
        self.assertNotEqual(visible, original)
        self.assertEqual(record(first)["revision"], original)
        with self.assertRaisesRegex(ValueError, "conflicting assessment"):
            record(conflict)
        self.assertEqual(authority.ref(LINE), visible)
        data = json.loads(subprocess.check_output(["git", "-C", str(host.root), "show",
                                                  visible + ":" + review_candidates.DECISIONS]))
        self.assertEqual({k: len(v["assessments"]) for k,v in data["decisions"].items()}, {case.a: 1, case.b: 1})
        with mock.patch("decisions_store.person_at_terminal", return_value=True):
            chosen = writer_projections.choose(
                sync.services(), authority, case.a, "reported", "Filed upstream", "https://example.org/issues/9"
            )
        visible = chosen["revision"]
        data = json.loads(subprocess.check_output(["git", "-C", str(host.root), "show",
                                                  visible + ":" + review_candidates.DECISIONS]))
        self.assertEqual(data["decisions"][case.a]["choices"][-1]["choice"], "reported")
        self.assertEqual(data["decisions"][case.a]["choices"][-1]["issue"], "https://example.org/issues/9")
        for name in ("verification/findings.md", sample.RECEIPT):
            event = {"repository": "example", "id": name, "after": visible, "evidence": {"changedPaths": [name]}}
            self.assertIn("candidate-page", writer_projections.schedule(authority, event)["projections"])
        renumber = dict(event, id="register", submission="projection/number",
                        evidence={"changedPaths": ["verification/findings.md"]})
        self.assertEqual(writer_projections.schedule(authority, renumber)["projections"], ["candidate-page"])

    @cost("tool")
    def test_judgments_that_land_with_their_case_are_recorded_once_and_a_persons_word_stands(self):
        import judged_results
        import review_candidates
        import test_judged_results as sample
        import test_review_candidates as widgets

        case = sample.ACase()
        case.setUp()
        self.addCleanup(case.doCleanups)
        # A plan question has its own candidate ID, alongside the measured claim in this review.
        case.publish(widgets.review(widgets.REGRESSED, widgets.CONTROL, questions=["Should ties round up?"]))
        case.write(judged_results.FILE, {"schema": judged_results.SCHEMA, "results": [
            sample.judgment("report", **sample.FULL, release="It was not asked."), {"claim": "q99", "outcome": "open"}]})
        case.judge()
        files = {str(p.relative_to(case.root)): p.read_bytes() for p in case.root.rglob("*") if p.is_file()}
        run = Outage(self, baseline_files=files)
        authority, name = run.authority, sample.CASE + "/" + judged_results.FILE

        def landed():
            event = {"repository": "example", "id": key([authority.ref(LINE)]), "after": authority.ref(LINE), "evidence": {"changedPaths": [name]}}
            self.assertEqual(writer_projections.schedule(authority, event)["projections"], ["candidate-page"])
            with mock.patch("sys.stderr", io.StringIO()) as said:
                receipt, = writer_effects.consume(sync.services(), authority, "candidate-page", 1)
            self.assertIn("is judged and not recorded: q99: not complete yet, python3 factory result judge", said.getvalue())
            shown = lambda path: subprocess.check_output(["git", "-C", str(run.root), "show", f"{authority.ref(LINE)}:{path}"])
            return json.loads(shown(review_candidates.DECISIONS))["decisions"], shown(review_candidates.PAGE).decode()

        decisions, page = landed()
        (ident, decision), = decisions.items()
        self.assertEqual((len(decision["assessments"]), decision["assessments"][0]["actor"]), (1, "a session"))
        self.assertIn("**external** · 2026-12-23", page)
        self.assertEqual(landed()[0], decisions, "asked again, the same judgment adds nothing")
        with mock.patch("decisions_store.person_at_terminal", return_value=True):
            writer_projections.choose(sync.services(), authority, ident, "declined", "Not worth their time")
        self.assertEqual(landed()[0][ident]["choices"][-1]["choice"], "declined")

    @cost("tool")
    def test_same_receipt_retries_on_both_sides_of_visibility(self):
        pair = {
            "url": "https://github.com/fixture/project/pull/1",
            "before": "a" * 40,
            "after": "b" * 40,
            "entry": "sample-review",
            "kind": "submitted",
            "compare": "fixture comparison",
            "submittedHead": "b" * 40,
            "targetTip": "a" * 40,
            "submittedAt": "2026-12-07T00:00:00Z",
        }
        case, job = project_pr.folder(pair).as_posix(), "20261207-000000-fixture"
        plan = {
            "schema": "project-review-plan/v1",
            "url": pair["url"],
            "summary": "One open claim",
            "revisions": {"parent": pair["before"], "fix": pair["after"]},
            "claims": [
                {
                    "id": "Q",
                    "role": "Control",
                    "statement": "Observe the original",
                    "basis": "Fixture",
                    "domain": "one sample",
                }
            ],
        }
        run = Outage(
            self,
            baseline_files={
                case + "/comparison.json": json.dumps(pair),
                case + "/plan.json": json.dumps(plan),
                "verification/batches/sample-review-proof.json": json.dumps(
                    {"rows": {"review": {"history": [{"job": job}]}}}
                ),
            },
        )
        prior = project_review.publish(run.root, pair, {"jobs": [{"id": job, "state": "queued", "why": None}]})
        self.assertEqual(prior["claims"][0]["sides"]["fix"]["kind"], "open")
        previous = run.authority.ref(LINE)

        def member(sha, name):
            return subprocess.check_output(["git", "-C", str(run.root), "show", f"{sha}:{case}/{name}"])

        visible = [member(previous, name) for name in ("review.md", "review.json")]
        name = case + "/runs/" + job + "/sample.txt"
        payload = b"sample"
        receipt = {
            "id": job,
            "status": "passed",
            "sourceCommit": pair["after"],
            "finishedAt": "2026-12-07T00:01:00Z",
            "job": {"path": "verification/jobs/sample.json", "spec": {}},
            "outputs": [{"path": name, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}],
        }
        directory = "verification/results/2026/12/07/" + job
        raw = json.dumps(receipt).encode()
        source = run.fixture.commit(
            "Collect the original receipt", {directory + "/result.json": raw, directory + "/outputs/" + name: payload}
        )
        got = submit(sync.services(), run.authority, "collect", previous, source)
        self.assertEqual(got["state"], "accepted", got)
        with contextlib.redirect_stdout(io.StringIO()):
            writer_effects.work(
                run.authority, "projections", lambda e: writer_projections.schedule(run.authority, e), limit=8
            )
            registered = writer_effects.work(
                run.authority, "review-intake", lambda e: writer_reviews.intake(run.authority, e), limit=8
            )
        self.assertEqual(registered[-1]["state"], "done", registered)
        with mock.patch.object(project_review, "render", side_effect=RuntimeError("fixture renderer interrupted")):
            (failure,) = writer_effects.work(
                run.authority, "review", lambda e: writer_reviews.apply(sync.services(), run.authority, e)
            )
        self.assertEqual(failure["state"], "retry")
        self.assertEqual(visible, [member(run.authority.ref(LINE), n) for n in ("review.md", "review.json")])
        with run.authority.ledger() as ledger:
            ledger.retry(failure["event"], "review")
        publish = writer_outputs.publish

        def lose_ack(*args, **kw):
            publish(*args, **kw)
            raise RuntimeError("exit after canonical visibility")

        with mock.patch.object(writer_outputs, "publish", side_effect=lose_ack):
            (lost,) = writer_effects.work(
                run.authority, "review", lambda e: writer_reviews.apply(sync.services(), run.authority, e)
            )
        self.assertEqual(lost["state"], "retry", lost)
        admitted = run.authority.ref(LINE)
        self.assertNotEqual(admitted, source)
        subject = run.authority.call("log", "-1", "--format=%s", admitted).decode().strip()
        self.assertEqual(subject, "project #1 · Assessment reported")
        observation = {"state": "reported", "primaryOutcome": "covered", "url": pair["url"],
                       "qualifiedQuestions": [{"role": "Intent", "verdict": "established",
                                               "evidenceClass": "finite original JVM", "pairedFormal": False}],
                       "attempts": [{"state": "recorded-elsewhere"}]}
        self.assertIn("finite JVM observations", review_history.subject(observation, None))
        self.assertIn("existing review", review_history.subject(dict(observation, attempts=[{"state": "collected"}]), observation))
        for outcome, expected in (("refuted", "Prediction refuted"), ("open", "remains open"), ("partial", "Partial result")):
            self.assertIn(expected, review_history.subject(dict(observation, primaryOutcome=outcome), observation))
        self.assertIn("Lean model", review_history.subject(dict(observation, evidenceKind="lean-kernel/v1"), observation))
        self.assertEqual(member(admitted, name.removeprefix(case + "/")), payload)
        with run.authority.ledger() as ledger:
            ledger.retry(lost["event"], "review")
        (settled,) = writer_effects.work(
            run.authority, "review", lambda e: writer_reviews.apply(sync.services(), run.authority, e)
        )
        self.assertEqual(settled["state"], "done", settled)
        self.assertEqual(parent := settled["result"]["revision"], admitted)
        self.assertEqual(len(settled["result"]["changes"]), 1)
        for note, digest in settled["result"]["changes"].items():
            raw_note = run.authority.call("cat-file", "blob", admitted + ":" + note)
            self.assertEqual(hashlib.sha256(raw_note).hexdigest(), digest)
            self.assertIn((case + "/review.json").encode(), raw_note)
        self.assertEqual(run.authority.call("ls-tree", previous, "--", "itl/changes"), b"")
        report = json.loads(member(parent, "review.json"))
        self.assertEqual(report["attempts"][0]["receiptSha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(run.authority.ref(LINE), admitted)
        self.assertEqual(run.authority.call("ls-tree", "-r", admitted, "--", "verification/jobs"), b"")


class IntakeSignals(unittest.TestCase):
    def test_inventory_agrees_on_both_sides_of_literal_batches_and_git_failure_surfaces(self):
        from factory.base.refs import WriterError
        from factory.rules import landings
        from factory.rules.files import Files, Recorded

        with mock.patch.object(sys, "path", [*sys.path, str(Path(__file__).resolve().parents[2] / "jobs")]):
            import script_inventory

        plain = {f"verification/case/{i}" for i in range(301)}
        sources = {"verification/one.py", "verification/two.sh"}
        excluded = {"jobs/other.py", "verification/results/sample.sh", "verification/jobs/sample"}
        old = {"verification/name [old]", "verification/removed", "verification/chmod-down"}
        new = {"verification/name *new*", "verification/added", "verification/chmod-up"}
        paths = plain | old | new | excluded | sources
        host = mock.Mock()

        def listing(*args):
            self.assertEqual(args[:3], ("--literal-pathspecs", "ls-tree", "-z"))
            self.assertLessEqual(len(args[5:]), 150)
            self.assertFalse(set(args[5:]) & (sources | excluded))
            marked = old if args[3] == "old" else new
            return b"".join((b"100755" if p in marked else b"100644") + b" blob oid\t" + p.encode() + b"\0"
                            for p in args[5:])

        host.call.side_effect = listing
        expected = set(script_inventory.scripts([p + ("\0x" if p in old | new | excluded else "") for p in paths]))
        self.assertEqual(landings.script_paths(host, ["old", "new"], paths), expected)
        self.assertEqual(host.call.call_count, 6)
        host.call.side_effect = RuntimeError("tree missing")
        with self.assertRaisesRegex(RuntimeError, "tree missing"):
            landings.script_paths(host, ["old", "new"], paths)

        # A failed listing must not become a recorded deletion. A retry can still find the file.
        read = {"trees": {}, "blobs": {}}
        recorded = Recorded(read, Path.cwd())
        missing = SimpleNamespace(returncode=128, stdout=b"")
        present = SimpleNamespace(returncode=0, stdout=b"100755 blob oid\tverification/one\0")
        with mock.patch.object(Files, "command", side_effect=[missing, present]):
            with self.assertRaisesRegex(WriterError, "landed files"):
                landings.script_paths(recorded, ["old"], ["verification/one"])
            self.assertEqual(landings.script_paths(recorded, ["old"], ["verification/one"]), {"verification/one"})
        self.assertEqual(landings.script_paths(Recorded(read), ["old"], ["verification/one"]), {"verification/one"})

    @cost("tool")
    def test_registration_shapes_caller_edits_plan_first_deletion_and_replay(self):
        from factory.rules import reviews

        host = Outage(self)
        writer = host.authority
        pair = {"url": "https://github.com/fixture/project/pull/4", "schema": "project-pr-comparison/v1",
                "kind": "landed", "entry": "fixture", "before": "1" * 40, "after": "2" * 40}
        release = {**pair, "kind": "release", "schema": "project-release-comparison/v1",
                   "url": f"https://github.com/fixture/project/compare/{pair['before']}...{pair['after']}"}
        unresolved = {"url": pair["url"], "schema": pair["schema"], "blocker": "missing revision",
                      "assessment": "retry", "requestedRevisions": {"parent": pair["before"], "fix": pair["after"]}}
        cases = [pair, {**pair, "assessment": "public"}, {**pair, "variant": "landed"}, release, unresolved]
        files = {str(project_pr.folder(p) / "comparison.json"): json.dumps(p) for p in cases}
        caller = {"schema": "public-comparison/v1", "source": pair["url"],
                  "revisions": {"parent": pair["before"], "fix": pair["after"]}}
        case = str(project_pr.folder(pair))
        member = case + "/public/comparison.json"
        files[member] = json.dumps(caller)
        bad = case + "/first-registration/comparison.json"
        files[bad] = json.dumps({**caller, "source": "different"})
        plan_first = str(project_pr.folder({**pair, "assessment": "later"}))
        files[plan_first + "/plan.json"] = "{}"
        admissible = host.fixture.commit("Add pinned registrations", files)
        self.assertEqual(subprocess.check_output(["git", "show", f"{admissible}:{member}"], cwd=host.root),
                         files[member].encode())
        event = {"id": "first", "after": admissible, "before": host.base, "repository": "fixture",
                 "evidence": {"changedPaths": list(files)}}
        planned = writer_projections.schedule(writer, event)
        self.assertEqual([r["case"] for r in planned["reviews"]],
                         sorted([str(project_pr.folder(p)) for p in cases] + [plan_first]))
        self.assertEqual(planned["ambiguousInputs"][0]["directory"], case + "/first-registration")
        self.assertIn("candidate-page", planned["projections"])
        with writer.ledger() as ledger:
            evidence, = [r for r in ledger.lookup(commit=admissible) if r.get("case") == plan_first]
            lease = ledger.claim("review-intake", event=evidence["id"])
            ledger.settle(lease, "waiting", {"member": "comparison.json"})
        self.assertEqual(writer_projections.schedule(writer, event), planned)
        with writer.ledger() as ledger:
            self.assertEqual(ledger.status(evidence["id"])[0]["state"], "waiting")
        previous = admissible
        for n, (changes, delete) in enumerate([({member: json.dumps({**caller, "questions": []})}, []),
                                                ({}, [member]), ({}, [case + "/comparison.json"]),
                                                ({case + "/comparison.json": json.dumps(pair)}, [])]):
            current = host.fixture.commit("Change input", changes, delete=delete)
            result = writer_projections.schedule(writer, {**event, "id": str(n), "before": previous,
                "after": current, "evidence": {"changedPaths": list(changes) + delete}})
            self.assertEqual(result["reviews"], [{"case": case}])
            previous = current
        self.assertFalse(reviews.registration({**pair, "schema": []}, Path(case)))
        self.assertFalse(reviews.registration({**pair, "url": []}, Path(case)))

    @cost("tool")
    def test_linked_caller_comparison_and_receipt_belong_to_the_assessment(self):
        from factory.rules import reviews

        host = Outage(self)
        pair = {"url": "https://github.com/fixture/project/pull/4", "schema": "project-pr-comparison/v1",
                "kind": "landed", "entry": "fixture", "before": "1" * 40, "after": "2" * 40,
                "assessment": "routing-1"}
        case = str(project_pr.folder(pair))
        child = case + "/callers/linked"
        member = child + "/public/comparison.json"
        caller = {"schema": "public-comparison/v1", "source": pair["url"],
                  "revisions": {"parent": pair["before"], "fix": pair["after"]}}
        job = "20261201-010203-linked"
        path = f"verification/results/2026/12/01/{job}/result.json"
        spec = {"case": pair["entry"], "labels": {"proof-case": [case]}}
        result = {"id": job, "status": "passed", "sourceCommit": pair["after"],
                  "job": {"path": "verification/jobs/linked.json", "spec": spec},
                  "outputs": [{"path": f"{child}/runs/{job}/observation.json"}]}
        raw = json.dumps(result)
        expected = {"case": case, "job": job, "receipt": hashlib.sha256(raw.encode()).hexdigest(),
                    "caller": child, "callerEntry": pair["entry"]}

        def schedule(rev, *paths):
            return writer_projections.schedule(host.authority, {"id": rev, "repository": "fixture",
                "after": rev, "evidence": {"changedPaths": paths}})

        first = host.fixture.commit("Collect linked observation", {path: raw})
        submit(sync.services(), host.authority, "early", host.base, first)
        self.assertEqual(subprocess.check_output(["git", "show", f"{LINE}:{path}"], cwd=host.root), raw.encode())
        self.assertEqual(schedule(first, path)["reviews"], [expected])
        with host.authority.ledger() as ledger:
            evidence, = [r for r in ledger.lookup(commit=first) if r.get("job") == job]
        self.assertEqual(writer_reviews.intake(host.authority, evidence)["member"], "comparison.json")
        tip = host.fixture.commit("Register the caller", {case + "/comparison.json": json.dumps(pair),
                                  case + "/plan.json": "{}", case + "/review.json": "{}", member: json.dumps(caller)})
        submit(sync.services(), host.authority, "registered", first, tip)
        self.assertEqual(schedule(tip, member)["reviews"], [{"case": case}])
        self.assertEqual(schedule(tip, path)["reviews"], [expected])
        self.assertEqual(reviews.classify(host.authority, tip, child + "/public")["case"], case)
        selected = writer_reviews.intake(host.authority, evidence)
        other = writer_reviews.intake(host.authority, {**evidence, "callerEntry": "other"})
        self.assertEqual(other["state"], "waiting")
        # Even an otherwise matching publication cannot cover the receipt
        # after a conflicting caller arrives on the line.
        with host.authority.ledger() as ledger:
            cmd = ledger.command(selected["reviewCommand"])
        cmd.update(state="completed", answer={"revision": tip, "receipts": {job: {"receipt": expected["receipt"]}},
                                             "files": {"review.json": hashlib.sha256(b"{}").hexdigest()}})
        def covered(current):
            with mock.patch.object(host.authority, "receipt", return_value={"after": cmd["answer"]["revision"]}):
                return writer_reviews.covers(host.authority, cmd, evidence, current)

        self.assertTrue(covered(tip))
        for index, change in enumerate(({member: json.dumps({**caller, "source": "different"})},
                                        {member: json.dumps(caller), child + "/plan.json": "{}"})):
            previous = tip
            tip = host.fixture.commit("Conflicting caller", change)
            submit(sync.services(), host.authority, f"conflict-{index}", previous, tip)
            self.assertFalse(covered(tip))
            self.assertEqual(writer_reviews.intake(host.authority, evidence)["state"], "waiting")
            answer = schedule(tip, *change, path)
            self.assertEqual(answer["reviews"], [expected])
            self.assertIn(child + "/public", [r["directory"] for r in answer["ambiguousInputs"]])
            self.assertIn("candidate-page", answer["projections"])

    @cost("tool")
    def test_disjoint_same_plan_arrivals_preserve_the_selected_receipt(self):
        from factory.landing.commit_writer import WriterError

        pair = {"url": "https://github.com/fixture/project/pull/4", "schema": "project-pr-comparison/v1",
                "kind": "landed", "entry": "fixture", "before": "1" * 40, "after": "2" * 40}
        case = str(project_pr.folder(pair))
        files = {case + "/comparison.json": json.dumps(pair), case + "/plan.json": "{}"}
        jobs = ["20261201-010203-previous", "20261201-010203-parent", "20261201-010203-retry"]
        for job in jobs:
            receipt = {"id": job, "status": "passed", "sourceCommit": pair["after"],
                       "finishedAt": "2026-12-01T01:02:03Z", "job": {"path": "verification/jobs/sample.json",
                       "spec": {}}, "outputs": []}
            files[f"verification/results/2026/12/01/{job}/result.json"] = json.dumps(receipt)
        writer = Outage(self, baseline_files=files).authority
        source = subprocess.check_output(["git", "rev-parse", LINE], cwd=writer.root, text=True).strip()

        def arrive(job):
            return writer_reviews.register(writer, pair, {"jobs": [{"id": job, "case": pair["entry"]}]})
        first = arrive(jobs[0])
        self.assertEqual(first["payload"]["source"], source)
        for job in jobs[1:]:
            with self.assertRaisesRegex(WriterError, "previously collected receipt.*" + jobs[0]):
                arrive(job)
            with writer.ledger() as ledger:
                self.assertEqual(ledger.selected(first["aggregate"])["command"], first["id"])
                self.assertEqual(ledger.command(first["id"])["payload"]["receipts"], jobs[:1])


if __name__ == "__main__":
    unittest.main()
