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

    def test_reassessment_keeps_shared_bytes_and_has_no_setup_leg(self):
        entry = queue_state.new_entry("again") | {"project":"verification/projects/mine", "copy":"llm-dlc/loops/again-brief.md"}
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
            handoff.return_value = {"tasks":[{"task":"t"}]}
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
