"""Pinned inputs, admission decisions and generation-specific publication."""
import copy
import hashlib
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
    def test_public_reason_accepts_none_and_strips_signed_queries(self):
        self.assertEqual(project_pr.public_reason(None), "")
        self.assertEqual(project_pr.public_reason("fetched https://example.com/a.jar?sig=secret ok"),
                         "fetched https://example.com/a.jar ok")

    def test_release_notes_and_changelogs_classify_as_documentation_unless_executable(self):
        for path in ("release-notes/VERSION", "release-notes/VERSION-2.x", "release-notes/CREDITS",
                     "src/changes/changes.xml", "src/changelog/.2.x.x/fix.xml", "h2/src/docsrc/html/changelog.html"):
            row, = routing.classify(packet(change(path, "old", "new")))["rows"]
            self.assertEqual(row["subject"], "documentation", path)
        exe = change("release-notes/VERSION", "#!/bin/sh\necho old", "#!/bin/sh\necho new")
        row, = routing.classify(packet(exe))["rows"]
        self.assertEqual(row["subject"], "unresolved")

    def test_packaging_change_selects_the_downstream_consumer(self):
        dependency = "<dependency><groupId>a</groupId><artifactId>b</artifactId><version>1</version>{}</dependency>"
        def pom(scope):
            return "<project><dependencies>" + dependency.format(scope) + "</dependencies></project>"
        for scope, subject in (("", "runtime-deployment"), ("<scope>test</scope>", "ci-build")):
            old = pom(scope)
            row, = routing.classify(packet(change("pom.xml", old, old.replace(">1<", ">2<"))))["rows"]
            self.assertEqual(row["subject"], subject)
            if subject == "runtime-deployment":
                self.assertIn("a:b", row["question"])
                self.assertIn("unchanged", row["question"])
        shade = ("<plugin><artifactId>maven-shade-plugin</artifactId><configuration><transformers>{}"
                 "</transformers></configuration></plugin>")
        transformer = '<transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>'
        for wrapper, subject in (("<plugins>{}</plugins>", "runtime-deployment"),
                                 ("<pluginManagement><plugins>{}</plugins></pluginManagement>", "ci-build")):
            build = "<project><build>" + wrapper + "</build></project>"
            row, = routing.classify(packet(change("pom.xml", build.format(shade.format("")),
                                                   build.format(shade.format(transformer)))))["rows"]
            self.assertEqual(row["subject"], subject)
            if subject == "runtime-deployment":
                self.assertIn("defining archive", row["question"])
                self.assertIn("unchanged provider", row["question"])

    def test_pinned_runtime_binds_both_classpaths_providers_and_artifacts(self):
        import project_environment
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = root / "public/runtime.json"
        cp = {s: [s + "/core.jar", "dep.jar"] for s in ("parent", "fix")}
        pins = {"classpath": cp, "providers": {"example.Api": 0}}
        runtime = {"jdkReleaseSha256": "jdk", "deployments": {"pins": pins},
                   "sha256": {"parent/core.jar": "old", "fix/core.jar": "new", "dep.jar": "dependency"}}
        project_evidence.write(path, runtime)
        route = {"kind": "public-comparison", "asset": "public",
                 "runtimeSha256": project_evidence.digest(path.read_bytes())}
        plan = {"route": route, "claims": []}
        registered = project_evidence.pinned_runtime(root, plan)
        verify = project_evidence.verify_public_runtime
        verify(registered, runtime, [])
        for variant in ({**pins, "classpath": {**cp, "fix": cp["fix"][::-1]}},
                        {**pins, "providers": {"example.Api": 1}},
                        {**pins, "openModules": ["java.base/java.lang"]}):
            with self.subTest(variant=variant), self.assertRaisesRegex(project_pr.Problem, "registered runtime"):
                verify(registered, {**runtime, "deployments": {"pins": variant}}, [])
        for variant in ({"jdkReleaseSha256": "other"}, {"sha256": {**runtime["sha256"], "dep.jar": "other"}}):
            with self.subTest(variant=variant), self.assertRaisesRegex(project_pr.Problem, "identity differs"):
                verify(registered, {**runtime, **variant}, [])
        rebuilt = {**runtime, "sha256": {**runtime["sha256"], "fix/core.jar": "repacked"}}
        attestation = {"side": "fix", "jar": "core.jar", "setupSha256": "new", "executedSha256": "repacked"}
        verify(registered, rebuilt, [attestation])
        for change in ([], [{**attestation, "side": "parent"}], [{**attestation, "setupSha256": "other"}]):
            with self.subTest(change=change), self.assertRaises(project_pr.Problem):
                verify(registered, rebuilt, change)
        project_evidence.write(path, rebuilt)
        with self.assertRaisesRegex(project_pr.Problem, "runtimeSha256"):
            project_environment.admission(root, PAIR, plan, {})
        project_evidence.write(path, None)
        route["runtimeSha256"] = project_evidence.digest(path.read_bytes())
        with self.assertRaisesRegex(project_pr.Problem, "identify its deployments"):
            project_evidence.pinned_runtime(root, plan)
        self.assertIsNone(project_evidence.pinned_runtime(root, {"route": {"kind": "public-comparison"}}))

    def test_cold_lookup_binds_only_the_registered_absence_to_the_original_basis(self):
        from project_cold_qualification import lookup_basis
        prior = [{"kind": "precondition", "basis": "stated", "text": "links <= 8"}]
        ident = "bootstrap-class-absence:example.Missing:" + "3" * 64
        fact = {"id": ident, "basis": "engine", "kind": "library", "text": "clean bootstrap lookup"}
        represented = {"assumptions": [fact, *prior]}
        self.assertTrue(lookup_basis(represented, prior, ident))
        self.assertTrue(lookup_basis({"assumptions": prior}, prior, None))
        self.assertFalse(lookup_basis(represented, prior, None))
        self.assertFalse(lookup_basis(represented, prior, ident.replace("Missing", "Different")))
        for extras in ([fact, fact], [{**fact, "basis": "stated"}], [], [fact, {"id": "observed-initializer:Example"}]):
            with self.subTest(extras=extras):
                self.assertFalse(lookup_basis({"assumptions": prior + extras}, prior, ident))
        self.assertFalse(lookup_basis({"assumptions": [fact]}, prior, ident))

    def test_subject_index_keeps_same_kind_artifacts_and_superseded_bindings_distinct(self):
        import project_assessment
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        def subject(ident):
            return {"id": ident, "subject": "shipped-runtime", "decision": "build-proof", "files": [{"path": ident + ".java"}]}
        decision = {"rows": [subject("Detector"), subject("Parser")]}
        plan = {"claims": [{"id": "detect", "subjectId": "Detector"}, {"id": "parse", "subjectId": "Parser"}]}
        project_evidence.write(root / "plan.json", plan)
        def question(ident):
            return {"id": ident, "role": "Intent", "subject": "shipped-runtime", "evidenceClass": "finite original JVM",
                    "verdict": "established", "sides": {"fix": {"outcome": "matched", "receipt": "measured.json"}}, "formal": {}}
        request = {"id": "archive", "routingSha256": routing.digest(decision), "subjectId": "Parser", "parentQuestions": ["detect"]}
        project_evidence.write(root / "check.json", request)
        project_evidence.write(root / "inspection.json", {"registrationSha256": project_evidence.digest((root / "check.json").read_bytes())})
        check = {"id": "archive", "method": "artifact-check", "status": "established", "parentQuestions": ["detect"],
                 "sides": ["fix"], "registration": "check.json", "receipt": "inspection.json",
                 "sha256": project_evidence.digest((root / "inspection.json").read_bytes())}
        report = {"routing": decision, "planSha256": project_evidence.digest((root / "plan.json").read_bytes()),
                  "qualifiedQuestions": [question("detect"), question("unbound")], "bytecodeInspection": check}
        def index():
            return project_assessment.subject_evidence(root, decision, report)
        result = index()
        self.assertEqual(result["binding"], "registered plan")
        detector, parser = result["subjects"]
        self.assertEqual([(s["paths"], [r["id"] for r in s["evidence"]]) for s in (detector, parser)],
                         [(["Detector.java"], ["detect"]), (["Parser.java"], ["parse", "archive"])])
        self.assertEqual(parser["evidence"][0]["verdict"], "unknown")
        self.assertEqual(result["unattributed"][0]["id"], "unbound")
        for q in report["qualifiedQuestions"]:
            q.update(conditionalScope="two initialized frames", entryConditions="one slot",
                     publicEntry={"receipt": "constructor.json"})
        report["conditionalFrameTransfer"] = {
            "claim": "detect", "coverage": {"completeOrders": 24}, "firstOutside": {"release": "load"},
            "status": "established", "scope": "two initialized frames",
            "receipt": "measured.json", "publicEntry": {"receipt": "constructor.json"},
            "wholeCaller": "open", "javaScheduleDenominator": None, "returnClasses": "classes.zip"}
        result = index()
        bounded = result["subjects"][0]["evidence"][0]
        self.assertEqual(bounded["coverage"], {"completeOrders": 24})
        self.assertIsNone(bounded["javaScheduleDenominator"])
        self.assertIn("classes.zip", bounded["receipts"])
        self.assertNotIn("coverage", result["unattributed"][0])
        report["conditionalFrameTransfer"]["receipt"] = "earlier-attempt.json"
        self.assertNotIn("coverage", index()["subjects"][0]["evidence"][0])
        # Two questions share this receipt. Each has its own initial cells and control.
        occupied = {"initialSlots": ["A", "B"], "prefixes": 100, "control": "independent", "receipt": "measured.json"}
        empty = {**occupied, "initialSlots": ["empty"], "prefixes": 5}
        shared = report["conditionalFrameTransfer"] = {
            "byClaim": {"detect": occupied, "parse": empty}, "profile": "compiled-double-release-entry/v1",
            "receipt": "measured.json", "status": "established", "scope": "two initialized frames",
            "publicEntry": {"receipt": "constructor.json"}, "coverage": {"prefixes": 105}, "prefixGraph": "frames.gz"}
        q = report["qualifiedQuestions"][0]
        q.update(conditionalScope="two initialized frames, occupied slot", conditionalCoverage=occupied, control="independent")
        self.assertEqual(index()["subjects"][0]["evidence"][0]["coverage"], occupied)
        self.assertIn("frames.gz", index()["subjects"][0]["evidence"][0]["receipts"])
        for replacement in ({"byClaim": {"detect": empty}}, {"receipt": "old.json"}, {"scope": "other frames"}):
            report["conditionalFrameTransfer"] = {**shared, **replacement}
            self.assertNotIn("coverage", index()["subjects"][0]["evidence"][0])
        report["conditionalFrameTransfer"] = shared
        q["control"] = "different"
        self.assertNotIn("coverage", index()["subjects"][0]["evidence"][0])
        project_evidence.write(root / "check.json", {**request, "subjectId": "Detector"})
        self.assertEqual([r["id"] for r in index()["unattributed"]], ["unbound", "archive"])
        (root / "check.json").unlink()
        self.assertEqual([r["id"] for r in index()["subjects"][1]["evidence"]], ["parse"])
        project_evidence.write(root / "plan.json", {"claims": []})
        self.assertEqual(index()["binding"], "unknown")
        case = project_pr.folder(PAIR)
        member = {"position": 1, "case": str(case), "url": URL}
        for changed, expected in ((change("pom.xml", "<project/>", "<project><dependencies/></project>"), 0),
                                  (change(".github/workflows/test.yml", "on: push", "on: pull_request"), 1)):
            with self.subTest(path=changed["fix"]["path"]):
                route = routing.classify(packet(changed))
                project_evidence.write(root / case / "routing.json", route)
                project_evidence.write(root / case / "comparison.json", {**PAIR, "routingSha256": routing.digest(route)})
                totals = project_assessment.rollup(root, [member])
                self.assertEqual(totals["scopedOutOfRuntimeProof"], expected)
                self.assertEqual(totals["positions"][0]["subjectEvidence"]["binding"], "unknown")

    def test_mixed_job_reserves_a_checker_only_for_an_admitted_strict_claim(self):
        import project_environment
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        pair = {**PAIR, "entry": "example", "submittedAt": "2026-12-02T00:00:00Z"}
        directory = root / project_pr.folder(pair)
        revisions = {"parent": pair["before"], "fix": pair["after"]}
        project_evidence.write(root / "lock.json", {"entries": [{"id": "jdk", "kind": "jdk", "tree": {"sha256": "tree"},
            "release": {"JAVA_VERSION": "17", "JAVA_RUNTIME_VERSION": "17.0.21+9"}}]})
        handoff = {"lock": "lock.json", "lockSha256": project_evidence.digest((root / "lock.json").read_bytes()),
                   "revisions": revisions, "jdk": {"id": "jdk", "treeSha256": "tree"},
                   "tasks": [{"task": "built", "jobStatus": "passed", "receiptKey": "prepared", "jobReceiptSha256": "receipt"}]}
        project_evidence.write(directory / "handoff.json", handoff)
        runtime = {"task": "built", "match": "exact", "version": "17.0.21+9"}
        plan = {"summary": "Partial admission", "environments": {"observation": runtime, "checker": {**runtime, "version": "17.0.10+7"}},
                "route": {"kind": "public-comparison", "asset": "public", "setupTask": "built", "formalAttempt": {"claim": "strict"}},
                "claims": [{"id": "caller", "control": "stable", "requiresRoles": ["observation"]},
                           {"id": "stable", "requiresRoles": ["observation"]},
                           {"id": "strict", "control": "stable", "requiresRoles": ["observation"]}]}
        def job():
            with (patch.object(project_evidence, "registered_plan", return_value=plan),
                  patch.object(routing, "checked", return_value={"decision": "build-proof"}), patch.object(project_evidence, "work_key")):
                return project_evidence.job_manifest(root, pair)["rows"][0]["override"]
        spec = job()
        self.assertEqual((spec["purpose"], spec["workload"], spec["requires"]), ("test", "generic", ["java", "javac"]))
        gate = project_environment.admission(root, pair, plan, handoff)
        self.assertEqual(gate["eligible"], ["caller", "stable"])
        stopped = [{"claim": "strict", "side": side, "kind": "open", "blocker": gate["blocked"]["strict"]} for side in revisions]
        qualified = {"roleAdmission": gate, "rows": stopped}
        def reopen(artifact):
            return project_environment.execution_admission(root, pair, plan, handoff, artifact)
        self.assertEqual(reopen(qualified), gate)
        for malformed in ({"rows": stopped}, {**qualified, "rows": stopped[:1]}, {**qualified, "rows": stopped * 2},
                          {**qualified, "rows": [stopped[0], {**stopped[1], "blocker": "different"}]},
                          {**qualified, "rows": [stopped[0], {**stopped[1], "kind": "target", "receipt": "strict.json"}]}):
            with self.subTest(malformed=malformed), self.assertRaises(project_pr.Problem):
                reopen(malformed)
        selected = root / "selected-comparison.json"
        original = {"questions": [{"id": "caller"}, {"id": "strict"}]}
        project_evidence.write(selected, {"questions": [{"id": "caller"}]})
        measured = {"comparisonSha256": project_evidence.digest(selected.read_bytes()),
                    "deployments": {"pins": {"observations": [{"id": "caller"}]}}}
        self.assertEqual(project_review.admitted_public_questions(original, gate, selected, measured), project_evidence.load(selected))
        measured["deployments"]["pins"]["observations"].append({"id": "strict"})
        with self.assertRaisesRegex(project_pr.Problem, "outside the admitted"):
            project_review.admitted_public_questions(original, gate, selected, measured)
        project_evidence.write(selected, original)
        with self.assertRaisesRegex(project_pr.Problem, "exact admitted set"):
            project_review.admitted_public_questions(original, gate, selected, measured)
        plan["environments"]["checker"] = runtime
        project_evidence.write(root / "public/comparison.json", original)
        with self.assertRaisesRegex(project_pr.Problem, "native predicate separately"):
            job()
        project_evidence.write(root / "public/comparison.json", {"questions": [{"id": "caller"}]})
        self.assertEqual(job()["workload"], "verification")
        self.assertIn("jvmcontract", job()["requires"])
        self.assertEqual(reopen({"rows": []})["blocked"], {})
        for kind, wrong_role in (("numbered-target", "checker"), ("public-comparison", "observation")):
            plan["route"] = {"kind": kind}
            plan["environments"][wrong_role] = {**runtime, "version": "17.0.10+7"}
            for claim in plan["claims"]:
                claim["requiresRoles"] = []
            gate = project_environment.admission(root, pair, plan, handoff)
            self.assertEqual(gate["eligible"], [])
            self.assertTrue(all(wrong_role in why for why in gate["blocked"].values()))
            plan["environments"][wrong_role] = runtime

    def test_recorded_initializer_requires_the_same_original_bytes_and_one_engine_state(self):
        from project_startup_qualification import records_state
        owner, original, state = "example.Registry", "1" * 64, "2" * 64
        entry = {"basis": "engine", "kind": "library", "id": f"observed-initializer:{owner}:{original}:{state}"}
        def matches(assumptions, code=original, snapshot=state):
            return records_state({"assumptions": assumptions}, owner, code, snapshot)
        self.assertTrue(matches([{"kind": "platform"}, entry]))
        self.assertFalse(matches([entry], code="3" * 64))
        self.assertFalse(matches([entry], snapshot="4" * 64))
        self.assertFalse(matches([{**entry, "basis": "user"}]))
        self.assertFalse(matches([entry, {**entry, "id": entry["id"].replace("Registry", "Other")}]))
        self.assertFalse(matches([]))

    def test_linked_caller_registers_a_distinct_control_and_parent_on_its_pinned_subject(self):
        from project_observations import linked_questions, linked_verdicts
        plan = {"claims": [{"id": "owner", "subjectId": "runtime"}]}
        route = {"rows": [{"id": "runtime", "decision": "build-proof"}]}
        row = {"id": "snapshot", "role": "Narrower obligation", "subjectId": "runtime", "parentQuestions": ["owner"],
               "control": "quiet", "args": ["observe"], "domain": "ordinary call", "history": "read while active",
               "prediction": "retains the object", "basis": "public contract", "refutation": "different object",
               "limitation": "one invocation", "expected": {s: {"return": "present"} for s in ("parent", "fix")}}
        control = {**row, "id": "quiet", "role": "Control", "args": ["idle"], "parentQuestions": []}
        comparison = {"schema": "public-comparison/v1", "source": URL,
                      "revisions": {"parent": PAIR["before"], "fix": PAIR["after"]}, "questions": [row, control]}
        self.assertEqual(set(linked_questions(comparison, PAIR, plan, route)), {"snapshot", "quiet"})
        questions = linked_questions(comparison, PAIR, plan, route)
        outcomes = {(ident, side): {"return": "present"} for ident in questions for side in ("parent", "fix")}
        def verdict(changes):
            actual = {k: v for k, v in {**outcomes, **changes}.items() if v is not None}
            return linked_verdicts(questions, actual, receipt="observations.json")[0]
        self.assertEqual(verdict({})["verdict"], "established")
        self.assertEqual(verdict({("snapshot", "fix"): {"return": "absent"}})["verdict"], "refuted")
        for changes, reason in (({("snapshot", "parent"): None}, "side"), ({("quiet", "fix"): None}, "control"),
                                ({("quiet", "fix"): {"return": "changed"}}, "control"),
                                ({("snapshot", "parent"): {"throws": "java.lang.LinkageError"}}, "exception")):
            observed = verdict(changes)
            self.assertEqual(observed["verdict"], "open")
            self.assertIn(reason, observed["firstOperation"])
            self.assertEqual(observed["parentQuestions"], ["owner"])
        for change in ({"id": "owner"}, {"parentQuestions": []}, {"parentQuestions": ["missing"]},
                       {"args": ["idle"]}, {"expected": {"fix": {"return": "present"}}},
                       {"subjectId": "other"}, {"control": "snapshot"}):
            with self.subTest(change=change), self.assertRaises(project_pr.Problem):
                linked_questions({**comparison, "questions": [{**row, **change}, control]}, PAIR, plan, route)

    def test_java_lexical_scope_and_packaged_files(self):
        self.assertEqual(routing.classify(packet(DOC))["decision"], "scope")
        for left, right in [('return "//one";', 'return "//two";'), ("return a + +b;", "return a ++b;"),
                            ('return "/*old*/";', 'return "/*new*/";'), (r"// \u000a int x;", "// doc")]:
            diff = change("src/main/java/C.java", left, right)
            self.assertEqual(routing.classify(packet(diff))["decision"], "build-proof")
        scope = routing.classify(packet(DOC))
        row = scope["rows"][0]
        correction = {"schema":"project-routing-correction/v1","url":URL,"revisions":scope["revisions"],
                 "supersedes":routing.digest(scope),"by":"reviewer","reason":"Check a released test consumer.",
                 "rows":[{"id":row["id"],"subject":"published-test-tooling", "question":"What can the suite author observe?",
                          "basis":{k:row["files"][0][k] for k in ("side","path","blob")}}]}
        self.assertEqual(routing.amend(scope,correction)["decision"],"focused")
        with self.assertRaisesRegex(project_pr.Problem,"outside this pinned subject"):
            routing.amend(scope,{**correction,"rows":[{**correction["rows"][0],"basis":{"blob":"changed"}}]})
        files = packet(DOC, change("src/main/resources/README.md", "a", "b"),
                       change("src/test/java/T.java", "old()", "new()"), change("pom.xml", "a", "b"))
        decision = routing.classify(files)
        self.assertEqual(decision["decision"], "build-proof")
        self.assertEqual({r["subject"] for r in decision["rows"]},
                         {"documentation", "shipped-resource", "repository-test", "ci-build"})
        self.assertEqual(routing.classify(packet(DOC), audit=True)["decision"], "focused")
        for name, before, after, decision in (
                ("src/main/java/example/README.java", "class README { int n = 1; }", "class README { int n = 2; }", "build-proof"),
                ("README.sh", "echo one", "echo two", "open"),
                ("docs/README.md", "#!/bin/sh\necho one", "#!/bin/sh\necho two", "open"),
                ("CHANGES.txt", "before", "after", "scope"),
                ("README", "before", "after", "scope")):
            with self.subTest(path=name):
                self.assertEqual(routing.classify(packet(change(name, before, after)))["decision"], decision)
        executable = change("README.md", "before", "after")
        for side in ("parent", "fix"):
            executable[side]["mode"] = "100755"
        self.assertEqual(routing.classify(packet(executable))["decision"], "open")
        import setup
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        url_list = root/"input.md"
        url_list.write_text(URL+"\n")
        (root/"brief.md").write_text("# Frozen documentation scope\n\n"+URL+"\n")
        routing_file = root/"brief.routing.json"
        aggregate = {"schema":"project-generation-routing/v1","positions":[
            {"position":1,"url":URL,"revisions":scope["revisions"],"routing":scope,"routingSha256":routing.digest(scope)}]}
        routing_file.write_text(json.dumps(aggregate))
        entry = {"name":"aggregate","source":str(url_list),"copy":"input.md","brief":"brief.md","routingFile":"brief.routing.json",
                 "pullRequests":["example/library#1"],"done":[],"runs":{}}
        with patch.object(brief_queue,"commit"), patch.object(routing,"tree_packet",return_value=packet(DOC)):
            brief_queue.written_brief(root,{"entries":[entry]},entry)
        self.assertEqual(entry["disposition"],"pinned-source")
        with patch.object(setup,"ROOT",root):
            routes = setup.routed_tasks({"routingIndex":{"path":"brief.routing.json","sha256":project_evidence.digest(routing_file.read_bytes())}})
        self.assertIn("no setup task",setup.routing_stop(routes,{"pullRequest":URL,"revisions":scope["revisions"]},{"name":"test"}))


    def test_missing_inventory_and_rename_cannot_conclude_documentation(self):
        path = "guide/modules/reference/partials/lifecycle.adoc"
        descriptor = {"path": "guide/antora.yml", "blob": "a" * 40, "text": "name: guide\n"}
        component = packet(change(path, "first", "second", antora="component"))
        self.assertEqual(routing.classify(component)["decision"], "open")
        component["packaging"]["component"] = descriptor
        scope = routing.classify(component)
        self.assertEqual(scope["decision"], "scope")
        self.assertEqual(scope["rows"][0]["files"][0]["componentDescriptor"]["blob"], descriptor["blob"])
        for item in component["files"][0].values():
            if isinstance(item, dict):
                item["mode"] = "100755"
        self.assertEqual(routing.classify(component)["decision"], "open")
        self.assertIsNone(routing.antora_descriptor("guide/modules/reference/examples/lifecycle.adoc"))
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
        old_tree = tables["git/trees/" + "1"*40 + "?recursive=1"]
        new_tree = tables["git/trees/" + "2"*40 + "?recursive=1"]
        blob, = old_tree["tree"]
        old_tree["tree"] = [dict(blob, path=p) for p in ("a/README.md", "b/README.md")]
        new_tree.update(truncated=False, tree=[dict(blob, path="c/README.md")])
        self.assertIn("ambiguous same-blob renames", inventory(PAIR, get)["unknown"])

    def test_attached_test_classes_and_resources_take_the_artifact_route(self):
        import base64
        import hashlib
        from project_remote_source import inventory
        tables = {}
        def entry(path, data):
            raw = data.encode()
            oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            tables["git/blobs/" + oid] = {"sha":oid, "encoding":"base64", "content":base64.b64encode(raw).decode()}
            return {"path":path, "sha":oid, "type":"blob", "mode":"100644", "size":len(raw)}

        plugin = ("<plugins><plugin><artifactId>maven-jar-plugin</artifactId><executions><execution>"
                  "<goals><goal>test-jar</goal></goals>OPTIONS</execution></executions></plugin></plugins>")
        def route(build):
            pom = entry("module/pom.xml", '<project xmlns="http://maven.apache.org/POM/4.0.0">'
                        '<artifactId>example-testkit</artifactId>' + build + '</project>')
            for side, rev, tree in (("parent", PAIR["before"], "1"*40), ("fix", PAIR["after"], "2"*40)):
                tables["git/commits/" + rev] = {"sha":rev, "tree":{"sha":tree}}
                files = [pom, entry("module/src/test/java/Fixture.java", "class F" + side + " {}"),
                         entry("module/src/test/resources/fixture.txt", side)]
                tables["git/trees/" + tree + "?recursive=1"] = {"sha":tree, "truncated":False, "tree":files}
            return routing.classify(inventory(PAIR, lambda p: tables[p.removeprefix("example/library/")]))

        active = "<build>" + plugin + "</build>"
        answer = route(active.replace("OPTIONS", "<configuration><classifier>fixtures</classifier></configuration>"))
        self.assertEqual(answer["decision"], "focused")
        subject, = answer["rows"]
        self.assertEqual(subject["subject"], "published-test-tooling")
        self.assertEqual({f["module"]["testArchive"] for f in subject["files"]}, {"fixtures"})
        self.assertEqual({f["path"].split("/")[-1] for f in subject["files"]}, {"Fixture.java", "fixture.txt"})
        self.assertIn("example-testkit:fixtures", subject["minimumInput"])
        for condition in ("<profiles><profile>" + active + "</profile></profiles>",
                          active.replace("OPTIONS", "<configuration><includes><include>p/**</include></includes></configuration>")):
            candidate = route(condition.replace("OPTIONS", ""))
            self.assertEqual(candidate["decision"], "open")
            self.assertIn("effective Maven test packaging", candidate["firstBlocker"])
        detached = active.replace("OPTIONS", "<configuration><attach>false</attach></configuration>")
        self.assertEqual(route(detached)["decision"], "scope")

        import project_assessment
        prior = route(active.replace("OPTIONS", ""))
        old_subject = prior["rows"][0]
        saved = {"summary":"a test artifact", "claims":[{"id":"test-member", "subjectId":old_subject["id"]}]}
        old = {**PAIR, "entry":"old", "routingSha256":routing.digest(prior)}
        case = project_pr.folder(old)
        selected = {**PAIR, "assessment":"new", "routingSha256":"new decision"}
        archived = (case, old, saved, {}, {"commit":"1"*40})
        with patch.object(project_assessment, "baseline", return_value=archived), \
                patch.object(project_assessment, "original_bytes", return_value=json.dumps(prior).encode()):
            retained = project_assessment.register(Path.cwd(), selected, prior, "1"*40)
            self.assertEqual(retained["claims"][0]["subjectId"], old_subject["id"])
            altered = {**prior, "rows":[{**old_subject, "method":"controlled-schedule"}]}
            self.assertIsNone(project_assessment.register(Path.cwd(), selected, altered, "1"*40)["claims"][0]["subjectId"])

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        names = [case / n for n in ("plan.json", "public/comparison.json", "review.md", "runs/old.json")]
        names.append(Path("verification/batches/old-proof.json"))
        (root / case).mkdir(parents=True)
        (root / names[0]).write_bytes(b"existing plan")
        listing = b"".join(b"100644 blob " + b"1"*40 + b"\t" + str(p).encode() + b"\0" for p in names)
        with patch.object(project_assessment, "baseline", return_value=archived), \
                patch.object(project_assessment.subprocess, "check_output", return_value=listing), \
                patch.object(project_assessment, "original_bytes", return_value=b"sealed input"):
            self.assertEqual(project_assessment.recover_inputs(root, selected, "1"*40), [str(names[1]), str(names[4])])
            self.assertEqual(project_assessment.recover_inputs(root, selected, "1"*40), [])
        self.assertEqual((root / names[0]).read_bytes(), b"existing plan")
        self.assertFalse((root / names[2]).exists())

    def test_mixed_routing_withholds_only_unqualified_subjects_and_their_consumers(self):
        import project_assessment
        import project_environment
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        decision = routing.classify(packet(change("src/main/java/C.java", "class Old {}", "class New {}"),
                                           change("README.md", "old", "new"), change("unknown.bin", None, None)))
        subjects = {r["subject"]: r for r in decision["rows"]}
        runtime, doc, unknown = (subjects[k]["id"] for k in ("shipped-runtime", "documentation", "unresolved"))
        pair = {**PAIR, "assessment": "mixed", "routingSha256": routing.digest(decision)}
        case = project_pr.folder(pair)
        project_evidence.write(root / case / "routing.json", decision)
        project_evidence.write(root / case / "comparison.json", pair)
        rows = [{"id": "runtime", "subjectId": runtime, "control": "stable"},
                {"id": "stable", "subjectId": runtime, "control": "stable"},
                {"id": "binary", "subjectId": unknown, "control": "stable"},
                {"id": "dependent", "subjectId": runtime, "control": "binary"},
                {"id": "doc", "subjectId": doc, "control": "stable"}]
        gate = project_environment.admission(root, pair, {"claims": rows}, {})
        self.assertEqual(gate["eligible"], ["runtime", "stable"])
        self.assertEqual(gate["blocked"]["binary"], subjects["unresolved"]["rationale"][0])
        self.assertIn(gate["blocked"]["binary"], gate["blocked"]["dependent"])
        self.assertIn("separate behavioral audit", gate["blocked"]["doc"])
        member = {"position": 1, "url": URL, "case": str(case)}
        total = project_assessment.rollup(root, [member])
        self.assertEqual((total["classified"], total["unresolvedOrBlocked"]), (0, 1))
        self.assertEqual(total["positions"][0]["unresolvedSubjects"], [{"id": unknown, "firstOperation": gate["blocked"]["binary"]}])

        # A pre-routing plan has no evidence assigning its claims to one of these artifacts.
        origin = project_pr.folder(PAIR)
        legacy = {"id": "old", "role": "Intent", "domain": "one call", "basis": "the contract",
                  "statement": "returns true", "formalRelation": "same-property", "control": "stable"}
        old_plan = {"summary": "prior comparison", "claims": [legacy]}
        project_evidence.write(root / origin / "plan.json", old_plan)
        ref = {"commit": "1" * 40, "case": str(origin), "planSha256": project_evidence.digest((root / origin / "plan.json").read_bytes())}
        side = {"kind": "formal proof", "conclusion": "established", "bounds": {"n": 1}, "checkedEntry": "C.f",
                "jdk": "17", "assert": "result", "assume": "true"}
        earlier = {**legacy, "sides": {s: {**side, "receipt": s + ".json"} for s in ("parent", "fix")},
                   "paired": {"status": "established", "receipt": "pair.json"}}
        stored = {"state": "reported", "claims": [earlier], "attempts": [], "preservation": {}}
        with patch.object(project_assessment, "baseline", return_value=(origin, PAIR, old_plan, stored, ref)), \
                patch.object(project_review, "collect", return_value=stored):
            plan = project_assessment.register(root, pair, decision, ref["commit"])
            self.assertIsNone(plan["claims"][0]["subjectId"])
            project_evidence.write(root / case / "handoff.json", {
                "schema": "project-reuse-handoff/v1", "url": URL, "assessment": "mixed", "revisions": decision["revisions"],
                "routingSha256": pair["routingSha256"], "reuse": ref, "tasks": []})
            review = project_assessment.collect(root, pair, plan, decision, {}, collect_original=project_review.collect)
            q, = review["claims"]
            self.assertEqual((q["verdict"], q["formal"], q["pairedFormal"]), ("open", {}, False))
            self.assertTrue(q["priorRoutingEvidence"]["pairedFormal"])
            self.assertEqual(q["priorRoutingEvidence"]["verdict"], "established")
            self.assertEqual(review["metrics"]["pairedProductProofs"], 0)
            rendered = project_assessment.render(review)
            self.assertIn(q["firstOperation"], rendered)
            self.assertIn("[Earlier paired receipt](", rendered)
        incomplete = routing.classify({**packet(), "unknown": "pin the missing parent tree"})
        with self.assertRaisesRegex(project_pr.Problem, "pin the missing parent tree"):
            project_assessment.register(root, pair, incomplete, ref["commit"])

    def test_single_parent_registers_and_reopens_cases_without_worker_entries(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        workspace = home / "parent"
        workspace.mkdir()
        run = brief_queue.single_run.Run(home, "campaign")
        with brief_queue.locked(home) as data:
            data["entries"].append({**brief_queue.queue_state.new_entry("campaign"), "state": "domain",
                                    "runs": {"domain": "campaign"}, "done": ["domain-start"]})
        run.update(name="campaign", folder=str(workspace), session="parent-session", queue={
            "entry": "campaign", "phase": "domain", "kind": "product", "settings": {"proofMode": "single-parent"}})
        self.enterContext(patch.object(brief_queue, "watcher_root", return_value=home))
        self.enterContext(patch.object(brief_queue, "enclosing_run", return_value={"run": "campaign"}))
        enqueue = self.enterContext(patch.object(brief_queue, "make_entry", side_effect=AssertionError("child start")))
        self.enterContext(patch.object(project_pr, "comparison", side_effect=lambda *_: dict(PAIR)))
        self.enterContext(patch.object(routing, "tree_packet", return_value=packet(DOC)))
        publish = self.enterContext(patch.object(project_review, "publish", side_effect=AssertionError("review")))
        original, = brief_queue.submit_project(workspace, URL)
        executable, = brief_queue.submit_project(workspace, URL, assessment="behavior", audit=True)
        self.assertTrue((workspace / executable["setup"]["request"]).is_file())
        for case in (original, executable):
            self.assertEqual((case["queueEntry"], case["parentRun"]), (None, "campaign"))
            self.assertFalse((workspace / case["report"]).exists())
        self.assertEqual(brief_queue.submit_project(workspace, URL), [original])
        self.assertEqual(brief_queue.submit_project(workspace, URL, assessment="behavior", audit=True), [executable])
        self.assertFalse((home / project_pr.PROJECTS).exists())
        parent, = brief_queue.read(home)["entries"]
        self.assertEqual(parent["ownedCases"], [str(project_pr.folder(original)), str(project_pr.folder(executable))])
        # An open proof with no review has no effect on the parent's ordinary checkpoint.
        with patch.object(brief_queue, "checkpoint", return_value={"checkpoint": "tip"}):
            self.assertIsNone(brief_queue.step(home, {}, parent, {}, "checkpoint", False))
        publish.assert_not_called()
        enqueue.assert_not_called()

    def test_intake_links_its_synchronous_source_publication_on_first_and_duplicate_delivery(self):
        import merge_intake
        import rounds

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / brief_queue.LOOPS).mkdir(parents=True)
        self.enterContext(patch.object(brief_queue, "commit"))
        self.enterContext(patch.object(routing, "tree_packet", return_value=packet(DOC)))
        self.enterContext(patch.object(merge_intake, "reopen", return_value=PAIR))
        declaration = rounds.declared({"parent": "sample", "round": "1", "decision": "Check source delivery",
                                       "positions": [{"position": "doc", "url": URL, "revisions": packet()["revisions"]}]})
        member, = rounds.memberships(declaration)
        member["mergeIntake"] = {"subscription": "github:7"}
        facts = self.enterContext(patch.object(brief_queue.round_handoff, "Facts")).return_value
        facts.reported.return_value = None
        first = brief_queue.submit_member(root, declaration, member)["linked"]
        outcome = lambda link: rounds.outcome_of({"existingIntake": link}, None, None, facts)
        self.assertEqual(outcome(first)["state"], "pending")
        path = Path(first["case"]) / "review.json"
        facts.reported.return_value = {"review": str(path), "commit": "a" * 40,
                                       "reviewSha256": hashlib.sha256((root / path).read_bytes()).hexdigest()}
        self.assertEqual(outcome(first)["state"], "reported")
        with patch.object(brief_queue, "submit_project", side_effect=AssertionError("duplicate submission")):
            repeat = brief_queue.submit_member(root, declaration, member)["linked"]
        self.assertEqual(outcome(repeat), outcome(first))
        self.assertEqual(outcome(repeat)["newStarts"], 0)
        self.assertEqual(len(brief_queue.read(root)["entries"]), 1)
        facts.reported.return_value = {**facts.reported.return_value, "reviewSha256": "b" * 64}
        self.assertEqual(outcome(first)["state"], "blocked")

    def test_source_submission_retry_audit_and_original_lookup(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / brief_queue.LOOPS).mkdir(parents=True)
        self.enterContext(patch.object(brief_queue, "commit"))
        self.enterContext(patch.object(project_pr, "comparison", side_effect=lambda *_: dict(PAIR)))
        self.enterContext(patch.object(routing, "tree_packet", return_value=packet(DOC)))
        original, = brief_queue.submit_project(root, URL)
        base = root / project_pr.folder(original)
        saved = (base / "review.json").read_bytes()
        self.assertEqual(json.loads(saved)["metrics"]["proofAdmissions"], 0)
        self.assertNotIn("setup", original)
        self.assertEqual(brief_queue.read(root)["entries"][0]["done"], ["classify", "source-handoff", "publish"])
        new, = brief_queue.submit_project(root, URL, assessment="second", revision=PAIR["after"])
        with patch.object(routing, "source_handoff", side_effect=AssertionError("reopened the source mirror")):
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
        previous = json.loads(saved)
        previous["attempts"] = [{"job":"completed-job","receiptSha256":"sealed"}]
        (base/"review.json").write_text(json.dumps(previous))
        with self.assertRaisesRegex(project_pr.Problem,"predates a published receipt"):
            project_review.publish(root,original,{"jobs":[]})
        self.assertEqual(json.loads((base/"review.json").read_bytes())["attempts"],previous["attempts"])

    def test_a_missing_comparison_and_a_stale_reuse_delivery_leave_ready_peers_published(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / brief_queue.LOOPS).mkdir(parents=True)
        self.enterContext(patch.object(brief_queue, "commit"))
        self.enterContext(patch.object(project_pr, "comparison", side_effect=lambda *_: dict(PAIR)))
        self.enterContext(patch.object(routing, "tree_packet", return_value=packet(DOC)))
        brief_queue.submit_project(root, URL)
        missing = URL.replace("/1", "/2")
        inputs = root / "input.md"
        inputs.write_text(f"{missing}\n{missing}\n{URL}\n")
        stopped, ready = brief_queue.submit_project(root, str(inputs), assessment="next")
        self.assertEqual((stopped["state"], ready["state"]), ("blocked", "reported"))
        self.assertIn("no recorded comparison", stopped["firstBlocker"])
        open_pair = project_pr.lookup(root, missing, assessment="next")
        missing_dir = root / project_pr.folder(open_pair)
        self.assertFalse((missing_dir / "plan.json").exists())
        first = (missing_dir / "first-publication-stop.json").read_bytes()
        edition, = (root / "verification/project-submissions" / stopped["submissionBatch"]).glob("*.json")
        import project_assessment
        totals = project_assessment.rollup(root, json.loads(edition.read_bytes())["members"])
        self.assertEqual((totals["received"], totals["classified"], totals["unresolvedOrBlocked"]), (3, 1, 2))
        entry = next(e for e in brief_queue.read(root)["entries"] if e["name"] == ready["entry"])
        self.assertEqual(entry["submission"]["position"], 3)
        again, _ = brief_queue.submit_project(root, str(inputs), assessment="next")
        self.assertEqual(again, stopped)
        self.assertEqual((missing_dir / "first-publication-stop.json").read_bytes(), first)
        directory = root / project_pr.folder(ready)
        sealed = {p: (directory / p).read_bytes() for p in ("review.json", "review.md", "admission.json")}
        # What `prove` itself rendered at a review's path is in the queue's log with its digest, so that the landing
        # of a run that publishes there can tell the submission's own text from anybody's work (landing.py).
        def wrote(folder):
            return [e["files"] for e in map(json.loads, brief_queue.queue_state.journal_bytes(root).decode().splitlines())
                    if e["action"] == "wrote" and e["project"] == str(folder)]
        self.assertEqual(wrote(project_pr.folder(ready)), [project_pr.wrote(directory)], "once: the redelivery rewrote nothing")
        self.assertEqual(wrote(project_pr.folder(open_pair))[-1], project_pr.wrote(missing_dir), "a first stop is its own too")
        self.assertEqual(set(wrote(project_pr.folder(ready))[0]), {"review.json", "review.md"})
        self.assertFalse(project_review.record_publication_stop(root, ready, "older collector has no receipt"))
        self.assertEqual(sealed, {p: (directory / p).read_bytes() for p in sealed})
        self.assertFalse((directory / "first-publication-stop.json").exists())
        with patch.object(routing, "source_handoff", side_effect=project_pr.Problem("source mirror unavailable")):
            no_handoff, = brief_queue.submit_project(root, URL, assessment="recover")
        stopped_dir = root / project_pr.folder(no_handoff)
        self.assertEqual(no_handoff["state"], "blocked")
        self.assertFalse((stopped_dir / "admission.json").exists())
        first = (stopped_dir / "first-publication-stop.json").read_bytes()
        recovered, = brief_queue.submit_project(root, URL, assessment="recover")
        self.assertEqual(recovered["state"], "reported")
        self.assertEqual((stopped_dir / "first-publication-stop.json").read_bytes(), first)
        self.assertEqual(json.loads((stopped_dir / "review.json").read_bytes())["firstPublicationStop"]["reason"],
                         "source mirror unavailable")
        self.assertEqual(len(wrote(project_pr.folder(no_handoff))), 2, "the stop, then the review that replaced it")
        self.assertEqual(wrote(project_pr.folder(no_handoff))[-1], project_pr.wrote(stopped_dir))
        with patch.object(project_pr, "comparison", return_value={**PAIR, "url": missing}), \
                patch.object(routing, "tree_packet", return_value={**packet(DOC), "url": missing}):
            brief_queue.submit_project(root, missing)
            found, = brief_queue.submit_project(root, missing, assessment="next")
        self.assertEqual(found["state"], "reported")
        found_dir = root / project_pr.folder(found)
        published = json.loads((found_dir / "review.json").read_bytes())
        self.assertEqual((found_dir / published["firstPublicationStop"]["receipt"]).resolve(),
                         missing_dir / "first-publication-stop.json")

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
        scoped = {"environments":{"observation":{**req,"version":"17.0.21+9"}},
                  "claims":[{"id":"target","control":"stable","requiresRoles":["observation"]},
                            {"id":"stable","requiresRoles":[]}]}
        gate = project_environment.admission(root,PAIR,scoped,deployment)
        self.assertEqual(gate["eligible"],["stable"])
        self.assertIn("target",gate["blocked"])
        with self.assertRaisesRegex(project_pr.Problem,"prepared 17.0.10"):
            project_environment.qualify(root,PAIR,{"environments":{"observation":{**req,"version":"17.0.21+9"}}},deployment)
        # Jackson Core #1847: missing match/version must raise Problem, never raw KeyError('match').
        with self.assertRaisesRegex(project_pr.Problem, "declare an exact build or compatible feature release"):
            project_environment.qualify(root, PAIR, {"environments": {"observation": {"task": "runtime"}}}, deployment)
        wrong = {**req,"artifacts":{side:{"jre.jar":side} for side in revisions}}
        selected = {"environments": {"observation": {**req, "jdkId": "jdk"}}}
        with self.assertRaisesRegex(project_pr.Problem, "task did not include"):
            project_environment.qualify(root, PAIR, selected, deployment)
        task = {**deployment["tasks"][0], "lockedTools": ["jdk"]}
        result = project_environment.qualify(root, PAIR, selected, {**deployment, "tasks": [task]})
        self.assertEqual(result["observation"]["resolved"]["treeSha256"], "tree")
        with self.assertRaisesRegex(project_pr.Problem,"artifact or flavor"):
            project_environment.qualify(root,PAIR,{"environments":{"observation":wrong}},deployment)
        launch = {"deployments": {"pins": {"classpath": {s: [s + "/android.jar"] for s in revisions}}},
                  "sha256": {s + "/android.jar": s for s in revisions}}
        routed = {"environments": {"observation": req}}
        self.assertIn("observation", project_environment.qualify(root, PAIR, routed, deployment, runtime=launch))
        launch["deployments"]["pins"]["classpath"]["fix"] = ["fix/jre.jar"]
        with self.assertRaisesRegex(project_pr.Problem, "pins fix classpath needs the registered android.jar"):
            project_environment.qualify(root, PAIR, routed, deployment, runtime=launch)
        registered = {"formalRelation":"same-property","role":"preservation"}
        proof = {"receipt":"original-receipt","bounds":{"unwind":32},"assert":"result","assume":"valid",
                 "checkedEntry":"Caller#observe(I)Z","jdk":"17.0.10+7","status":"established"}
        self.assertFalse(project_assessment.paired_formal(registered,{"fix":proof}))
        self.assertFalse(project_assessment.paired_formal(registered,{"fix":proof,"parent":{**proof,"bounds":{"unwind":4}}}))
        self.assertFalse(project_assessment.paired_formal({"formalRelation":"difference"},{"fix":proof,"parent":proof}))
        self.assertFalse(project_assessment.paired_formal(registered, {"fix": proof, "parent": {**proof, "jdk": "17.0.21+9"}}))
        self.assertTrue(project_assessment.paired_formal(registered,{"fix":proof,"parent":proof}))
        from project_caller_qualification import previous_bounds
        first = {"unwind": 32, "maxArrayLength": 96}
        retry = {"schema": "project-caller-target/v2", "previousBounds": first,
                 "bounds": {**first, "unwind": 96}, "reason": "Fully unwind the original initializer."}
        self.assertEqual(previous_bounds({"schema": "project-caller-target/v1", "bounds": first}), first)
        self.assertEqual(previous_bounds(retry), first)
        for update in ({"bounds": {**first, "unwind": 16}}, {"bounds": {**first, "maxArrayLength": 64}},
                       {"previousBounds": {"unwind": True, "maxArrayLength": 96}}, {"reason": ""}):
            with self.subTest(bound_change=update), self.assertRaises(project_pr.Problem):
                previous_bounds({**retry, **update})
        side = {"kind": "finite original JVM", "conclusion": "matched", "receipt": "observations.json"}
        finite = {"id": "q", "role": "Intent", "domain": "one named caller input", "statement": "returns one",
                  "basis": "the public contract", "falsifier": "returns a different value", "subjectId": "runtime",
                  "expected": {"parent": {"return": "1"}, "fix": {"return": "1"}}, "control": "c",
                  "sides": {"parent": side, "fix": side}}
        control = {**finite, "id": "c", "role": "Control"}
        decisions = {"rows": [{"id": "runtime", "subject": "shipped-runtime"}]}
        for missing in ({}, {"fix": side}, {"fix": {**side, "receipt": None}, "parent": side}):
            with self.subTest(missing=missing):
                self.assertEqual(project_assessment.live_summary(
                    {"claims": [finite, {**control, "sides": missing}]}, decisions)["primaryOutcome"], "open")
        full = project_assessment.live_summary({"claims": [finite, control]}, decisions)
        observed = {**finite, "sides": {"fix": {**side, "observation": {"return": "1"}},
                    "parent": {**side, "conclusion": "unexpected difference", "observation": {"return": "0"}}}}
        counterexample = project_assessment.live_summary({"claims": [observed, control]}, decisions)
        self.assertEqual(counterexample["primaryOutcome"], "refuted")
        self.assertEqual([counterexample["qualifiedQuestions"][0]["sides"][s]["finiteVerdict"] for s in ("parent", "fix")],
                         ["refuted", "established"])
        self.assertEqual(counterexample["pairedProductProofs"], 0)
        forecast = {**observed, "expected": {"parent": {"contains": ["before"]}, "fix": {"contains": ["1"]}}}
        def qualify_forecast(registration, basis=control):
            return project_assessment.live_summary({"claims": [registration, basis]}, decisions)["qualifiedQuestions"][0]
        split = qualify_forecast(forecast)
        self.assertEqual((split["expectedRelation"], split["verdict"]), ("predicted difference", "refuted"))
        self.assertEqual([split["sides"][s]["finiteVerdict"] for s in ("parent", "fix")], ["refuted", "established"])
        self.assertEqual(qualify_forecast(forecast, {**control, "expected": forecast["expected"]})["verdict"], "open")
        for incomplete in ({"contains": []}, {"contains": "before"}, {"return": "before", "files": {}}, {"throws": "E"}):
            self.assertEqual(qualify_forecast({**forecast, "expected": {**forecast["expected"], "parent": incomplete}})["verdict"], "open")
        formal = {**finite, "role": "Formal obligation", "expected": None, "sides": {
            s: {**side, "checkerBlocker": "old assertion setting", "targetQualification": {**proof, "status": status}}
            for s, status in (("parent", "refuted"), ("fix", "established"))}}
        finished = qualify_forecast(formal)
        self.assertEqual((finished["verdict"], finished["firstOperation"]), ("refuted", None))
        formal["sides"]["fix"]["targetQualification"].update(status="unresolved", firstOperation="new strict stop")
        self.assertEqual(qualify_forecast(formal)["firstOperation"], "new strict stop")
        for missing_control in ({}, {"parent": side}, {"parent": side, "fix": {**side, "receipt": None}}):
            self.assertEqual(project_assessment.live_summary(
                {"claims": [observed, {**control, "sides": missing_control}]}, decisions)["primaryOutcome"], "open")
        observed["sides"]["parent"]["observation"] = {"throws": "java.lang.RuntimeException"}
        self.assertEqual(project_assessment.live_summary({"claims": [observed, control]}, decisions)["primaryOutcome"], "open")
        self.assertEqual((full["primaryOutcome"], full["pairedProductProofs"]), ("covered", 0))
        from project_observations import assess_measurement
        answers = {(qid, side): True for qid in ("q", "c") for side in ("parent", "fix")}
        for changed, status in (({("c", "parent"): None}, "missing control"), ({("q", "fix"): False}, "prediction mismatch"),
                                ({("c", "fix"): False}, "control mismatch"), ({("q", "parent"): None}, "missing side")):
            row = {"id": "q", "role": "Intent", "verdict": "established", "evidenceClass": "finite original JVM"}
            assess_measurement(row, finite, {**answers, **changed}, "originals.json", "retry")
            self.assertEqual((row["priorVerdict"], row["verdict"], row["freshObservation"]["status"]),
                             ("established", "open", status))


class AsBriefed(unittest.TestCase):
    """The worker gets one setup, five admitted decisions and no child launches."""

    def setUp(self):
        import os
        import project_register
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / "worker"
        self.root.mkdir()
        self.run = brief_queue.single_run.Run(self.home, "campaign")
        self.queued = dict(entry="campaign", phase="domain", kind="pull-requests",
                           settings=dict(proofMode="as-briefed"), definitionSha256="c" * 64)
        self.run.update(name=self.run.name, folder=str(self.root), session="parent", loop=dict(pid=os.getpid()),
                        queue=self.queued)
        with brief_queue.locked(self.home) as data:
            data["entries"].append({**brief_queue.queue_state.new_entry("campaign"), "state": "domain",
                                    "runs": {"domain": self.run.name}, "done": ["domain-start"], "copy": "brief.md",
                                    "durableBrief": {"definitionSha256": self.queued["definitionSha256"]}})
        self.enterContext(patch.object(brief_queue, "watcher_root", return_value=self.home))
        self.enterContext(patch.object(brief_queue, "enclosing_run", return_value={"run": self.run.name}))
        for module, name in ((brief_queue, "commit"), (brief_queue, "make_entry"), (project_pr, "github"),
                             (project_pr, "comparison"), (project_pr, "setup_request"), (project_review, "publish")):
            self.enterContext(patch.object(module, name, side_effect=AssertionError(name)))
        self.path = Path("verification/setups/campaign/request.json")
        cases, entries, index = [], [], []
        self.pairs = []
        source = change("src/main/java/C.java", "class Old {}", "class New {}")
        for i in range(5):
            url = URL[:-1] + str(i + 1)
            name = "P" + str(i + 1)
            route = dict(packet(source), url=url)
            index.append(f"| {name} | subject | 1 | `{routing.digest(routing.classify(route))}` |")
            cases.append(dict(case=name, pullRequest=url, revisions=route["revisions"], source="library"))
            self.pairs.append(dict(PAIR, url=url))
            for side, pin in route["revisions"].items():
                entries.append(dict(kind="revision", source="library", commit=pin, tree=route["trees"][side],
                                    cases=[{"case": name, "as": side}]))
        self.lock = dict(state="pinned", entries=entries)
        self.request = dict(batch="campaign", cases=cases)
        project_evidence.write(self.root / self.path, self.request)
        project_evidence.write(self.root / self.path.parent / "input-lock.json", self.lock)
        project_evidence.write(self.root / self.path.parent / "setup-record.json",
                               dict(batch="campaign", request=str(self.path), asked=cases))
        table = "## Comparison index\n\n| Case | Subject | Count | Decision SHA-256 |\n|---|---|---|---|\n"
        self.index = dict(body=table + "\n".join(index))
        self.enterContext(patch.object(project_register.durable_brief, "read_admitted", return_value=self.index))
        self.enterContext(patch.object(project_evidence.job_setup, "read_lock", return_value=self.lock))
        self.enterContext(patch.object(project_evidence.job_setup, "queue_view", return_value={}))
        self.enterContext(patch.object(routing, "mirror_for", return_value=self.home))
        self.enterContext(patch.object(routing, "tree_packet", side_effect=lambda pair, _: dict(packet(source), url=pair["url"])))
        def git(_, op, *args, **options):
            if op == "rev-list":
                return b"1"
            if op == "log":
                return b"New class"
            return None if args[-1].endswith("^2") else PAIR["before"].encode()
        self.enterContext(patch.object(routing, "git", side_effect=git))

    def cli(self, *, success=False):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            result = brief_queue.main(["project-register", str(self.path), "--json"], root=self.root)
        self.assertEqual(result, 0 if success else 1, err.getvalue())
        return json.loads(out.getvalue()) if success else err.getvalue()

    def test_register_reopen_without_child_entries_or_publication(self):
        self.assertIn("project-register", brief_queue.single_run.proof_guidance(self.queued))
        self.assertNotIn("project-register", brief_queue.single_run.proof_guidance(dict(self.queued, phase="setup")))
        original = self.cli(success=True)
        self.assertEqual(self.cli(success=True), original)
        parent, = brief_queue.read(self.home)["entries"]
        paths = [str(project_pr.folder(pair)) for pair in self.pairs]
        self.assertEqual(parent["ownedCases"], paths)
        batch, = (self.root / "verification/project-submissions" / original[0]["submissionBatch"]).glob("*.json")
        self.assertEqual([m["case"] for m in json.loads(batch.read_bytes())["members"]], paths)
        self.assertFalse((self.home / project_pr.PROJECTS).exists())
        for row in original:
            self.assertEqual((row["parentRun"], row["queueEntry"]), ("campaign", None))
            self.assertEqual(row["setup"]["request"], str(self.path))
            case = self.root / project_pr.folder(row)
            routing.checked(case, row)
            with self.assertRaises(project_pr.Problem):
                project_pr.lookup(self.root, row["url"], "e" * 40)
            self.assertEqual({p.name for p in case.iterdir()}, {"comparison.json", "routing.json"})
        # An earlier registration has a parent but did not record its phase.
        for row in original:
            path = self.root / project_pr.folder(row) / "comparison.json"
            legacy = project_evidence.load(path)
            legacy.pop("parentPhase")
            project_evidence.write(path, legacy)
        self.cli(success=True)
        self.assertEqual(project_evidence.load(path), legacy)

    def test_a_case_set_up_by_two_tasks_registers_once(self):
        saved = self.root / self.path.parent / "setup-record.json"
        record = project_evidence.load(saved)
        first = record["asked"][0]
        # Setup replaced a withheld task of the first case with a second one on the same pins.
        record["asked"][1:1] = [dict(first, task="jars-offline", level="builds")]
        project_evidence.write(saved, record)
        rows = self.cli(success=True)
        self.assertEqual([row["url"] for row in rows], [pair["url"] for pair in self.pairs])
        parent, = brief_queue.read(self.home)["entries"]
        self.assertEqual(parent["ownedCases"], [str(project_pr.folder(pair)) for pair in self.pairs])
        # A second task on other pins is another comparison, and a case nobody requested has none.
        for other in (dict(first, revisions=dict(first["revisions"], fix="e" * 40)), dict(first, case="P9")):
            project_evidence.write(saved, dict(record, asked=[*record["asked"], other]))
            self.assertIn("in order", self.cli())

    def test_an_extra_setup_case_on_an_indexed_comparisons_pins_is_not_registered(self):
        """boot-u41-u45-resources asked U45's landed tests again on a Latin-1 JVM, as the case U45-latin1 (2026-12-22)."""
        saved = self.root / self.path.parent / "setup-record.json"
        cases = list(self.request["cases"])
        def ask(extra, asked=True):
            project_evidence.write(self.root / self.path, dict(self.request, cases=[*cases, extra]))
            project_evidence.write(saved, dict(batch="campaign", request=str(self.path), asked=[*cases, *([extra] if asked else [])]))
        beside = dict(cases[-1], case="P5-latin1")
        # Another pin, another pull request on the same pins, or a case missing from the record is still refused.
        for extra, asked in ((dict(beside, revisions=dict(beside["revisions"], fix="e" * 40)), True),
                             (dict(beside, pullRequest=URL[:-1] + "9"), True), (beside, False)):
            ask(extra, asked)
            self.assertIn("in order", self.cli())
        self.assertFalse((self.root / project_pr.PROJECTS).exists())
        ask(beside)
        rows = self.cli(success=True)
        self.assertEqual([row["url"] for row in rows], [pair["url"] for pair in self.pairs])
        self.assertEqual([row["setup"]["case"] for row in rows], ["P1", "P2", "P3", "P4", "P5"])
        parent, = brief_queue.read(self.home)["entries"]
        self.assertEqual(parent["ownedCases"], [str(project_pr.folder(pair)) for pair in self.pairs])

    def test_registered_domain_owns_the_whole_observation_batch_across_replays(self):
        import os
        import pipeline
        import project_environment
        import upcoming_work
        self.cli(success=True)
        self.enterContext(patch.object(pipeline, "ROOT", self.root))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(project_environment, "admission", return_value={"eligible": ["q"]}))
        parts = []
        for name in ("project_worker", "project_evidence", "project_reuse", "case_helpers", "project_environment", "project_routing"):
            project_evidence.write(self.root / "llm-dlc/tools" / (name + ".py"), {})
        for row in self.pairs:
            pair = project_pr.lookup(self.root, row["url"])
            case = self.root / project_pr.folder(pair)
            route = routing.checked(case, pair)
            project_evidence.write(case / "handoff.json", dict(tasks=[dict(task="build", receiptKey="b" * 64)]))
            project_evidence.write(case / "plan.json", dict(schema="project-review-plan/v1", url=pair["url"],
                revisions=route["revisions"], routingSha256=pair["routingSha256"], summary="Check one public caller",
                route=dict(kind="public-comparison", asset="public", setupTask="build"), environments={"observation": {}},
                claims=[dict(id="q", statement="test", role="control", control="q", basis="api", domain="input",
                             subjectId=route["rows"][0]["id"], falsifier="different outcome")],
                verificationBatch=dict(name="observations", row=pair["setup"]["case"])))
            parts.append(project_evidence.job_manifest(self.root, pair))
        with self.assertRaisesRegex(project_pr.Problem, "pinned domain"):
            project_evidence.job_manifest(self.root, dict(pair, parentRun="other"))
        manifest = dict(parts[0], rows=[row for part in parts for row in part["rows"]])
        self.assertEqual(manifest["submitted"], {"run": "single-campaign", "phase": "domain"})
        jobs = pipeline.batch.expand(manifest, pipeline)
        self.assertEqual(len(jobs), 5)
        unassigned = copy.deepcopy(manifest)
        unassigned.pop("submitted")
        for row in unassigned["rows"]:
            row.pop("projectParent")
        self.assertEqual([j["id"] for j in jobs], [j["id"] for j in pipeline.batch.expand(unassigned, pipeline)])
        for job in jobs:
            self.assertEqual(job["submitted"], dict(manifest["submitted"], at=manifest["created"]))
            self.assertEqual(job["labels"], {"capability": ["public:jvm"]})
            job.update(state="running", claim={"pid": 1})
        owners = {"campaign": dict(brief="brief", family="family", phase="domain")}
        def forecast():
            return upcoming_work.job_rows(self.root, dict(jobs=jobs), 0, owners, {}, {})[0]
        self.assertEqual([(r["brief"], r["run"], r["family"], r["group"]) for r in forecast()],
                         [("brief", "campaign", "family", "running")] * 5)
        jobs[-1].update(state="collected", result={"status": "failed"},
                        operationalReasons=[dict(level="action", reason="job-failed")])
        self.assertEqual(forecast()[-1]["group"], "attention")
        for change in (lambda m: m["rows"][-1].update(projectParent="other"),
                       lambda m: m["rows"][-1].pop("projectParent"),
                       lambda m: m.pop("submitted"),
                       lambda m: m["rows"][0]["override"]["labels"].update({"proof-producer": ["another"]})):
            mixed = copy.deepcopy(manifest)
            change(mixed)
            with self.assertRaisesRegex(pipeline.batch.Problem, "project parent"):
                pipeline.batch.submit(mixed, pipeline)
        self.assertFalse((self.root / "verification/jobs").exists())
        write = pipeline.write_json
        def interrupt(path, document):
            if document.get("id") == jobs[2]["id"]:
                raise KeyboardInterrupt
            write(path, document)
        with patch.object(pipeline, "write_json", interrupt), self.assertRaises(KeyboardInterrupt):
            pipeline.batch.submit(manifest, pipeline)
        with patch.object(pipeline, "submitting_run", return_value="single-another"):
            resumed = pipeline.batch.submit(manifest, pipeline)
        self.assertEqual([r["did"] for r in resumed["rows"]], ["there"] * 2 + ["written"] * 3)
        saved = {p: p.read_bytes() for p in (self.root / "verification").rglob("*.json")}
        again = pipeline.batch.submit(manifest, pipeline)
        self.assertEqual(saved, {p: p.read_bytes() for p in (self.root / "verification").rglob("*.json")})
        self.assertEqual(resumed["jobs"], again["jobs"])
        self.assertEqual([r["did"] for r in again["rows"]], ["there"] * 5)

    def test_wrong_final_pin_or_existing_owner_refuses_the_entire_batch(self):
        self.lock["entries"][-1]["tree"] = "0" * 40
        self.assertIn("the input lock pins other trees", self.cli())
        self.lock["entries"][-1]["tree"] = "2" * 40
        # An index entry made from another reading of the same trees names both decisions and registers no case.
        admitted = self.index["body"]
        named = admitted.split("| P3 |")[1].split("`")[1]
        self.index["body"] = admitted.replace(named, "d" * 64)
        self.assertIn(f"/pull/3: the pinned revisions, trees or executable routing differ from the comparison index: "
                      f"the pinned trees give decision {named} and the index names {'d' * 64}", self.cli())
        self.index["body"] = admitted
        self.index["body"] = self.index["body"].replace("| P5 |", "| P6 |")
        self.assertIn("in order", self.cli())
        self.index["body"] = self.index["body"].replace("| P6 |", "| P5 |")
        with brief_queue.locked(self.home) as data:
            data["entries"].append({**brief_queue.queue_state.new_entry("another"),
                                    "ownedCases": [str(project_pr.folder(self.pairs[-1]))]})
        self.assertIn("already belongs", self.cli())
        self.assertFalse((self.root / project_pr.PROJECTS).exists())
        self.assertNotIn("ownedCases", brief_queue.read(self.home)["entries"][0])

    def test_recheck_domain_and_workspace_after_source_checks(self):
        self.run.update(folder=str(self.home))
        self.assertIn("own workspace", self.cli())
        import contextlib
        import io
        import os
        import project_register
        self.run.update(folder=str(self.root), launchIntent="superseded")
        self.assertIn("stale", self.cli())
        self.run.update(launchIntent="missing-pid", loop={})
        with patch.object(self.run.__class__, "running", return_value=True), self.assertRaisesRegex(brief_queue.Problem, "stale"):
            project_register.owner(self.root, self.home, self.run, brief_queue.read(self.home))
        self.run.update(launchIntent=None, loop={"pid": os.getpid()})
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(brief_queue.main(["project-register", "/outside/request.json", "--json"], root=self.root), 1)
        self.assertIn("inside this domain workspace", err.getvalue())
        saved = (self.root / self.path).read_bytes()
        (self.root / self.path).write_text("{not-json")
        self.assertIn("cannot register", self.cli())
        (self.root / self.path).write_bytes(saved)
        with patch.object(project_evidence.job_setup, "queue_view", side_effect=lambda: self.run.update(loop={})):
            self.assertIn("active as-briefed", self.cli())
        self.assertFalse((self.root / project_pr.PROJECTS).exists())
        self.assertNotIn("ownedCases", brief_queue.read(self.home)["entries"][0])
