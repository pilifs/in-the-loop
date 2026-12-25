#!/usr/bin/env python3
"""Tests for durable brief records (`durable-brief/v1`): completeness contract regression,
validation, canonical definition-only digests, amendments, every committed record read back,
queue/watcher integration and canonical writer custody (N166).
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
import unittest
from functools import reduce
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from factory.briefs import brief_queue  # noqa: E402
from factory.briefs import brief_records  # noqa: E402
from factory.briefs import durable_brief  # noqa: E402
from factory.briefs import queue_settings  # noqa: E402
from factory.briefs import queue_state  # noqa: E402
from factory.briefs import run_record  # noqa: E402
from factory.briefs import single_run  # noqa: E402
from factory.older import sync  # noqa: E402
from factory.briefs import writer_runs  # noqa: E402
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


# Where a brief keeps what each launch argument of single_run.py (start, setup, review) says, or why it doesn't.
LAUNCH_FLAG_REPRESENTATION: dict[str, str] = {
    "client": "settings.phases.<phase>.client",
    "model": "settings.phases.<phase>.model",
    "effort": "settings.phases.<phase>.effort",
    "session": "settings.phases.<phase>.session",
    "workspace": "settings.execution.workspace",
    "memory": "settings.execution.memory",
    "cycles": "settings.execution.cycles",
    "compact_at": "settings.phases.<phase>.compactAt / settings.launchArgs.compactAt",
    "compact_first": "settings.launchArgs.compactFirst",
    "prompt": "prompts.<phase>.first",
    "prompt_file": "prompts.<phase>.first",
    "continue": "prompts.<phase>.continue",
    "continue_file": "prompts.<phase>.continue",
    "brief": "identity.lineage.copyPath / body",
    "start_revision": "settings.launchArgs.startRevision / runtimeBindings.baseRevision",
    "verdict_wait": "settings.launchArgs.verdictWait",
    "verification": "settings.launchArgs.verification",
    "no_verification": "settings.launchArgs.verification",
    "summary_interval": "settings.launchArgs.summaryInterval",
    "change_plan": "settings.launchArgs.changePlan",
    "record": "settings.phases.<phase>.recordPath",
    "base": "runtimeBindings.reviewRange.base",
    "head": "runtimeBindings.reviewRange.head",
    "domain_run": "runtimeBindings.domainRun",
    # Controller-ephemeral arguments (bound per attempt by the watcher, not static definition settings)
    "name": "controller-ephemeral:runtimeBindings.run",
    "leg_id": "controller-ephemeral:runtimeBindings.leg",
    "queue_leg": "controller-ephemeral:writer-reservation",
    "force": "controller-ephemeral:setup-wait-override",
    "queue_record": "controller-ephemeral:derived-from-definition",
    "command": "controller-ephemeral:subcommand",
    "root": "controller-ephemeral:checkout-root",
}


class CompletenessContract(unittest.TestCase):
    """Regression guard: any new executable setting, launch flag, or member field that can affect a launch
    must be represented in `durable-brief/v1`."""

    def test_every_queue_setting_is_represented_and_round_trips(self):
        multiline_first = "Read {brief} carefully.\nLine 2 preserves exact indentation:\n  - keep placeholders\n  - keep {brief}\n"
        multiline_cont = "Continue {brief}.\nVerify all criteria.\n"
        multiline_setup_first = "Prepare {brief} and write {record}.\nCheck receipts.\n"
        multiline_setup_cont = "Continue setup for {brief}.\n"
        multiline_rev_first = "Review {brief} ({base}..{head}) for {domain_run}:\n{commits}\nUpdate {section}.\n"
        multiline_rev_cont = "Continue review of {brief}.\n"
        custom = {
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
            "proofMode": "single-parent",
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
        self.assertEqual(set(custom), set(queue_settings.DEFAULTS), "a new setting needs its place in build and extract_flat_settings")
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
        with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
            queue_settings.validate_early_setup({**opted, "setup": "none"})
        for value in ("maybe", True, 1, ""):
            with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
                queue_settings.checked({"earlySetup": value})
        with self.assertRaisesRegex(queue_settings.Problem, "earlySetup"):
            _sample_doc(flat_settings={"earlySetup": "yes"})
        doc = _sample_doc(flat_settings={"setup": run_record.SETUP_MODEL, "earlySetup": "yes"})
        self.assertEqual(durable_brief.queue_metadata(doc)["pinnedSettings"]["earlySetup"], "yes")

    def test_the_watcher_reads_only_what_the_author_wrote_of_a_stopping_point(self):
        authored = "# A brief\n\nWork.\n\n## Stopping point\n\nAll tests pass.\n"
        router = {"enabled": True, "router": "briefs/artifacts/sample-brief/README.md", "text": "", "pins": {"README.md": "0" * 64}}
        doc = _sample_doc(body=authored, artifacts=router)
        with tempfile.TemporaryDirectory() as tmp:
            for form, text in (("raw", authored), ("accepted", durable_brief.render(doc)), ("retained", durable_brief.render_definition_only(doc))):
                Path(tmp, form).write_text(text)
                self.assertEqual(single_run.stopping_point(Path(tmp), form), {"from": form, "text": "All tests pass."})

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

    def test_every_launch_flag_and_phase_setting_is_represented(self):
        parser = single_run.build_parser()
        commands = next(action.choices for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        launch_parsers = [parser, *(commands[phase] for phase in ("start", "setup", "review"))]
        launch_flags = {action.dest for p in launch_parsers for action in p._actions if action.dest != "help"}
        self.assertEqual(launch_flags, set(LAUNCH_FLAG_REPRESENTATION))

        phase_keys = {k for keys in queue_settings.PHASE_KEYS.values() for k in keys}
        self.assertLessEqual(phase_keys, set(queue_settings.DEFAULTS))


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
            reduce(dict.__getitem__, field.split("."), bad)[invalid] = 1
            with self.assertRaisesRegex(durable_brief.Problem, field + ".*" + invalid):
                durable_brief.validate_definition(bad)
        incomplete = copy.deepcopy(doc["definition"])
        del incomplete["settings"]["phases"]["domain"]["model"]
        with self.assertRaisesRegex(durable_brief.Problem, "domain.*model"):
            durable_brief.validate_definition(incomplete)

        # Misspelled setting in legacy frontmatter
        with self.assertRaisesRegex(queue_settings.Problem, "unknown setting.*modle"):
            durable_brief.parse("---\nqueue.modle: gpt-6.3-astra\n---\n# Legacy\n", strict=True)

        # Tampered body claiming same immutable revision digest
        tampered_body = doc["raw"].replace("All unit and integration tests pass.", "Changed without amending.")
        with self.assertRaises(durable_brief.ConflictError):
            durable_brief.parse(tampered_body, strict=True)

    def test_every_committed_record_reads_and_renders_the_same(self):
        kinds = set()
        for path in sorted([*(REPO / "briefs/accepted").glob("*.md"), *(REPO / "llm-dlc/loops/records").glob("*.md")]):
            text = path.read_text()
            if durable_brief.is_durable_text(text):
                with self.subTest(path.name):
                    doc = durable_brief.parse(text, strict=True)
                    self.assertEqual(durable_brief.render(doc), text)
                    kinds.add(doc["header"]["recordKind"])
        # The shareable copy is from December, when a command could still make one.
        self.assertEqual(kinds, {"runnable", "shareable-result"})

    def test_an_amendment_names_the_revision_it_changes(self):
        base = _sample_doc(brief_id="amend-test")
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

        change, = side_a["delivery"]["changelog"][1:]
        self.assertEqual(change["affected"], ["body", "identity.lineage.kind"])
        self.assertEqual(change["changes"], [{"field": "identity.lineage.kind", "before": "commissioned", "after": "amendment"}])
        self.assertIn("+- Add clean-checkout readback check.", change["bodyDiff"])

        # An edit of the revision before is refused, by digest and by number
        for expected in (base["definitionSha256"], 1, "1"):
            with self.assertRaisesRegex(durable_brief.ConflictError, "stale predecessor"):
                durable_brief.amend(side_a, expected=expected, actor="operator-b", reason="Change effort",
                                    settings_updates={"effort": "high"}, root=REPO)
        side_b = durable_brief.amend(side_a, expected="2", actor="operator-b", reason="Change effort",
                                     settings_updates={"effort": "high"}, root=REPO)
        self.assertEqual(durable_brief.extract_flat_settings(side_b["definition"])["effort"], "high")
        fields = side_b["delivery"]["changelog"][-1]
        self.assertIn({"field": "settings.phases.domain.effort", "before": "xhigh", "after": "high"}, fields["changes"])
        self.assertNotIn("bodyDiff", fields)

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
        newer = {
            "eventId": "ev-result-2",
            "kind": "result-recorded",
            "at": "2026-12-13T05:00:00Z",
            "causalOrder": ["2026-12-13T05:00:00Z", "002"],
            "actor": "watcher",
            "reason": "Result after the second landing",
            "payload": {"status": "completed-with-caveats", "summary": "One open handover remains.",
                        "caveats": ["The handover is open."]},
        }
        doc, applied = durable_brief.deliver_event(doc, newer)
        self.assertTrue(applied)
        # Redelivering exact same eventId is a no-op (single changelog entry)
        before_count = len(doc["delivery"]["changelog"])
        doc_dup, applied_dup = durable_brief.deliver_event(doc, newer)
        self.assertFalse(applied_dup)
        self.assertEqual(len(doc_dup["delivery"]["changelog"]), before_count)

        # A delayed older result arrives after the newer one: it fills a gap and overwrites nothing
        delayed = {
            "eventId": "ev-result-1",
            "kind": "result-recorded",
            "at": "2026-12-13T04:00:00Z",
            "causalOrder": ["2026-12-13T04:00:00Z", "001"],
            "actor": "watcher",
            "reason": "Initial result (delayed delivery)",
            "payload": {"status": "completed", "summary": "Initial summary.", "resultRevision": "original"},
        }
        doc_final, applied_delayed = durable_brief.deliver_event(doc, delayed)
        self.assertTrue(applied_delayed)
        results = doc_final["delivery"]["results"]
        self.assertEqual((results["status"], results["summary"], results["resultRevision"], results["caveats"]),
                         ("completed-with-caveats", "One open handover remains.", "original", ["The handover is open."]))
        ordered, _ = durable_brief.deliver_event(_sample_doc(brief_id="delivery-order"), delayed)
        ordered, _ = durable_brief.deliver_event(ordered, newer)
        self.assertEqual(ordered["delivery"]["results"], results)
        # Causal order preserved in the changelog
        ids = [c["eventId"] for c in doc_final["delivery"]["changelog"]]
        self.assertLess(ids.index("ev-result-1"), ids.index("ev-result-2"))

        # The earliest v1 writer stored one order for the whole correction. A delayed
        # landing must still respect it, even after a newer receipt updates one field.
        earlier = _sample_doc(brief_id="delivery-order")
        earlier["delivery"]["results"].update(status="failed", summary="Corrected",
                                              _lastCorrectionCausal=["2026-12-13T04:30:00Z", "correction"])
        saved = durable_brief.parse(durable_brief.render(earlier))
        receipt = {"eventId": "publication", "kind": "result-recorded", "at": "2026-12-13T06:00:00Z",
                   "payload": {"publicationState": "published"}}
        saved, _ = durable_brief.deliver_event(saved, receipt)
        saved, _ = durable_brief.deliver_event(saved, delayed)
        results = saved["delivery"]["results"]
        self.assertEqual((results["status"], results["summary"], results["publicationState"]),
                         ("failed", "Corrected", "published"))
        saved, _ = durable_brief.deliver_event(saved, newer)
        self.assertEqual(saved["delivery"]["results"]["status"], "completed-with-caveats")
        with self.assertRaisesRegex(durable_brief.Problem, "unsupported delivery event kind"):
            durable_brief.deliver_event(doc, {"eventId": "x", "kind": "result-correction"})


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
        ):
            src = REPO / rel
            dst = self.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(src.read_text())

    def tearDown(self):
        self.tmp.cleanup()

    def test_authored_durable_brief_dedup_conflict_and_defaults_immunity(self):
        multiline = "Work strictly on {brief}.\nKeep every line:\n  1. First\n  2. Second\n"
        doc = _sample_doc(
            root=self.root,
            brief_id="durable-alpha",
            queue_name="durable-alpha",
            flat_settings={"client": "codex", "model": "gpt-6.2-astra", "effort": "high", "session": "new", "first": multiline},
            origins={"client": "kind product", "model": "kind product", "effort": "kind product", "session": "entry", "first": "entry"},
        )
        # Rename file completely: queueName MUST survive renaming/moving
        renamed = self.root / "external" / "99-renamed-copy.md"
        renamed.parent.mkdir(parents=True)
        renamed.write_text(doc["raw"])

        with mock.patch.object(brief_queue, "commit"):
            entry = brief_queue.add(self.root, renamed)
        self.assertEqual(entry["name"], "durable-alpha")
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

        # An amendment of one setting does not take in the changed defaults or template
        copy_file = self.root / stored_entry["copy"]
        loaded = durable_brief.parse(copy_file.read_text(), strict=True, root=self.root)
        rebound = durable_brief.amend(loaded, expected=1, actor="tester", reason="Move workspace",
                                      settings_updates={"workspace": "other"}, root=self.root)
        self.assertEqual(rebound["definition"]["prompts"], loaded["definition"]["prompts"])

        # A shareable copy, which a command could make until December 2026, is for reading only
        shared = REPO / "llm-dlc/loops/records/in-the-loop-proof-storage-two-drives-shareable.md"
        with self.assertRaisesRegex(queue_settings.Problem, "shareable-result"):
            brief_queue.add(self.root, shared)

    def test_queued_phase_texts_survive_template_drift_and_require_the_admitted_revision(self):
        doc = _sample_doc(root=self.root, flat_settings={"setup": run_record.SETUP_MODEL})
        path = self.root / "admitted.md"
        path.write_text(doc["raw"])
        for phase in ("setup", "review"):
            prompts = doc["definition"]["prompts"][phase]
            (self.root / prompts["templatePath"]).write_text("## First text\nchanged\n## Continue message\nchanged\n")
            argv = [phase, f"test-{phase}", "--brief", str(path), "--queue-record", json.dumps({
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

    def test_setup_notes_amend_the_admitted_brief_and_name_what_it_was_before(self):
        doc = _sample_doc(root=self.root, brief_id="noted", flat_settings={"setup": run_record.SETUP_MODEL})
        path, record = "llm-dlc/loops/noted.md", "llm-dlc/loops/noted-setup.md"
        (self.root / path).write_text(doc["raw"])
        (self.root / record).write_text(
            "## Setup record\n\n"
            + "\n\n".join(f"### {sec}\n\nVerified item for {sec}." for sec in run_record.SETUP_SECTIONS)
            + "\n"
        )
        run = single_run.Run(self.root, "noted-setup")
        run.update(name="noted-setup", setup={"brief": path, "record": record})
        with mock.patch("sys.stdout"):
            self.assertEqual(single_run.cmd_notes(run, []), 0)
        amended = durable_brief.parse((self.root / path).read_text(), strict=True, root=self.root)
        self.assertEqual((amended["header"]["revision"], amended["header"]["predecessor"]), (2, doc["definitionSha256"]))
        self.assertEqual(amended["definition"]["identity"]["lineage"]["preSetupSha256"], doc["definitionSha256"])
        self.assertIn("## Setup record", amended["body"])
        self.assertEqual(amended["delivery"]["changelog"][-1]["kind"], "setup-handoff")

    def test_a_brief_admitted_with_settings_of_the_removed_modes_still_pins_its_definition(self):
        doc = _sample_doc(root=self.root)
        entry = {"copy": "sample.md", "durableBrief": durable_brief.queue_metadata(doc, copy_path="sample.md")}
        pinned = entry["durableBrief"]["pinnedSettings"]
        pinned.update(generate="none", generatedBrief="next", aimsToUnblock="")
        self.assertTrue(durable_brief.admitted_as(doc, entry))
        pinned["effort"] = "max"
        self.assertFalse(durable_brief.admitted_as(doc, entry))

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

        # Only the queue's decision may be there, with neither run's own record.
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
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
                self.assertEqual(brief_records._measured_spend(self.root) is None, unknown)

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
        launched, = durable_brief.parse(path.read_text())["delivery"]["runs"]
        self.assertEqual((launched["phase"], launched["session"], launched["status"]), ("final", "bound", "running"))
        brief_records.record_landing_on_file(self.root, entry, "final", "sample-final", "a"*40,
                                             at="2026-12-15T08:01:00Z")
        saved = durable_brief.parse(path.read_text())
        self.assertEqual(saved["definitionSha256"], doc["definitionSha256"])
        bound, = [r for r in saved["delivery"]["runtimeBindings"] if r["phase"] == "final"]
        self.assertEqual((bound["selectionRule"], bound["resolvedSession"]["session"], bound["state"]),
                         ("fixed", "bound", "completed"))
        warned = dict(entry, state="done", finalNote=dict(status="warning", reason="private"))
        brief_records.record_landing_on_file(self.root, warned, "domain", "sample", "a"*40)
        results = durable_brief.parse(path.read_text())["delivery"]["results"]
        self.assertEqual(results["status"], "completed-with-caveats")
        self.assertIn(brief_records.FINAL_WARNING, results["caveats"])
        self.assertNotIn("private", str(results))

    def test_only_the_selected_reviewers_annotation_can_skip_the_final_pass(self):
        import io
        from factory.briefs import final_review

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
            with (mock.patch("factory.landing.landing.is_ancestor", return_value=True),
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


if __name__ == "__main__":
    unittest.main()
