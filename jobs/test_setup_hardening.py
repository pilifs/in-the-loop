"""Replay the setup contract with a local queue and retained evidence."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "jobs"), str(ROOT / "llm-dlc/tools")]
os.environ["VERIFY_MACHINE_CONFIG"] = ""
import setup
import pipeline
import readiness
import case_task
import project_environment
from test_setup import request, lock


class Hardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.suppress(ImportError):
            import jsonschema  # noqa: F401  (the first job loads it, which takes longer than the rest of a test)

    def setUp(self):
        context = contextlib.ExitStack()
        self.addCleanup(context.close)
        self.root = Path(context.enter_context(tempfile.TemporaryDirectory()))
        context.enter_context(patch.object(setup, "ROOT", self.root))
        context.enter_context(patch.object(pipeline, "ROOT", self.root))
        context.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_check_and_tasks_validate_effective_specs_before_publishing_any_task(self):
        args = argparse.Namespace(request=self.root / "request.json")
        document = request()
        case, = document["cases"]
        first, = case["tasks"]
        data = {"z": 1, "case": "S48"}
        raw = json.dumps(data, indent=2).encode()
        (self.root / "spec.json").write_bytes(raw)
        digest = setup.sha256(json.dumps(data, sort_keys=True).encode())
        correct = {"path": "spec.json", "sha256": digest}
        stale = {**correct, "sha256": setup.sha256(raw)}
        document["operation"]["describes"] = {"template": setup.template.SCRIPT, "spec": stale}
        first["describes"] = {"spec": correct}
        second = {"name": "jars", "level": "builds", "steps": [{"run": "true"}]}
        case["tasks"].append(second)
        with patch.object(setup, "queue_view", return_value={}) as view, patch.object(setup, "read_lock", return_value=lock()):
            for script in (setup.template.SCRIPT, setup.template.REBUILD_SCRIPT):
                second["describes"] = {"template": script}
                setup.write_json(args.request, document)
                for command in (setup.cmd_check, setup.cmd_tasks):
                    with self.assertRaisesRegex(setup.Problem, f"S48.*jars.*spec.json.*{stale['sha256'][:12]}.*{digest[:12]}"):
                        command(args)
                self.assertFalse((self.root / readiness.FOLDER).exists())
                self.assertFalse((self.root / setup.folder_of(document) / "tasks.manifest.json").exists())
                view.assert_not_called()
            # The case operation replaces the request's description. The task can replace it again.
            case["operation"] = {"describes": {"template": setup.template.SCRIPT, "spec": correct}}
            second["operation"] = {"describes": {"spec": stale}}
            second["describes"]["spec"] = correct
            setup.write_json(args.request, document)
            self.assertEqual(setup.cmd_check(args), 0)
            self.assertEqual(setup.cmd_tasks(args), 0)
            self.assertEqual(len(list((self.root / readiness.FOLDER).glob("*.json"))), 2)

    # guards: esc-690c8dc551074234a9b20f4f534e24e3
    def test_tasks_writes_nothing_while_another_file_has_the_name_of_an_operation(self):
        """tasks left the file as it was, and its manifest asked for the operation all the same."""
        args = argparse.Namespace(request=self.root / "request.json")
        document = request()
        document["cases"][0]["tasks"].append({"name": "jars", "level": "builds", "steps": [{"run": "true"}]})
        setup.write_json(args.request, document)
        files = lambda: {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        with patch.object(setup, "queue_view", return_value={}), patch.object(setup, "read_lock", return_value=lock()):
            self.assertEqual(setup.cmd_tasks(args), 0)
            written = files()
            first, second = sorted((self.root / readiness.FOLDER).glob("*.json"))
            for taken, free in ((first, second), (second, first)):
                for held in (written[free], b"{", b'{"storage": {"version": 1}}'):
                    free.unlink()
                    taken.write_bytes(held)
                    before = files()
                    with self.assertRaises(setup.Problem) as refused:
                        setup.cmd_tasks(args)
                    self.assertIn(f"{readiness.FOLDER}/{taken.name} holds ", str(refused.exception))
                    self.assertEqual(files(), before)
                    taken.unlink()
                    self.assertEqual(setup.cmd_tasks(args), 0)
                    self.assertEqual(files(), written)
            setup.write_json(first, {**json.loads(first.read_text()), "title": "The same request in other words"})
            before = files()
            self.assertEqual(setup.cmd_tasks(args), 0)
            self.assertEqual(files(), before)

    def test_template_specs_are_local_json_objects_with_pins(self):
        args = argparse.Namespace(request=self.root / "request.json")
        document = request()
        task = document["cases"][0]["tasks"][0]
        other = self.enterContext(tempfile.TemporaryDirectory())
        outside = Path(other) / "outside"
        outside.write_text("{}")
        (self.root / "link").symlink_to(outside)
        (self.root / "bad").write_text("bad")
        (self.root / "array").write_text("[]")
        bad_specs = [{"path": p, "sha256": setup.sha256(b"{}")}
                     for p in ("../outside", str(outside), "link", "bad", "missing", None)]
        for spec in [*bad_specs, {"path": "array", "sha256": setup.sha256(b"[]")}, {"path": "bad"}, None]:
            task["describes"] = {"template": setup.template.SCRIPT, "spec": spec}
            setup.write_json(args.request, document)
            # Loading alone must still work so expand can repair the files.
            setup.load(args.request)
            with self.assertRaisesRegex(setup.Problem, "S48.*landed-tests.*spec"):
                setup.cmd_check(args)
        task["describes"] = {"template": "other", "spec": "opaque"}
        setup.write_json(args.request, document)
        self.assertEqual(setup.cmd_check(args), 0)

    # guards: esc-7a3f4bbccf804822845717b959d8138c
    def test_active_source_survives_resolution_and_resubmission(self):
        """What counts is the job in its file. The test once watched a function that wrote it, and failed when another one did."""
        op = setup.planned(request(), lock())[0]["operation"]
        key = readiness.key(op)
        path = str(Path(readiness.FOLDER) / (key + ".json"))
        setup.write_json(self.root / path, op)
        view = {"jobs": [{"id": v, "source": v * 40, "state": "queued", **({"supersededBy":"b"} if v == "c" else {})}
                         for v in "abc"], "snapshot":{"queueHeads":[]},
                "readiness":[{"key":key, "unanswered":False, "wantedBy":list("abc"), "state":"failed"}]}
        config = {"runner":{"state_dir":self.root}}
        args = argparse.Namespace(keys=[key], again=True, dry_run=False, json=True, run_phase=None, by="unit test")
        with (patch.object(pipeline, "view_of", return_value=view), patch.object(pipeline, "load_config", return_value=config),
              patch.object(pipeline, "sources_not_allowed", return_value=[]), patch.object(pipeline, "job_moment"), patch.object(os, "fsync"),
              patch.object(pipeline, "resolve", side_effect=lambda commit: commit),
              patch.object(pipeline, "show", side_effect=lambda rev, p: json.dumps(op) if p == path else None),
              patch.object(pipeline, "stamp_format", wraps=pipeline.stamp_format) as stamp):
            pipeline.cmd_resolve(args)
            self.assertTrue(stamp.called)
            name, = (self.root / "verification/jobs").rglob("*.json")
            job = json.loads(name.read_bytes())
            self.assertEqual(job["source"]["revision"], "b" * 40)
            args = argparse.Namespace(id=job["id"], revision=None, drop=[], cpus=None, memory="3G", duration=None,
                                      memory_limit=None, timeout=None, disk=None, estimate_notes=None)
            for name, refresh, source in (("20261227-000001-kept", False, {"source": job["source"]}), ("20261227-000002-refreshed", True, {})):
                args.refresh_source = refresh
                with patch.object(pipeline, "new_id", return_value=name):      # two in one second would get one name
                    pipeline.cmd_resubmit(args)
                new = json.loads(pipeline.layout.find_job(self.root, name).read_bytes())
                self.assertEqual({word: new[word] for word in ("id", "supersedes", "source") if word in new}, {"id": name, "supersedes": job["id"], **source})

    def test_java_release_identity(self):
        for version, normalized, feature in [("1.8.0_512", "1.8.0_512", 8), ("8u512-b07", "1.8.0_512-b07", 8),
                                              ("21.0.13+9-LTS", "21.0.13+9", 21)]:
            self.assertEqual(setup.normalize_jdk_release(version), normalized)
            self.assertEqual(case_task.feature_of(version), feature)
            jdk = {"id": "tool:j", "kind": "jdk", "release": {"JAVA_RUNTIME_VERSION": normalized}, "tree":{"sha256":"a"*64}}
            need = {"task":"caller", "match":"exact", "version":version}
            self.assertIsNone(setup.release_falls_short(need, jdk))
            self.assertEqual(project_environment.exact_task_jdk(need, None, [jdk], {"tool:j"}), "tool:j")
            tool = setup.template.jdk_for(feature, version, [])
            self.assertEqual(setup.problems(request(tools=[*request()["tools"], tool])), [])
            with patch.object(readiness, "download", side_effect=lambda url, path, allow:
                              path.write_text('[{"ref":"refs/tags/jdk8u512-b07"}]')):
                pinned = setup.jdk_release(tool, self.root, [])
            self.assertEqual(pinned["feature"], feature)
            self.assertIn(f"temurin{feature}-binaries", pinned["url"])
        self.assertFalse(setup.matches_release("8u512-b08", "1.8.0_512-b07"))
        self.assertIsNone(project_environment.exact_task_jdk(need, None, [{"kind":"jdk","id":"tool:j"}], {"tool:j"}))

    def test_setup_can_propose_a_checked_profile_without_editing_the_promoted_copy(self):
        asked = request()
        path = self.root / setup.folder_of(asked) / "request.json"
        setup.write_json(path, asked)
        proposal = path.with_name("profile-proposal.json")
        profile = {"schema":setup.template.PROFILE,"repository":"example/app","tool":"maven","settings":[]}
        setup.write_json(proposal, [profile])
        self.assertEqual(setup.load(path)["batch"], asked["batch"])
        setup.write_json(proposal, [{**profile, "base":"../escape"}])
        with self.assertRaisesRegex(setup.Problem, "base must be a relative"):
            setup.load(path)

    def test_expected_failure_updates_must_match_the_original_outcomes(self):
        asked = request()
        tests = asked["cases"][0]["tasks"][0]["tests"]
        tests["failing"] = ["changed"]
        old = setup.planned(asked, lock())
        setup.write_json(self.root / setup.folder_of(asked) / "tasks.manifest.json", setup.tasks_manifest(asked, "request.json", old))
        previous = old[0]
        receipt = {"operation":previous["operation"],"state":"ready","key":previous["key"],"rounds":[{"result":"passed"}],
                   "bundle":{"digest":"a"*64},"offline":{"evidence":{"source":"junit-xml","executed":2,"errors":0,"failed":1,
                   "failing":["Test.changed"]}}}
        setup.write_json(self.root / readiness.FOLDER / "receipts" / (previous["key"]+".json"), receipt)
        tests["failing"] = ["Test.changed"]
        self.assertEqual(setup.planned(asked, lock())[0]["key"], previous["key"])
        tests["failing"] = ["other"]
        self.assertNotEqual(setup.planned(asked, lock())[0]["key"], previous["key"])
        tests["failing"] = ["changed"]
        tests["min"] = 3
        self.assertNotEqual(setup.planned(asked, lock())[0]["key"], previous["key"])

    def test_cross_batch_receipt_is_bound_to_both_pins_and_tool_digests(self):
        asked = request()
        old, = setup.planned(asked, lock())
        op, key = old["operation"], old["key"]
        receipt = {"schema":readiness.RECEIPT, "operation":op,"key":key,"state":"ready","level":"tests-run",
                   "bundle":{"digest":"d"*64},"rounds":[{"result":"passed"}]}
        path = self.root / readiness.FOLDER / "receipts" / (key+".json")
        setup.write_json(path, receipt)
        ready = {"case":"S48","task":"landed-tests","key":key,"job":{"id":"original"},"bundle":"d"*64}
        setup.write_json(self.root / setup.folder_of(asked) / "setup-record.json", {"ready":[ready]})
        ref = {"case":"S48","task":"landed-tests","key":key,"sha256":setup.sha256(path.read_bytes()), "repo":op["describes"]["project"],
               "commit":"f"*40,"role":"fix","jdk":"jdk-25","toolDigest":setup.tool_digest(op)}
        asked.update(batch="another", reuseReceipts=[ref])
        verified = setup.verified_reuse(asked,lock(),ref)
        self.assertEqual(verified["job"],"original")
        plan = setup.planned(asked,lock(reuseReceipts=[verified]))
        self.assertEqual(setup.tasks_manifest(asked,"request.json",plan)["rows"],[])
        for name in ("role","commit","repo","jdk","toolDigest","sha256"):
            self.assertRaises(setup.Problem, setup.verified_reuse, asked, lock(), {**ref,name:"0"*64})
        asked["cases"][0]["tasks"][0]["steps"][1]["run"] += " changed"
        self.assertRaises(setup.Problem, setup.verified_reuse, asked, lock(), ref)

    def test_scoped_digest_tracks_only_the_selected_executable_branch(self):
        path = self.root / "task.py"
        code = ("def main():\n    if tool == 'maven':\n        return maven()\n    else:\n        return gradle()\n"
                "def maven():\n    return 1\n\ndef gradle():\n    return 2\n")
        path.write_text(code)
        before = {mode:setup.template.behavior_digest(mode,path) for mode in ("maven","gradle")}
        path.write_text("# unrelated\n"+code.replace("return 2","return 3"))
        self.assertEqual(before["maven"], setup.template.behavior_digest("maven", path))
        self.assertNotEqual(before["gradle"], setup.template.behavior_digest("gradle", path))
        self.assertTrue(setup.template.exact_sources_task({"case":"c"},"f","x")["describes"]["templateSha256"])

    def test_opt_in_build_modes_and_detached_configurations(self):
        self.assertNotIn("-Djapicmp.skip=true", case_task.maven_skips({"keepMavenPlugins":["japicmp"]}))
        self.assertIn("-Drevapi.skip=true", case_task.maven_skips({"keepMavenPlugins":["japicmp"]}))
        self.assertIn("-Dit.test=ExampleIT,ExampleIT$*", case_task.maven_tests({"failsafe":True}, [(".", "ExampleIT")]))
        gradle = case_task.gradle_inspection(["testRuntimeClasspath", {"name":"probe", "dependencies":["g:a:1"]}])
        self.assertIn("detachedConfiguration",gradle)
        self.assertIn("testRuntimeClasspath",gradle)
        self.assertIn("itlInspect1",gradle)
        self.assertEqual(case_task.gradle_tests(lambda _:":app", [("app","T")], ["integrationTest"]),
                         [":app:integrationTest","--tests","T"])
        self.assertNotIn("getModule()",case_task.prepared_source(True))
        self.assertNotIn("ProcessHandle.",case_task.prepared_source(True))
        self.assertIn("1.8</version><vendor>Other Vendor",case_task.toolchains_xml({"jdk":Path("home")},{"jdk":{"feature":8,"implementor":"Other Vendor"}},[]))
        self.assertIsNone(case_task.binding_control({"jars":[{"members":{"only/":""}, "changedClasses":{}}]},self.root,self.root))
        import zipfile
        archive = self.root / "test.zip"
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr("gradle-7/../outside","")
        self.assertRaises(case_task.Stop,case_task.extract_gradle,archive,self.root,"7")

    def test_install_and_probe_consumer_use_a_side_specific_repository(self):
        work = self.root
        local = work / "m2-fix"
        artifact = local / "g/a/1-SNAPSHOT/a-1-SNAPSHOT.jar"
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"fixture")
        artifact.with_suffix(".pom").write_text("<project/>")
        seen = []
        def command(args, cwd, env):
            seen.append(args)
            self.assertIn("<artifactId>a</artifactId>",(cwd / "pom.xml").read_text())
            (cwd / "tree.txt").write_text("g:a:1-SNAPSHOT")
            (cwd / "classpath.txt").write_text(str(artifact))
            return argparse.Namespace(returncode=0)
        with patch.object(case_task,"run",side_effect=command):
            case_task.maven_consumer({"consumerCheck":{"coordinates":["g:a:1-SNAPSHOT"]}}, work, work, work, "fix",
                {"ITL_READINESS_M2":str(work / "cache")}, ["mvn",f"-Dmaven.repo.local={local}"],local)
        self.assertTrue(all(f"-Dmaven.repo.local={local}" in a for a in seen))
        self.assertEqual(json.loads((work / "consumer-fix.json").read_bytes())["entries"][0]["sha256"],setup.sha256(b"fixture"))

    def test_parent_and_imported_bom_supply_the_module_version(self):
        def pom(folder, body):
            folder.mkdir(parents=True,exist_ok=True)
            (folder / "pom.xml").write_text("<project>"+body+"</project>")
        gav = "<groupId>g</groupId><artifactId>root</artifactId><version>1</version>"
        bom = "<groupId>g</groupId><artifactId>bom</artifactId><version>1</version>"
        dep = "<groupId>g</groupId><artifactId>lib</artifactId>"
        def management(spec):
            return f"<dependencyManagement><dependencies><dependency>{spec}</dependency></dependencies></dependencyManagement>"
        pom(self.root, gav+management(bom+"<type>pom</type><scope>import</scope>"))
        repo = self.root / "cache"
        path = repo / "g/bom/1/bom-1.pom"
        path.parent.mkdir(parents=True)
        path.write_text("<project>"+bom+management(dep+"<version>7</version>")+"</project>")
        pom(self.root/"app", "<parent>"+gav+"</parent><artifactId>app</artifactId><dependencies><dependency>"+dep+"</dependency></dependencies>")
        model = case_task.pom_of(self.root/"app/pom.xml",self.root,[repo])
        self.assertEqual((model["version"],model["dependencies"][0]["version"]),("1","7"))

    def test_multi_release_and_compatible_plan_pins(self):
        pins = {"compile":{"jdkId":"tool:build","match":"exact","version":"17.0.1+1"},
                "observation":{"jdkId":"tool:run","match":"exact","version":"17.0.2+3"},
                "checker":{"match":"compatible","version":"21"}}
        case = setup.with_plan_pins({"case":"a","template":"landed-tests"},{"environments":pins})
        opts = setup.for_template(case)["template"]
        self.assertEqual(set(opts["jdkById"]),{"build","run"})
        self.assertEqual(opts["jdkFeatures"],[21])

    def test_promotion_requires_archive_digest_release_and_tree(self):
        import tarfile
        home = self.root / "distribution"
        (home / "bin").mkdir(parents=True)
        for binary in ("java","javac"):
            (home / "bin" / binary).touch()
        (home / "release").write_text('JAVA_VERSION="17.0.1"\nJAVA_RUNTIME_VERSION="17.0.1+2-LTS"\n')
        archive = self.root / "pinned.tar.gz"
        with tarfile.open(archive,"w:gz") as target:
            target.add(home,"jdk")
        entry = {"kind":"jdk-distribution","id":"tool:compile","url":archive.as_uri(),"sha256":readiness.digest(archive),
                 "version":"17.0.1+2","feature":17}
        with patch.dict(os.environ, ITL_READINESS_STORE=str(self.root/"store"),ITL_JDK_STORE=str(self.root/"jdks")):
            result = setup.install_distribution(entry, self.root / "request", [])
            self.assertEqual((result["kind"],result["tree"]["sha256"]),("jdk",readiness.read_digest(home)[0]))
            self.assertRaises(setup.Problem,setup.install_distribution,{**entry,"feature":8},self.root/"request",[])
            self.assertRaises(readiness.Withheld,setup.install_distribution,{**entry,"sha256":"a"*64},self.root/"request",[])

    def test_unanswered_sources_remain_proposed_after_a_second_pin(self):
        url = "https://outside.example.invalid/"
        old = {"batch":"mine", "pinnedAt":"then", "unlisted":[{"folder":url, "first":url+"p.git"}]}
        new = {"batch":"mine"}
        setup.retain_sources(new, old)
        setup.write_json(self.root / "verification/setups/mine/pins.json", new)
        runner = {"fetch_allow":[], "fetch_local":[], "readiness_dir": self.root / "store"}
        self.assertEqual(pipeline.proposed_sources({"runner":runner})[0]["folder"], url)
        self.assertEqual(pipeline.proposed_sources({"runner":{**runner, "fetch_allow":[url]}}), [])

    def test_rebuilt_virtual_tree_is_checked_through_the_router(self):
        case = {"case":"pr","tasks":[{"name":"rebuilt-inputs"}]}
        tree = {"kept":"virtual", "sha256":"a"*64}
        ready = {"state":"ready", "offline":{"outputs":[{"tree":tree}]}}
        with patch.object(setup,"operation_of",return_value={}), patch.object(setup,"receipt_of",return_value=ready), \
                patch.object(setup.storage,"host_path",return_value=self.root) as routed:
            self.assertEqual(setup.rebuilt_tree({},case,{})["kept"], "virtual")
            routed.assert_called_once_with("virtual")


if __name__ == "__main__":
    unittest.main()
