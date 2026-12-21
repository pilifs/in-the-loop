#!/usr/bin/env python3
"""Tests for durable brief records (`durable-brief/v1`): completeness contract regression,
validation, canonical definition-only digests, 3-way conflict reconciliation, defaults adoption,
queue/watcher integration, canonical writer custody (N166), privacy/embargo shareable export,
and the five real-work acceptance cases from Brief 16.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
sys.path.append(str(REPO / "lib/tools"))
from cost_tier import cost  # noqa: E402

import brief_batch  # noqa: E402
import brief_queue  # noqa: E402
import brief_records  # noqa: E402
import durable_brief  # noqa: E402
import proof_line  # noqa: E402
import queue_settings  # noqa: E402
import queue_state  # noqa: E402
import rounds  # noqa: E402
import run_record  # noqa: E402
import single_run  # noqa: E402
import sync  # noqa: E402
import writer_runs  # noqa: E402
from test_writer_workflows import Outage  # noqa: E402


def _sample_body(title: str = "# Sample durable brief") -> str:
    return (
        f"{title}\n\n"
        "Implement the requested capability.\n\n"
        "## Acceptance criteria\n\n"
        "- All unit and integration tests pass.\n"
        "- Documentation matches behavior.\n"
    )


def _sample_doc(root: Path | None = REPO, **overrides) -> dict:
    flat = {
        **queue_settings.DEFAULTS,
        "kind": "product",
        "setup": "none",
        "client": "agy",
        "model": "gemini-4-neon",
        "effort": "xhigh",
        "session": "e8f44f09-b8e5-4866-bcdc-de8b1923af95",
        "proofMode": "single-parent",
        "prompt": "aspirational-product",
        "holdAfter": "yes",
        "review": "auto",
        "reviewClient": "auto",
        "reviewEffort": "auto",
        **(overrides.pop("flat_settings", {})),
    }
    origins = {k: "entry" for k in flat}
    origins.update(overrides.pop("origins", {}))
    return durable_brief.build(
        brief_id=overrides.pop("brief_id", "sample-brief"),
        body=overrides.pop("body", _sample_body()),
        flat_settings=flat,
        origins=origins,
        root=root,
        **overrides,
    )


class CompletenessContract(unittest.TestCase):
    """Regression guard: any new executable setting, launch flag, or member field that can affect a launch
    must be represented in `durable-brief/v1`."""

    def test_every_queue_setting_is_represented_and_round_trips(self):
        self.assertEqual(
            set(queue_settings.DEFAULTS),
            set(durable_brief.SETTING_PATHS),
            "New queue_settings.DEFAULTS key(s) must be mapped in durable_brief.SETTING_PATHS and extract_flat_settings",
        )
        multiline_first = "Read {brief} carefully.\nLine 2 preserves exact indentation:\n  - keep placeholders\n  - keep {brief}\n"
        multiline_cont = "Continue {brief}.\nVerify all criteria.\n"
        multiline_setup_first = "Prepare {brief} and write {record}.\nCheck receipts.\n"
        multiline_setup_cont = "Continue setup for {brief}.\n"
        multiline_rev_first = "Review {brief} ({base}..{head}) for {domain_run}:\n{commits}\nUpdate {section}.\n"
        multiline_rev_cont = "Continue review of {brief}.\n"
        custom = {
            "generate": "gpt-6.3-astra",
            "generateClient": "codex",
            "generateEffort": "ultra",
            "generateSession": "new",
            "generateCompactAt": "500k",
            "generateKind": "product-planning",
            "generatedBrief": "end",
            "setupClient": "codex",
            "setup": "gpt-6.3-astra",
            "setupEffort": "high",
            "earlySetup": "no",
            "ending": "open",
            "client": "claude",
            "model": "claude-fable-5-2",
            "effort": "xhigh",
            "session": "new",
            "handover": "new",
            "handoverCompactAt": "400k",
            "workspace": "custom-ws",
            "holdAfter": "yes",
            "proofMode": "two-pr-fork",
            "aimsToUnblock": "entry-a, entry-b",
            "memory": "16G",
            "cycles": "3",
            "prompt": "aspirational-product",
            "kind": "product",
            "first": multiline_first,
            "continue": multiline_cont,
            "setupFirst": multiline_setup_first,
            "setupContinue": multiline_setup_cont,
            "review": "gemini-4-neon",
            "reviewClient": "agy",
            "reviewEffort": "xhigh",
            "reviewSession": "new",
            "reviewCycles": "2",
            "reviewHandover": "off",
            "reviewCompactAt": "350k",
            "reviewFirst": multiline_rev_first,
            "reviewContinue": multiline_rev_cont,
        }
        self.assertEqual(set(custom), set(queue_settings.DEFAULTS))
        doc = durable_brief.build(
            brief_id="complete-roundtrip",
            body=_sample_body("# Complete roundtrip"),
            flat_settings=custom,
            origins={k: "entry" for k in custom},
            root=REPO,
        )
        reparsed = durable_brief.parse(doc["raw"], strict=True, root=REPO)
        self.assertEqual(reparsed["definitionSha256"], doc["definitionSha256"])
        got = durable_brief.extract_flat_settings(reparsed["definition"])
        self.assertEqual(got, custom)

    def test_early_setup_requires_an_explicit_setting_and_compatible_phases(self):
        ambient = {"defaults": {"earlySetup": "yes"},
                   "kinds": {"product": {"settings": {"earlySetup": "yes"}}}}
        legacy = {"settingsBy": "kind", "kind": "product"}
        for entry in (legacy, {**legacy, "settings": {"earlySetup": "yes"}, "auto": ["earlySetup"]}):
            plan, origins = queue_settings.resolved(ambient, entry)
            self.assertEqual((plan["earlySetup"], origins["earlySetup"]), ("no", "built-in"))
        opted = queue_settings.effective(ambient, {**legacy, "settings": {"earlySetup": "yes"}})
        self.assertEqual(opted["earlySetup"], "yes")
        for incompatible in ({"member": {"slot": "x"}}, {"view": {"narrow": True}},
                             {"view": {"mode": "ordinary"}}, {"agent": {"beside": "other"}},
                             {"generatorRun": {"run": "prior"}}, {"brief": "awaiting.md"}, {"awaiting": {"round": 1}},
                             {"project": "sample"}, {"wholeBrief": {"revision": "1"}}):
            with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
                queue_settings.validate_early_setup(opted, incompatible)
        for value in ("maybe", True, 1, ""):
            with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
                queue_settings.checked({"earlySetup": value})
        with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
            _sample_doc(flat_settings={"earlySetup": "yes"})
        doc = _sample_doc(flat_settings={"setup": run_record.SETUP_MODEL, "earlySetup": "yes"})
        self.assertEqual(durable_brief.queue_metadata(doc)["pinnedSettings"]["earlySetup"], "yes")
        _, preview = durable_brief.adopt_defaults(doc, queue_data={"defaults": {}}, root=REPO,
                                                  actor="preview", include_explicit=True, preview=True)
        self.assertNotIn("earlySetup", {row["field"] for row in preview["settingChanges"]})

    def test_earlier_brief_keeps_digest_and_custody_without_an_early_setup_setting(self):
        doc = _sample_doc(flat_settings={"setup": run_record.SETUP_MODEL})
        definition = doc["definition"]
        definition["settings"]["execution"].pop("ending")
        definition["settings"]["origins"].pop("ending")
        definition["settings"]["execution"].pop("earlySetup")
        definition["settings"]["origins"].pop("earlySetup")
        sha = durable_brief.definition_digest(doc["body"], definition)
        for part in (doc, doc["header"], doc["delivery"]):
            part["definitionSha256"] = sha
        before = durable_brief.render_definition_only(doc)
        parsed = durable_brief.parse(before)
        self.assertEqual(durable_brief.render_definition_only(parsed), before)
        metadata = durable_brief.queue_metadata(parsed)
        self.assertNotIn("ending", metadata["pinnedSettings"])
        self.assertNotIn("earlySetup", metadata["pinnedSettings"])
        plan = queue_settings.effective({"defaults": {"earlySetup": "yes"}},
                                        {"settingsBy": "durable", "durableBrief": metadata})
        self.assertEqual(plan["earlySetup"], "no")
        self.assertEqual(plan["ending"], "bounded")
        updated = durable_brief.amend(parsed, expected=sha, actor="user", reason="Prepare ahead",
                                      settings_updates={"earlySetup": "yes"})
        self.assertEqual(updated["header"]["predecessor"], sha)
        self.assertEqual(durable_brief.extract_flat_settings(updated["definition"])["earlySetup"], "yes")

    def test_every_single_run_launch_flag_member_field_and_whole_brief_field_is_represented(self):
        parser = single_run.build_parser()
        commands = next(action.choices for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        launch_parsers = [parser, *(commands[phase] for phase in ("start", "setup", "generate", "review"))]
        launch_flags = {action.dest for p in launch_parsers for action in p._actions if action.dest != "help"}
        self.assertEqual(launch_flags, set(durable_brief.LAUNCH_FLAG_REPRESENTATION))

        # Member phase fields from rounds.PHASE_FIELDS
        expected_member_pairs = {(p, f) for p, fields in rounds.PHASE_FIELDS.items() for f in fields}
        self.assertEqual(
            expected_member_pairs,
            set(durable_brief.MEMBER_FIELD_REPRESENTATION),
            "New rounds.PHASE_FIELDS entry must be represented in durable_brief.MEMBER_FIELD_REPRESENTATION",
        )
        # Every PHASE_KEYS item is covered by SETTING_PATHS
        phase_keys = {k for keys in queue_settings.PHASE_KEYS.values() for k in keys}
        self.assertTrue(phase_keys <= set(durable_brief.SETTING_PATHS))


class FormatDigestAndValidation(unittest.TestCase):
    def test_definition_digest_excludes_self_and_delivery_annotations(self):
        doc = _sample_doc()
        sha0 = doc["definitionSha256"]
        def_bytes_0 = durable_brief.render_definition_only(doc)

        # Deliver runtime binding, run record, result, review annotation, and result correction
        doc1, applied1 = durable_brief.deliver_event(doc, {
            "eventId": "ev-bind-1",
            "kind": "runtime-binding",
            "at": "2026-12-13T03:00:00Z",
            "payload": {"phase": "domain", "attempt": 1, "state": "running", "run": "sample-brief"},
        })
        self.assertTrue(applied1)
        doc2, applied2 = durable_brief.deliver_event(doc1, {
            "eventId": "ev-res-1",
            "kind": "result-recorded",
            "at": "2026-12-13T03:30:00Z",
            "payload": {"status": "completed", "summary": "All checks passed.", "resultRevision": "deadbeef1234"},
        })
        self.assertTrue(applied2)
        self.assertEqual(doc2["definitionSha256"], sha0)
        self.assertEqual(durable_brief.render_definition_only(doc2), def_bytes_0)
        reparsed = durable_brief.parse(doc2["raw"], strict=True, root=REPO)
        self.assertEqual(reparsed["definitionSha256"], sha0)
        self.assertEqual(reparsed["delivery"]["results"]["status"], "completed")

    def test_validation_rejects_unsupported_version_misspelled_keys_and_tampered_digest(self):
        doc = _sample_doc()
        # Unsupported version
        bad_ver = doc["raw"].replace("format: durable-brief/v1", "format: durable-brief/v99", 1)
        with self.assertRaisesRegex(durable_brief.Problem, "unsupported durable brief version"):
            durable_brief.parse(bad_ver, strict=True)

        # Misspelled executable setting in durable JSON
        tampered_def = copy.deepcopy(doc["definition"])
        tampered_def["settings"]["phases"]["domain"]["effrot"] = "max"
        with self.assertRaisesRegex(durable_brief.Problem, r"settings\.phases\.domain.*effrot"):
            durable_brief.validate_definition(tampered_def)
        for field, invalid in (("settings.launchArgs", "verdictWiat"), ("wholeBrief", "postions")):
            bad = copy.deepcopy(doc["definition"])
            durable_brief._get_nested(bad, tuple(field.split(".")))[invalid] = 1
            with self.assertRaisesRegex(durable_brief.Problem, field + ".*" + invalid):
                durable_brief.validate_definition(bad)
        incomplete = copy.deepcopy(doc["definition"])
        del incomplete["settings"]["phases"]["domain"]["model"]
        with self.assertRaisesRegex(durable_brief.Problem, "domain.*model"):
            durable_brief.validate_definition(incomplete)

        # Misspelled setting in legacy frontmatter
        with self.assertRaisesRegex(queue_settings.Problem, "unknown setting.*modle"):
            durable_brief.parse("---\nqueue.modle: gpt-6.3-astra\n---\n# Legacy\n", strict=True)

        with mock.patch.object(brief_records, "_git_show", return_value=doc["raw"]):
            snapshot = brief_records.reconstruct(REPO, "old-name.md", queue_root=REPO, at_git_rev="old")
            self.assertEqual(snapshot["raw"], doc["raw"])

        # Tampered body claiming same immutable revision digest
        tampered_body = doc["raw"].replace("All unit and integration tests pass.", "Changed without amending.")
        with self.assertRaises(durable_brief.ConflictError):
            durable_brief.parse(tampered_body, strict=True)

    def test_amendment_predecessor_check_and_three_way_conflict_reconciliation(self):
        base = _sample_doc(brief_id="reconcile-test")
        # Side A amends authored prose (rev 1 -> rev 2)
        side_a = durable_brief.amend(
            base,
            expected=base["definitionSha256"],
            actor="author-a",
            reason="Add third acceptance criterion",
            kind="source-amendment",
            body=base["body"] + "- Add clean-checkout readback check.\n",
            root=REPO,
        )
        self.assertEqual(side_a["header"]["revision"], 2)
        self.assertEqual(side_a["header"]["predecessor"], base["definitionSha256"])

        # Stale edit without reconcile_base raises ConflictError
        with self.assertRaises(durable_brief.ConflictError):
            durable_brief.amend(
                side_a,
                expected=base["definitionSha256"],
                actor="operator-b",
                reason="Change effort",
                settings_updates={"effort": "high"},
                root=REPO,
            )

        # Stale edit WITH reconcile_base merges disjoint prose + settings cleanly into rev 3
        merged = durable_brief.amend(
            side_a,
            expected=base["definitionSha256"],
            actor="operator-b",
            reason="Lower effort while preserving concurrent prose edit",
            settings_updates={"effort": "high", "holdAfter": "no"},
            reconcile_base=base,
            root=REPO,
        )
        self.assertEqual(merged["header"]["revision"], 3)
        self.assertIn("Add clean-checkout readback check.", merged["body"])
        self.assertEqual(durable_brief.extract_flat_settings(merged["definition"])["effort"], "high")
        self.assertEqual(durable_brief.extract_flat_settings(merged["definition"])["holdAfter"], "no")
        self.assertEqual(
            merged["delivery"]["changelog"][-1]["reconciledFrom"],
            [base["definitionSha256"], side_a["definitionSha256"]],
        )

        # Conflicting edits to the same setting surface structured conflict without silent overwrite
        side_c = durable_brief.amend(
            base,
            expected=base["definitionSha256"],
            actor="operator-c",
            reason="Set effort to medium",
            settings_updates={"effort": "medium"},
            root=REPO,
        )
        with self.assertRaises(durable_brief.ConflictError) as ctx:
            durable_brief.amend(
                side_c,
                expected=base["definitionSha256"],
                actor="operator-d",
                reason="Set effort to low",
                settings_updates={"effort": "low"},
                reconcile_base=base,
                root=REPO,
            )
        self.assertTrue(any("effort" in c["field"] for c in ctx.exception.conflicts))

    def test_review_notes_merge_with_launch_without_changing_reviewed_inputs(self):
        base = _sample_doc()
        launch, _ = durable_brief.deliver_event(base, {
            "eventId": "launch", "kind": "run-recorded", "at": "2026-12-15T16:08:27Z",
            "payload": {"phase": "review", "runId": "review", "status": "started"}})
        reviewed, _ = durable_brief.add_review_notes(base, "review", "Checked", "2026-12-15T16:15:49Z")
        expected, _ = durable_brief.add_review_notes(launch, "review", "Checked", "2026-12-15T16:15:49Z")

        def merge(a, b):
            return durable_brief.merge_deliveries(base["raw"], a["raw"], b["raw"])

        self.assertEqual(merge(launch, reviewed), expected["raw"])
        self.assertEqual(merge(reviewed, launch), expected["raw"])
        self.assertEqual(merge(expected, reviewed), expected["raw"])
        changed = copy.deepcopy(reviewed)
        changed["delivery"]["annotations"][0]["text"] = "different content under the same event ID"
        changed["raw"] = durable_brief.render(changed)
        with self.assertRaises(durable_brief.ConflictError):
            merge(expected, changed)
        with self.assertRaises(durable_brief.ConflictError):
            merge(launch, _sample_doc(body="Different instructions."))

    def test_idempotent_and_causal_delayed_event_delivery(self):
        doc = _sample_doc(brief_id="delivery-order")
        corr = {
            "eventId": "ev-corr-2",
            "kind": "result-correction",
            "at": "2026-12-13T05:00:00Z",
            "causalOrder": ["2026-12-13T05:00:00Z", "002"],
            "actor": "reviewer",
            "reason": "Corrected verdict after audit",
            "payload": {"status": "completed-with-caveats", "summary": "Corrected: one open handover remains.",
                        "items": [{"id": "pilot", "status": "corrected"}]},
        }
        doc, applied = durable_brief.deliver_event(doc, corr)
        self.assertTrue(applied)
        # Redelivering exact same eventId is a no-op (single changelog entry)
        before_count = len(doc["delivery"]["changelog"])
        doc_dup, applied_dup = durable_brief.deliver_event(doc, corr)
        self.assertFalse(applied_dup)
        self.assertEqual(len(doc_dup["delivery"]["changelog"]), before_count)

        # Delayed older result-recorded arrives AFTER newer correction: must NOT overwrite newer correction!
        delayed = {
            "eventId": "ev-orig-1",
            "kind": "result-recorded",
            "at": "2026-12-13T04:00:00Z",
            "causalOrder": ["2026-12-13T04:00:00Z", "001"],
            "actor": "watcher",
            "reason": "Initial result (delayed delivery)",
            "payload": {"status": "completed", "summary": "Initial uncorrected summary.", "resultRevision": "original",
                        "items": [{"id": "pilot", "status": "initial", "revision": "original"}]},
        }
        doc_final, applied_delayed = durable_brief.deliver_event(doc, delayed)
        self.assertTrue(applied_delayed)
        self.assertEqual(doc_final["delivery"]["results"]["status"], "completed-with-caveats")
        self.assertEqual(doc_final["delivery"]["results"]["summary"], "Corrected: one open handover remains.")
        self.assertEqual(doc_final["delivery"]["results"]["resultRevision"], "original")
        self.assertEqual(doc_final["delivery"]["results"]["items"],
                         [{"id": "pilot", "status": "corrected", "revision": "original"}])
        ordered, _ = durable_brief.deliver_event(_sample_doc(brief_id="delivery-order"), delayed)
        ordered, _ = durable_brief.deliver_event(ordered, corr)
        self.assertEqual(ordered["delivery"]["results"], doc_final["delivery"]["results"])
        correction = next(c for c in ordered["delivery"]["changelog"] if c["eventId"] == "ev-corr-2")
        self.assertIn({"field": "results.status", "before": "completed", "after": "completed-with-caveats"},
                      correction["changes"])
        # Causal order preserved in changelog (ev-orig-1 ordered before ev-corr-2)
        ids = [c["eventId"] for c in doc_final["delivery"]["changelog"]]
        self.assertLess(ids.index("ev-orig-1"), ids.index("ev-corr-2"))


class QueueAndWatcherIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root / "home"))
        (self.root / "llm-dlc" / "loops").mkdir(parents=True)
        (self.root / "llm-dlc" / "loop-summaries").mkdir(parents=True)
        # Copy real kinds file and prompt templates so resolution works realistically
        for rel in (
            "llm-dlc/loops/brief-kinds.json",
            "llm-dlc/loops/domain-prompt-aspirational.md",
            "llm-dlc/loops/domain-prompt-aspirational-product.md",
            "llm-dlc/loops/setup-agent-template.md",
            "llm-dlc/loops/review-agent-template.md",
            run_record.GENERATE_TEMPLATE,
            run_record.GENERATE_HANDOFF,
        ):
            src = REPO / rel
            dst = self.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src.read_text())

    def tearDown(self):
        self.tmp.cleanup()

    def test_authored_durable_brief_dedup_conflict_defaults_immunity_and_adoption(self):
        multiline = "Work strictly on {brief}.\nKeep every line:\n  1. First\n  2. Second\n"
        doc = _sample_doc(
            root=self.root,
            brief_id="durable-alpha",
            queue_name="durable-alpha",
            family="alpha-fam",
            flat_settings={"client": "codex", "model": "gpt-6.2-astra", "effort": "high", "session": "new", "first": multiline},
            origins={"client": "kind product", "model": "kind product", "effort": "kind product", "session": "entry", "first": "entry"},
        )
        # Rename file completely: queueName and family MUST survive renaming/moving
        renamed = self.root / "external" / "99-renamed-copy.md"
        renamed.parent.mkdir(parents=True)
        renamed.write_text(doc["raw"])

        with mock.patch.object(brief_queue, "commit"):
            entry = brief_queue.add(self.root, renamed)
        self.assertEqual(entry["name"], "durable-alpha")
        self.assertEqual(entry["family"]["key"], "alpha-fam")
        self.assertEqual(entry[queue_settings.SETTINGS_BY], "durable")
        self.assertEqual(entry["durableBrief"]["definitionSha256"], doc["definitionSha256"])

        # Copied file with same briefId, revision, and content resolves to the existing entry (zero duplicates!)
        second_copy = self.root / "external" / "second-location-copy.md"
        second_copy.write_text(doc["raw"])
        with mock.patch.object(brief_queue, "commit") as mocked_commit:
            resolved_again = brief_queue.add(self.root, second_copy)
        self.assertTrue(resolved_again.get("resolvedExisting"))
        self.assertEqual(resolved_again["name"], "durable-alpha")
        mocked_commit.assert_not_called()

        # Different payload claiming the SAME immutable revision surfaces ConflictError!
        forged_def = copy.deepcopy(doc["definition"])
        forged_def["settings"]["phases"]["domain"]["effort"] = "max"
        forged_sha = durable_brief.definition_digest(doc["body"], forged_def)
        forged = copy.deepcopy(doc)
        forged["definition"] = forged_def
        forged["definitionSha256"] = forged_sha
        forged["header"]["definitionSha256"] = forged_sha
        forged["delivery"]["definitionSha256"] = forged_sha
        forged_path = self.root / "external" / "conflicting-rev1.md"
        forged_path.write_text(durable_brief.render(forged))
        with self.assertRaises(durable_brief.ConflictError):
            brief_queue.add(self.root, forged_path)

        # Mutate ambient brief-kinds.json AND prompt template on disk: admitted durable plan MUST NOT drift!
        kinds_p = self.root / queue_settings.KINDS
        kdoc = json.loads(kinds_p.read_text())
        kdoc["kinds"]["product"]["settings"]["model"] = "claude-opus-5-6"
        kdoc["kinds"]["product"]["settings"]["client"] = "claude"
        kinds_p.write_text(json.dumps(kdoc, indent=1))
        (self.root / "llm-dlc/loops/domain-prompt-aspirational-product.md").write_text(
            "## First text\n\nCHANGED TEMPLATE {brief}\n\n## Continue message\n\nCHANGED CONTINUE {brief}\n"
        )

        qdata = queue_state.read(self.root)
        stored_entry = next(e for e in qdata["entries"] if e["name"] == "durable-alpha")
        eff, _ = queue_settings.resolved(qdata, stored_entry)
        self.assertEqual(eff["client"], "codex")
        self.assertEqual(eff["model"], "gpt-6.2-astra")
        self.assertEqual(eff["effort"], "high")
        self.assertEqual(eff["first"], multiline)

        # prompt_files uses embedded texts (not mutated template!)
        p_first, p_cont = brief_queue.prompt_files(self.root, stored_entry, eff)
        self.assertIn("  1. First\n  2. Second", p_first.read_text())
        self.assertNotIn("CHANGED CONTINUE", p_cont.read_text())

        # Explicit adopt-defaults previews diff with zero changes, then adopts with reason
        copy_file = self.root / stored_entry["copy"]
        loaded = durable_brief.parse(copy_file.read_text(), strict=True, root=self.root)
        rebound = durable_brief.amend(loaded, expected=1, actor="tester", reason="Move workspace",
                                      settings_updates={"workspace": "other"}, root=self.root)
        self.assertEqual(rebound["definition"]["prompts"], loaded["definition"]["prompts"])
        _, preview = durable_brief.adopt_defaults(loaded, queue_data=qdata, root=self.root, actor="tester", preview=True)
        self.assertTrue(preview["hasChanges"])
        self.assertTrue(any(c["field"] == "model" and c["after"] == "claude-opus-5-6" for c in preview["settingChanges"]))
        self.assertTrue(any(c["field"] == "continue" for c in preview["promptTemplateChanges"]))

        adopted, applied_rep = durable_brief.adopt_defaults(
            loaded, queue_data=qdata, root=self.root, actor="tester", reason="Adopt updated product defaults", preview=False
        )
        self.assertEqual(adopted["header"]["revision"], 2)
        self.assertEqual(adopted["header"]["predecessor"], doc["definitionSha256"])
        self.assertEqual(adopted["delivery"]["changelog"][-1]["kind"], "defaults-adoption")
        self.assertEqual(adopted["definition"]["prompts"]["domain"]["continue"], "CHANGED CONTINUE {brief}")

        # Shareable-result record refused from direct dispatch
        shareable = durable_brief.to_shareable(doc, root=self.root)
        sh_path = self.root / "external" / "shared-only.md"
        sh_path.write_text(shareable["raw"])
        with self.assertRaisesRegex(queue_settings.Problem, "shareable-result"):
            brief_queue.add(self.root, sh_path)

    def test_queued_phase_texts_survive_template_drift_and_require_the_admitted_revision(self):
        doc = _sample_doc(root=self.root, flat_settings={"setup": run_record.SETUP_MODEL,
                                                        "generate": run_record.GENERATE_MODEL})
        path = self.root / "admitted.md"
        path.write_text(doc["raw"])
        for phase in ("setup", "generate", "review"):
            prompts = doc["definition"]["prompts"][phase]
            (self.root / prompts["templatePath"]).write_text("## First text\nchanged\n## Continue message\nchanged\n")
            files = ["--input", str(path), "--output", "out.md"] if phase == "generate" else ["--brief", str(path)]
            argv = [phase, f"test-{phase}", *files, "--queue-record", json.dumps({
                "phase": phase, "definitionSha256": doc["definitionSha256"], "briefRevision": 1,
            })]
            with self.subTest(phase=phase), mock.patch.object(single_run, "cmd_start", return_value=0) as start, \
                    mock.patch.object(single_run, "review_range", return_value=("base", "head", "changes")):
                self.assertEqual(single_run.main(argv, root=self.root), 0)
                args = start.call_args.args[1]
                for field, key in (("prompt", "first"), ("continue", "continue")):
                    self.assertIn(prompts[key].split("{")[0], getattr(args, field))
                    self.assertIn("admitted.md", getattr(args, field))

        domain = _sample_doc(root=self.root, flat_settings={"first": "Read {brief}", "continue": "Resume {brief}"})
        path.write_text(domain["raw"])
        with mock.patch.object(brief_queue, "commit"):
            entry = brief_queue.add(self.root, path)
        data = queue_state.read(self.root)
        path.write_text(durable_brief.amend(domain, expected=1, actor="editor", reason="New scope",
                                             body="# A different task")["raw"])
        with mock.patch.object(brief_queue, "onto_line"), mock.patch.object(brief_queue, "run_tool") as start:
            with self.assertRaisesRegex(durable_brief.ConflictError, "admitted"):
                brief_queue.step(self.root, data, entry, queue_settings.effective(data, entry), "domain-start", False)
            start.assert_not_called()

    def test_planning_admission_and_restart_keep_the_verified_handoff(self):
        kind = "product-planning"
        template = run_record.PLANNING_TEMPLATE
        old, new = run_record.LEGACY_PLANNING_HANDOFF, run_record.PLANNING_HANDOFF
        for rel in (template, old, new):
            (self.root / rel).write_bytes((REPO / rel).read_bytes())
        self.assertEqual(durable_brief.sha256_bytes((self.root / old).read_bytes()),
                         "48ea2d7f11b262da4debca3af5554af9441365482b93c8b4b66ac9236bbcfc7b")
        self.assertNotIn("ARCHITECTURE.md", (self.root / new).read_text())

        def admission(handoff):
            # Issue the previous definition through the same writer with its old selection.
            with mock.patch.dict(run_record.GENERATE_KINDS, {kind: (template, handoff)}):
                return _sample_doc(root=self.root, flat_settings={"generate": run_record.GENERATE_MODEL,
                                                                  "generateKind": kind})

        def launch(doc, name):
            path = self.root / "proposal.md"
            path.write_text(doc["raw"])
            args = single_run.build_parser().parse_args([
                "generate", name, "--input", str(path), "--output", "out.md", "--kind", kind,
                "--queue-record", json.dumps({"phase": "generate", "definitionSha256": doc["definitionSha256"]})])
            run = single_run.Run(self.root, name)
            with mock.patch.object(single_run, "cmd_start", return_value=0):
                self.assertEqual(single_run.cmd_generate(run, args), 0)
            single_run.prepare_leg_files(run, True, args.prompt, getattr(args, "continue"), {})
            first = run.first.read_text()
            single_run.prepare_leg_files(run, False, None, None, {})
            return first, run.first.read_text()

        frozen = admission(old)
        current = _sample_doc(root=self.root, flat_settings={"generate": run_record.GENERATE_MODEL,
                                                            "generateKind": kind})
        for doc, name, selected in ((frozen, "old", old), (current, "new", new)):
            for text in launch(doc, name):
                for rel in (selected, "proposal.md", "out.md", single_run.generation_record("out.md")):
                    self.assertIn(f"`{rel}`", text)
                self.assertNotIn("ARCHITECTURE.md", text)
        (self.root / old).write_text("Changed after admission")
        with self.assertRaisesRegex(single_run.Problem, "handoffSha256"):
            launch(frozen, "changed")
        with self.assertRaisesRegex(single_run.Problem, "handoffPath"):
            launch(admission(run_record.GENERATE_HANDOFF), "wrong-role")

    def test_generated_brief_handoff_h1_validation_setup_notes_and_idempotent_landing(self):
        # Set up a parent PR-list entry whose generator wrote a durable-brief/v1 child
        pr_url = "https://github.com/FasterXML/jackson-core/pull/1847"
        list_file = self.root / "external" / "pr-list.md"
        list_file.parent.mkdir(parents=True, exist_ok=True)
        list_file.write_text(f"---\nqueue.generate: none\n---\n{pr_url}\n")
        disabled = brief_records.reconstruct(self.root, str(list_file), include_git_history=False)
        self.assertFalse(disabled["definition"]["settings"]["phases"]["generate"]["enabled"])
        list_file.write_text(f"{pr_url}\n")
        migrated = brief_records.reconstruct(self.root, str(list_file), include_git_history=False)
        self.assertTrue(migrated["definition"]["settings"]["phases"]["generate"]["enabled"])

        with mock.patch.object(brief_queue, "commit"):
            parent = brief_queue.add(self.root, list_file, name="gen-list")
        self.assertEqual(durable_brief.extract_flat_settings(migrated["definition"]),
                         queue_settings.effective(queue_state.read(self.root), parent))

        # 1. Missing H1 inside durable brief body -> rejected!
        bad_child = _sample_doc(
            root=self.root,
            brief_id="gen-list-brief",
            body=f"No heading here, only {pr_url}\n",
            flat_settings={"setup": "claude-opus-5-6", "generate": "none"},
        )
        gen_path = self.root / parent["brief"]
        gen_path.write_text(bad_child["raw"])
        qdata = queue_state.read(self.root)
        p_entry = next(e for e in qdata["entries"] if e["name"] == "gen-list")
        # Clear routingFile for focused H1 + PR test
        queue_state.discard_field(p_entry, "routingFile", None)
        with self.assertRaisesRegex(queue_settings.Problem, "does not start with a title"):
            brief_queue.written_brief(self.root, qdata, p_entry)
        missing_pr = _sample_doc(root=self.root, brief_id="gen-list-brief", body="# Title only",
                                 lineage={"kind": "generated-child", "sourcePath": pr_url})
        gen_path.write_text(missing_pr["raw"])
        with self.assertRaisesRegex(queue_settings.Problem, "does not name 1"):
            brief_queue.written_brief(self.root, qdata, p_entry)

        # 2. Valid H1 + PR URL inside durable brief body (even with leading durable frontmatter!) -> accepted!
        good_child = _sample_doc(
            root=self.root,
            brief_id="gen-list-brief",
            body=f"# Generated verification brief\n\nVerify {pr_url} on its pinned revisions.\n",
            flat_settings={"setup": "claude-opus-5-6", "generate": "none", "kind": "pull-requests"},
            lineage={"kind": "generated-child", "parentBriefId": "gen-list"},
        )
        gen_path.write_text(good_child["raw"])
        with mock.patch.object(brief_queue, "commit"):
            brief_queue.written_brief(self.root, qdata, p_entry)
        self.assertEqual(p_entry["queued"], "gen-list-brief")
        children = [e for e in qdata["entries"] if e.get("generatedBy") == "gen-list"]
        self.assertEqual(len(children), 1)

        # 3. Repeated landing of written_brief is idempotent: one logical child, zero duplicates!
        with mock.patch.object(brief_queue, "commit") as mocked_commit:
            brief_queue.written_brief(self.root, qdata, p_entry)
        self.assertEqual(len([e for e in qdata["entries"] if e.get("generatedBy") == "gen-list"]), 1)
        mocked_commit.assert_not_called()

        # 4. Setup notes routed through single_run.cmd_notes amend the durable brief cleanly
        child_copy = self.root / children[0]["copy"]
        setup_rec = self.root / "llm-dlc/loops/gen-list-brief-setup.md"
        setup_rec.write_text(
            "## Setup record\n\n"
            + "\n\n".join(f"### {sec}\n\nVerified item for {sec}." for sec in run_record.SETUP_SECTIONS)
            + "\n"
        )
        setup_run = single_run.Run(self.root, "gen-list-brief-setup")
        setup_run.update(name="gen-list-brief-setup", setup={"brief": children[0]["copy"], "record": "llm-dlc/loops/gen-list-brief-setup.md"})
        with mock.patch("sys.stdout"):
            self.assertEqual(single_run.cmd_notes(setup_run, []), 0)
        amended = durable_brief.parse(child_copy.read_text(), strict=True, root=self.root)
        self.assertEqual(amended["header"]["revision"], 2)
        self.assertEqual(amended["header"]["predecessor"], good_child["definitionSha256"])
        self.assertEqual(amended["definition"]["identity"]["lineage"]["preSetupSha256"], good_child["definitionSha256"])
        self.assertIn("## Setup record", amended["body"])
        self.assertEqual(amended["delivery"]["changelog"][-1]["kind"], "setup-handoff")

    def test_portability_rebind_and_shareable_privacy_embargo_scrubbing(self):
        secret_note = "round4-hint.md"
        private_prompt = "Private reviewer prompt mentioning {brief} and /home/secretuser/private.txt\n"
        doc = _sample_doc(
            root=self.root,
            brief_id="privacy-case",
            body=f"# Privacy case\n\nNote containing {secret_note} and /home/alice/work/file.md.\n",
            flat_settings={
                "client": "agy",
                "model": "gemini-4-neon",
                "effort": "xhigh",
                "session": "11111111-2222-3333-4444-555555555555",
                "first": private_prompt,
            },
        )
        # Amend inline prompt so the OLD changelog entry also holds a historical private prompt value!
        doc2 = durable_brief.amend(
            doc,
            expected=doc["definitionSha256"],
            actor="author",
            reason=f"Removed {secret_note} from prompt",
            kind="prompt-change",
            settings_updates={"first": "Updated prompt for {brief} still mentioning /home/alice/path.\n"},
            member_updates={"views": [{"name": secret_note, "description": "see ~/private/view"}]},
            root=self.root,
        )
        # Simulate worker_view sealed.json holding an unsealed embargoed round
        sealed_dir = self.root / "llm-dlc/loops/rounds/privacy-case"
        sealed_dir.mkdir(parents=True)
        (sealed_dir / "sealed.json").write_text(json.dumps({
            "schema": "round-sealed/v1", "parent": "privacy-case",
            "notes": {secret_note: {"sha256": "a" * 64, "until": "4"}},
        }))

        # Clean-checkout portability preview reports missing fixed agy session with ZERO side effects
        qdata = {"version": 1, "defaults": {}, "entries": [], "kinds": queue_settings.load_kinds(self.root)}
        port = durable_brief.portability_check(doc2, self.root, queue_data=qdata)
        self.assertEqual(port["sideEffects"], "none")
        self.assertFalse(port["portable"])
        self.assertTrue(any(m["kind"] == "session" and m["target"] == "11111111-2222-3333-4444-555555555555" for m in port["missingPrerequisites"]))

        # When the agy session binding exists on the host, portability reports `bound` with its bindingFile
        bdir = self.root / "llm-dlc/loop-summaries/agent-sessions"
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / "11111111-2222-3333-4444-555555555555.json").write_text(json.dumps({
            "client": "agy",
            "thread": "11111111-2222-3333-4444-555555555555",
        }))
        port_bound = durable_brief.portability_check(doc2, self.root, queue_data=qdata)
        self.assertTrue(port_bound["portable"])
        self.assertEqual(port_bound["phases"]["domain"]["state"], "bound")
        self.assertTrue(port_bound["phases"]["domain"]["bindingFile"].endswith("11111111-2222-3333-4444-555555555555.json"))

        # Shareable export scrubs embargoed term, host paths, local traces, AND historical changelog values!
        doc2 = durable_brief.amend(
            doc2, expected=2, actor="operator", reason="Move off 11111111-2222-3333-4444-555555555555",
            settings_updates={"session": "new"}, kind="rebinding",
        )
        doc2, _ = durable_brief.deliver_event(doc2, {
            "eventId": "evidence", "kind": "result-recorded", "payload": {"evidenceLinks": [
                {"path": "unapproved.md", "approved": False},
                {"path": "undecided.md"},
                {"path": "report.md", "approved": True, "sha256": "b" * 64},
            ]},
        })
        shared = durable_brief.to_shareable(doc2, root=self.root)
        self.assertEqual(shared["header"]["recordKind"], "shareable-result")
        self.assertEqual(shared["delivery"]["results"]["sourceDefinitionSha256"], doc2["definitionSha256"])
        self.assertEqual(shared["delivery"]["results"]["sourceRevision"], doc2["header"]["revision"])
        self.assertNotIn(secret_note, shared["raw"])
        self.assertNotIn("/home/alice/", shared["raw"])
        self.assertNotIn("/home/secretuser/", shared["raw"])
        self.assertNotIn("11111111-2222-3333-4444-555555555555", shared["raw"])
        self.assertNotIn("~/private/view", shared["raw"])
        self.assertNotIn("unapproved.md", shared["raw"])
        self.assertNotIn("undecided.md", shared["raw"])
        self.assertNotIn("Private reviewer prompt", shared["raw"])
        labels = {w["label"] for w in shared["definition"]["withheld"]}
        self.assertIn("withheld:embargoed-evaluator", labels)
        self.assertIn("withheld:private-prompt", labels)
        self.assertIn("withheld:host-path", labels)
        # Reparsing shareable copy succeeds cleanly
        reparsed = durable_brief.parse(shared["raw"], strict=True)
        self.assertEqual(reparsed["header"]["recordKind"], "shareable-result")
        self.assertEqual(durable_brief.to_shareable(reparsed, root=self.root)["raw"], shared["raw"])
        (self.root / "report.md").write_text("different evidence")
        port = durable_brief.portability_check(reparsed, self.root)
        self.assertFalse(port["portable"])
        self.assertEqual([p["kind"] for p in port["missingPrerequisites"]], ["evidence-link-digest"])

    def test_ordinary_watcher_dispatch_smoke_and_cli_set_amendment(self):
        doc = _sample_doc(
            root=self.root,
            brief_id="smoke-watch",
            queue_name="smoke-watch",
            flat_settings={"client": "codex", "model": "gpt-6.2-astra", "effort": "high", "session": "new", "setup": "none", "review": "none"},
        )
        src = self.root / "llm-dlc/loops/smoke-watch.md"
        durable_brief.write_atomic(src, doc["raw"])
        with mock.patch.object(brief_queue, "commit"):
            brief_queue.add(self.root, src)

        # Amend via `brief_queue.py set --reason ...` -> bumps durable revision & updates copy
        set_args = argparse.Namespace(name="smoke-watch", settings=["effort=max"], reason="Raise effort for smoke dispatch", expected=None)
        with mock.patch.object(brief_queue, "commit"), mock.patch("sys.stdout"):
            brief_queue.cli_set(self.root, set_args)

        qdata = queue_state.read(self.root)
        entry = next(e for e in qdata["entries"] if e["name"] == "smoke-watch")
        rev2_doc = durable_brief.parse(src.read_text(), strict=True, root=self.root)
        self.assertEqual(rev2_doc["header"]["revision"], 2)
        self.assertEqual(entry["durableBrief"]["revision"], 2)
        self.assertEqual(entry["durableBrief"]["definitionSha256"], rev2_doc["definitionSha256"])

        # Dispatch domain-start through ordinary watcher `step` (mocking only run_tool spawn)
        eff, _ = queue_settings.resolved(qdata, entry)
        captured_cmd = []

        def fake_run_tool(root, *cmd_args):
            captured_cmd.append(cmd_args)
            run_obj = single_run.Run(root, "smoke-watch")
            qrec_idx = cmd_args.index("--queue-record") + 1
            qrec = json.loads(cmd_args[qrec_idx])
            run_obj.update(
                name="smoke-watch",
                client="codex",
                model="gpt-6.2-astra",
                effort="max",
                session="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                workspace=eff["workspace"],
                base="abc123456789",
                queue=qrec,
                legs=[{
                    "started": "2026-12-13T03:00:00Z",
                    "client": "codex",
                    "model": "gpt-6.2-astra",
                    "effort": "max",
                    "definitionSha256": qrec["definitionSha256"],
                    "briefRevision": qrec["briefRevision"],
                }],
            )
            return {"session": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "model": "gpt-6.2-astra"}

        with (
            mock.patch.object(brief_queue, "onto_line", return_value="ok"),
            mock.patch.object(brief_queue, "run_tool", side_effect=fake_run_tool),
        ):
            started = brief_queue.step(self.root, qdata, entry, eff, "domain-start", False)
        self.assertEqual(started["ranWith"]["definitionSha256"], rev2_doc["definitionSha256"])
        self.assertEqual(started["ranWith"]["briefRevision"], 2)

        # Delivery recorded on brief file without mutating definitionSha256!
        after_launch = durable_brief.parse(src.read_text(), strict=True, root=self.root)
        self.assertEqual(after_launch["definitionSha256"], rev2_doc["definitionSha256"])
        self.assertTrue(any(r["runId"] == "smoke-watch" and r["briefRevision"] == 2 for r in after_launch["delivery"]["runs"]))

        # An amendment before landing changes the next attempt's instructions only. At one-second
        # resolution the landing may have exactly the same stamp as the launch.
        future = durable_brief.amend(after_launch, expected=2, body="# Further work", actor="tester",
                                     reason="Future instruction")
        durable_brief.write_atomic(src, future["raw"])
        stamp = after_launch["delivery"]["runs"][0]["at"]
        self.assertTrue(brief_records.record_landing_on_file(self.root, entry, "domain", "smoke-watch", "cafebabe1234", at=stamp))
        self.assertFalse(brief_records.record_landing_on_file(self.root, entry, "domain", "smoke-watch", "cafebabe1234"))
        after_land = durable_brief.parse(src.read_text(), strict=True, root=self.root)
        self.assertEqual(after_land["definitionSha256"], future["definitionSha256"])
        self.assertEqual(after_land["delivery"]["runs"][0]["briefRevision"], 2)
        self.assertEqual(after_land["delivery"]["runs"][0]["landedRevision"], "cafebabe1234")
        bound = next(b for b in after_land["delivery"]["runtimeBindings"] if b["phase"] == "domain")
        self.assertEqual((bound["state"], bound["revision"]), ("completed", 2))
        self.assertEqual(after_land["delivery"]["results"]["resultRevision"], "cafebabe1234")
        self.assertEqual(after_land["delivery"]["results"]["consumedDefinitionSha256"], rev2_doc["definitionSha256"])
        self.assertEqual(after_land["delivery"]["results"]["consumedRevision"], 2)
        self.assertEqual(after_land["delivery"]["results"]["publicationState"], "pending-publication")

    def test_a_restarted_domain_closes_the_run_it_replaces_and_says_it_is_a_restart(self):
        # 2026-12-21: the documentation brief's first run was stopped after three minutes and replaced. Its row said
        # running for good, and the run that replaced it called itself the original.
        doc = _sample_doc(root=self.root)
        path = self.root / "copy.md"
        path.write_text(doc["raw"])
        ran = {"phase": "domain", "settings": {}, "definitionSha256": doc["definitionSha256"], "briefRevision": 1}
        entry = {"name": "sample-brief", "copy": path.name, "runs": {"domain": "sample"}}
        ended = {"ended": "2026-12-21T17:56:34Z", "status": 130}
        first = single_run.Run(self.root, "sample")
        first.update(session="first", legs=[{"started": "2026-12-21T17:53:55Z"}])
        self.assertTrue(brief_records.record_launch_on_file(self.root, entry, "domain", "sample", ran, {}))
        first.update(legs=[{"started": "2026-12-21T17:53:55Z", **ended}], loop=ended)
        amended = durable_brief.amend(durable_brief.parse(path.read_text()), expected=1, body="# Again", actor="tester", reason="Restart")
        durable_brief.write_atomic(path, amended["raw"])
        entry.update(runs={"domain": "sample-r1"}, intake={"domainRestart": {"domain": "sample", "run": "sample-r1"}})
        single_run.Run(self.root, "sample-r1").update(session="second", legs=[{"started": "2026-12-21T18:15:06Z"}])
        again = {**ran, "definitionSha256": amended["definitionSha256"], "briefRevision": 2}
        self.assertTrue(brief_records.record_launch_on_file(self.root, entry, "domain", "sample-r1", again, {}))
        self.assertFalse(brief_records.record_launch_on_file(self.root, entry, "domain", "sample-r1", again, {}))
        delivery = durable_brief.parse(path.read_text())["delivery"]
        self.assertEqual([(r["runId"], r["attemptKind"], r["status"], r.get("endedAt"), r["briefRevision"]) for r in delivery["runs"]],
                         [("sample", "original", "stopped", ended["ended"], 1), ("sample-r1", "restart", "running", None, 2)])
        self.assertEqual([(b["run"], b["state"], b["definitionSha256"]) for b in delivery["runtimeBindings"] if b["phase"] == "domain"],
                         [("sample", "stopped", doc["definitionSha256"]), ("sample-r1", "running", amended["definitionSha256"])])
        self.assertEqual(brief_records._collect_run_records(self.root, self.root, entry)[0][0]["attemptKind"], "restart")

        # A reconstruction may have only the queue decision, with neither local watch file.
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        missing, = brief_records._collect_run_records(elsewhere, elsewhere, entry)[0]
        self.assertEqual(missing["attemptKind"], "restart")
        sparse = durable_brief.amend(doc, expected=1, body="# Again", actor="tester", reason="Restart")
        (elsewhere / path.name).write_text(sparse["raw"])
        entry["ranWith"] = {"domain": again}
        brief_records.record_launch_on_file(elsewhere, entry, "domain", "sample-r1", again, {})
        prior = next(r for r in durable_brief.parse((elsewhere / path.name).read_text())["delivery"]["runs"]
                     if r["runId"] == "sample")
        self.assertEqual(prior["status"], "stopped")
        for field in ("definitionSha256", "briefRevision", "endedAt"):
            self.assertIsNone(prior.get(field))
        for unknown in (True, False):
            total = {"usd": 0, "turns": 1, "unknownTurns": int(unknown)}
            with mock.patch.object(brief_records.session_costs, "spent", return_value=total):
                row, = brief_records._collect_run_records(self.root, self.root, entry)[0]
                self.assertEqual(row["usage"] is None, unknown)

    def test_final_pass_reuses_the_domain_session_without_changing_the_definition(self):
        doc = _sample_doc(root=self.root, flat_settings={"session": "new"})
        path = self.root / "copy.md"
        path.write_text(doc["raw"])
        ran = {"phase": "final", "settings": {"session": "bound", "client": "codex", "model": "astra"},
               "definitionSha256": doc["definitionSha256"], "briefRevision": 1}
        entry = {"name": "sample-brief", "copy": path.name, "state": "final", "settings": {"session": "new"},
                 "runs": {"domain": "sample", "review": "sample-review", "final": "sample-final"}}
        for phase, name in entry["runs"].items():
            single_run.Run(self.root, name).update(session="other" if phase == "review" else "bound",
                                                   legs=[{"started": "2026-12-15T08:00:00Z", "status": 0}])
        brief_records.record_launch_on_file(self.root, entry, "final", "sample-final", ran, {})
        runs, bindings = brief_records._collect_run_records(self.root, self.root, entry)
        self.assertEqual([(r["phase"], r["session"]) for r in runs],
                         [("domain", "bound"), ("review", "other"), ("final", "bound")])
        self.assertEqual(bindings[-1]["selectionRule"], "fixed")
        self.assertEqual(brief_records._collect_results_evidence(self.root, path.name, entry, runs)["status"], "running")
        pending = dict(entry, finalNote=dict(status="pending", reason="private"))
        self.assertEqual(brief_records._collect_results_evidence(self.root, path.name, pending, runs)["status"], "blocked")
        warned = dict(entry, state="done", finalNote=dict(status="warning", reason="private"))
        result = brief_records._collect_results_evidence(self.root, path.name, warned, runs)
        self.assertEqual(result["status"], "completed-with-caveats")
        self.assertNotIn("private", str(result))
        brief_records.record_landing_on_file(self.root, entry, "final", "sample-final", "a"*40,
                                             at="2026-12-15T08:01:00Z")
        saved = durable_brief.parse(path.read_text())
        self.assertEqual(saved["definitionSha256"], doc["definitionSha256"])
        self.assertIn("sample-final", brief_records._format_inspect_text(saved))
        bound, = [r for r in saved["delivery"]["runtimeBindings"] if r["phase"] == "final"]
        self.assertEqual((bound["selectionRule"], bound["resolvedSession"]["session"], bound["state"]),
                         ("fixed", "bound", "completed"))
        brief_records.record_landing_on_file(self.root, warned, "domain", "sample", "a"*40)
        results = durable_brief.parse(path.read_text())["delivery"]["results"]
        self.assertEqual(results["status"], "completed-with-caveats")
        self.assertIn(brief_records.FINAL_WARNING, results["caveats"])
        self.assertNotIn("private", str(results))

    def test_only_the_selected_reviewers_annotation_can_skip_the_final_pass(self):
        import io
        import final_review

        doc = _sample_doc(root=self.root)
        copy_file, source = self.root / "copy.md", self.root / "source.md"
        copy_file.write_text(doc["raw"])
        source.write_text(doc["raw"])
        reviewer = "sample-review"
        notes = "## Review & Fixer Notes\n\nNo fixes needed."
        args = ["review-notes", "copy.md", "--run", reviewer]
        with mock.patch("sys.stdout"), mock.patch("sys.stdin", io.StringIO(notes)):
            self.assertEqual(brief_records.main(args, root=self.root), 0)
        updated = copy_file.read_text()
        parsed = durable_brief.parse(updated)
        self.assertEqual(parsed["definitionSha256"], doc["definitionSha256"])
        self.assertFalse(brief_records.record_review_notes_on_file(copy_file, reviewer, notes))

        def skip(text, run=reviewer):
            result = lambda stdout: SimpleNamespace(returncode=0, stdout=stdout)
            with (mock.patch("landing.is_ancestor", return_value=True),
                  mock.patch("run_common.jj", side_effect=[result("copy.md\n"), result(doc["raw"]), result(text)])):
                return final_review.reason_to_skip(self.root, "copy.md", "before", "after", run)

        self.assertTrue(skip(updated))
        self.assertIsNone(skip(updated, "another-review"))
        self.assertIsNone(skip(updated + "\nChanged after the ledger."))
        mixed, _ = durable_brief.deliver_event(parsed, {"kind": "annotation", "eventId": "another-edit",
                                                       "payload": {"kind": "result", "text": "New result."}})
        self.assertIsNone(skip(mixed["raw"]))
        self.assertIsNone(skip(_sample_doc(root=self.root, body="# Changed scope\n")["raw"]))
        entry = {"name": "sample", "copy": "copy.md", "source": str(source)}
        with mock.patch.object(brief_queue, "log"):
            self.assertTrue(brief_queue._mirror_review_notes(self.root, entry, reviewer))
            self.assertIsNone(brief_queue._mirror_review_notes(self.root, entry, reviewer))
        self.assertEqual(durable_brief.parse(source.read_text())["delivery"]["annotations"][0]["text"], notes)

        queue = {"phase": "review", "entry": "sample", "definitionSha256": doc["definitionSha256"]}
        with (mock.patch.object(single_run, "review_range", return_value=("base", "head", "work")),
              mock.patch.object(single_run, "cmd_start", return_value=0) as start):
            self.assertEqual(single_run.main(["review", reviewer, "--brief", "copy.md",
                                              "--queue-record", json.dumps(queue)], root=self.root), 0)
        launch = start.call_args.args[1]
        for text in (launch.prompt, getattr(launch, "continue")):
            self.assertIn("review-notes copy.md --run sample-review", text)

    def test_landing_closes_review_attempt_and_mirrors_only_its_notes(self):
        doc = _sample_doc(root=self.root, body="# Review\n\n## Review & Fixer Notes\n\nFix recorded.\n")
        source = self.root / "source.md"
        source.write_text(doc["raw"])
        copy_file = self.root / "copy.md"
        copy_file.write_text(doc["raw"])
        entry = {"name": "sample-brief", "copy": copy_file.name, "source": str(source),
                 "durableBrief": durable_brief.queue_metadata(doc),
                 "runs": {"domain": "sample", "review": "sample-review", "final": "sample-final"}}
        for phase, name in entry["runs"].items():
            single_run.Run(self.root, name).update(
                session="test", landed="original-landing", legs=[{
                    "briefRevision": 1, "definitionSha256": doc["definitionSha256"],
                    "status": 1 if phase == "review" else 0,
                }])
        with mock.patch.object(brief_queue, "line", return_value="later-head"):
            brief_queue.land_phase(self.root, {}, entry, "domain-land", True)
        landed = durable_brief.parse(copy_file.read_text())
        rows = {r["phase"]: r for r in landed["delivery"]["runs"]}
        self.assertEqual(rows["review"]["status"], "failed")
        self.assertEqual(rows["domain"]["landedRevision"], "original-landing")
        self.assertEqual(rows["final"]["landedRevision"], "original-landing")
        self.assertEqual(landed["delivery"]["results"]["resultRevision"], "original-landing")
        annotation = durable_brief.parse(source.read_text())["delivery"]["annotations"][0]
        self.assertEqual(annotation["text"], "## Review & Fixer Notes\n\nFix recorded.")

    def test_cli_subcommands_inspect_diff_amend_rebind_portability_deliver_export(self):
        doc = _sample_doc(root=self.root, brief_id="cli-demo")
        f1 = self.root / "cli-demo.md"
        durable_brief.write_atomic(f1, doc["raw"])
        f2 = self.root / "cli-demo-v2.md"
        first = self.root / "custom.txt"
        first.write_text("  Read {brief}\n    Check the evidence.\n\n")
        sh = self.root / "cli-demo-shared.md"
        ev = self.root / "ev.json"
        ev.write_text(json.dumps({
            "eventId": "cli-ev-1",
            "kind": "result-recorded",
            "at": "2026-12-13T04:00:00Z",
            "payload": {"status": "completed", "summary": "CLI delivery ok"},
        }))
        with mock.patch("sys.stdout"):
            self.assertEqual(brief_records.main(["inspect", str(f1), "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["amend", str(f1), "--set", "effort=high", "--prompt-first", str(first),
                                                "--reason", "CLI amend", "-o", str(f2), "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["diff", str(f1), str(f2), "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["rebind", str(f2), "--session", "new", "--reason", "Rebind for clean host", "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["portability", str(f2), "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["deliver", str(f2), "--event", str(ev), "--json"], root=self.root), 0)
            self.assertEqual(brief_records.main(["export", str(f2), "--shareable", "-o", str(sh), "--json"], root=self.root), 0)
        d2 = durable_brief.parse(f2.read_text(), strict=True, root=self.root)
        self.assertEqual(durable_brief.extract_flat_settings(d2["definition"])["first"], first.read_text())
        self.assertEqual(d2["header"]["revision"], 3)  # rev1 -> amend(rev2) -> rebind(rev3)
        self.assertEqual(d2["delivery"]["results"]["status"], "completed")
        dsh = durable_brief.parse(sh.read_text(), strict=True)
        self.assertEqual(dsh["header"]["recordKind"], "shareable-result")


class CanonicalWriterCustodyIntegration(unittest.TestCase):
    def test_staging_canonical_writer_survives_delivery_annotations_and_rejects_definition_tamper(self):
        doc = _sample_doc(root=REPO, brief_id="writer-durable", queue_name="writer-durable")
        host = Outage(self, baseline_files={"llm-dlc/loops/writer-durable.md": doc["raw"]})
        copy_path = host.root / "llm-dlc/loops/writer-durable.md"
        run = single_run.Run(host.root, "writer-durable")
        entry = {
            "name": "writer-durable",
            "copy": "llm-dlc/loops/writer-durable.md",
            "source": "llm-dlc/loops/writer-durable.md",
            "generation": "g1",
            "runs": {"domain": "writer-durable"},
            "done": [],
            "durableBrief": durable_brief.queue_metadata(doc, copy_path="llm-dlc/loops/writer-durable.md"),
        }
        entry["approvedBrief"] = writer_runs.freeze_entry(host.authority, host.root, entry)
        approved_digest = entry["approvedBrief"]["digest"]
        self.assertEqual(entry["approvedBrief"]["definitionSha256"], doc["definitionSha256"])

        # Append runtime binding + result + review annotation directly to the on-disk brief file!
        annotated, _ = durable_brief.deliver_event(doc, {
            "eventId": "ev-post-admit-result",
            "kind": "result-recorded",
            "at": "2026-12-13T04:00:00Z",
            "payload": {"status": "running", "summary": "Delivery annotation appended after freeze."},
        })
        durable_brief.write_atomic(copy_path, annotated["raw"])
        self.assertNotEqual(copy_path.read_bytes(), doc["raw"].encode("utf-8"))
        self.assertEqual(annotated["definitionSha256"], doc["definitionSha256"])

        # Canonical writer custody MUST still accept launch & N166 retained input path!
        args = SimpleNamespace(
            leg_id="leg-1",
            queue_record=json.dumps({
                "entry": "writer-durable",
                "phase": "domain",
                "definitionSha256": doc["definitionSha256"],
                "briefRevision": 1,
            }),
            brief=None,
            start_revision=None,
            prompt="Run durable brief under canonical writer",
        )
        state = {"entries": [entry]}
        with mock.patch.object(queue_state, "read", return_value=state):
            cmd = writer_runs.register(host.authority, sync.services(), run, args)
            self.assertEqual(cmd["payload"]["brief"]["digest"], approved_digest)
            pinned = writer_runs.brief_file(host.authority, cmd["payload"]["brief"])
            # N166 check: single_run.brief_named accepts .git/itl-writer-v1/run-inputs/<64-hex>
            self.assertEqual(single_run.brief_named(run, str(pinned), None), str(pinned.resolve()))
            # Even if retained input file is deleted and restored from delivery-annotated copy, custody matches!
            held = host.authority.directory / "run-inputs" / approved_digest
            held.unlink()
            restored = writer_runs.brief_at(host.authority, host.root, entry, "g1")
            self.assertEqual(restored["digest"], approved_digest)
            self.assertTrue(writer_runs.reserve(host.authority, run, cmd))

        # Intentional replacement via writer_runs.replace_brief using durable definitionSha256 succeeds
        rev2 = durable_brief.amend(
            annotated,
            expected=doc["definitionSha256"],
            actor="operator",
            reason="Amend instruction before fresh generation",
            body=doc["body"] + "- Second check.\n",
            root=REPO,
        )
        rev2_path = host.root / "llm-dlc/loops/writer-durable-v2.md"
        durable_brief.write_atomic(rev2_path, rev2["raw"])
        entry2 = {**entry, "name": "writer-durable-2", "generation": "g2", "runs": {}, "done": []}
        entry2["approvedBrief"] = writer_runs.freeze_entry(host.authority, host.root, entry2, copy_path)
        with mock.patch.object(brief_queue, "locked") as mocked_lock:
            mocked_lock.return_value.__enter__.return_value = {"entries": [entry2]}
            replaced = writer_runs.replace_brief(host.authority, host.root, "writer-durable-2", rev2_path, doc["definitionSha256"])
        self.assertEqual(replaced["definitionSha256"], rev2["definitionSha256"])
        self.assertEqual(replaced["replaces"], approved_digest)


class RealWorkAcceptanceCases(unittest.TestCase):
    """Acceptance checks on the five real retained repository cases from Brief 16."""

    def test_case1_brief_16_itself_amend_conflict_and_second_checkout_readback(self):
        doc = brief_records.reconstruct(REPO, "llm-dlc/loops/16-durable-brief-records.md", include_git_history=True)
        flat = durable_brief.extract_flat_settings(doc["definition"])
        self.assertEqual(flat["client"], "agy")
        self.assertEqual(flat["model"], "gemini-4-neon")
        self.assertEqual(flat["effort"], "xhigh")
        self.assertEqual(flat["holdAfter"], "yes")
        self.assertEqual(flat["session"], "e8f44f09-b8e5-4866-bcdc-de8b1923af95")

        # Amend a future instruction with reason and exercise a conflicting stale edit in an isolated copy
        with tempfile.TemporaryDirectory() as tmp:
            second_checkout = Path(tmp)
            copy_f = second_checkout / "16-copy.md"
            durable_brief.write_atomic(copy_f, doc["raw"])
            # Clean second-checkout readback & validation (zero queue DB or home-dir access needed!)
            read_back = durable_brief.parse(copy_f.read_text(), strict=True)
            self.assertEqual(read_back["definitionSha256"], doc["definitionSha256"])

            amended = durable_brief.amend(
                read_back,
                expected=doc["definitionSha256"],
                actor="pilot-check",
                reason="Test future instruction amendment in isolated copy",
                body=read_back["body"] + "\n<!-- isolated-amendment-note -->\n",
            )
            self.assertEqual(amended["header"]["revision"], doc["header"]["revision"] + 1)
            with self.assertRaises(durable_brief.ConflictError):
                durable_brief.amend(
                    amended,
                    expected=doc["definitionSha256"],
                    actor="stale-writer",
                    reason="Conflicting stale edit",
                    body=read_back["body"] + "\n<!-- conflicting-edit -->\n",
                    reconcile_base=read_back,
                )

    def test_case2_briefs_04_07_and_old_08_fixed_vs_previous_and_multiline_prompt(self):
        # Verify committed journal captures 04 (previous + xhigh), 07 (fixed Fable 2dca147d), and old 08 parked on 07
        j04 = brief_records._journal_events_for(REPO, REPO, "pr-first-attempt-evidence", "pr-first-attempt-evidence")
        j07 = brief_records._journal_events_for(REPO, REPO, "in-the-loop-continuous-merged-pr-verific", "in-the-loop-continuous-merged-pr-verific")
        j08 = brief_records._journal_events_for(REPO, REPO, "in-the-loop-merge-intake-hardening", "in-the-loop-merge-intake-hardening")
        self.assertTrue(any((e.get("settings") or {}).get("effort") == "xhigh" for e in j04))
        self.assertTrue(any((e.get("settings") or {}).get("session") == "2dca147d-9441-4ae8-ae79-418de6a68614" for e in j07))
        self.assertTrue(any(
            e.get("action") == "family-parked" and (e.get("until") or {}).get("landed") == "in-the-loop-continuous-merged-pr-verific"
            for e in j08
        ))

        # Build durable records representing 04 (previous) vs 07 (fixed Fable) with multiline inline prompt
        ml_prompt = "Verify {brief} with strict controls.\nKeep multiline formatting:\n  - check fixed vs previous\n  - check dependency on 07\n"
        doc07 = _sample_doc(
            root=REPO,
            brief_id="in-the-loop-continuous-merged-pr-verific",
            body=(REPO / "llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md").read_text(),
            flat_settings={
                "client": "claude",
                "model": "claude-fable-5-2",
                "effort": "high",
                "session": "2dca147d-9441-4ae8-ae79-418de6a68614",
                "setup": "none",
                "review": "none",
                "first": ml_prompt,
            },
            members={"defaults": {"domain": {"session": "parent-fork", "forkLife": "round"}}},
            dependencies={"familyParks": [{"family": "in-the-loop-merge-intake-hardening", "until": {"landed": "in-the-loop-continuous-merged-pr-verific"}}]},
        )
        # Isolated checkout with altered defaults & queue order MUST retain admitted settings and flag fixed session unavailable
        with tempfile.TemporaryDirectory() as tmp:
            iso = Path(tmp)
            altered_q = {"version": 1, "defaults": {"client": "codex", "model": "gpt-6.3-astra", "effort": "max"}, "entries": []}
            port = durable_brief.portability_check(doc07, iso, queue_data=altered_q)
            self.assertEqual(port["pinnedPlan"]["phases"]["domain"]["client"], "claude")
            self.assertEqual(port["pinnedPlan"]["phases"]["domain"]["session"], "2dca147d-9441-4ae8-ae79-418de6a68614")
            self.assertEqual(port["phases"]["domain"]["sessionRule"], "fixed")
            self.assertTrue(any(m["target"] == "2dca147d-9441-4ae8-ae79-418de6a68614" for m in port["missingPrerequisites"]))
            reparsed = durable_brief.parse(doc07["raw"], strict=True)
            self.assertEqual(durable_brief.extract_flat_settings(reparsed["definition"])["first"], ml_prompt)

    def test_case3_generated_brief_12_and_per_leg_override(self):
        # Verify committed generation + admission journal events for Brief 12 exist and preserve distinct sources
        admit_ev = json.loads((REPO / "llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.160928Z-8ffba565f5d6.json").read_text())
        gen_ev = json.loads((REPO / "llm-dlc/loops/queue-journal/2026-12-09/20261209T123150.151086Z-2c8a5e85fd04.json").read_text())
        self.assertEqual(admit_ev["name"], "proof-follow-ups-brief")
        self.assertEqual(admit_ev["generatedBy"], "proof-follow-ups")
        self.assertEqual(admit_ev["settings"]["session"], "abaf5e8b-2258-41fb-b177-52fb6a14dcb7")
        self.assertEqual(gen_ev["action"], "brief")

        # Read the committed journal and Git history independently of later runs in the live watcher queue.
        with tempfile.TemporaryDirectory() as queue:
            doc12 = brief_records.reconstruct(
                REPO, "llm-dlc/loops/proof-follow-ups-brief.md", queue_root=Path(queue), include_git_history=True
            )
        # Reconstructed from committed repo (no unverified launch fabricated)
        self.assertTrue(any(c.get("kind") == "generated-handoff" for c in doc12["delivery"]["changelog"]))
        self.assertEqual(doc12["delivery"]["runs"], [])

        # Per-leg model override (Brief 17 pattern: leg 1 gpt-6.3-astra failed -> leg 2 gpt-6.2-astra succeeded)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "llm-dlc/loop-summaries/single-b17-fixture"
            run_dir.mkdir(parents=True)
            (run_dir / "watch.json").write_text(json.dumps({
                "name": "b17-fixture",
                "client": "codex",
                "model": "gpt-6.2-astra",
                "effort": "max",
                "session": "d338b519-2940-401f-ae58-7a6af38bc9dc",
                "legs": [
                    {"started": "2026-12-12T22:16:17Z", "ended": "2026-12-12T22:16:23Z", "status": 1, "client": "codex", "model": "gpt-6.3-astra", "effort": "max"},
                    {"started": "2026-12-12T22:34:22Z", "ended": "2026-12-12T23:55:00Z", "status": 0, "client": "codex", "model": "gpt-6.2-astra", "effort": "max"},
                ],
            }))
            fake_entry = {"name": "b17-fixture", "runs": {"domain": "b17-fixture"}, "done": ["domain-start", "domain-land"], "settings": {"session": "d338b519-2940-401f-ae58-7a6af38bc9dc"}}
            runs_out, bindings_out = brief_records._collect_run_records(root, root, fake_entry)
            self.assertEqual([(r["attempt"], r["model"], r["status"]) for r in runs_out],
                             [(1, "gpt-6.3-astra", "failed"), (2, "gpt-6.2-astra", "completed")])
            self.assertEqual([(b["attempt"], b["model"]) for b in bindings_out], [(1, "gpt-6.3-astra"), (2, "gpt-6.2-astra")])

    def test_case4_transfer_10_and_kafka_git_snapshots(self):
        # Transfer-10: rounds 1, 2 (sealed), round 3 (3 schedule-cover-2 reassessments, withdrawn), and Brief 14 handoff
        t10_journal = brief_records._journal_events_for(REPO, REPO, "in-the-loop-concurrency-transfer-10", "in-the-loop-concurrency-transfer-10")
        t10_members = brief_records._collect_rounds_info(REPO, REPO, "in-the-loop-concurrency-transfer-10", None, t10_journal)
        by_round = {r["round"]: r for r in t10_members.get("rounds", [])}
        self.assertIn("1", by_round)
        self.assertIn("2", by_round)
        self.assertIn("3", by_round)
        self.assertTrue(by_round["1"].get("sealed"))
        self.assertTrue(by_round["2"].get("sealed"))
        self.assertTrue(by_round["3"].get("withdrawn"))
        r3_reassessments = [
            m["assessment"]
            for pos in by_round["3"]["positions"]
            for m in pos.get("members", [])
            if m.get("assessment") == "schedule-cover-2"
        ]
        self.assertEqual(len(r3_reassessments), 3)

        # Brief 14 standalone-family handoff round-trips twice with zero side effects
        doc14 = brief_records.reconstruct(REPO, "llm-dlc/loops/14-transfer-10-round-3-handoff.md", queue_root=REPO, include_git_history=False)
        self.assertEqual(durable_brief.parse(doc14["raw"], strict=True)["definitionSha256"], doc14["definitionSha256"])

        # Kafka: pre-decision snapshots (38bd739b89 / 5af6253766) vs resolved assisted-only (3adf934445)
        k_path = "llm-dlc/loops/apache-kafka-30-pr-project-affinity-brief.md"
        k_pre = brief_records.reconstruct(REPO, k_path, queue_root=REPO, include_git_history=False, at_git_rev="5af6253766")
        k_res = brief_records.reconstruct(REPO, k_path, queue_root=REPO, include_git_history=False, at_git_rev="3adf934445")
        pre_arms = [
            p.get("arms")
            for r in (k_pre["definition"]["members"].get("forecast") or {}).get("rounds", [])
            for p in r.get("positions", [])
            if p.get("arms")
        ]
        res_arms = [
            p.get("arms")
            for r in (k_res["definition"]["members"].get("forecast") or {}).get("rounds", [])
            for p in r.get("positions", [])
            if p.get("arms")
        ]
        self.assertTrue(pre_arms and all(a == ["baseline", "assisted"] for a in pre_arms))
        self.assertTrue(res_arms and all(a == ["assisted"] for a in res_arms))
        # Export/import preserves both snapshots without mutating study arms
        self.assertEqual(durable_brief.parse(k_pre["raw"], strict=True)["definition"]["members"]["forecast"],
                         k_pre["definition"]["members"]["forecast"])
        self.assertEqual(durable_brief.parse(k_res["raw"], strict=True)["definition"]["members"]["forecast"],
                         k_res["definition"]["members"]["forecast"])

    def test_case5_spring_boot_51505_two_drive_shareable_result_and_redelivery(self):
        doc = brief_records.reconstruct(
            REPO,
            "llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md",
            queue_root=REPO,
            include_git_history=True,
        )
        shared = durable_brief.to_shareable(doc, root=REPO)
        text = shared["raw"]
        # Independent reader sees cold-proof revision, 8 passing outer jobs, 5 earlier failed attempts, and open handover
        self.assertIn("db79d843d2c9", text)
        self.assertIn("8 passing, 5 earlier failed attempts", text)
        self.assertIn("handover-proof-storage.sh 4b524250ce92", text)
        self.assertIn("verification/storage/two-drives/jobs.json", text)
        self.assertIn("verification/storage/two-drives/spring.json", text)
        # Shareable copy leaks zero host home paths, local traces, or historical host session UUIDs
        self.assertNotIn("/home/", text)
        self.assertNotIn("~/", text)
        self.assertNotIn("agent-sessions/", text)
        self.assertNotIn("2dca147d-9441-4ae8-ae79-418de6a68614", text)
        self.assertNotIn("abaf5e8b-2258-41fb-b177-52fb6a14dcb7", text)
        self.assertNotIn("6c5c7798-21e3-46a5-b989-5313736bdc7f", text)

        # Clean-checkout evidence link resolution (zero side effects, non-runnable shareable view)
        port = durable_brief.portability_check(shared, REPO)
        self.assertTrue(port["portable"])
        self.assertFalse(port["runnable"])
        self.assertEqual(port["sideEffects"], "none")
        resolved_links = {l["path"]: l["exists"] and l["digestMatches"] for l in port["evidenceLinks"] if l.get("path")}
        self.assertTrue(resolved_links.get("verification/storage/two-drives/jobs.json"))
        self.assertTrue(resolved_links.get("verification/storage/two-drives/spring.json"))

        # Delayed publication & duplicate event redelivery -> identical logical history/result, 1 copy per event
        pub_event = {
            "eventId": "ev-two-drives-pub-1",
            "kind": "result-recorded",
            "at": "2026-12-09T10:31:13Z",
            "actor": "watcher",
            "reason": "Publish completed two-drive pilot result",
            "payload": {"publicationState": "published", "resultRevision": "23c8981ef6ac"},
        }
        after1, ok1 = durable_brief.deliver_event(shared, pub_event)
        after2, ok2 = durable_brief.deliver_event(after1, pub_event)
        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertEqual(after1["raw"], after2["raw"])
        self.assertEqual(sum(1 for c in after2["delivery"]["changelog"] if c["eventId"] == "ev-two-drives-pub-1"), 1)


if __name__ == "__main__":
    unittest.main()
