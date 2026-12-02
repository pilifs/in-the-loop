"""Pinned inputs, admission decisions and generation-specific publication."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import brief_queue
import project_evidence
import project_pr
import project_review
import project_routing as routing


URL = "https://github.com/example/library/pull/1"
PAIR = {"schema": "project-pr-comparison/v1", "url": URL, "kind": "landed", "before": "a"*40,
        "after": "b"*40, "title": "Clarify the cursor", "submittedHead": "c"*40, "targetTip": "d"*40,
        "method": "first parent", "compare": URL + "/files"}


def change(path, before, after, **kwargs):
    def blob(source):
        return {"path": path, "blob": routing.digest(source)[:40], "mode": "100644", "text": source, **kwargs}
    return {"status": "M", "parent": blob(before), "fix": blob(after)}


def packet(*files):
    return {"url": URL, "revisions": {"parent": PAIR["before"], "fix": PAIR["after"]},
            "trees": {"parent": "1"*40, "fix": "2"*40}, "files": files, "packaging": {}}


DOC = change("src/main/java/C.java", "/** Once. */ class C {}", "/** Advance. */ class C {}")


class Routes(unittest.TestCase):
    def test_java_lexical_scope_and_packaged_files(self):
        self.assertEqual(routing.classify(packet(DOC))["decision"], "scope")
        for left, right in [('return "//one";', 'return "//two";'), ("return a + +b;", "return a ++b;"),
                            ('return "/*old*/";', 'return "/*new*/";'), (r"// \u000a int x;", "// doc")]:
            diff = change("src/main/java/C.java", left, right)
            self.assertEqual(routing.classify(packet(diff))["decision"], "build-proof")
        files = packet(DOC, change("src/main/resources/README.md", "a", "b"),
                       change("src/test/java/T.java", "old()", "new()"), change("pom.xml", "a", "b"))
        decision = routing.classify(files)
        self.assertEqual(decision["decision"], "build-proof")
        self.assertEqual({r["subject"] for r in decision["rows"]},
                         {"documentation", "shipped-resource", "repository-test", "ci-build"})
        self.assertEqual(routing.classify(packet(DOC), audit=True)["decision"], "focused")

    def test_missing_inventory_and_rename_cannot_conclude_documentation(self):
        missing = routing.classify({**packet(), "unknown": "pin the parent tree"})
        self.assertIsNone(missing["changedFiles"])
        self.assertEqual(missing["firstBlocker"], "pin the parent tree")
        rename = change("README.md", "same", "same")
        rename["fix"]["path"] = "CHANGELOG.md"
        rename["status"] = "R100"
        self.assertEqual(routing.classify(packet(rename))["decision"], "open")
        import base64
        import hashlib
        from project_remote_source import inventory
        tables = {}
        for key, rev in (("parent", PAIR["before"]), ("fix", PAIR["after"])):
            data = ("/** " + key + " */ class C {}").encode()
            oid = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            tree = ("1" if key == "parent" else "2")*40
            tables["git/commits/"+rev] = {"sha":rev,"tree":{"sha":tree}}
            tables["git/trees/"+tree+"?recursive=1"] = {"sha":tree,"truncated":False,"tree":[
                {"path":"src/main/java/C.java","mode":"100644","type":"blob","size":len(data),"sha":oid}]}
            tables["git/blobs/"+oid] = {"sha":oid,"encoding":"base64","content":base64.b64encode(data).decode()}
        get = lambda path: tables[path.removeprefix("example/library/")]
        self.assertEqual(routing.classify(inventory(PAIR,get))["decision"],"scope")
        tables["git/trees/"+"2"*40+"?recursive=1"]["truncated"] = True
        self.assertFalse(routing.classify(inventory(PAIR,get))["complete"])

    def test_source_submission_retry_audit_and_original_lookup(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / brief_queue.LOOPS).mkdir(parents=True)
        self.enterContext(patch.object(brief_queue, "commit"))
        self.enterContext(patch.object(project_pr, "comparison", return_value=PAIR))
        self.enterContext(patch.object(routing, "tree_packet", return_value=packet(DOC)))
        original, = brief_queue.submit_project(root, URL)
        base = root / project_pr.folder(original)
        saved = (base / "review.json").read_bytes()
        self.assertEqual(json.loads(saved)["metrics"]["proofAdmissions"], 0)
        self.assertNotIn("setup", original)
        self.assertEqual(brief_queue.read(root)["entries"][0]["done"], ["classify", "source-handoff", "publish"])
        new, = brief_queue.submit_project(root, URL, assessment="second", revision=PAIR["after"])
        again, = brief_queue.submit_project(root, URL, assessment="second", revision=PAIR["after"])
        self.assertEqual(new, again)
        self.assertNotEqual(new["entry"], original["entry"])
        self.assertEqual(project_pr.lookup(root, URL, PAIR["after"], "second")["entry"], new["entry"])
        self.assertEqual(project_pr.lookup(root, URL)["entry"], original["entry"])
        different, = brief_queue.submit_project(root, URL, assessment="behavior", audit=True)
        self.assertIn("setup", different)
        with self.assertRaisesRegex(brief_queue.Problem, "audit choice"):
            brief_queue.submit_project(root, URL, assessment="second", audit=True)
        directory = root / project_pr.folder(new)
        (directory / "plan.json").write_bytes((base / "plan.json").read_bytes())
        with self.assertRaisesRegex(project_pr.Problem, "exact routing"):
            project_review.publish(root, new, {"jobs": []})
        self.assertEqual(saved, (base / "review.json").read_bytes())

    def test_role_specific_jdk_flavor_and_paired_qualification(self):
        import project_assessment
        import project_environment
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        lock = root/"lock.json"
        project_evidence.write(lock, {"entries":[{"id":"jdk","kind":"jdk","tree":{"sha256":"tree"},
            "release":{"JAVA_VERSION":"17.0.10","JAVA_RUNTIME_VERSION":"17.0.10+7","IMPLEMENTOR":"Eclipse Adoptium"}}]})
        revisions = {"parent":PAIR["before"], "fix":PAIR["after"]}
        deployment = {"revisions":revisions,"lock":"lock.json","lockSha256":project_evidence.digest(lock.read_bytes()),
                      "jdk":{"id":"jdk","treeSha256":"tree"},"tasks":[{"task":"runtime","jobStatus":"passed",
                      "receiptKey":"ready","jobReceiptSha256":"receipt","outputs":[{"contents":{"step":s,"revision":r,
                      "jars":[{"name":"android.jar","sha256":s}]}} for s,r in revisions.items()]}]}
        req = {"task":"runtime","match":"exact","version":"17.0.10+7",
               "artifacts":{side:{"android.jar":side} for side in revisions}}
        self.assertIn("observation",project_environment.qualify(root,PAIR,{"environments":{"observation":req}},deployment))
        with self.assertRaisesRegex(project_pr.Problem,"prepared 17.0.10"):
            project_environment.qualify(root,PAIR,{"environments":{"observation":{**req,"version":"17.0.21+9"}}},deployment)
        wrong = {**req,"artifacts":{side:{"jre.jar":side} for side in revisions}}
        with self.assertRaisesRegex(project_pr.Problem,"artifact or flavor"):
            project_environment.qualify(root,PAIR,{"environments":{"observation":wrong}},deployment)
        registered = {"formalRelation":"same-property","role":"preservation"}
        proof = {"receipt":"original-receipt","bounds":{"unwind":32},"assert":"result","assume":"valid","status":"established"}
        self.assertFalse(project_assessment.paired_formal(registered,{"fix":proof}))
        self.assertFalse(project_assessment.paired_formal(registered,{"fix":proof,"parent":{**proof,"bounds":{"unwind":4}}}))
        self.assertFalse(project_assessment.paired_formal({"formalRelation":"difference"},{"fix":proof,"parent":proof}))
        self.assertTrue(project_assessment.paired_formal(registered,{"fix":proof,"parent":proof}))
