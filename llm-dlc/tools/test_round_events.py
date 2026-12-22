"""Merge rounds from retained receipts, without a queue, worker, provider or Git."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import discovery_events
import factory_events as events
import round_events
import round_records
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


def select(rows, *, sources, source_prefixes, kinds=()):
    return [row for row in rows if (row["source"] in sources or row["source"].startswith(source_prefixes))
            and (not kinds or row["kind"] in kinds)]


class MergeRound(unittest.TestCase):
    def test_declaration_partial_memberships_and_seal_do_not_imply_execution(self):
        wave = round_events.Wave(events.ROOT, FIRST, "1")
        before, partial, complete = (events.Group(None) for _ in range(3))
        is_file = Path.is_file
        read, text = Path.read_bytes, Path.read_text
        checked = set()

        def first_read(path, *args, **kwargs):
            self.assertNotIn(path, checked, "parse the verified snapshot or provider bytes without reopening the path")
            return text(path, *args, **kwargs)

        def without_projects(path):
            checked.add(path)
            if path.is_relative_to(events.ROOT / "verification/projects"):
                self.fail("a membership read the case")
            return read(path)

        with patch("subprocess.run", side_effect=AssertionError("external command")), \
                patch.object(Path, "read_bytes", without_projects), patch.object(Path, "read_text", first_read):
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
        shown, = round_events.on_record(rows)
        self.assertEqual((shown["declaration"], shown["positions"], shown["members"], len(shown["released"]), len(shown["sealed"])),
                         (f"llm-dlc/loops/rounds/{FIRST}/1/declaration.json", 8, 8, 8, 1))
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
            self.assertEqual(round_events.reports(select(rows, **events.report_filters("rounds"))), [report])
            member, = report["members"]
            self.assertEqual(member["assessments"], [ref])
            self.assertEqual(member["requestedSettings"]["domain"]["session"], "fresh")
            self.assertEqual(member["settings"]["domain"]["session"], "new")
            observed, = workflow_events.cases(rows)
            self.assertEqual(observed["membership"], member["membership"])
            doc = discovery_events.status(rows, 26426726, *roster["interval"], roster["asOf"])
            selected = select(rows, **discovery_events.roster_events(26426726))
            self.assertLess(len(selected), len(rows))
            self.assertEqual(discovery_events.status(selected, 26426726, *roster["interval"], roster["asOf"],
                                                     doc["history"]["cut"]), doc)
            # A selection for another subscription cannot use this
            # enrollment to make us open a foreign observation.
            foreign = events.Group(None)
            observed = foreign.add("discovery/github:42", "foreign", "MergeObserved", dict(number=5))
            foreign.add("merge-intake", "foreign", "MergeSelected",
                        dict(subscription="github:42", enrollment=doc["enrollmentReceipt"],
                             observation="foreign", merge="github:42:5"), observed)
            mixed = rows + history(foreign)
            for view in (mixed, select(mixed, **discovery_events.roster_events(26426726))):
                self.assertEqual(discovery_events.status(view, 26426726, *roster["interval"], roster["asOf"]), doc)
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
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "checkout"
            path = root / wave.folder / "declaration.json"
            path.parent.mkdir(parents=True)
            path.symlink_to(events.ROOT / wave.folder / "declaration.json")
            with self.assertRaisesRegex(ValueError, "repository-relative"):
                round_records.read_declaration(root, FIRST, "1")

        link = wave.plan["positions"][0]["mergeIntake"]
        registration = round_records.registration(events.ROOT, link)
        for allowance in ({}, dict(registration["allowanceCents"], novel=True)):
            changed_request = dict(registration, allowanceCents=allowance)
            with patch.object(round_records, "hashed_file", return_value=json.dumps(changed_request).encode()):
                with self.assertRaisesRegex(ValueError, "allowance"):
                    round_records.registration(events.ROOT, link)
        member = wave.members[0]
        original, _ = wave.membership(member)
        with patch.object(Path, "read_bytes", return_value=json.dumps(dict(original, settings={"prompt": "private"})).encode()):
            with self.assertRaisesRegex(ValueError, "membership"):
                wave.membership(member)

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
            outcome = {"state": "observed", "evidence": manual["publication"]} if published else {"state": "blocked", "entry": manual["entry"]}
            self.assertEqual(round_events.outcome(record, outcome)["state"], outcome["state"])

    def test_linked_source_reopens_one_whole_edition_only_for_round_replay(self):
        wave = round_events.Wave(events.ROOT, FIRST, "2")
        original = events.Group(None)
        with patch("subprocess.run", side_effect=AssertionError("complete copy needs no Git")):
            wave.observe(original)
        record, _ = wave.membership(wave.members[0])
        directory = events.ROOT / record["case"]
        commit = record["existingIntake"]["publication"]["commit"]
        files = {str(p.relative_to(events.ROOT)): p.read_bytes() for p in directory.glob("*.json")}
        read = Path.read_bytes

        def changed(path):
            if path == directory / "review.json":
                return read(path) + b"\n"  # valid later edition with an otherwise identical plan
            return read(path)

        with patch("loop_review.pinned.LocalTree") as local, patch.object(Path, "read_bytes", changed):
            tree = local.return_value
            tree.sha = commit
            tree.list_paths.return_value = list(files)
            tree.regular_paths.return_value = set(files)
            tree.read_many.return_value = files
            recovered = events.Group(None)
            wave.observe(recovered)
            self.assertEqual(recovered.rows, original.rows)
            local.assert_called_once_with(events.ROOT, commit)
            tree.read_many.assert_called_once_with(sorted(files))

            # A caller supplying its own Java case cannot borrow the old admission.
            with self.assertRaisesRegex(ValueError, "source handoff"):
                workflow_events.observe(events.Group(None), events.Java(events.ROOT, directory))
            local.assert_called_once()
            for name in ("review", "comparison", "routing", "handoff", "plan", "admission"):
                with self.subTest(name=name):
                    path = record["case"] + "/" + name + ".json"
                    tree.read_many.return_value = dict(files, **{path: files[path] + b"\n" if name == "review" else b"{}"})
                    with self.assertRaisesRegex(round_events.SourceUnavailable, commit):
                        wave.observe(events.Group(None))
            tree.read_many.return_value = files
            tree.sha = "0" * 40
            with self.assertRaisesRegex(round_events.SourceUnavailable, commit):
                wave.observe(events.Group(None))

    def test_reported_runs_can_be_checked_without_a_review_or_session_text(self):
        wave = round_events.Wave(events.ROOT, SECOND, "2")
        before, after = events.Group(None), events.Group(None)
        read = Path.read_bytes

        def without_reviews(path):
            if path.name in ("review.json", "handoff.json", "brief.md", "plan.json"):
                self.fail("a launch check read a question or review")
            return read(path)

        with patch.object(Path, "read_bytes", without_reviews), patch("subprocess.run", side_effect=AssertionError):
            wave.observe(before)
            wave.observe(after, runs=True)
        prior, = round_events.reports(history(before))
        observed, = round_events.reports(history(before, after))
        self.assertEqual(prior["seal"], observed["seal"])
        self.assertIsNone(prior["members"][0]["work"]["runs"]["domain"]["check"])
        held = observed["members"][0]
        self.assertEqual(held["outcome"]["state"], "held-by-policy")
        self.assertEqual(held["entry"], "pr-jackson-core-1769-eeec870d9d0e")
        work = held["work"]
        self.assertEqual(work["entry"], "pr-jackson-core-1769-eeec870d9d0e-brief")
        self.assertEqual((work["stage"], work["policy"]), ("domain", "provider-filter-stop"))
        self.assertEqual(work["runs"]["setup"]["legs"], 3)
        self.assertIsNotNone(work["runs"]["setup"]["check"]["finish"])
        self.assertIsNone(work["runs"]["domain"]["check"]["finish"])
        self.assertEqual(work["event"], prior["members"][0]["work"]["event"])
        for row in after.rows:
            if row["kind"] in ("RoundWorkReported", "RoundRunChecked"):
                for field in ("session", "forkOf", "why", "reason", "prompt"):
                    self.assertNotIn('"' + field + '":', json.dumps(row))

    def test_a_seal_cannot_replace_the_assembly_choice_or_skip_a_predecessor(self):
        wave = round_events.Wave(events.ROOT, SECOND, "5")
        read = Path.read_bytes
        # Only the file digest covers the execution details. Check them
        # against the assembly even when the native seal still matches.
        def changed(path):
            raw = read(path)
            if path.parent.name == "results":
                receipt = json.loads(raw)
                runs = receipt["members"][0]["outcome"]["effective"]["runs"]
                if omit:
                    del runs["setup"]
                else:
                    runs["domain"]["run"] = runs["generate"]["run"]
                return json.dumps(receipt).encode()
            return raw

        for omit, expected in ((False, "effective invocation"), (True, "recorded starts")):
            with patch.object(Path, "read_bytes", changed), self.assertRaisesRegex(ValueError, expected):
                wave.observe(events.Group(None), runs=True)
        group = events.Group(None)
        wave.observe(group, runs=True)
        directory = events.ROOT / "verification/projects/apache/commons-text/770"
        case = next(directory.glob("*/assessments/packaged-caller-qualification"))
        review = events.Group(None)
        workflow_events.observe(review, events.Java(events.ROOT, case))
        for rows in (history(group, review), history(review, group)):
            report, = round_events.reports(rows)
            assessment, = workflow_events.cases(rows)
            self.assertEqual(round_events.reports(select(rows, **round_events.ROUND_EVENTS)), [report])
            work = report["members"][0]["work"]
            for phase in assessment["phases"]:
                check = work["runs"][phase["stage"]]["check"]
                self.assertEqual(check["start"], phase["started"])
                self.assertEqual(check["effort"], phase["invocation"]["effort"])
                self.assertEqual(bool(check["finish"]), phase["finished"])

    def test_early_registration_keeps_the_caller_when_discovery_is_unavailable(self):
        import claim_events
        folder = events.ROOT / "verification/projects/stleary/json-java/1078"
        case = events.Java(events.ROOT, next(folder.glob("*-*")), plan_only=True)
        self.assertFalse((case.directory / "handoff.json").exists())
        saved = events.Group(None)

        def append(rows):
            saved.rows.extend(rows)
            return [events.identity(r["source"], r["key"]) for r in rows]

        with patch.dict("os.environ", ITL_EVENT_CLI="/unused", ITL_EVENT_INVOCATION="step"), \
                patch.object(events.Events, "lookup", return_value={}), \
                patch.object(events.Events, "append", side_effect=append), \
                patch("subprocess.run", side_effect=AssertionError("external command")):
            args = events.ROOT, case.directory, case.force["planSha256"], "PlanChecked"
            with patch.object(round_records, "frozen_snapshot", side_effect=OSError("private path")), \
                    patch("sys.stderr.write") as diagnostic:
                claim_events.record(*args)
            self.assertIn("--plan-only --workflow", str(diagnostic.call_args_list))
            self.assertNotIn("private path", str(diagnostic.call_args_list))
            early, = claim_events.claims(history(saved))
            self.assertEqual(early["actions"][0]["invocation"], "step")
            self.assertNotIn("origin", early)
            claim_events.record(*args)
        linked, = claim_events.claims(history(saved))
        self.assertEqual(linked["claims"], early["claims"])
        self.assertEqual(linked["actions"], early["actions"])
        self.assertEqual(linked["origin"]["slot"], "json-1078--original")
        self.assertEqual(len(linked["claims"]), 6)
        self.assertFalse(linked["executions"])
        self.assertFalse(any(r["kind"] in ("SetupAvailable", "ClaimReviewed", "RoundSealed") for r in saved.rows))

    def test_same_merge_separate_assessments_and_execution_pins_before_review(self):
        import claim_events
        folder = events.ROOT / "verification/projects/stleary/json-java/1078"
        original = next(folder.glob("*-*"))
        recovered = original / "assessments/recovered-handoff"
        admitted, linked, collected = (events.Group(None) for _ in range(3))
        wave = round_events.Wave(events.ROOT, SECOND, "2")
        with patch.object(Path, "glob", return_value=[]):
            wave.observe(admitted)
        read = Path.read_bytes

        def before_review(path):
            if path.name in ("review.json", "brief.md"):
                self.fail("early history read a review or a launch")
            return read(path)

        with patch.object(Path, "read_bytes", before_review), patch("subprocess.run", side_effect=AssertionError):
            for directory in (original, recovered):
                case = events.Java(events.ROOT, directory, plan_only=True)
                case.register(linked)
                workflow_events.intake(linked, case)
            case = events.Java(events.ROOT, recovered)
            case.register(collected)
            for execution in sorted(recovered.glob("runs/*/execution.json")):
                case.execution(collected, execution.parent.name)
        self.assertFalse(any("origin" in p for p in claim_events.claims(history(collected))))
        for rows in (history(admitted, linked, collected), history(collected, linked, admitted)):
            self.assertEqual(workflow_events.cases(rows), [])
            report, = round_events.reports(rows)
            selected = select(rows, **events.report_filters("rounds"))
            self.assertFalse(any(r["kind"] == "WorkerOutput" for r in selected))
            self.assertEqual(round_events.reports(selected), [report])
            self.assertIsNone(report["seal"])
            member, = [r for r in report["members"] if "plans" in r]
            self.assertIsNone(member["outcome"])
            self.assertEqual(member["slot"], "json-1078--recovered-handoff")
            first, second, earlier, latest = member["plans"]
            self.assertEqual(first["executions"] + second["executions"], [])
            self.assertEqual([(e["count"], e["fulfilled"]) for e in earlier["executions"]], [(14, True), (0, False)])
            self.assertEqual(len(latest["executions"]), 1)
            plans = {p["planSha256"]: p for p in claim_events.claims(rows)}
            results = {g["job"]: g["results"][0] for g in events.job_activity(rows)[1]}
            for number, plan in enumerate(member["plans"]):
                from_claim = plans[plan["planSha256"]]
                self.assertEqual(from_claim["origin"]["membership"], member["membership"])
                reg, = plan["registrations"]
                self.assertEqual(reg["revision"], number)
                self.assertEqual(reg["link"], from_claim["revisions"][0]["link"])
                for run in plan["executions"]:
                    result = results[run["job"]]
                    self.assertEqual(result["event"], run["result"])
                    matched, = result["plans"]
                    self.assertEqual(matched["origin"], from_claim["origin"])
                    self.assertEqual(matched["registrations"], [reg])
                    self.assertEqual(matched["execution"], run["event"])
        # The plan still names a claim. A different kind occupying that
        # ID must fail even when the reader cannot see its payload.
        claim = member["plans"][0]["claims"][0]["event"]
        wrong = [dict(r, kind="Other") if r["id"] == claim else r for r in rows]
        for view in (wrong, select(wrong, **round_events.ROUND_EVENTS)):
            with self.assertRaisesRegex(ValueError, "claim differs"):
                round_events.reports(view, on_gap=self.fail)

        changed = [dict(r, data=dict(r["data"], revision=30)) if r["kind"] == "RoundPlanLinked" else r for r in rows]
        with self.assertRaisesRegex(ValueError, "registration"):
            round_events.reports(changed)
        gaps = []
        report, = round_events.reports(changed, on_gap=gaps.append)
        self.assertTrue(all("plans" not in m for m in report["members"]))
        self.assertEqual(gaps, [r for r in changed if r["kind"] == "RoundPlanLinked"])
        self.assertTrue(all("origin" not in p for p in claim_events.claims(changed, on_gap=gaps.append)))
        changed = [dict(r, data=dict(r["data"], url="another")) if r["kind"] == "SetupAvailable" else r for r in rows]
        with self.assertRaisesRegex(ValueError, "setup"):
            events.job_activity(changed)
        with self.assertRaisesRegex(ValueError, "setup"):
            events.job_activity(changed, on_gap=gaps.append)

        # A second, internally consistent admission cannot displace the
        # first or be ignored in favor of the first by journal order.
        link = next(r for r in rows if r["kind"] == "RoundPlanLinked")
        member, registration = link["inputs"]
        membership = next(r for r in rows if r["id"] == member)
        data = dict(membership["data"], slot="other")
        extra = events.Group(None)
        other = extra.add("rounds", events.key(data["parent"], data["round"], data["slot"]),
                          membership["kind"], data, *membership["inputs"])
        conflict = extra.add("round-plans", events.key(other, registration), link["kind"],
                             link["data"], other, registration)
        mixed = rows + history(extra)
        with self.assertRaisesRegex(ValueError, "ambiguous admission"):
            claim_events.claims(mixed)
        for reader in (round_events.reports, claim_events.claims, events.job_activity):
            gaps = []
            partial = reader(mixed, on_gap=gaps.append)
            self.assertCountEqual([r["id"] for r in gaps], [link["id"], conflict])
            self.assertEqual(partial, reader([r for r in rows if r != link]))

        # A subsequent return to revision 2's bytes does not resolve which
        # of the two positions an execution used.
        restored = events.Group(None)
        case.force["revisions"].append(dict(revision=4, planSha256=earlier["planSha256"]))
        case.register(restored)
        workflow_events.intake(restored, case)
        rows = history(admitted, collected, restored)
        member, = [m for m in round_events.reports(rows)[0]["members"] if "plans" in m]
        plan = member["plans"][2]
        self.assertEqual([r["revision"] for r in plan["registrations"]], [2, 4])
        self.assertEqual(plan["executions"], earlier["executions"])
        self.assertEqual(plan["claims"], earlier["claims"])

    def test_early_import_requires_routed_plans_and_a_new_delegation(self):
        folder = events.ROOT / "verification/projects/fasterxml/jackson-core/1807"
        linked = next(folder.glob("*/assessments/intake-07-source-handoff"))
        case = events.Java(events.ROOT, linked, plan_only=True)
        with self.assertRaisesRegex(ValueError, "full --workflow review"):
            workflow_events.intake(events.Group(None), case)
        directory = next((events.ROOT / "verification/projects/apache/commons-text/770").glob("*-*"))
        case = events.Java(events.ROOT, directory, plan_only=True)
        group = events.Group(None)
        case.register(group)
        case.plans[case.force["frozenSha256"]]["plan"]["assessment"] = "another"
        with self.assertRaisesRegex(ValueError, "routed merge"):
            workflow_events.intake(group, case)
        del case.plans[case.force["frozenSha256"]]["plan"]["assessment"]
        del case.pair["routingSha256"]
        with self.assertRaisesRegex(ValueError, "routed merge"):
            workflow_events.intake(group, case)
