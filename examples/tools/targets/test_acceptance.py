#!/usr/bin/env python3
"""Tier A on the merged packets (Phase 5 step 3 of llm-dlc/loops/example-targets.md): rows A1, A2, A6 and A8 of
llm-dlc/loops/example-targets-acceptance.md, checked on the real sidecars and on the receipts that the pipeline's jobs
left in the tree, where test_targets_contract.py checks the same rows on Phase 0's fixture. Offline and read-only: it
reads files, imports the route's modules, and runs nothing.

  A1  every task of every sidecar example plans, and hands off, with no network, process or write; a native task
      needs no JBMC; a task that acquires says so; a blocker the sidecar records is in the handoff of each task it
      blocks, and in discovery.
  A2  every receipt records its revisions' commits, each JDK's release file, and the classpath in order with each
      entry's role and sha256, the same in the claim and in each JVM's record; a published revision ran its pinned
      bytes. The refusals (wrong bytes, a shadowed class, an escaping path) are runtime's and the sidecar's unit tests,
      named in A2's last test so a renamed one is noticed.
  A6  every receipt is a valid format-2 receipt whose bundle is the files beside it; tasks and attempts keep distinct
      receipts; a replay concludes nothing; a proof is native, not vacuous, and a refutation carries its witness (an
      equivalence's with its interpreter replay; a property check's replay is stated only in its proof text);
      execution, conclusion, expectation, scope and replay are separate fields; each is its task's current receipt.
      An unresolved receipt must carry a measured solver deadline or the refusal an observed gap packet recorded, and is never
      as expected; a proof task's controls may be not-started (its adapter doesn't call its target), a replay's never.
  A8  every task of the deep packets and the calibration has a collected pipeline job step, and its latest passed;
      the legacy reports 106-109 stay historical and not executable, and 105 keeps its historical label. A8's jobs
      (the tasks with JBMC absent, a constructed example per run path) are the pipeline's, not this file's.
"""

import contextlib
import functools
import json
import os
import re
import socket
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent.parent
ROOT = EXAMPLES.parent
sys.path.insert(0, str(HERE.parent))
import example_build as build  # noqa: E402
import result_format  # noqa: E402
from targets import claim_history, interfaces, sidecar, workflow, workflow_discovery, workflow_ingest, workflow_refusal  # noqa: E402
from targets.interfaces import Unsupported  # noqa: E402

SHA256 = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
# The deep packets and the calibration: the examples whose receipts this file reads.
PACKETS = ("105", "285", "286", "287", "305", "306", "307")
# The catalog entries (288-300) a setup session has since set up: each brings its replays' receipts, and its proof
# tasks were the proof run's, not this loop's jobs.
CATALOG = range(288, 301)


def sidecar_examples():
    """(folder, example, target) of every example with a target.json, in number order."""
    out = []
    for path in sorted(EXAMPLES.glob("[0-9][0-9][0-9]-*/target.json")):
        example = build.load_example(path.parent)
        out.append((path.parent, example, sidecar.load(path.parent, example)))
    return out


def receipts():
    """Every receipt in the tree: (folder, task, attempt directory, stored document)."""
    out = []
    for path in sorted(EXAMPLES.glob("[0-9][0-9][0-9]-*/receipts/*/*/result.json")):
        out.append((path.parents[3], path.parent.parent.name, path.parent, json.loads(path.read_text())))
    return out


def tree(folder):
    return {p.relative_to(folder).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(Path(folder).rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


@contextlib.contextmanager
def offline():
    """No network and no subprocess, as test_targets_contract.py's A1 has it."""
    def refuse(*a, **k):
        raise AssertionError("an offline operation opened a connection or started a process")
    with mock.patch.object(socket.socket, "connect", refuse), mock.patch.object(socket, "create_connection", refuse), \
            mock.patch.object(subprocess, "Popen", refuse), mock.patch.object(os, "system", refuse):
        yield


listed_results = functools.cache(claim_history.accept.layout.results)  # there are thousands


@contextlib.contextmanager
def once():
    """Make each plan and each search of the receipts once. A handoff asks for the plans of all the example's tasks,
    and nothing changes in between."""
    plans, plan_task, folders = {}, workflow.plan_task, claim_history.evidence_folders

    def planned(folder, example, target, task):
        if (folder, task) not in plans:
            plans[folder, task] = plan_task(folder, example, target, task)
        return plans[folder, task]
    with mock.patch.multiple(workflow, plan_task=planned, attempts=functools.cache(workflow.attempts)), \
            mock.patch.object(claim_history.accept.layout, "results", listed_results), \
            mock.patch.object(claim_history, "evidence_folders", functools.cache(lambda root, folder: list(folders(root, folder)))):
        yield


def base_of(target, revision):
    """A mutant's base revision, else the revision itself."""
    r = target["history"]["revisions"][revision]
    return r["mutant"]["base"] if "mutant" in r else revision


def run_identity(target, revision):
    """The base commit or fixture identity, plus the exact patch digest for a mutant."""
    r = target["history"]["revisions"][revision]
    if "mutant" in r:
        base = run_identity(target, r["mutant"]["base"])
        return f"mutant:{base}+{r['mutant']['sha256']}"
    return r["commit"] if "commit" in r else f"fixture:{r['fixture']}"


class A1OfflinePlanningOnThePackets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = sidecar_examples()

    def test_the_tree_has_the_twenty_sidecar_examples(self):
        original = {"105", *map(str, range(285, 301)), "305", "306", "307"}
        self.assertLessEqual(original, {e["id"] for _, e, _ in self.examples})

    def test_every_task_plans_and_hands_off_offline_without_writing(self):
        for folder, example, target in self.examples:
            before = tree(folder)
            with once():
                for t in target["tasks"]:
                    with self.subTest(example=example["id"], task=t["id"]):
                        with offline():
                            plan = workflow.plan_task(folder, example, target, t["id"])
                            packet = workflow.handoff(folder, example, target, t["id"])
                        self.assertIsInstance(plan, (interfaces.TaskPlan, Unsupported))
                        if isinstance(plan, Unsupported):
                            self.assertTrue(plan.reason, "a refusal says why")
                            self.assertFalse(packet["plan"]["executable"])
                            continue
                        self.assertEqual((plan.task, plan.kind, plan.expected), (t["id"], t["kind"], t.get("expected")))
                        if plan.engine == "native":
                            self.assertNotIn("jbmc", plan.tools["required"] + plan.tools["optional"])
                        routes = {a["route"] for a in plan.artifacts}
                        acquisition = bool(routes - {"fixture"}) or any(a.get("libraries") for a in plan.artifacts)
                        self.assertEqual(plan.network, acquisition,
                                         f"routes {sorted(routes)}: a task that acquires says so")
                        self.assertTrue(all(isinstance(g["observed"], bool) for g in packet["gaps"]))
                        self.assertEqual(packet["commands"][0], f"python3 examples/tools/build.py --plan {example['id']} "
                                                                f"--task {t['id']}")
            self.assertEqual(tree(folder), before, f"{folder.name}: planning or the handoff wrote into the folder")

    def test_each_recorded_blocker_is_in_the_handoff_of_every_task_it_blocks(self):
        """A target's blocker (one naming no task) is in each task's handoff, a capability one only where the
        verifier runs. Before Phase 5's A1, 307's predicted build blocker showed in none of its four handoffs, whose
        next action said to run the replay with no word of the build."""
        for folder, example, target in self.examples:
            for b in target.get("handoff", {}).get("blockers", []):
                for t in target["tasks"]:
                    if b.get("task") not in (None, t["id"]):
                        continue
                    if b.get("task") is None and t["kind"] == "replay" and b["kind"] in workflow.CAPABILITY_KINDS:
                        continue
                    with self.subTest(example=example["id"], task=t["id"], kind=b["kind"]):
                        with offline():
                            gaps = workflow.handoff(folder, example, target, t["id"])["gaps"]
                        self.assertIn((b["kind"], b["observed"], b["summary"]),
                                      [(g["kind"], g["observed"], g["summary"]) for g in gaps])
        _, example, target = next(x for x in self.examples if x[1]["id"] == "307")
        folder = next(EXAMPLES.glob("307-*"))
        self.assertIn("build-or-dependency", [g["kind"] for g in workflow.handoff(folder, example, target, "replay")["gaps"]])

    def test_discovery_projects_each_target_offline_and_keeps_predictions_apart(self):
        index = {e["id"]: e for e in json.loads((EXAMPLES / "index.json").read_text())["examples"]}
        for folder, example, target in self.examples:
            with self.subTest(example["id"]):
                with offline():
                    projected = workflow.project(folder, example, target)
                self.assertNotIsInstance(projected, Unsupported)
                gaps = workflow_discovery.gaps(folder, target)
                self.assertEqual(projected["predictedGaps"], gaps["predictedGaps"])
                self.assertEqual(set(projected["gaps"]) & set(projected["predictedGaps"]) - set(gaps["gaps"]), set())
                committed = index[example["id"]]["target"]
                self.assertEqual((committed["readiness"], committed["predictedGaps"], committed["gaps"]),
                                 (projected["readiness"], projected["predictedGaps"], projected["gaps"]),
                                 "the committed index is the projection: rerun build.py --index-only")


class A2PreparationIntegrityOnTheReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipts = receipts()
        cls.targets = {str(f.name[:3]): (f, e, t) for f, e, t in sidecar_examples()}

    def test_the_packets_have_receipts(self):
        self.assertGreaterEqual(len(self.receipts), 14)
        # 307's replays came back on the source slice on 2026-11-15, so every packet has receipts now; a catalog entry
        # has receipts only once it is set up, with tasks in its sidecar.
        set_up = {n for n, (_, _, t) in self.targets.items() if int(n) in CATALOG and t["tasks"]}
        with_receipts = {f.name[:3] for f, _, _, _ in self.receipts}
        self.assertLessEqual(set(PACKETS) | set_up, with_receipts)
        self.assertTrue(all(self.targets[n][2]["tasks"] for n in with_receipts))

    def test_each_receipt_names_its_commits_jdks_and_ordered_classpath(self):
        for folder, task, directory, doc in self.receipts:
            _, _, target = self.targets[folder.name[:3]]
            t = doc["claim"]["target"]
            with self.subTest(str(directory.relative_to(EXAMPLES))):
                self.assertEqual(t["task"], task)
                self.assertRegex(t["sidecar"], SHA256)
                for revision, commit in t["revisions"].items():
                    self.assertRegex(commit, COMMIT)
                    base = target["history"]["revisions"][base_of(target, revision)]
                    identity = base["commit"] if "commit" in base else workflow_ingest.git_tree_id(folder / base["fixture"])
                    self.assertEqual(commit, identity)
                self.assertTrue(t["jdks"] and all("version" in j for j in t["jdks"]))
                for revision in t["revisions"]:
                    entries = sorted((d for d in t["dependencies"] if d["revision"] == revision),
                                     key=lambda d: d["position"])
                    self.assertEqual([d["position"] for d in entries], list(range(len(entries))))
                    self.assertTrue(all(SHA256.match(d["sha256"]) for d in entries))
                    self.assertEqual(sum(d["role"] == "original" for d in entries), 1, revision)
                    self.assertIn("driver", [d["role"] for d in entries])
                for name, digest in t["files"].items():
                    self.assertRegex(digest, SHA256, name)

    def test_each_jvm_record_ran_the_classpath_its_claim_names_on_a_recorded_jdk(self):
        for folder, task, directory, doc in self.receipts:
            _, _, target = self.targets[folder.name[:3]]
            t = doc["claim"]["target"]
            records = json.loads((directory / "records/execution.json").read_text())["records"]
            jvms = [r for r in records if r["kind"] == "jvm-control"]
            kind = next(x for x in target["tasks"] if x["id"] == task)["kind"]
            with self.subTest(str(directory.relative_to(EXAMPLES))):
                self.assertTrue(jvms, "every receipt records its concrete controls")
                started = [r for r in jvms if r["status"] != "not-started"]
                for r in jvms:
                    if r["status"] == "not-started":
                        # A proof task whose adapter doesn't call its target runs no controls (runtime's
                        # _check_classpath, adapterCallsTarget), as 287's guard tasks on BCrypt.checkpw(byte[],
                        # String): the record says nothing ran. A replay's controls are its evidence, so it always ran.
                        self.assertNotEqual(kind, "replay", "a replay's controls are its evidence")
                        self.assertEqual((r["argv"], r["observations"], set(r["identities"])),
                                         ([], None, {"feature"}), "a not-started record ran nothing")
                if not started:
                    continue
                for r in started:
                    ids = r["identities"]
                    self.assertEqual(ids["commit"], run_identity(target, r["revision"]))
                    if "fixture" not in target["history"]["revisions"][base_of(target, r["revision"])]:
                        self.assertTrue(ids["commit"].startswith(t["revisions"][r["revision"]]) or
                                        ids["commit"].startswith(f"mutant:{t['revisions'][r['revision']]}+"))
                    self.assertTrue({"JAVA_VERSION", "IMPLEMENTOR"} <= set(ids["jdkRelease"]), ids["jdkRelease"])
                    self.assertIn(ids["jdk"], t["jdks"])
                    claimed = [(d["role"], d["sha256"]) for d in sorted(
                        (d for d in t["dependencies"] if d["revision"] == r["revision"]), key=lambda d: d["position"])]
                    self.assertEqual([(c["role"], c["sha256"]) for c in ids["classpath"]], claimed)
                    self.assertEqual(ids["inputs"]["oracleSha256"], t["files"][ids["inputs"]["oracle"]])
                    self.assertEqual(ids["replay"], "original-jvm")
                features = {(r["revision"], r["identities"]["jdkFeature"]) for r in started}
                planned = json.loads((directory / "plan.json").read_text())["plan"]["artifacts"]
                self.assertEqual(features, {(a["revision"], jdk) for a in planned for jdk in a["jdks"]},
                                 "a JVM replay on every JDK frozen in the task plan")

    def test_a_published_revision_ran_its_pinned_bytes(self):
        """Each library JAR of a published revision, and its original unless the revision is a mutant (rebuilt from
        its base), is one the sidecar pins for that revision (or the mutant's base)."""
        for folder, task, directory, doc in self.receipts:
            _, _, target = self.targets[folder.name[:3]]
            prep = target["preparation"]
            t = doc["claim"]["target"]
            for revision in t["revisions"]:
                base = base_of(target, revision)
                route = target["history"]["revisions"][base].get("route", prep["route"])
                pinned = {a["sha256"] for a in prep.get("artifacts", []) if a["revision"] == base}
                pinned |= {a["sha256"] for a in prep.get("slice", {}).get("published", {}).get(base, [])
                           if isinstance(a, dict) and "sha256" in a}
                with self.subTest(str(directory.relative_to(EXAMPLES)), revision=revision, route=route):
                    if capture := prep.get("capturedBuilds", {}).get(revision):
                        record = json.loads((folder / capture).read_text())
                        expected = [(a["role"], a["sha256"]) for a in record["artifacts"]]
                        got = [(d["role"], d["sha256"]) for d in t["dependencies"]
                               if d["revision"] == revision and d["role"] in ("original", "dependency")]
                        self.assertEqual(got, expected)
                        pinned.update(digest for _, digest in expected)
                    if prep.get("libraryCatalog") and route == "fixture":
                        catalog = json.loads((folder / prep["libraryCatalog"]).read_text())
                        names = target["history"]["revisions"][base].get("runtimeLibraries", [])
                        got = [d["sha256"] for d in t["dependencies"]
                               if d["revision"] == revision and d["role"] == "dependency"]
                        self.assertEqual(got, [catalog[name]["sha256"] for name in names])
                        pinned.update(got)
                    if route == "fixture" and (roots := target["history"]["revisions"][base].get("fixtureClasspath")):
                        plan = json.loads((directory / "plan.json").read_text())["plan"]
                        source = next(a for a in plan["artifacts"] if a["revision"] == revision)
                        self.assertEqual(source["fixtureClasspath"], roots)
                        self.assertEqual(source["dependencySourceDigests"], [workflow.canonical_digest([
                            (p.relative_to(folder / root).as_posix(), workflow.file_sha256(p))
                            for p in sorted((folder / root).rglob("*.java"))]) for root in roots])
                        records = json.loads((directory / "records/execution.json").read_text())["records"]
                        for record in records:
                            if record["kind"] == "jvm-control" and record["revision"] == revision:
                                deps = [a for a in record["identities"]["classpath"] if a["role"] == "dependency"]
                                self.assertEqual([a["path"] for a in deps], [f"lib/{root}.jar" for root in roots])
                                pinned.update(a["sha256"] for a in deps)
                    for d in t["dependencies"]:
                        if d["revision"] != revision:
                            continue
                        if d["role"] == "dependency" or (d["role"] == "original" and route == "published-artifact"
                                                         and base == revision):
                            self.assertIn(d["sha256"], pinned, d)

    def test_the_refusals_are_runtimes_and_the_sidecars_unit_tests(self):
        from targets import test_runtime, test_runtime_upstream, test_sidecar
        named = {
            test_runtime.PublishedTest: ["test_bytes_that_differ_from_the_lock_are_refused_never_cached_or_used",
                                         "test_a_dependency_that_repeats_a_class_is_refused_as_shadowing"],
            test_runtime.ControlsTest: ["test_bytes_changed_since_preparation_are_not_run"],
            test_runtime.PrepareTest: ["test_a_shadowing_adapter_fails_at_the_classpath_with_what_exists"],
            test_runtime.LockTest: ["test_a_path_out_of_the_folder_is_refused", "test_a_link_out_of_the_folder_is_refused"],
        }
        for cls, names in named.items():
            for name in names:
                self.assertTrue(callable(getattr(cls, name, None)), f"{cls.__name__}.{name}")
        found = {n for m in (test_runtime_upstream, test_sidecar) for c in vars(m).values()
                 if isinstance(c, type) and issubclass(c, unittest.TestCase) for n in dir(c)}
        for name in ("test_a_dependency_that_repeats_the_targets_class_is_refused_as_shadowing",
                     "test_a_zip_entry_outside_its_root_is_never_unpacked", "test_a_path_escape_is_refused"):
            self.assertIn(name, found)


class A6ReceiptIntegrityOnTheReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipts = receipts()
        cls.targets = {str(f.name[:3]): (f, e, t) for f, e, t in sidecar_examples()}

    def test_each_receipt_is_a_valid_format_2_receipt_whose_bundle_is_beside_it(self):
        for folder, task, directory, doc in self.receipts:
            with self.subTest(str(directory.relative_to(EXAMPLES))):
                self.assertEqual(result_format.stored_format(doc), 2)
                self.assertTrue((directory / workflow.PLAN_RECORD).is_file())
                try:
                    build.check_result(directory, result_format.view(doc))
                except SystemExit as e:
                    self.fail(str(e))

    def test_tasks_and_attempts_keep_distinct_receipts(self):
        attempts = [d["attempt"]["id"] for _, _, _, d in self.receipts]
        self.assertEqual(len(attempts), len(set(attempts)))
        claims = {}
        for folder, task, directory, doc in self.receipts:
            self.assertEqual(doc["attempt"]["claim"], doc["claim"]["id"])
            self.assertEqual(doc["conclusion"]["claim"], doc["claim"]["id"])
            self.assertEqual(doc["conclusion"]["attempt"], doc["attempt"]["id"])
            claims.setdefault(doc["claim"]["id"], set()).add((folder.name[:3], task))
        self.assertTrue(all(len(v) == 1 for v in claims.values()), "one claim id, one example's task")
        # A task keeps one frozen source-level key across its attempts. Its claim id, bound to the sidecar's sha256 and
        # the prepared artifacts, changes when they do: 105 fix-property-before's attempt of 2026-11-15 05:15 has
        # another id than A7's, after review item 1 edited 105's target.json (the user's review item 6 says which to
        # compare: claim.target.claimKey for the claim, claim.id for the artifacts it ran on).
        keys = {}
        for folder, task, _, doc in self.receipts:
            key = doc["claim"]["statement"]["claim"]["key"]
            self.assertEqual(doc["claim"]["target"].get("claimKey", key), key, f"{folder.name} {task}")
            keys.setdefault((folder.name[:3], task), set()).add(key)
        self.assertEqual({k: v for k, v in keys.items() if len(v) != 1}, {}, "one frozen key per task")

    def test_execution_conclusion_expectation_scope_and_replay_stay_apart(self):
        for folder, task, directory, doc in self.receipts:
            _, _, target = self.targets[folder.name[:3]]
            kind = next(t for t in target["tasks"] if t["id"] == task)["kind"]
            c, e = doc["conclusion"], doc["evidence"]
            with self.subTest(str(directory.relative_to(EXAMPLES)), kind=kind):
                self.assertEqual(doc["attempt"]["execution"]["status"], "completed")
                if c["status"] == "unresolved":
                    # A strict refusal must correspond to the task's observed prediction, its closed
                    # packet or an immutable historical measurement on that exact checker and claim.
                    self.assertNotEqual(kind, "replay")
                    journal = directory.parent / "executions" / doc["attempt"]["id"]
                    registered = doc["claim"]["statement"]["claim"].get("expectedRefusal")
                    if registered and c["expectation"] == "yes":
                        [raw] = json.loads((journal / "checker.json").read_text())["outcomes"]
                        self.assertEqual((raw["verdict"], raw["problem"], e["problem"]),
                                         ("unverifiable", registered, registered))
                        self.assertEqual(doc["attempt"]["engine"], "native")
                        self.assertEqual(raw["stated"]["gap_mode"], "strict")
                        continue
                    self.assertEqual(c["expectation"], "no")
                    if (journal / "attempt.json").is_file():
                        run = json.loads((journal / "attempt.json").read_text())
                        if run.get("budgetExhausted"):
                            raw = json.loads((journal / "checker.json").read_text())
                            [outcome] = raw["outcomes"]
                            self.assertEqual(outcome["verdict"], "unverifiable")
                            self.assertEqual(outcome["search"]["runs"][-1]["ending"], "timeout")
                            self.assertEqual(outcome["search"]["deadline_seconds"], run["budget"]["checkerSeconds"])
                            self.assertEqual(doc["claim"]["id"], run["preparedClaim"])
                            self.assertGreater(run["usage"]["peakRssBytes"], 0)
                            continue
                    predicted = workflow_refusal.predictions(folder, target, task)
                    if predicted:
                        [p] = predicted
                    elif (archived := folder / "records/refusals" / f"{task}.json").is_file():
                        packet = json.loads(archived.read_text())
                        decided = json.loads((folder / packet["closed"]["receipt"]).read_text())["conclusion"]
                        self.assertIn(decided["status"], ("established", "refuted"))
                        self.assertEqual(decided["expectation"], "yes")
                        p = packet["refusal"]
                    else:
                        p = workflow_refusal.measured_refusal(folder, task, directory, doc)
                        self.assertIsNotNone(p, "no prediction, closure or hash-bound historical measurement")
                        altered = {**doc, "evidence": {**e, "problem": "a different refusal"}}
                        self.assertIsNone(workflow_refusal.measured_refusal(folder, task, directory, altered))
                    self.assertEqual(p["stage"], "verifier")
                    self.assertIn(p["text"], e["problem"])
                    self.assertEqual(doc["attempt"]["engine"], "native")
                    continue
                self.assertEqual(c["expectation"], "yes")
                if kind == "replay":
                    self.assertIsNone(c["status"], "a replay decides no claim")
                    self.assertEqual(c["obligations"], [])
                    self.assertEqual(e["replay"], {"by": "jvm", "reproduced": True})
                    self.assertIsNone(doc["attempt"]["engine"])
                else:
                    self.assertIn(c["status"], ("established", "refuted"))
                    self.assertEqual(doc["attempt"]["engine"], "native")
                    if kind == "prove":
                        self.assertTrue(c["obligations"], "a property check lists its obligations")
                    self.assertFalse(c["vacuous"])
                    if c["status"] == "refuted":
                        self.assertTrue(e["counterexamples"])
                        if kind == "equivalence":
                            # A claim with frozen observation descriptors or a bound environment is qualified
                            # (workflow_ingest.verifier_outcome, qualification.check), which takes a JVM replay of the
                            # witness: 197's paired array roots are replayed there by pairing.rs. Otherwise the
                            # interpreter replays it.
                            claimed = doc["claim"]["statement"]["claim"]
                            executions = json.loads((directory / "records/execution.json").read_text())["records"]
                            verifier = next(r for r in executions if r["kind"] == "verifier")
                            independent = verifier["identities"].get("independentReplay", [])
                            if independent:
                                self.assertTrue(all(r["by"] == "jvm" and r["reproduced"] and
                                                    set(r["sides"]) == set(doc["claim"]["target"]["revisions"])
                                                    for r in independent))
                            qualified = claimed.get("boundEnvironment") or any(
                                isinstance(o, dict) for o in claimed.get("observations") or []) or independent
                            self.assertEqual(e["replay"], {"by": "jvm" if qualified else "interpreter",
                                                           "reproduced": True})
                slices = {r for r, a in target["history"]["revisions"].items()
                          if (a.get("route") or target["preparation"]["route"]) == "source-slice"}
                if target["preparation"]["route"] == "source-slice":
                    self.assertEqual(set(doc["claim"]["target"]["scopes"]), set(doc["claim"]["target"]["revisions"]))
                    self.assertTrue(slices)
                else:
                    self.assertNotIn("scopes", doc["claim"]["target"])

    def test_each_receipt_is_its_tasks_current_receipt(self):
        attempts = {}
        for folder, task, directory, _ in self.receipts:
            attempts.setdefault(folder, {}).setdefault(task, []).append(directory)
        for folder, tasks in attempts.items():
            _, example, target = self.targets[folder.name[:3]]
            with once():
                for task, directories in tasks.items():
                    with offline():
                        packet = workflow.handoff(folder, example, target, task)
                    current = workflow.inputs_key(workflow.plan_task(folder, example, target, task))
                    for directory in directories:
                        with self.subTest(str(directory.relative_to(EXAMPLES))):
                            frozen = json.loads((directory / "plan.json").read_text())["key"]
                            self.assertEqual(directory.name in [r["attempt"] for r in packet["receipts"]], current == frozen)
                            self.assertEqual(directory.name in [r["attempt"] for r in packet["staleReceipts"]], current != frozen)


# A pipeline step that runs one task: `build.py N --task T`, or workflow_refusal.py's rerun of a recorded refusal,
# either maybe inside without_jbmc.sh.
TASK_STEP = re.compile(r"(?:build\.py (\d{3}) --task|workflow_refusal\.py (\d{3})) ([\w-]+)")
LEGACY = ("106", "107", "108", "109")


def task_steps():
    """{(example, task): [(job id, step status), ...]} of every collected job step that ran a task, oldest first."""
    out = {}
    for path in sorted((ROOT / "verification/results").glob("*/result.json")):
        result = json.loads(path.read_text())
        for step in result.get("steps", []):
            m = TASK_STEP.search(step.get("run") or "")
            if m:
                out.setdefault((m[1] or m[2], m[3]), []).append((result["id"], step["status"]))
    return out


class A8CombinedIntegrationOnTheJobs(unittest.TestCase):
    """A8's offline part. Its two jobs (the tasks with JBMC absent, a constructed example per run path) are the
    pipeline's; this checks what their results and the earlier ones left: every task of the deep packets and the
    calibration has a collected job step, and the latest passed (a refusal rerun passes only at its recorded refusal,
    so a first attempt that stopped there is superseded, never hidden). And the legacy reports stay historical."""

    def test_each_tasks_latest_collected_job_step_passed(self):
        steps = task_steps()
        for folder, example, target in sidecar_examples():
            if example["id"] not in PACKETS:
                continue
            for task in target["tasks"]:
                with self.subTest(example=example["id"], task=task["id"]):
                    runs = steps.get((example["id"], task["id"]))
                    self.assertTrue(runs, "no collected job step ran it")
                    self.assertEqual(runs[-1][1], "passed", f"its latest job, {runs[-1][0]}")

    def test_the_legacy_reports_stay_historical_and_not_executable(self):
        index = {e["id"]: e for e in json.loads((EXAMPLES / "index.json").read_text())["examples"]}
        for number in LEGACY:
            with self.subTest(example=number):
                folder = next(EXAMPLES.glob(f"{number}-*"))
                example = build.load_example(folder)
                self.assertIsNone(example.get("target"))
                plan = build.plan(example)
                self.assertFalse(plan["executable"])
                self.assertIn("its report is its README.md", plan["notExecuted"])
                self.assertEqual(index[number]["verdictLabel"], example["verdictLabel"])
                self.assertIsNone(index[number]["verdict"])
                self.assertIsNone(index[number]["target"])
                self.assertFalse((folder / "result.json").exists())
        example = build.load_example(next(EXAMPLES.glob("105-*")))
        self.assertEqual(index["105"]["verdictLabel"], example["verdictLabel"], "105's historical label stays")
        self.assertIn("run one task at a time", build.plan(example)["notExecuted"])


if __name__ == "__main__":
    unittest.main()
