"""Merge rounds from retained receipts, without a queue, worker, provider or Git."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import discovery_events
import factory_events as events
import merge_intake
import round_events
import round_handoff
import rounds
import workflow_events

FIRST = "in-the-loop-continuous-merged-pr-verific"
SECOND = "in-the-loop-merge-intake-hardening-2"


def history(*groups):
    rows = {}
    for group in groups:
        for row in group.rows:
            ref = events.identity(row["source"], row["key"])
            observed = dict(row, id=ref)
            if rows.setdefault(ref, observed) != observed:
                raise AssertionError("conflicting observation")
    return list(rows.values())


class MergeRound(unittest.TestCase):
    def test_declaration_partial_memberships_and_seal_do_not_imply_execution(self):
        wave = round_events.Wave(events.ROOT, FIRST, "1")
        before, partial, complete = (events.Group(None) for _ in range(3))
        is_file = Path.is_file
        read = Path.read_bytes

        def without_projects(path):
            if path.is_relative_to(events.ROOT / "verification/projects"):
                self.fail("a membership read the case")
            return read(path)

        with patch.object(merge_intake, "live_gate", side_effect=AssertionError("live state")), \
                patch("subprocess.run", side_effect=AssertionError("external command")), \
                patch.object(Path, "read_bytes", without_projects):
            with patch.object(Path, "glob", return_value=[]):
                with patch.object(Path, "is_file", lambda p: p.parent.name != "members" and is_file(p)):
                    declared = wave.observe(before)
                with patch.object(Path, "is_file", lambda p: not p.name.startswith("generator-output--") and is_file(p)):
                    self.assertEqual(wave.observe(partial), declared)
            self.assertEqual(wave.observe(complete), declared)
        initial, = round_events.reports(history(before))
        self.assertEqual(len(initial["members"]), 8)
        self.assertFalse(any(r["membership"] for r in initial["members"]))
        progress, = round_events.reports(history(before, partial))
        self.assertIsNone(progress["seal"])
        self.assertEqual([m["position"] for m in progress["members"] if not m["membership"]], ["generator-output"])
        self.assertFalse(any(r["outcome"] for r in progress["members"]))
        rows = history(before, partial, complete)
        self.assertEqual(round_events.reports(rows), round_events.reports(history(complete, partial, before)))
        report, = round_events.reports(rows)
        self.assertCountEqual([r["disposition"] for r in report["members"]],
                              ["admitted"] * 3 + ["observation requested"] * 2 + ["refused"] * 3)
        self.assertCountEqual([r["outcome"]["state"] for r in report["members"]],
                              ["observed"] * 2 + ["reported"] * 2 + ["refused"] * 3 + ["blocked"])
        self.assertEqual(list(round_events.on_record(rows)), [r for r in rounds.on_record(events.ROOT, FIRST) if r["round"] == "1"])
        for field in ("by", "why", "decision", "changedInputs", "prompt", "effective", "title", "reason"):
            self.assertNotIn('"' + field + '":', json.dumps(rows))
        self.assertEqual(workflow_events.cases(rows), [])

    def test_merge_and_review_links_follow_the_exact_edition_in_both_orders(self):
        wave = round_events.Wave(events.ROOT, SECOND, "5")
        release, review, discovery = (events.Group(None) for _ in range(3))
        wave.observe(release)
        base = events.ROOT / "verification/experiments/merge-intake-hardening/text"
        roster = json.loads((base / "roster.json").read_bytes())
        discovery_events.restore(discovery, base, json.loads((base / "manifest.json").read_bytes())["snapshotDigest"])
        case = next((events.ROOT / "verification/projects/apache/commons-text/770").glob("*/assessments/packaged-caller-qualification"))
        ref = workflow_events.observe(review, events.Java(events.ROOT, case))
        for rows in (history(discovery, release, review), history(review, release, discovery)):
            report, = round_events.reports(rows)
            member, = report["members"]
            self.assertEqual(member["assessments"], [ref])
            self.assertEqual(member["requestedSettings"]["domain"]["session"], "fresh")
            self.assertEqual(member["settings"]["domain"]["session"], "new")
            observed, = workflow_events.cases(rows)
            self.assertEqual(observed["membership"], member["membership"])
            doc = discovery_events.status(rows, 26426726, *roster["interval"], roster["asOf"])
            target = next(r for r in doc["rows"] if r["number"] == 770)
            selection, = target["selections"]
            self.assertEqual((selection["event"], selection["members"][0]["event"]),
                             (member["selection"], member["membership"]))
            other = [dict(r, data=dict(r["data"], reviewSha256="0" * 64)) if r["id"] == ref else r for r in rows]
            self.assertEqual(round_events.reports(other)[0]["members"][0]["assessments"], [])

    def test_invalid_results_and_undeclared_settings_stop_recording(self):
        wave = round_events.Wave(events.ROOT, FIRST, "1")
        read = Path.read_bytes

        def changed(path):
            raw = read(path)
            if path.parent.name == "results":
                receipt = json.loads(raw)
                receipt["members"][0]["outcome"]["evidence"]["reviewSha256"] = "0" * 64
                return json.dumps(receipt).encode()
            return raw

        with patch.object(Path, "read_bytes", changed):
            with self.assertRaisesRegex(ValueError, "seal"):
                wave.observe(events.Group(None))
        member = wave.members[0]
        original, _ = wave.membership(member)
        with patch.object(Path, "read_bytes", return_value=json.dumps(dict(original, settings={"prompt": "private"})).encode()):
            with self.assertRaisesRegex(ValueError, "membership"):
                wave.membership(member)
        with patch.dict("os.environ", ITL_EVENT_CLI="/unused"), patch.object(round_events, "record") as record:
            record.side_effect = ValueError("private details")
            with patch("sys.stderr.write") as diagnostic:
                round_handoff.observe_round(events.ROOT, wave.plan)
            self.assertNotIn("private details", str(diagnostic.call_args_list))
            self.assertIn("import-round", str(diagnostic.call_args_list))
            record.assert_called_once_with(events.ROOT, wave.plan, "/unused")

    def test_existing_owner_is_distinct_from_new_delegation(self):
        wave = round_events.Wave(events.ROOT, FIRST, "2")
        group = events.Group(None)
        wave.observe(group)
        report, = round_events.reports(history(group))
        self.assertEqual([m["existing"]["newStarts"] for m in report["members"]], [0, 0, 0])
        member = wave.members[0]
        original, _ = wave.membership(member)
        linked = original["existingIntake"]
        for published in (True, False):
            manual = dict(linked, entry=None if published else linked["entry"],
                          publication=linked["publication"] if published else None)
            del manual["sourceReviewSha256"]
            raw = json.dumps(dict(original, entry=manual["entry"], existingIntake=manual)).encode()
            with patch.object(Path, "read_bytes", return_value=raw):
                record, pin = wave.membership(member)
            single = events.Group(None)
            wave.release(single, report["members"][0]["selection"], record, pin)
            self.assertEqual(single.rows[0]["kind"], "RoundMemberLinked")
            outcome = rounds.outcome_of(record, None, None, self)
            self.assertEqual(round_events.outcome(record, outcome)["state"], "observed" if published else "blocked")

    def reported(self, entry):
        return None
