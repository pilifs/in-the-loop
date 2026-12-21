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
import project_pr
import brief_queue
import worker_view
import queue_state
import project_evidence
from test_setup import request, lock


class Hardening(unittest.TestCase):
    def setUp(self):
        context = contextlib.ExitStack()
        self.addCleanup(context.close)
        self.root = Path(context.enter_context(tempfile.TemporaryDirectory()))
        context.enter_context(patch.object(setup, "ROOT", self.root))
        context.enter_context(patch.object(pipeline, "ROOT", self.root))
        context.enter_context(patch.dict(setup.REUSED, clear=True))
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

    def test_active_source_survives_resolution_and_resubmission(self):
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
              patch.object(pipeline, "sources_not_allowed", return_value=[]), patch.object(pipeline, "job_moment"),
              patch.object(pipeline, "show", side_effect=lambda rev, p: json.dumps(op) if p == path else None),
              patch.object(pipeline, "stamp_format", wraps=pipeline.stamp_format) as stamp):
            pipeline.cmd_resolve(args)
            self.assertTrue(stamp.called)
            name, = (self.root / "verification/jobs").rglob("*.json")
            job = json.loads(name.read_bytes())
            self.assertEqual(job["source"]["revision"], "b" * 40)
            args = argparse.Namespace(id=job["id"], revision=None, drop=[], cpus=None, memory="3G", duration=None,
                                      memory_limit=None, timeout=None, disk=None, estimate_notes=None)
            with patch.object(pipeline, "write_json") as save:
                pipeline.cmd_resubmit(args)
                self.assertEqual(save.call_args.args[1]["source"], job["source"])
                args.refresh_source = True
                pipeline.cmd_resubmit(args)
                self.assertNotIn("source", save.call_args.args[1])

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
        import assembly_records
        asked = request()
        folder = setup.folder_of(asked)
        scope = {"case":"verification/projects/mine","setup":folder,"producer":"mine-brief-setup"}
        setup.write_json(self.root / scope["case"] / "comparison.json", {"entry":"mine"})
        path = self.root / folder / "request.json"
        setup.write_json(path, asked)
        proposal = path.with_name("profile-proposal.json")
        profile = {"schema":setup.template.PROFILE,"repository":"example/app","tool":"maven","settings":[]}
        setup.write_json(proposal, [profile])
        self.assertEqual(setup.load(path)["batch"], asked["batch"])
        assembly_records.phase_outputs(self.root, scope, lambda _:None, [str(proposal.relative_to(self.root))])
        with self.assertRaisesRegex(ValueError, "cannot land"):
            assembly_records.phase_outputs(self.root, scope, lambda _:None, ["jobs/profiles/example/app.json"])
        setup.write_json(proposal, [{**profile, "base":"../escape"}])
        with self.assertRaisesRegex(setup.Problem, "base must be a relative"):
            setup.load(path)

    def test_reassessment_keeps_shared_bytes_and_has_no_setup_leg(self):
        entry = queue_state.new_entry("again-brief") | {"project":"verification/projects/mine", "copy":"llm-dlc/loops/again-brief.md"}
        case = self.root / entry["project"]
        asked = request()
        asked["cases"][0].update(template="landed-tests", comparison="verification/projects/old/comparison.json")
        route = "llm-dlc/loops/pr-old-brief.routing.json"
        (self.root / route).parent.mkdir(parents=True)
        (self.root / route).write_text("{}")
        asked["routingIndex"] = {"path":route,"sha256":setup.sha256(b"{}")}
        folder = Path(setup.folder_of(asked))
        request_path = self.root / folder / "request.json"
        setup.write_json(request_path, asked)
        original = request_path.read_bytes()
        source = {"case":"S48","created":False,"request":str(folder / "request.json"), "record":str(folder / "setup-record.json")}
        pair = {"schema":"project-pr-comparison/v1", "url":asked["cases"][0]["pullRequest"], "before":"a"*40, "after":"f"*40,
                "entry":"again","setup":source}
        setup.write_json(case / "comparison.json", pair)
        (self.root / entry["copy"]).write_text("# Plan\n")
        visible = worker_view.reused_inputs(self.root, entry)
        self.assertTrue({"verification/batches/made-up.json", "verification/batches/made-up-pin.json", route} <= visible)
        args = argparse.Namespace(request=request_path, by="review", case="S48", what="reuse", why="verified", rely="may", supersedes=None)
        with patch.dict(os.environ, ITL_SETUP_COMPARISON=entry["project"] + "/comparison.json"), patch.object(setup.template,"expanded") as expand:
            setup.cmd_expand(args)
            expand.assert_not_called()
            setup.cmd_judge(args)
        self.assertTrue((case / "setup-judgments.json").exists())
        self.assertFalse((request_path.parent / "judgments.json").exists())
        self.assertEqual(original, request_path.read_bytes())
        record = {"batch":"made-up","request":source["request"],"resolveFrom":[], "lock":{"path":"lock","entries":2,"state":"pinned"}, "asked":[{"case":"S48","task":"t","level":"builds"}],
                  "ready":[{"case":"S48","task":"t","level":"builds","receipt":"r","lock":[]}],
                  "withheld":[],"judgments":[],"rely":{"may":["use the fix"],"mayNot":["other builds"]}}
        setup.write_json(self.root / source["record"], record)
        with (patch.object(setup,"queue_view",return_value={}), patch.object(brief_queue,"commit"), patch.object(brief_queue,"log"),
              patch.object(project_evidence, "handoff") as handoff, patch.object(brief_queue,"run_tool") as launch):
            handoff.side_effect = project_pr.Problem("insufficient")
            self.assertFalse(brief_queue.reuse_setup(self.root, {}, entry))
            self.assertFalse(entry["done"])
            handoff.side_effect = None
            task = {"task":"t","receiptKey":"a"*64,"jobReceiptSha256":"b"*64}
            handoff.return_value = {"tasks":[{**task,"jobStatus":"failed"}]}
            self.assertFalse(brief_queue.reuse_setup(self.root, {}, entry))
            self.assertFalse(entry["done"])
            handoff.return_value = {"tasks":[{**task,"jobStatus":"passed"}]}
            self.assertTrue(brief_queue.reuse_setup(self.root, {}, entry))
            launch.assert_not_called()
            self.assertEqual(entry["done"], ["setup-start","setup-land","notes"])
            self.assertEqual(entry["runs"], {})
            self.assertIn("## Setup record", (self.root / "llm-dlc/loops/again-brief-setup.md").read_text())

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

    def test_existing_flat_mirror_and_forge_case(self):
        base = self.root / ".cache/in-the-loop/git-mirrors"
        pair = {"url":"https://github.com/fasterxml/jackson-core/pull/7", "repository":"FasterXML/jackson-core",
                "entry":"one", "submittedAt":"now", "title":"Inspect", "before":"a"*40, "after":"b"*40}
        with patch.object(Path,"home",return_value=self.root):
            for rel in ("fasterxml/jackson-core.git", "jackson-core.git"):
                (base / rel / "objects").mkdir(parents=True)
                (base / rel / "HEAD").touch()
                pair["entry"] += "a"
                doc = project_pr.setup_request(self.root,pair)
                source, = json.loads((self.root / doc["request"]).read_bytes())["sources"]
                self.assertEqual(source["mirror"], "~/.cache/in-the-loop/git-mirrors/" + rel)
                self.assertIn("FasterXML", source["url"])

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
