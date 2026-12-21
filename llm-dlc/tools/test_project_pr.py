"""A PR keeps its comparison and project scope through generation, setup and lookup."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import brief_queue as queue
import project_pr
import project_evidence
import project_review


URL = "https://github.com/Example/Library/pull/17"
A, B, C, D, E = [format(i, "040x") for i in range(1, 6)]


def metadata(merged=False, count=1):
    return {"number": 17, "merged": merged, "state": "closed" if merged else "open",
            "base": {"repo": {"full_name": "example/library"}, "sha": D}, "head": {"sha": B},
            "merge_commit_sha": E, "title": "Keep the printed column aligned", "commits": count, "changed_files": 1}


def api(routes):
    def get(path):
        return routes[path.removeprefix("example/library/")]
    return get


class ProjectComparison(unittest.TestCase):
    def test_generation_handover_requires_verified_pins_and_keeps_the_project_prompt(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            (root / queue.LOOPS).mkdir(parents=True)
            routes = {"pulls/17": metadata(), f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}}
            row, = queue.submit_project(root, URL, api(routes))
            data = queue.read(root)
            entry, = data["entries"]
            brief = root / entry["brief"]
            brief.write_text("# The project change\n\n" + row["url"])
            with self.assertRaisesRegex(queue.Problem, "verified before"):
                queue.written_brief(root, data, entry)
            brief.write_text(brief.read_text() + "\n" + row["compare"] + "\n" + row["setup"]["request"])
            queue.written_brief(root, data, entry)
            child = data["entries"][1]
            self.assertEqual(child["project"], entry["project"])
            self.assertEqual(queue.workflow_name(child), "Proof Workflow")
            settings = queue.effective({"defaults": {"setup": "none"}}, child)
            self.assertEqual(settings["prompt"], "project")
            self.assertEqual(queue.steps_of(settings), queue.STEPS_SETUP + queue.STEPS_DOMAIN)
            (root / queue.LOOPS / "domain-prompt-project.md").write_text(
                (Path(__file__).parents[1] / "loops/domain-prompt-project.md").read_text())
            with patch.object(Path, "home", return_value=root):
                first, cont = queue.prompt_files(root, child, settings)
                for prompt in (first, cont):
                    self.assertIn(row["before"], prompt.read_text())
                    self.assertIn(row["setup"]["request"], prompt.read_text())
            with self.assertRaisesRegex(queue.Problem, "registered project plan"):
                queue.step(root, data, child, settings, "checkpoint", True)

    def test_numbered_projects_use_the_explicit_locked_jdk_in_an_empty_job_home(self):
        import os, sys
        sys.path.append(str(Path(__file__).resolve().parents[2] / "examples/tools"))
        from targets import runtime_jdk
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "bin").mkdir()
            (home / "bin/java").touch()
            (home / "release").write_text('JAVA_VERSION="21.0.13"\n')
            with patch.dict(os.environ, {"TARGETS_JDK_HOME": tmp}):
                self.assertEqual(runtime_jdk.home("21"), tmp)
                self.assertIsNone(runtime_jdk.home("17"))

    def test_a_setup_whose_asked_task_is_ready_is_reused_before_one_with_only_a_fallback(self):
        pair = {"url": URL.lower(), "before": A, "after": B}
        asked = {"case": "library-17", "pullRequest": URL, "revisions": {"parent": A, "fix": B}, "task": "landed-tests"}
        fallback = {"case": "library-17", "task": "released inputs", "level": "released-input"}
        built = {"case": "library-17", "task": "landed-tests", "level": "builds"}

        def chosen(records):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name, ready in records.items():
                    project_evidence.write(root / "verification/setups" / name / "setup-record.json",
                                           {"asked": [asked, {**asked, "task": "released inputs", "pullRequest": None}],
                                            "ready": ready})
                got = project_pr.setup_request(root, pair)
                return Path(got["request"]).parent.name, got["case"], got["created"]

        # The batch that sorts first has the build withheld and a released input ready; the later setup built it.
        self.assertEqual(chosen({"a-batch": [fallback], "b-again": [built]}), ("b-again", "library-17", False))
        # With nothing better on record, the setup that has only the fallback is reused as before.
        self.assertEqual(chosen({"a-batch": [fallback]}), ("a-batch", "library-17", False))
        # Among setups that each built the asked task, the first by name where no record names a job.
        self.assertEqual(chosen({"a-batch": [fallback, built], "b-again": [built]}), ("a-batch", "library-17", False))
        # A setup made again for the pair is the one reused: its task was made ready by the later job.
        first = {**built, "job": {"id": "20261206-023956-a-batch-library-17-landed-tests-6ef17bc8", "status": "passed"}}
        again = {**built, "job": {"id": "20261208-172000-b-again-library-17-landed-tests-dc3d84f5", "status": "passed"}}
        self.assertEqual(chosen({"a-batch": [first], "b-again": [again]}), ("b-again", "library-17", False))
        self.assertEqual(chosen({"a-batch": [again], "b-again": [first]}), ("a-batch", "library-17", False))
        # A later job does not make a fallback the better setup.
        self.assertEqual(chosen({"a-batch": [first], "b-again": [{**fallback, "job": again["job"]}]}), ("a-batch", "library-17", False))
        # Another case's ready row is no reason to reuse a setup.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project_evidence.write(root / "verification/setups/a-batch/setup-record.json",
                                   {"asked": [asked], "ready": [{**built, "case": "library-18"}]})
            got = project_pr.setup_request(root, {**pair, "entry": "pr-library-17-0001", "title": "t",
                                                  "submittedAt": "2026-12-07T22:00:00+00:00"})
            self.assertTrue(got["created"])
            self.assertEqual(got["request"], "verification/setups/pr-library-17-0001/request.json")

    def test_supplemental_setup_checks_both_revision_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            primary = {"case": "library-17", "request": "verification/setups/initial/request.json"}
            secondary = {**primary, "request": "verification/setups/source/request.json"}
            revisions = {"parent": A, "fix": B}
            pair = {"url": URL.lower(), "before": A, "after": B, "kind": "landed", "setup": primary}
            case = {"case": "library-17", "source": "library", "pullRequest": URL.lower(), "revisions": revisions}
            claim = {"id": "q", "role": "Control", "statement": "Same value", "domain": "one call", "basis": "fixed value"}
            directory = root / project_pr.folder(pair)
            project_evidence.write(directory / "plan.json", {"schema": "project-review-plan/v1", "url": pair["url"],
                                   "revisions": revisions, "claims": [claim], "sourceSetup": secondary})
            for source in (primary, secondary):
                request = root / source["request"]
                project_evidence.write(request, {"schema": "itl-setup-request/v1", "batch": request.parent.name,
                    "created": "2026-12-01T14:00:00+00:00",
                    "sources": [{"name": "library", "mirror": "~/cache/library.git",
                                 "url": "https://github.com/example/library.git"}], "cases": [case]})
                project_evidence.write(request.with_name("input-lock.json"), {})
            entries = [{"kind": "revision", "source": "library", "commit": sha, "cases": [{"case": "library-17", "as": side}]}
                       for side, sha in revisions.items()]
            good = {"state": "pinned", "entries": entries}
            wrong = {"state": "pinned", "entries": [entries[0], {**entries[1], "commit": C}]}
            for initial, alternate, count in [(wrong, good, 1), (good, wrong, 2)]:
                with self.subTest(count=count), patch.object(project_evidence.job_setup, "read_lock",
                                                              side_effect=[initial, alternate]) as checked:
                    with self.assertRaisesRegex(project_pr.Problem, "same two revisions"):
                        project_evidence.handoff(root, pair, {})
                    self.assertEqual(checked.call_count, count)

    def test_reference_to_original_job_output_can_be_recovered_from_verified_patch_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = "20261130-010000-example"
            base = root / "verification/results/2026/11/30" / job
            base.mkdir(parents=True)
            rel = "verification/record.json"
            original = b"{}\n"
            (base / "result.json").write_text(json.dumps({"id": job, "outputs": [
                {"path": "empty.stderr", "sha256": project_evidence.digest(b""), "bytes": 0},
                {"path": "invalid.stderr", "sha256": project_evidence.digest(original), "bytes": 0},
                {"path": rel, "sha256": project_evidence.digest(original), "bytes": len(original)}]}))
            (root / rel).write_text("different")
            patch_file = base / "changes.diff"
            patch_file.write_text(f"--- /dev/null\n+++ b/{rel}\n@@ -0,0 +1 @@\n+{{}}\n")
            self.assertEqual(project_evidence.JobOutput(root, job).output(rel), original)
            self.assertEqual(project_evidence.JobOutput(root, job).output("empty.stderr"), b"")
            with self.assertRaisesRegex(project_pr.Problem, "recorded digest"):
                project_evidence.JobOutput(root, job).output("invalid.stderr")
            import gzip
            receipt = base / "result.json"
            receipt.write_text(json.dumps({**json.loads(receipt.read_text()), "changesDiff": "changes.diff.gz"}))
            compressed = base / "changes.diff.gz"
            compressed.write_bytes(gzip.compress(patch_file.read_bytes()))
            patch_file.write_text(patch_file.read_text().replace("+{}", "+[]"))
            self.assertEqual(project_evidence.JobOutput(root, job).output(rel), original)
            compressed.write_bytes(gzip.compress(patch_file.read_bytes()))
            with self.assertRaisesRegex(project_pr.Problem, "recorded digest"):
                project_evidence.JobOutput(root, job).output(rel)
            compressed.write_bytes(compressed.read_bytes()[:-4])
            with self.assertRaisesRegex(project_pr.Problem, "intact compressed collector patch"):
                project_evidence.JobOutput(root, job).output(rel)
    def test_rebased_series_checks_the_entire_patch_and_refuses_an_ambiguous_range(self):
        change = {"filename": "A.java", "status": "modified", "sha": B, "additions": 1, "deletions": 1,
                  "patch": "@@ -4,1 +4,1 @@\n-before\n+after"}
        routes = {"pulls/17": metadata(True, 2), f"commits/{E}": {"sha": E, "parents": [{"sha": C}]},
                  f"commits/{C}": {"sha": C, "parents": [{"sha": A}]}, "pulls/17/files?per_page=100&page=1": [change],
                  f"compare/{C}...{E}": {"merge_base_commit": {"sha": C}, "files": []},
                  f"compare/{A}...{E}": {"merge_base_commit": {"sha": A}, "files": [change]}}
        self.assertEqual(project_pr.comparison(URL, api(routes))["before"], A)
        routes[f"compare/{C}...{E}"]["files"] = [change]
        with self.assertRaisesRegex(project_pr.Problem, "ambiguous"):
            project_pr.comparison(URL, api(routes))
        routes[f"compare/{A}...{E}"]["files"] = []
        self.assertEqual(project_pr.comparison(URL, api(routes))["before"], C)
        routes[f"compare/{C}...{E}"]["files"] = []
        routes[f"compare/{A}...{E}"]["files"] = []
        with self.assertRaisesRegex(project_pr.Problem, "does not match"):
            project_pr.comparison(URL, api(routes))

    def test_url_repeat_new_head_and_report_lookup_survive_a_fresh_session(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            urls = root / "list.md"
            urls.write_text(URL + "\n" + URL.lower() + "\n")
            pr = metadata()
            routes = {"pulls/17": pr, f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}}
            first, = queue.submit_project(root, str(urls), api(routes))
            self.assertEqual((first["before"], first["after"], first["targetTip"]), (A, B, D))
            self.assertEqual(queue.submit_project(root, URL, api(routes))[0]["report"], first["report"])
            self.assertEqual(len(queue.read(root)["entries"]), 1)
            request = json.loads((root / first["setup"]["request"]).read_text())
            self.assertEqual(request["cases"][0]["revisions"], {"parent": A, "fix": B})
            hint = Path(first["report"]).with_name("hints.md")
            (root / hint).write_text("Rebind the formatter fixture to the new JAR.")
            pr["head"]["sha"] = C
            routes[f"compare/{D}...{C}"] = {"merge_base_commit": {"sha": A}}
            second, = queue.submit_project(root, URL, api(routes))
            self.assertEqual(second["previousReport"], first["report"])
            self.assertEqual(second["projectHints"], [str(hint)])
            (root / queue.QUEUE).unlink()
            self.assertEqual(queue.project_status(root, URL, B)["report"], first["report"])
            self.assertNotEqual(first["report"], second["report"])
            pr.update(merged=True, state="closed", commits=1, merge_commit_sha=C)
            routes[f"commits/{C}"] = {"sha": C, "parents": [{"sha": A}]}
            landed, = queue.submit_project(root, URL, api(routes))
            self.assertNotEqual(landed["report"], second["report"])
            self.assertEqual(landed["previousReport"], second["report"])
            self.assertEqual(queue.project_status(root, URL, C)["kind"], "landed")

    def test_missing_pin_gets_a_report_and_product_brief_with_link_keeps_its_scope(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            pr = metadata()
            pr["head"] = {}
            row, = queue.submit_project(root, URL, api({"pulls/17": pr}))
            self.assertIn("submitted head", (root / row["report"]).read_text())
            self.assertEqual(queue.describe(root)["queue"][0]["nextStep"], "generate-start")
            data = queue.read(root)
            generation, = data["entries"]
            (root / generation["brief"]).write_text(f"# Open comparison\n\n{row['url']}\n\n{row['firstBlocker']}\n")
            queue.written_brief(root, data, generation)
            self.assertEqual(generation["generationStop"], row["firstBlocker"])
            self.assertEqual(len(data["entries"]), 1, "no head-only setup or proof is queued")
            brief = root / "product.md"
            brief.write_text("# Improve the checker\n\nExercise its limitation with " + URL + ".\n")
            entry = queue.make_entry(root, {"entries": []}, brief, over={"setup": "none"})
            self.assertEqual(queue.workflow_name(entry), "Brief Workflow")
            self.assertEqual(queue.steps_of(queue.effective({"defaults": {}}, entry)), queue.STEPS_DOMAIN)

    def test_supplied_product_brief_can_use_the_project_failure_without_generating_a_new_project(self):
        fixture = Path(__file__).with_name("fixtures") / "project-build-correspondence-brief.md"
        text = fixture.read_text()
        receipt = fixture.parent / text.split("[First execution record](", 1)[1].split(")", 1)[0]
        stop = json.loads(receipt.read_text())
        self.assertIn("differs from setup", stop["blocker"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            entry = queue.add(root, fixture, over={"setup": "none"})
            self.assertEqual(queue.workflow_name(entry), "Brief Workflow")
            self.assertEqual((root / entry["copy"]).read_text(), text)
            self.assertEqual(queue.effective(queue.read(root), entry)["prompt"], "aspirational")
            self.assertNotIn("project", entry)
            self.assertIn(stop["url"], text)
            directory = receipt.resolve().parents[2]
            review = project_evidence.load(directory / "review.json")
            retry = project_evidence.load(directory / review["attempts"][-1]["evidence"])
            observations = project_evidence.load(directory / "runs" / retry["job"] / "observations.json")
            answer = project_review.finite(directory, retry["rows"][0], project_evidence.load(directory / "plan.json"),
                                            retry, observations)
            self.assertEqual(answer["kind"], "finite original JVM")
            original = retry["rows"][0]
            plan = project_evidence.load(directory / "plan.json")
            bound = next(c for c in plan["claims"] if c["id"] == original["claim"])
            bound["deployment"] = "other-classpath"
            with self.assertRaisesRegex(project_pr.Problem, "different registered deployment"):
                project_review.finite(directory, original, plan, retry, observations)
            self.assertIn(stop["blocker"], project_review.render(review))
            missing = {"types": ["java.lang.RuntimeException", "java.lang.NoClassDefFoundError",
                                 "java.lang.ClassNotFoundException"], "missingClass": "example.Annotation"}
            controls = {"claims": [{"id": "oracle", "role": "Control", "expected": {"fix": {"return": "ready"}}}]}
            trial = {"id": "oracle", "side": "fix", "outcome": {"throws": "java.lang.RuntimeException"},
                     "exceptionContext": missing}
            seen = {"deployments": {"pins": {"observations": [trial]}}}
            diagnosed = project_review.linkage_stops(Path("run"), controls, seen)["fix"]
            self.assertEqual((diagnosed["exception"], diagnosed["missingClass"]),
                             ("java.lang.NoClassDefFoundError", "example.Annotation"))
            controls["claims"][0]["expected"]["fix"] = {"throws": "java.lang.RuntimeException"}
            self.assertEqual(project_review.linkage_stops(Path("run"), controls, seen), {})

    def test_rebuilt_jars_report_member_content_and_missing_baselines(self):
        import project_worker

        with tempfile.TemporaryDirectory() as tmp:
            jar = Path(tmp) / "example.jar"
            contents = {"Main.class": b"old class", "META-INF/services/S": b"original provider"}

            def pack(year, members):
                with zipfile.ZipFile(jar, "w") as out:
                    for name, data in members.items():
                        out.writestr(zipfile.ZipInfo(name, (year, 1, 1, 0, 0, 0)), data)
                return {"name": jar.name, "sha256": project_evidence.digest(jar.read_bytes()), "changedClasses": {},
                        "members": {n: project_evidence.digest(v) for n, v in members.items()}}

            baseline = pack(2025, contents)

            def explain(before, current):
                record = project_worker.rebuilt_jar(jar, before, current["sha256"], current)
                self.assertEqual((record["setupSha256"], record["executedSha256"]), (before["sha256"], current["sha256"]))
                return project_evidence.describe_members(record["memberChanges"])

            fresh = pack(2026, contents)
            self.assertNotEqual(fresh["sha256"], baseline["sha256"])
            self.assertIn("Identical member names and contents", explain(baseline, fresh))
            # Such a rebuild is the setup's archive at the level of its entries, and is bound there with no fresh build
            # receipt: until 2026-12-03 it was refused without one, and Kafka #24440's run copied the first build's
            # files about instead (VF-097 item 14). An inventory that records the entries digest alone binds the same.
            for setup in (baseline, {k: v for k, v in baseline.items() if k != "members"} | {"entries": project_worker.archives.entries_of(baseline["members"])}):
                record = project_worker.rebuilt_jar(jar, setup, fresh["sha256"], None)
                self.assertEqual((record["level"], record["memberChanges"], record["entries"]["count"]), ("entries", {}, 2))
            # One that records neither is bound by its bytes or not at all, and a changed class is still refused.
            with self.assertRaisesRegex(project_worker.Problem, "member differences are unknown"):
                project_worker.rebuilt_jar(jar, {k: v for k, v in baseline.items() if k != "members"}, fresh["sha256"], None)
            changed = pack(2026, {**contents, "Main.class": b"another class"})
            with self.assertRaisesRegex(project_worker.Problem, "differs from setup; changed Main.class"):
                project_worker.rebuilt_jar(jar, baseline, changed["sha256"], None)
            pack(2026, contents)
            for member in contents:
                fresh = pack(2026, {**contents, member: b"changed"})
                self.assertEqual(explain(baseline, fresh), "changed " + member)
            fresh = pack(2026, {"Other.class": b"new"})
            difference = explain(baseline, fresh)
            self.assertIn("added Other.class", difference)
            self.assertIn("removed Main.class", difference)
            self.assertIn("unavailable", explain({k: v for k, v in baseline.items() if k != "members"}, fresh))
            fresh["members"]["Other.class"] = baseline["members"]["Main.class"]
            with self.assertRaisesRegex(project_pr.Problem, "fresh build receipt"):
                explain(baseline, fresh)

    def test_formal_qualification_rejects_a_receipt_from_another_job_or_original_jar(self):
        pair = project_pr.lookup(project_evidence.ROOT, "https://github.com/apache/commons-io/pull/879")
        directory = project_evidence.ROOT / project_pr.folder(pair)
        run = next((directory / "runs").glob("*/execution.json"))
        original = project_evidence.load(run)
        row = next(r for r in original["rows"] if r["task"] == "bytes-parent")
        plan = project_evidence.load(directory / "plan.json")
        handoff = project_evidence.load(directory / "handoff.json")
        verified = project_review.verify_target(directory, row, plan, handoff, original["job"])
        self.assertEqual(verified["kind"], "qualified counterexample")
        self.assertIn("code=13", verified["witness"][0]["input"])
        # Case-owned targets retain their project identity through the ordinary result schema.
        import jsonschema
        schema = project_evidence.load(project_evidence.ROOT / "examples/schema/result.schema.json")
        check = jsonschema.Draft202012Validator(schema["properties"]["claim"])
        qualified = project_evidence.load(directory / verified["receipt"])["claim"]
        subject = {**qualified, "example": project_pr.run_name(pair)}
        self.assertTrue(check.is_valid(subject))
        self.assertFalse(check.is_valid({**subject, "example": "pr-commons-io-879"}))
        plain = {k: v for k, v in subject.items() if k != "target"}
        plain["inputs"] = {**plain["inputs"], "patch": "0" * 64}
        self.assertFalse(check.is_valid(plain))
        self.assertTrue(check.is_valid({**plain, "example": "338"}))
        wrong = dict(row, side="fix")
        with self.assertRaisesRegex(project_pr.Problem, "receipt path"):
            project_review.verify_target(directory, wrong, plan, handoff, original["job"])
        for item in handoff["tasks"][0]["outputs"]:
            for jar in item["contents"]["jars"]:
                jar["sha256"] = "0" * 64
        with self.assertRaisesRegex(project_pr.Problem, "original setup bytes"):
            project_review.verify_target(directory, row, plan, handoff, original["job"])
        with self.assertRaisesRegex(project_pr.Problem, "another archive"):
            project_evidence.ordered_inputs(project_evidence.ROOT, pair, plan, handoff)

    def test_the_pr_question_stays_open_when_a_checker_answer_is_unqualified(self):
        pair = project_pr.lookup(project_evidence.ROOT, "https://github.com/apache/commons-io/pull/879")
        directory = project_evidence.ROOT / project_pr.folder(pair)
        run = project_evidence.load(next((directory / "runs").glob("*/execution.json")))
        plan = project_evidence.load(directory / "plan.json")
        handoff = project_evidence.load(directory / "handoff.json")
        claim = next(c for c in plan["claims"] if c["role"] == "Intent")
        rows = [r for r in run["rows"] if r["claim"] == claim["id"]]

        def read_row(row):
            return project_review.verify_target(directory, row, plan, handoff, run["job"])

        def headlines(sides):
            collected = {**claim, "sides": sides}
            reassessed = project_review.project_assessment.question_result(collected, "shipped-runtime", directory, directory)
            return [project_review.review_findings.own_question({"claims": [c]}) for c in (collected, reassessed)]

        qualified = {row["side"]: read_row(row) for row in rows}
        self.assertEqual({s: r["kind"] for s, r in qualified.items()},
                         {"parent": "qualified counterexample", "fix": "formal proof"})
        good = headlines(qualified)
        self.assertEqual(good[0], good[1])
        self.assertNotIn("open", good[0])

        def weakened(path):
            doc = project_evidence.load(path)
            if path.name == "result.json":
                if doc["conclusion"]["status"] == "refuted":
                    doc["evidence"]["replay"]["reproduced"] = False
                else:
                    doc["conclusion"]["vacuous"] = True
            return doc

        with patch.object(project_review, "load", weakened):
            opened = {row["side"]: read_row(row) for row in rows}
        for side, raw in (("parent", "refuted"), ("fix", "established")):
            result = opened[side]
            self.assertEqual((result["kind"], result["conclusion"]), ("open", "open"))
            self.assertEqual((result["checkerConclusion"], result["receipt"]), (raw, qualified[side]["receipt"]))
            self.assertTrue(result["blocker"])
            # A repeated raw answer without qualification cannot supersede
            # the independently qualified attempt, in either arrival order.
            attempt = {"job": "retry", "evidence": "runs/retry/execution.json"}
            retry = {**result, "receipt": "runs/retry/result.json"}
            choose = project_review.select_side
            self.assertIs(choose(None, retry, {}), retry)
            self.assertIs(choose(retry, qualified[side], {}), qualified[side])
            self.assertIs(choose(qualified[side], retry, attempt), qualified[side])
            [stop] = attempt["openTargets"]
            self.assertEqual((stop["blocker"], stop["receipt"]), (result["blocker"], retry["receipt"]))
            self.assertNotIn("blocker", attempt)  # Other claims in the job can still qualify.
            self.assertEqual(attempt["evidence"], "runs/retry/execution.json")
            stored = project_evidence.load(directory / "review.json")
            stored["attempts"].append(attempt)
            page = project_review.render(stored, directory)
            self.assertIn(retry["receipt"], page)
            self.assertIn(result["blocker"], page)
            contrary = {**qualified["fix" if side == "parent" else "parent"], "side": side}
            with self.assertRaisesRegex(project_pr.Problem, "disagree"):
                choose(qualified[side], contrary, {})
            for text in headlines({**qualified, side: result}):
                self.assertIn("open", text)
                self.assertNotEqual(text, good[0])
        self.assertEqual(headlines(opened), ["open on both revisions"] * 2)

    def test_a_retry_that_reaches_no_answer_keeps_the_qualified_one_whichever_ran_first(self):
        # Until 2026-12-21 an unresolved retry after a proof stopped the whole collection with "successful attempts
        # disagree", and the same two attempts in the other order gave the proof.
        choose = project_review.select_side
        side = {"claim": "c", "side": "fix"}
        proof = {**side, "kind": "formal proof", "conclusion": "established", "receipt": "runs/one/result.json"}
        unresolved = {**side, "kind": "open", "conclusion": "unresolved", "blocker": "out of time",
                      "receipt": "runs/two/result.json"}
        stopped = {**side, "kind": "open", "conclusion": "operational failure", "blocker": "OutOfMemoryError"}
        for retry in (unresolved, stopped):
            attempt = {}
            self.assertIs(choose(proof, retry, attempt), proof)
            self.assertEqual(attempt["openTargets"], [{k: v for k, v in retry.items() if k not in ("kind", "conclusion")}])
            attempt = {}
            self.assertIs(choose(retry, proof, attempt), proof)
            self.assertIs(choose(None, retry, attempt), retry)
            self.assertEqual(attempt, {})  # with nothing qualified the side itself says why it is open
        opposite = {**unresolved, "conclusion": "open", "checkerConclusion": "refuted"}
        self.assertIs(choose(opposite, proof, {}), proof)  # what never qualified blocks no later answer
        for contrary in (opposite, {**side, "kind": "qualified counterexample", "conclusion": "refuted"}):
            with self.assertRaisesRegex(project_pr.Problem, "disagree"):
                choose(proof, contrary, {})

    def test_paired_claims_require_the_registered_classpath_and_independent_observation(self):
        root = project_evidence.ROOT
        directory, = (root / "verification/projects/apache/commons-codec/448").glob("*")
        path, = (directory / "runs").glob("*4a8f692f/change-plan/result.json")
        plan = project_evidence.load(directory / "plan.json")
        execution = project_evidence.load(path.parents[1] / "execution.json")
        observations = project_evidence.load(path.parents[1] / "observations.json")
        def read():
            return project_review.paired_claims(root, path, directory, plan, execution, observations)
        self.assertEqual(read()["q3"]["status"], "established")
        archive = execution["classpath"]["pins"]["fix"][0]
        digest = archive["sha256"]
        archive["sha256"] = "0" * 64
        with self.assertRaisesRegex(project_pr.Problem, "different original classpath"):
            read()
        archive["sha256"] = digest
        observations["deployments"]["pins"]["observations"][0]["outcome"] = {"return": "unrelated"}
        with self.assertRaisesRegex(project_pr.Problem, "independent public caller"):
            read()

    def test_review_keeps_paired_evidence_with_and_without_rebuilt_jars(self):
        source = project_evidence.ROOT
        cases = [
            ("junit-team/junit-framework", 6281, "7d2f611ee153", "refuted", True),
            ("apache/commons-codec", 448, "38087c0fc523", "established", False),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "verification").mkdir()
            for name in ("batches", "results"):
                (root / "verification" / name).symlink_to(source / "verification" / name, target_is_directory=True)
            for repo, pr, revision, expected, has_rebuild in cases:
                with self.subTest(repo=repo, pr=pr):
                    pair = project_pr.lookup(source, f"https://github.com/{repo}/pull/{pr}", revision)
                    folder = project_pr.folder(pair)
                    shutil.copytree(source / folder, root / folder)
                    batch = project_evidence.load(root / folder / "plan.json")["verificationBatch"]
                    rows = project_evidence.load(root / "verification/batches" / (batch["name"] + ".json"))["rows"]
                    job = rows[batch["row"]]["history"][-1]["job"]
                    view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "here"}}]}
                    review = project_review.collect(root, pair, view)
                    claim = next(c for c in review["claims"] if c["id"] == "q1")
                    self.assertEqual(claim["paired"]["status"], expected)
                    page = project_review.render(review)
                    self.assertIn(f"[Qualification receipt]({claim['paired']['receipt']})", page)
                    self.assertEqual(set(review["freshBuilds"]), set(review["jarComparisons"]))
                    self.assertEqual(bool(review["freshBuilds"]), has_rebuild)
                    if has_rebuild:
                        path, = review["freshBuilds"]
                        self.assertIn(f"[Build differences]({path})", page)
                        for jar in project_evidence.load(root / folder / path):
                            self.assertIn(f"{jar['side']} {jar['jar']}: Setup member inventory unavailable", page)

    def test_a_corrected_caller_keeps_only_attributable_earlier_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            asset = root / "public"
            asset.mkdir()
            (asset / "comparison.json").write_bytes(b"question")
            caller = asset / "Caller.java"
            caller.write_bytes(b"first caller")
            record = {"inputs": {"Caller.java": project_evidence.digest(caller.read_bytes())},
                      "comparisonSha256": project_evidence.digest(b"question")}
            self.assertTrue(project_review.current_public_caller(root, asset, record, A))
            caller.write_bytes(b"corrected caller")
            with patch.object(project_review.job_setup, "shown", return_value=b"first caller") as stored:
                self.assertFalse(project_review.current_public_caller(root, asset, record, A))
                stored.assert_called_once_with(A, "public/Caller.java")
            with patch.object(project_review.job_setup, "shown", return_value=b"unrelated caller"):
                with self.assertRaisesRegex(project_pr.Problem, "job source"):
                    project_review.current_public_caller(root, asset, record, A)

        root = project_evidence.ROOT
        directory, = (root / "verification/projects/fasterxml/jackson-core/1838").iterdir()
        run, = (directory / "runs").glob("*-424af692")
        execution = project_evidence.load(run / "execution.json")
        change_plan = run / "change-plan/result.json"
        frozen = {str(p.relative_to(root)): p.read_bytes() for p in
                  (directory / "plan.json", directory / "public/comparison.json")}
        with patch.object(project_review.job_setup, "shown", side_effect=lambda rev, path: frozen[path]):
            stop = project_review.earlier_stops(root, directory, change_plan, execution, A)["q4"]
            self.assertEqual(stop["stoppedAt"], "parent prediction")
            self.assertTrue((directory / stop["receipt"]).is_file())
            frozen[str((directory / "public/comparison.json").relative_to(root))] = b"another registration"
            with self.assertRaisesRegex(project_pr.Problem, "registration does not match"):
                project_review.earlier_stops(root, directory, change_plan, execution, A)

    def test_run_names_fit_every_run_and_keep_the_spellings_that_fitted(self):
        def name(url):
            return project_pr.run_name({"url": url, "before": A, "after": E})
        for url in ("https://github.com/spring-projects/spring-framework/pull/37234",
                    "https://github.com/spring-projects/spring-framework/pull/12345678"):
            for run in ("-generate", "-brief-setup", "-setup"):
                self.assertTrue(queue.single_run.NAME.fullmatch(name(url) + run), name(url) + run)
        self.assertTrue(name("https://github.com/spring-projects/spring-framework/pull/37234")
                        .startswith("pr-spring-framewo-37234-"))
        for url, start in (("https://github.com/micronaut-projects/micronaut-core/pull/14581", "pr-micronaut-core-14581-"),
                           ("https://github.com/apache/incubator-xtable/pull/906", "pr-incubator-xtabl-906-"),
                           ("https://github.com/junit-team/junit-framework/pull/6307", "pr-junit-framework-6307-"),
                           ("https://github.com/apache/tika/pull/3543", "pr-tika-3543-")):
            self.assertTrue(name(url).startswith(start), name(url))


if __name__ == "__main__":
    unittest.main()
