import json
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import merge_intake as intake
import project_pr
import proof_line
import project_routing
import rounds
from writer_ledger import Ledger


class MergeIntake(unittest.TestCase):
    def test_interrupted_delivery_recovers_the_original_command_and_stages_one_wave(self):
        plan = {"parent": "example", "round": "1", "planSha256": "1" * 64}
        staged = {}
        def accept(value):
            return staged.setdefault(value["planSha256"], {"declaration": "example/1/declaration.json", "planSha256": value["planSha256"]})
        def disconnect():
            raise InterruptedError
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "writer.sqlite"
            with Ledger(path) as ledger:
                first = intake.issue(ledger, plan)
                with self.assertRaises(InterruptedError):
                    intake.deliver(ledger, first, accept, clock=100, interrupt=disconnect)
            with Ledger(path) as ledger:
                duplicate = intake.issue(ledger, plan)
                self.assertEqual(first["id"], duplicate["id"])
                self.assertEqual(intake.deliver(ledger, duplicate, accept, clock=210)["state"], "waiting")
                answer = intake.deliver(ledger, duplicate, accept, clock=221)
                self.assertEqual(intake.deliver(ledger, intake.issue(ledger, plan), accept, clock=250), answer)
                self.assertEqual(len(staged), 1)
                self.assertEqual([row["tries"] for row in ledger.lookup(consumer=intake.CONSUMER, deliveries=True)], [2])
                with self.assertRaisesRegex(ValueError, "stale"):
                    intake.issue(ledger, {**plan, "planSha256": "2" * 64})

    def test_paid_share_and_continuation_use_the_actual_phase_charge_once(self):
        policy = dict(proof_line.DEFAULTS)
        link = {"sha256": "a" * 64, "pool": "catch-up", "capCents": 1200}
        ledger = {}
        for _ in range(2):
            proof_line.charge_admission(ledger, policy, "case-generate", None, "generate", intake=link)
        proof_line.charge_admission(ledger, policy, "case-generate", "jobs-1", "generate", intake=link)
        self.assertIsNotNone(proof_line.intake_limit(link, ledger, 1))
        self.assertIsNone(proof_line.intake_limit({**link, "pool": "incoming"}, ledger, 1200))
        self.assertIsNone(proof_line.intake_limit(link, ledger, 0))
        self.assertEqual(ledger["starts"], 1)
        ledger["phases"]["case-generate"].update(reportedCents=100, turns=1, open=False)
        self.assertIsNone(proof_line.intake_limit(link, ledger, 1100))
        self.assertIsNotNone(proof_line.intake_limit(link, ledger, 1101))

    def test_workflow_scope_requires_a_real_action_reference(self):
        def item(body):
            return {"path": ".github/workflows/build.yml", "mode": "100644", "text": body}
        true = "jobs:\n  check:\n    steps:\n      - uses: acme/build@v1 # old\n"
        false = "jobs:\n  check:\n    steps:\n      - run: |\n          uses: acme/build@v1 # old\n"
        update = lambda s: item(s.replace("v1 # old", "v2 # new"))
        self.assertEqual(project_routing.workflow_references(item(true), update(true))[0]["fix"], "v2")
        self.assertEqual(project_routing.workflow_references(item(false), update(false)), [])

    def test_manual_submission_owns_its_generation_and_a_corrected_pin_is_new(self):
        pair = {"kind": "landed", "url": "https://github.com/acme/lib/pull/2", "before": "a"*40, "after": "b"*40}
        origin = {"wave": ["family", "1"], "slot": "first", "subscription": "github:7"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = project_pr.folder(pair)
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps(pair))
            entries = [{"project": str(case), "name": "manual", "state": "domain", "generation": 3}]
            linked = intake.existing(root, pair, None, origin, entries, lambda path: None)
            self.assertEqual((linked["entry"], linked["generation"], linked["newStarts"]), ("manual", 3, 0))
            published = {"review": str(case / "review.json"), "commit": "c"*40}
            record = {"operation": "delegate", "existingIntake": {**linked, "publication": published}}
            self.assertEqual(rounds.outcome_of(record, None, None, None)["state"], "observed")
            self.assertIsNone(intake.existing(root, {**pair, "before": "d"*40}, None, origin, entries, lambda path: None))
            self.assertIsNone(intake.existing(root, pair, "different-question", origin, entries, lambda path: None))

    def test_domain_effort_increase_requires_a_new_handoff_and_stops_after_two(self):
        selected = {"position": "regression", "question": "What scalar is returned?", "control": "A second scalar is preserved.",
                    "scope": "Two finite ordinary values.", "settings": {},
                    "effortBasis": {"generate": "Plan from prior inputs.", "setup": "Prepare original artifacts.", "domain": "Qualify the new deployment."}}
        gen_setting = {"client": "codex", "model": "gpt-6.2-astra", "effort": "medium"}
        low_domain = {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"}
        high_domain = {"client": "codex", "model": "gpt-6.2-astra", "effort": "high"}
        max_domain = {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"}
        ultra_domain = {"client": "codex", "model": "gpt-6.2-astra", "effort": "ultra"}
        selected["settings"] = {"generate": gen_setting, "domain": low_domain}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = json.dumps({"schema": intake.POLICY, "stateName": "local", "positions": [selected], "at": "2026-12-01T00:00:00Z"}).encode()
            (root / "wave.json").write_bytes(raw)
            pair = {"url": "https://github.com/acme/lib/pull/2", "kind": "landed", "before": "a"*40, "after": "b"*40}
            case = project_pr.folder(pair)
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps(pair))
            link = {"path": "wave.json", "sha256": hashlib.sha256(raw).hexdigest(), "comparison": "5"*64, "observation": "6"*64}
            entry = {"project": str(case), "generation": "one", "member": {"position": "regression", "mergeIntake": link, "settings": dict(selected["settings"])}}
            path, first_gen = intake.effort_at(root, entry, "generate")
            self.assertEqual(first_gen["policy"], "merged-subject-effort/v2")
            self.assertFalse(first_gen["automaticIncrease"])
            self.assertEqual(first_gen["increasesForSubject"], 0)
            (root/path).parent.mkdir(parents=True)
            (root/path).write_text(json.dumps(first_gen))
            revisions = {"parent": pair["before"], "fix": pair["after"]}
            (root/case/"plan.json").write_text(json.dumps({"revisions": revisions}))
            handoff = root/case/"handoff.json"
            handoff.write_text(json.dumps({"revisions": revisions, "tasks": []}))
            with self.assertRaisesRegex(ValueError, "return.*setup"):
                intake.effort_at(root, entry, "domain")
            # First frozen domain decision is baseline for the domain phase (0 automatic increases).
            handoff.write_text(json.dumps({"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": "0"*64}]}))
            path, first_domain = intake.effort_at(root, entry, "domain")
            self.assertFalse(first_domain["automaticIncrease"])
            self.assertEqual(first_domain["increasesForSubject"], 0)
            self.assertEqual(first_domain["phaseAttempt"], 1)
            (root/path).parent.mkdir(parents=True, exist_ok=True)
            (root/path).write_text(json.dumps(first_domain))
            # Escalating domain on the SAME handoff is withheld.
            entry["generation"] = "same-handoff-escalation"
            entry["member"]["settings"]["domain"] = high_domain
            with self.assertRaisesRegex(ValueError, "new deployment evidence"):
                intake.effort_at(root, entry, "domain")
            # Two real automatic increases, each backed by a new handoff, succeed; repeat handoffs are withheld.
            for i, dom in enumerate((high_domain, max_domain), start=1):
                handoff.write_text(json.dumps({"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": str(i)*64}]}))
                entry["generation"] = f"inc-{i}"
                entry["member"]["settings"]["domain"] = dom
                path, increased = intake.effort_at(root, entry, "domain")
                self.assertTrue(increased["automaticIncrease"])
                self.assertEqual(increased["increasesForSubject"], i)
                self.assertEqual(increased["priorDecision"], intake.digest(first_domain))
                (root/path).parent.mkdir(parents=True)
                (root/path).write_text(json.dumps(increased))
                entry["generation"] = f"repeat-{i}"
                with self.assertRaisesRegex(ValueError, "new deployment evidence"):
                    intake.effort_at(root, entry, "domain")
            # Third automatic increase exceeds the cap of two even with a fresh handoff.
            handoff.write_text(json.dumps({"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": "f"*64}]}))
            entry["generation"] = "inc-3"
            entry["member"]["settings"]["domain"] = ultra_domain
            with self.assertRaisesRegex(ValueError, "at most two"):
                intake.effort_at(root, entry, "domain")

    def test_first_domain_above_generation_is_not_an_automatic_increase_in_v2(self):
        selected = {"position": "transfer-case", "question": "Does it preserve order?", "control": "Unchanged key order.",
                    "scope": "Finite pair.", "settings": {
                        "generate": {"client": "codex", "model": "gpt-6.2-astra", "effort": "medium"},
                        "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "high"},
                    }, "effortBasis": {"generate": "Transfer plan.", "domain": "Transfer domain."}}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = json.dumps({"schema": intake.POLICY, "stateName": "local", "positions": [selected], "at": "2026-12-01T00:00:00Z"}).encode()
            (root / "wave.json").write_bytes(raw)
            pair = {"url": "https://github.com/acme/lib/pull/9", "kind": "landed", "before": "a"*40, "after": "b"*40}
            case = project_pr.folder(pair)
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps(pair))
            revisions = {"parent": pair["before"], "fix": pair["after"]}
            (root / case / "plan.json").write_text(json.dumps({"revisions": revisions}))
            (root / case / "handoff.json").write_text(json.dumps({"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": "1"*64}]}))
            link = {"path": "wave.json", "sha256": hashlib.sha256(raw).hexdigest(), "comparison": "7"*64, "observation": "8"*64}
            entry = {"project": str(case), "generation": "g1", "member": {"position": "transfer-case", "mergeIntake": link, "settings": selected["settings"]}}
            gpath, gen = intake.effort_at(root, entry, "generate")
            (root / gpath).parent.mkdir(parents=True)
            (root / gpath).write_text(json.dumps(gen))
            _, dom = intake.effort_at(root, entry, "domain")
            self.assertEqual(dom["policy"], "merged-subject-effort/v2")
            self.assertFalse(dom["automaticIncrease"])
            self.assertEqual(dom["increasesForSubject"], 0)
            self.assertIsNone(dom["priorDecision"])

    def test_operator_override_is_recorded_and_legacy_v1_replays_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pair = {"url": "https://github.com/acme/lib/pull/10", "kind": "landed", "before": "a"*40, "after": "b"*40}
            case = project_pr.folder(pair)
            (root / case).mkdir(parents=True)
            (root / case / "comparison.json").write_text(json.dumps(pair))
            revisions = {"parent": pair["before"], "fix": pair["after"]}
            (root / case / "plan.json").write_text(json.dumps({"revisions": revisions}))
            (root / case / "handoff.json").write_text(json.dumps({"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": "2"*64}]}))
            # 1) Operator override on a v2 position is recorded cleanly without burning automatic increase allowance.
            settings = {
                "generate": {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"},
                "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"},
            }
            pos = {"position": "manual-bump", "question": "Q?", "control": "C.", "scope": "S.",
                   "settings": settings, "effortBasis": {"generate": "G", "domain": "D"},
                   "effortOverride": {"effort": {"domain": "max"}, "reason": "Operator requested max for known tricky parser"}}
            raw = json.dumps({"schema": intake.POLICY, "stateName": "local", "positions": [pos], "at": "2026-12-01T00:00:00Z"}).encode()
            (root / "wave-ov.json").write_bytes(raw)
            link = {"path": "wave-ov.json", "sha256": hashlib.sha256(raw).hexdigest(), "comparison": "9"*64, "observation": "0"*64}
            entry = {"project": str(case), "generation": "ov1", "member": {"position": "manual-bump", "mergeIntake": link, "settings": settings}}
            gpath, gen = intake.effort_at(root, entry, "generate")
            (root / gpath).parent.mkdir(parents=True)
            (root / gpath).write_text(json.dumps(gen))
            dpath, dom = intake.effort_at(root, entry, "domain")
            self.assertTrue(dom["operatorOverride"])
            self.assertEqual(dom["override"]["reason"], "Operator requested max for known tricky parser")
            self.assertFalse(dom["automaticIncrease"])
            self.assertEqual(dom["increasesForSubject"], 0)
            # 2) Historical v1 generation receipt keeps v1 replay behavior.
            v1_pos = {"position": "legacy", "question": "Q?", "control": "C.", "scope": "S.",
                      "settings": settings, "effortBasis": {"generate": "G", "domain": "D"}}
            raw_v1 = json.dumps({"schema": intake.POLICY, "stateName": "local", "positions": [v1_pos], "at": "2026-12-01T00:00:00Z"}).encode()
            (root / "wave-v1.json").write_bytes(raw_v1)
            link_v1 = {"path": "wave-v1.json", "sha256": hashlib.sha256(raw_v1).hexdigest(), "comparison": "4"*64, "observation": "3"*64}
            subj = intake.digest([link_v1["comparison"], v1_pos["question"], v1_pos["control"]])
            gen_v1_path = root / case / "assembly" / "v1gen" / "effort-generate.json"
            gen_v1_path.parent.mkdir(parents=True)
            gen_v1_path.write_text(json.dumps({
                "schema": "merge-intake-effort/v1", "policy": "merged-subject-effort/v1", "subject": subj,
                "stage": "generate", "wave": link_v1["sha256"], "selectedInvocation": {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"},
                "evidence": {"merge": link_v1["observation"], "routing": None}, "automaticIncrease": False,
            }))
            entry_v1 = {"project": str(case), "generation": "v1dom", "member": {"position": "legacy", "mergeIntake": link_v1, "settings": settings}}
            _, dom_v1 = intake.effort_at(root, entry_v1, "domain")
            self.assertEqual(dom_v1["policy"], "merged-subject-effort/v1")
            self.assertTrue(dom_v1["automaticIncrease"])
            self.assertEqual(dom_v1["increasesForSubject"], 1)

    def test_paused_shadow_reserved_or_outside_frozen_coverage_never_reaches_resolver(self):
        p = {"position": "sample", "number": 2, "repository": "example"}
        for state in ("paused", "reserved", "shadow", "pin-blocked", "awaiting-reconciliation"):
            with self.subTest(state=state), patch.object(intake, "resolved") as resolver:
                with self.assertRaisesRegex(ValueError, state):
                    intake.select(Path("."), {"sources": {"example": {}}}, p,
                                  {"example": {"rows": [{"number": 2, "consumerDisposition": state}]}})
                resolver.assert_not_called()

    def test_verified_wave_pins_are_bound_to_one_membership_and_the_final_receipt(self):
        ref = {"path": "experiment/wave.json", "sha256": "1"*64, "subscription": "github:7", "enrollment": "2"*64,
               "merge": "github:7:2", "comparison": "3"*64, "observation": "4"*64, "pool": "novel", "capCents": 300}
        one = {"position": "example", "url": "acme/tool#2", "revisions": {"parent": "a"*40, "fix": "b"*40}, "mergeIntake": ref}
        req = {"parent": "test", "round": "1", "decision": "Which original deployment is ready?", "positions": [one]}
        plan = rounds.declared(req)
        member, = rounds.memberships(plan)
        record = rounds.membership_record(plan, member, None, family="test", admitted={})
        outcomes = {member["slot"]: {"state": "blocked", "why": "the original deployment is unavailable"}}
        final = rounds.results(plan, {member["slot"]: record}, outcomes, family="test", at="2026-12-10", line=None)
        self.assertEqual(record["mergeIntake"], final["members"][0]["mergeIntake"])
        self.assertEqual(plan, rounds.declared(json.loads(json.dumps(plan))))
        with self.assertRaises(rounds.Problem):
            rounds.declared({**req, "positions": [{**one, "mergeIntake": {**ref, "merge": "github:8:2"}}]})

    def test_matched_arms_under_one_comparison_do_not_collide_in_effort_at(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base_pair = {"url": "https://github.com/acme/lib/pull/42", "kind": "landed", "before": "a"*40, "after": "b"*40}
            revisions = {"parent": base_pair["before"], "fix": base_pair["after"]}
            adaptive_pair = {**base_pair, "assessment": "adaptive-v2"}
            fixed_pair = {**base_pair, "assessment": "fixed-control"}
            adaptive_case = project_pr.folder(adaptive_pair)
            fixed_case = project_pr.folder(fixed_pair)
            for case_dir, pair_doc in ((adaptive_case, adaptive_pair), (fixed_case, fixed_pair)):
                (root / case_dir).mkdir(parents=True)
                (root / case_dir / "comparison.json").write_text(json.dumps(pair_doc))
                (root / case_dir / "plan.json").write_text(json.dumps({"revisions": revisions}))
                (root / case_dir / "handoff.json").write_text(json.dumps(
                    {"revisions": revisions, "tasks": [{"jobStatus": "passed", "jobReceiptSha256": "e"*64}]}))

            adaptive_pos = {
                "position": "pr42-adaptive", "question": "Does it hold?", "control": "Unchanged branch.",
                "scope": "Finite pair.", "settings": {
                    "generate": {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"},
                    "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "low"},
                }, "effortBasis": {"generate": "Routine adaptive.", "domain": "Routine adaptive."}
            }
            fixed_pos = {
                "position": "pr42-fixed", "question": "Does it hold?", "control": "Unchanged branch.",
                "scope": "Finite pair.", "settings": {
                    "generate": {"client": "codex", "model": "gpt-6.2-astra", "effort": "ultra"},
                    "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "max"},
                }, "effortBasis": {"generate": "Fixed control.", "domain": "Fixed control."}
            }
            raw_adaptive = json.dumps({"schema": intake.POLICY, "stateName": "local",
                                       "positions": [adaptive_pos], "at": "2026-12-12T00:00:00Z"}).encode()
            raw_fixed = json.dumps({
                "schema": intake.POLICY, "stateName": "local",
                "effortPolicy": {
                    "reason": "Fixed-effort control arm",
                    "tiers": {
                        "routine": {"generate": "ultra", "setup": "high", "domain": "max"},
                        "transfer": {"generate": "ultra", "setup": "high", "domain": "max"},
                        "novel": {"generate": "ultra", "setup": "high", "domain": "max"},
                    },
                },
                "positions": [fixed_pos], "at": "2026-12-12T00:00:00Z"
            }).encode()
            (root / "wave-adaptive.json").write_bytes(raw_adaptive)
            (root / "wave-fixed.json").write_bytes(raw_fixed)

            link_a = {"path": "wave-adaptive.json", "sha256": hashlib.sha256(raw_adaptive).hexdigest(),
                      "comparison": "1"*64, "observation": "2"*64}
            link_f = {"path": "wave-fixed.json", "sha256": hashlib.sha256(raw_fixed).hexdigest(),
                      "comparison": "1"*64, "observation": "2"*64}
            entry_a = {"project": str(adaptive_case), "generation": "a1",
                       "member": {"position": "pr42-adaptive", "mergeIntake": link_a, "settings": adaptive_pos["settings"]}}
            entry_f = {"project": str(fixed_case), "generation": "f1",
                       "member": {"position": "pr42-fixed", "mergeIntake": link_f, "settings": fixed_pos["settings"]}}

            # Adaptive arm runs generate (low) and domain (low) first.
            for stage in ("generate", "domain"):
                p, rec = intake.effort_at(root, entry_a, stage)
                self.assertEqual((rec["phaseAttempt"], rec["automaticIncrease"]), (1, False))
                (root / p).parent.mkdir(parents=True, exist_ok=True)
                (root / p).write_text(json.dumps(rec))

            # Fixed-effort control arm runs generate (ultra) and domain (max) on the SAME comparison and handoff.
            for stage in ("generate", "domain"):
                p, rec = intake.effort_at(root, entry_f, stage)
                self.assertEqual((rec["phaseAttempt"], rec["automaticIncrease"], rec["increasesForSubject"]), (1, False, 0))
                (root / p).parent.mkdir(parents=True, exist_ok=True)
                (root / p).write_text(json.dumps(rec))

            # Escalating the SAME adaptive arm without a new handoff is still refused.
            retry_a = {"project": str(adaptive_case), "generation": "a2",
                       "member": {"position": "pr42-adaptive", "mergeIntake": link_a,
                                  "settings": {**adaptive_pos["settings"],
                                               "domain": {"client": "codex", "model": "gpt-6.2-astra", "effort": "high"}}}}
            with self.assertRaisesRegex(ValueError, "new deployment evidence"):
                intake.effort_at(root, retry_a, "domain")


if __name__ == "__main__":
    unittest.main()
