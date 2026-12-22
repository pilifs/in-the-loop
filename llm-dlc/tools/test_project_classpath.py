#!/usr/bin/env python3
"""The proof worker takes a caller's class path from its task's readiness receipt (project_worker.scoped).

In process, on a made-up receipt: a deployment that names a module in place of a list of jars is written out from
the receipt's resolved runtime scope, two configurations of one caller differ by a declared exception, and a list
written by hand is left as it is.

    python3 llm-dlc/tools/test_project_classpath.py
"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "jobs"))
import archives  # noqa: E402
import project_environment  # noqa: E402
import project_evidence  # noqa: E402
import project_review  # noqa: E402
import project_worker  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ACallersRuntime(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="project-classpath-test-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        members = {"jcache.jar": {"j/CacheProxy.class": "1" * 64}, "caffeine.jar": {"c/Caffeine.class": "2" * 64}}
        # What the resolution built, as its receipt records it, and what the task's own job built of the same pins:
        # the sibling's jar has other bytes there and the same entries.
        proved = [{"name": name, "sha256": sha(name.encode()), "entries": archives.entries_of(listed)} for name, listed in sorted(members.items())]
        self.jars = {side: [{"name": "jcache.jar", "sha256": sha(b"jcache.jar"), "members": members["jcache.jar"]},
                            {"name": "caffeine.jar", "sha256": sha(b"built again"), "members": members["caffeine.jar"]}] for side in ("fix", "parent")}
        scope = {"own": ["jcache.jar"], "entries": [{"kind": "project", "project": ":caffeine", "jar": "caffeine.jar", "sha256": sha(b"caffeine.jar")},
                                                    {"kind": "module", "coordinates": "javax.cache:cache-api:1.1.1", "file": "cache-api-1.1.1.jar", "sha256": sha(b"the API")}]}
        bundle = {"m2/javax/cache/cache-api/1.1.1/cache-api-1.1.1.jar": b"the API", "m2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar": b"the released core"}
        receipt = {"key": "9bd7" * 16, "state": "ready", "bundle": {"digest": "b" * 64, "files": [{"path": p, "sha256": sha(d), "bytes": len(d)} for p, d in bundle.items()]},
                   "offline": {"outputs": [{"path": f"artifacts-{side}.json", "runtime": {"jcache": scope}, "archives": proved} for side in ("fix", "parent")]}}
        path = self.root / "verification/readiness/receipts" / f"{receipt['key']}.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(receipt))
        self.task = {"receipt": f"verification/readiness/receipts/{receipt['key']}.json", "receiptKey": receipt["key"]}
        root = unittest.mock.patch.object(project_worker, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)

    def test_a_deployment_that_names_a_module_gets_its_class_path_from_the_tasks_receipt(self):
        """Caffeine #2010's two runtime configurations were two hand-written lists, and the second needed setup asked
        again mid-run for the sibling core jar: here both come from one receipt, and the one that is not the build's
        own scope says so with its reason."""
        released = "m2/com/github/ben-manes/caffeine/caffeine/3.2.4/caffeine-3.2.4.jar"
        runtime = {"cache": "prepared", "jdk": "jdk-25", "jdkReleaseSha256": "r" * 64, "sha256": {}, "deployments": {
            "pins": {"classpath": {"receipt": {"module": "jcache"}}, "providers": {"j.CacheProxy": 0, "c.Caffeine": 1}},
            "released-core": {"classpath": {"receipt": {"module": "jcache", "replace": [[":caffeine", released, "the adapter as published, over the released core"]]}},
                              "providers": {"j.CacheProxy": 0}}}}
        result = {}
        written = project_worker.scoped(runtime, self.task, self.jars, result)
        self.assertEqual(written["deployments"]["pins"], {"classpath": {side: [f"{side}/jcache.jar", f"{side}/caffeine.jar", "dependencies/cache-api-1.1.1.jar"] for side in ("fix", "parent")},
                                                          "providers": {"j.CacheProxy": 0, "c.Caffeine": 1}})
        self.assertEqual(written["deployments"]["released-core"]["classpath"]["fix"], ["fix/jcache.jar", "dependencies/caffeine-3.2.4.jar", "dependencies/cache-api-1.1.1.jar"])
        # A dependency is named by the digest the receipt records; a jar the task built by the task's own inventory, as before.
        expected = {f"{side}/{jar['name']}": jar['sha256'] for side, jars in self.jars.items() for jar in jars}
        expected.update({"dependencies/cache-api-1.1.1.jar": sha(b"the API"), "dependencies/caffeine-3.2.4.jar": sha(b"the released core")})
        self.assertEqual(written["sha256"], expected)
        self.assertEqual(result["classpathFrom"], {"pins": {"receipt": "9bd7" * 16, "module": "jcache", "exceptions": []},
                                                   "released-core": {"receipt": "9bd7" * 16, "module": "jcache", "exceptions": [
                                                       {"how": "replace", "what": ":caffeine", "by": released, "sha256": sha(b"the released core"), "why": "the adapter as published, over the released core"}]}})
        self.assertIn("receipt", runtime["deployments"]["pins"]["classpath"])      # what was registered is not changed in place

        # The build resolves a timestamped Maven snapshot under a stable classpath name.
        path = self.root / self.task["receipt"]
        receipt = json.loads(path.read_bytes())
        timestamped = "m2/org/demo/api/2-SNAPSHOT/api-2-20261209.070611-1.jar"
        receipt["bundle"]["files"].append({"path": timestamped, "sha256": sha(b"snapshot")})
        for output in receipt["offline"]["outputs"]:
            output["runtime"]["jcache"]["entries"].append({
                "kind": "module", "coordinates": "org.demo:api:2-SNAPSHOT",
                "file": "api-2-SNAPSHOT.jar", "sha256": sha(b"snapshot")})
        path.write_text(json.dumps(receipt))
        dependencies = {}
        resolved = project_worker.scoped(runtime, self.task, self.jars, dependencies=dependencies)
        name = "dependencies/api-2-SNAPSHOT.jar"
        self.assertEqual(resolved["deployments"]["pins"]["classpath"]["fix"][-1], name)
        entry = dependencies["pins", "fix", name]
        self.assertEqual(entry["bundle"], timestamped)
        jar = self.root / timestamped
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"snapshot")
        self.assertEqual(project_worker.scopes.dependency(entry, self.root / "fix", self.root / "m2"), jar)
        jar.write_bytes(b"other snapshot")
        self.assertIsNone(project_worker.scopes.dependency(entry, self.root / "fix", self.root / "m2"))

    def test_a_list_written_by_hand_is_left_as_it_is_and_a_scope_the_task_cannot_meet_is_refused(self):
        by_hand = {"sha256": {"fix/jcache.jar": "x"}, "deployments": {"pins": {"classpath": {"fix": ["fix/jcache.jar"], "parent": ["parent/jcache.jar"]}, "providers": {}}}}
        self.assertIs(project_worker.scoped(by_hand, self.task, self.jars), by_hand)
        self.assertIsNone(project_worker.scoped(None, self.task, self.jars))
        asked = {"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache"}}, "providers": {}}}}
        without_sibling = {side: rows[:1] for side, rows in self.jars.items()}
        with self.assertRaisesRegex(project_worker.Problem, "the task's inventory of the fix does not hold fix/caffeine.jar as its receipt records it"):
            project_worker.scoped(asked, self.task, without_sibling)
        another = {side: [rows[0], {**rows[1], "members": {"c/Caffeine.class": "9" * 64}}] for side, rows in self.jars.items()}
        with self.assertRaisesRegex(project_worker.Problem, "does not hold fix/caffeine.jar as its receipt records it"):
            project_worker.scoped(asked, self.task, another)
        with self.assertRaisesRegex(project_worker.Problem, "records no runtime scope of core at the fix"):
            project_worker.scoped({"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "core"}}}}}, self.task, self.jars)
        with self.assertRaisesRegex(project_worker.Problem, "an exception says why"):
            project_worker.scoped({"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache", "without": [[":caffeine", ""]]}}}}}, self.task, self.jars)

    def test_a_deployment_can_name_another_scope_the_task_kept(self):
        """Spring Boot's modules have the context runner in their test scope alone, and setup kept each module's
        testRuntimeClasspath beside its runtime scope (boot-u31-u35-actuator, 2026-12-22). A deployment names it
        with "scope". The isolated worker's inventory lists the bundle files of the runtime scope only, and it
        still finds a dependency of the other scope by its coordinates and digest."""
        import readiness
        path = self.root / self.task["receipt"]
        full = json.loads(path.read_bytes())
        assertj = {"kind": "module", "coordinates": "org.assertj:assertj-core:3.27.7", "file": "assertj-core-3.27.7.jar", "sha256": sha(b"assertj")}
        full["bundle"]["files"].append({"path": "m2/org/assertj/assertj-core/3.27.7/assertj-core-3.27.7.jar", "sha256": sha(b"assertj"), "bytes": 7})
        for output in full["offline"]["outputs"]:
            scope = output["runtime"]["jcache"]
            scope["scopes"] = {"testRuntimeClasspath": {"own": scope["own"], "entries": [assertj, *scope["entries"]]}}
        operation = {"level": "builds", "task": {"steps": []}}
        full.update(operation=operation, key=readiness.key(operation), level="builds", rounds=[{"result": "passed"}])
        path.write_text(json.dumps(full))
        task = {**self.task, "receiptKey": full["key"]}
        runtime = {"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache"}}},
                                                 "tests": {"classpath": {"receipt": {"module": "jcache", "scope": "testRuntimeClasspath"}}}}}
        result, dependencies = {}, {}
        written = project_worker.scoped(runtime, task, self.jars, result, dependencies=dependencies)
        name = "dependencies/assertj-core-3.27.7.jar"
        for side in ("fix", "parent"):
            self.assertEqual(written["deployments"]["pins"]["classpath"][side], [f"{side}/jcache.jar", f"{side}/caffeine.jar", "dependencies/cache-api-1.1.1.jar"])
            self.assertEqual(written["deployments"]["tests"]["classpath"][side], [f"{side}/jcache.jar", name, f"{side}/caffeine.jar", "dependencies/cache-api-1.1.1.jar"])
        self.assertEqual(written["sha256"][name], sha(b"assertj"))
        self.assertNotIn("scope", result["classpathFrom"]["pins"])
        self.assertEqual(result["classpathFrom"]["tests"]["scope"], "testRuntimeClasspath")
        self.assertEqual(dependencies["tests", "fix", name]["bundle"], "m2/org/assertj/assertj-core/3.27.7/assertj-core-3.27.7.jar")
        with self.assertRaisesRegex(project_worker.Problem, "no compileClasspath classpath of jcache at fix"):
            project_worker.scoped({"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache", "scope": "compileClasspath"}}}}}, task, self.jars)

        raw = json.dumps(full).encode()
        summary = {"key": full["key"], "level": "builds", "state": "ready", "bundle": {"digest": full["bundle"]["digest"]},
                   "metadata": {"receiptDigest": sha(raw), "access": "ordinary", "key": sha(b"metadata")}}
        path.write_text(json.dumps(summary))
        isolated = {**task, "workerReceipt": project_evidence.worker_receipt(summary, full)}
        self.assertEqual([f["path"] for f in isolated["workerReceipt"]["bundle"]["files"]], ["m2/javax/cache/cache-api/1.1.1/cache-api-1.1.1.jar"])
        found = {}
        with unittest.mock.patch("storage.configured", side_effect=AssertionError("isolated job accessed private storage")):
            self.assertEqual(project_worker.scoped(runtime, isolated, self.jars, dependencies=found), written)
        entry = found["tests", "fix", name]
        self.assertIsNone(entry["bundle"])
        jar = self.root / "m2/org/assertj/assertj-core/3.27.7/assertj-core-3.27.7.jar"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"assertj")
        self.assertEqual(project_worker.scopes.dependency(entry, self.root / "fix", self.root / "m2"), jar)
        jar.write_bytes(b"another build")
        self.assertIsNone(project_worker.scopes.dependency(entry, self.root / "fix", self.root / "m2"))

    def test_held_trees_reads_rebuilt_input_roots_from_the_task_operation(self):
        op = self.root / "verification/readiness/op.json"
        op.parent.mkdir(parents=True, exist_ok=True)
        tree = self.root / "held-rebuilt"
        op.write_text(json.dumps({"door": {"held": [{"read": str(tree)}]}}))
        self.assertEqual(project_worker.held_trees({"operation": "verification/readiness/op.json"}), [tree])
        self.assertEqual(project_worker.held_trees({"operation": "verification/readiness/missing.json"}), [])

    def test_admission_and_publication_resolve_the_same_registered_scope_as_the_worker(self):
        runtime = {"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache"}}}}}
        path = self.root / "caller/runtime.json"
        project_evidence.write(path, runtime)
        plan = {"route": {"kind": "public-comparison", "setupTask": "caller", "asset": "caller",
                          "runtimeSha256": sha(path.read_bytes())}}
        revisions = {"parent": "old", "fix": "new"}
        task = {**self.task, "job": "build", "task": "caller", "outputs": [
            {"contents": {"step": s, "revision": revisions[s], "jars": jars}} for s, jars in self.jars.items()]}
        handoff = {"tasks": [task], "revisions": revisions, "lockSha256": "lock", "jdk": {}}
        pinned = project_evidence.pinned_runtime(self.root, plan)
        order = project_evidence.ordered_inputs(self.root, {"url": "pr"}, plan, handoff)["orderedClasspaths"]["pins"]
        worker = project_worker.scoped(runtime, task, self.jars)
        for side, rows in order.items():
            self.assertEqual([r["file"] for r in rows], worker["deployments"]["pins"]["classpath"][side])
            self.assertEqual([r["sha256"] for r in rows], [worker["sha256"][r["file"]] for r in rows])
        project_evidence.verify_public_runtime(project_evidence.scoped_runtime(self.root, pinned, task, self.jars), worker, [])

        # A dependency can supply an additional class loaded by the same call as the original.
        receipt = self.root / task["receipt"]
        ready = json.loads(receipt.read_bytes())
        bundle = ready["bundle"]
        bundle["digest"] = project_evidence.job_setup.readiness.tree_digest(bundle["files"])
        project_evidence.write(receipt, ready)
        job = {"readiness": [{"key": task["receiptKey"], "bundleDigest": bundle["digest"]}]}
        dependencies = {}
        deploy = project_worker.scoped(runtime, task, self.jars, dependencies=dependencies)["deployments"]["pins"]
        deploy["providers"] = {"j.CacheProxy": 0, "javax.cache.Cache": 2}
        api = dependencies["pins", "fix", deploy["classpath"]["fix"][2]]

        def qualify(primary="j.CacheProxy", question=None, row=api):
            project_review.verify_supporting_providers(self.root, task, job, primary, deploy,
                                                       [question or {"id": "call"}], {"javax.cache.Cache": row})

        qualify()
        with self.assertRaisesRegex(project_worker.Problem, "replace the original"):
            qualify(primary="javax.cache.Cache")
        with self.assertRaisesRegex(project_worker.Problem, "same call"):
            qualify(question={"id": "control", "callProviders": ["javax.cache.Cache"]})
        for other in ({"bundle": "elsewhere/cache-api-1.1.1.jar"}, {"sha256": sha(b"other bytes")}):
            with self.subTest(other=other), self.assertRaisesRegex(project_worker.Problem, "prepared bundle"):
                qualify(row={**api, **other})
        bundle["files"][0]["sha256"] = sha(b"changed receipt")
        project_evidence.write(receipt, ready)
        with self.assertRaisesRegex(project_worker.Problem, "collected job"):
            qualify()
        bundle["digest"] = project_evidence.job_setup.readiness.tree_digest(bundle["files"])
        project_evidence.write(receipt, ready)
        with self.assertRaisesRegex(project_worker.Problem, "collected job"):
            qualify()

        # A supporting provider from a verified rebuilt-inputs tree (operation.door.held, bundle=None) qualifies only when
        # both the readiness receipt and collected observation job verify the same held tree digest and on-disk tree matches.
        held_dir = self.root / "held-rebuilt"
        rebuilt_jar = held_dir / "org/springframework/spring-core/7.0.0-SNAPSHOT/spring-core-7.0.0-SNAPSHOT.jar"
        rebuilt_jar.parent.mkdir(parents=True, exist_ok=True)
        rebuilt_jar.write_bytes(b"rebuilt spring core")
        held_sha = project_evidence.job_setup.readiness.read_digest(held_dir)[0]
        rebuilt_sha = sha(b"rebuilt spring core")
        ready["bundle"]["files"] = [f for f in ready["bundle"]["files"] if f["sha256"] != sha(b"changed receipt")]
        ready["bundle"]["digest"] = project_evidence.job_setup.readiness.tree_digest(ready["bundle"]["files"])
        ready["operation"] = {"door": {"held": [{"layout": "maven", "read": str(held_dir), "owns": True}]}}
        ready["reads"] = [{"path": str(held_dir), "sha256": held_sha, "verified": True}]
        project_evidence.write(receipt, ready)
        rebuilt_row = {"kind": "module", "coordinates": "org.springframework:spring-core:7.0.0-SNAPSHOT",
                       "file": "dependencies/spring-core-7.0.0-SNAPSHOT.jar", "sha256": rebuilt_sha, "bundle": None}
        rebuilt_deploy = {**deploy, "providers": {"j.CacheProxy": 0, "org.springframework.util.Assert": 2}}
        rebuilt_job = {"readiness": [{"key": task["receiptKey"], "bundleDigest": ready["bundle"]["digest"],
                                      "reads": [{"path": str(held_dir), "sha256": held_sha, "verified": True}]}]}
        project_review.verify_supporting_providers(self.root, task, rebuilt_job, "j.CacheProxy", rebuilt_deploy,
                                                   [{"id": "call"}], {"org.springframework.util.Assert": rebuilt_row})
        # Missing or mismatched job read attestation, or tampered bytes in the held tree, are refused.
        no_reads_job = {"readiness": [{"key": task["receiptKey"], "bundleDigest": ready["bundle"]["digest"], "reads": []}]}
        with self.assertRaisesRegex(project_worker.Problem, "prepared bundle"):
            project_review.verify_supporting_providers(self.root, task, no_reads_job, "j.CacheProxy", rebuilt_deploy,
                                                       [{"id": "call"}], {"org.springframework.util.Assert": rebuilt_row})
        wrong_sha_job = {"readiness": [{"key": task["receiptKey"], "bundleDigest": ready["bundle"]["digest"],
                                        "reads": [{"path": str(held_dir), "sha256": sha(b"other"), "verified": True}]}]}
        with self.assertRaisesRegex(project_worker.Problem, "prepared bundle"):
            project_review.verify_supporting_providers(self.root, task, wrong_sha_job, "j.CacheProxy", rebuilt_deploy,
                                                       [{"id": "call"}], {"org.springframework.util.Assert": rebuilt_row})
        rebuilt_jar.write_bytes(b"tampered spring core")
        with self.assertRaisesRegex(project_worker.Problem, "prepared bundle"):
            project_review.verify_supporting_providers(self.root, task, rebuilt_job, "j.CacheProxy", rebuilt_deploy,
                                                       [{"id": "call"}], {"org.springframework.util.Assert": rebuilt_row})

        task["receiptKey"] = "another"
        with self.assertRaisesRegex(project_worker.Problem, "another readiness receipt"):
            project_evidence.ordered_inputs(self.root, {"url": "pr"}, plan, handoff)

    def test_routed_scope_survives_isolation_and_is_rechecked_against_the_original(self):
        import classpath
        import readiness
        path = self.root / self.task["receipt"]
        full = json.loads(path.read_bytes())
        operation = {"level": "builds", "task": {"steps": []}}
        key = readiness.key(operation)
        full.update(operation=operation, key=key, level="builds", rounds=[{"result": "passed", "log": "private"}])
        raw = json.dumps(full).encode()
        private = self.root / "receipt.json"
        private.write_bytes(raw)
        summary = {"key": key, "level": "builds", "state": "ready", "bundle": {"digest": full["bundle"]["digest"]},
                   "metadata": {"receiptDigest": sha(raw), "access": "ordinary", "key": sha(b"metadata")}}
        path.write_text(json.dumps(summary))
        task = {**self.task, "task": "caller", "receiptKey": key, "jobStatus": "passed", "jobReceiptSha256": sha(b"job"),
                "workerReceipt": project_evidence.worker_receipt(summary, full)}
        facts = task["workerReceipt"]
        self.assertNotIn("private", json.dumps(facts))
        self.assertEqual(len(facts["bundle"]["files"]), 1)  # exclude the unused released core
        plan = {"route": {"kind": "public-comparison", "module": "jcache", "setupTask": "caller"}}
        handoff = {"tasks": [task]}
        runtime = {"sha256": {}, "deployments": {"pins": {"classpath": {"receipt": {"module": "jcache"}}}}}
        with unittest.mock.patch("storage.configured", side_effect=AssertionError("isolated job accessed private storage")):
            project_environment.served(self.root, plan, handoff, "route", "caller", worker=True)
            executed = project_worker.scoped(runtime, task, self.jars)
            with self.assertRaisesRegex(project_worker.Problem, "refresh"):
                project_worker.scoped(runtime, {**task, "workerReceipt": {}}, self.jars)
            with self.assertRaisesRegex(project_worker.Problem, "refresh"):
                project_worker.scoped(runtime, {**task, "workerReceipt": {**facts, "receiptDigest": sha(b"stale")}}, self.jars)
        with unittest.mock.patch("storage.configured") as configured, unittest.mock.patch("assembly_records.worker", return_value=None):
            configured.return_value.confined.return_value = self.root
            self.assertEqual(classpath.receipt_at(str(path)), full)
            project_environment.served(self.root, plan, handoff, "route", "caller")
            self.assertEqual(executed, project_evidence.scoped_runtime(self.root, runtime, task, self.jars))
            facts["offline"]["outputs"][0]["runtime"]["jcache"]["entries"].reverse()
            with self.assertRaisesRegex(project_worker.Problem, "inventory differs"):
                project_environment.served(self.root, plan, handoff, "route", "caller")
            path.write_text(json.dumps({**summary, "bundle": {"digest": sha(b"other")}}))
            with self.assertRaisesRegex(classpath.Problem, "summary differs"):
                classpath.receipt_at(str(path))
            path.write_text(json.dumps(summary))
            private.write_bytes(raw + b" ")
            with self.assertRaisesRegex(project_worker.Problem, "Git digest"):
                project_evidence.task_receipt(self.root, task)

    def test_caller_target_requires_the_measured_order_and_collector_bound_dependencies(self):
        from project_caller_qualification import check_original_classpath
        side = "fix"
        main = self.jars[side][0]
        dependency = "dependencies/cache-api-1.1.1.jar"
        order = [f"fix/{main['name']}", dependency]
        hashes = dict(zip(order, [main["sha256"], sha(b"the API")]))
        path = self.root / "caller/runtime.json"
        project_evidence.write(path, {"sha256": hashes, "deployments": {"pins": {"classpath": {side: order}}}})
        plan = {"route": {"kind": "public-comparison", "asset": "caller", "setupTask": "caller",
                          "runtimeSha256": sha(path.read_bytes())}}
        revisions = {"parent": "old", "fix": "new"}
        task = {**self.task, "task": "caller", "outputs": [
            {"contents": {"step": s, "revision": revisions[s], "jars": jars}} for s, jars in self.jars.items()]}
        handoff = {"tasks": [task], "revisions": revisions}
        receipt = self.root / task["receipt"]
        ready = json.loads(receipt.read_bytes())
        ready["resolvedBy"] = {"job": "resolver"}
        project_evidence.write(receipt, ready)
        with unittest.mock.patch("project_caller_qualification.JobOutput") as reader:
            reader.return_value.output.return_value = receipt.read_bytes()
            measured = [{"file": p, "sha256": hashes[p]} for p in order]
            check_original_classpath(self.root, plan, handoff, side, measured)
            with self.assertRaisesRegex(project_worker.Problem, "registered pins deployment"):
                check_original_classpath(self.root, plan, handoff, side, list(reversed(measured)))
            ready["bundle"]["files"] = []
            project_evidence.write(receipt, ready)
            with self.assertRaisesRegex(project_worker.Problem, "differs from its collector"):
                check_original_classpath(self.root, plan, handoff, side, measured)
            reader.return_value.output.return_value = receipt.read_bytes()
            with self.assertRaisesRegex(project_worker.Problem, "absent from the prepared bundle"):
                check_original_classpath(self.root, plan, handoff, side, measured)


if __name__ == "__main__":
    unittest.main()
