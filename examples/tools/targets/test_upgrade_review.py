"""Class-file and observed-return checks used by the public dependency-upgrade review."""
import hashlib
import base64
import sys
import os
from unittest.mock import patch
import json
import subprocess
import tempfile
import zipfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from targets import public_comparison, runtime_jar, runtime_jdk, upgrade_claims, upgrade_jdbc, upgrade_replay
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))


# For the compiler, javap and every JVM of one evaluation together. One takes two or three seconds alone. The limit is
# only for one that hangs, so it leaves room for a machine that is busy with proofs.
SECONDS = 120


class UpgradeReviewTest(unittest.TestCase):
    @cost("tool")
    def test_same_return_requires_the_prepared_caller_and_first_provider(self):
        home = runtime_jdk.home("21") or runtime_jdk.home("8")
        if not home:
            self.skipTest("requires JDK 8 or 21")
        jdk = Path(home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = "public static String observe(String[] args) { return dep.Number.value(); }"
            api = 'public static String value() { return "ok"; }'
            self.prepared_pair(root, jdk, client, {"base":api, "other":api + " public static int extra() {return 2;}"})
            provider, caller = root / "base/Number.jar", root / "base/Real.jar"
            pins = {"dep.Number":(provider, upgrade_replay.sha(root / "base/dep/Number.class")),
                    "app.Real":(caller, upgrade_replay.sha(root / "base/app/Real.class"))}
            launcher = root / "launcher"
            public_comparison.compile_java(jdk, str(provider), launcher, [upgrade_replay.LAUNCHER])
            substitute = root / "another-caller"
            source = root / "Real.java"
            source.write_text("package app; public class Real { " + client + " public static int marker() {return 3;} }")
            public_comparison.compile_java(jdk, str(provider), substitute, [source])
            for name, order, mismatch in (("correct", [caller,provider], None),
                                          ("shadowed", [caller,root/"other/Number.jar",provider], "dep.Number"),
                                          ("caller", [substitute,caller,provider], "app.Real")):
                trial = root / ("trial-" + name)
                trial.mkdir()
                records = {}
                def run():
                    return public_comparison.observe(jdk, os.pathsep.join(map(str,[launcher,*order])), trial,
                            "app.Real", ["read"], {"dep.Number":provider}, label=name, prepared=pins, bindings=records)
                if mismatch:
                    with self.assertRaisesRegex(ValueError, mismatch):
                        run()
                else:
                    self.assertEqual(run(), {"return":"ok"})
                    self.assertEqual(set(records), set(pins))
                self.assertEqual(upgrade_replay.typed_outcome((trial/"observed").read_text().splitlines()), {"return":"ok"})

    def prepared_pair(self, root, jdk, client, versions):
        client_source = root / "Real.java"
        client_source.write_text("package app; public class Real { " + client + " }")
        prepared, dependencies = [], []
        for side, methods in versions.items():
            classes = root / side
            classes.mkdir()
            source = root / "Number.java"
            source.write_text("package dep; public class Number { " + methods + " }")
            subprocess.run([str(jdk / "bin/javac"), "-J-Djava.io.tmpdir=" + str(root), "-d", str(classes),
                            str(client_source), str(source)], check=True, capture_output=True)
            rows = []
            for owner in ("app/Real", "dep/Number"):
                jar = classes / (owner.split("/")[-1] + ".jar")
                with zipfile.ZipFile(jar, "w") as archive:
                    archive.write(classes / (owner + ".class"), owner + ".class")
                    for member in classes.glob(owner + "$*.class"):
                        archive.write(member, member.relative_to(classes).as_posix())
                rows.append({"file": str(jar), "sha256": upgrade_replay.sha(jar)})
            path = classes / "prepared.json"
            path.write_text(json.dumps({"commit": side, "sourceSha256": upgrade_replay.sha(client_source), "classpath": rows}))
            prepared.append(path)
            dependencies.append(rows[1]["sha256"])
        return prepared, dependencies

    @cost("tool")
    def test_throwing_public_call_keeps_exact_stdout_and_destination_state(self):
        jdk_home = runtime_jdk.home("8") or runtime_jdk.home("21")
        if not jdk_home:
            self.skipTest("requires JDK 8 or 21")
        jdk = Path(jdk_home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            methods = """
                public static String call(String mode) throws Exception {
                    if (mode.equals("return")) return "done";
                    if (mode.equals("create")) java.nio.file.Files.createFile(java.nio.file.Paths.get("result.json"));
                    System.out.write(new byte[]{(byte)(mode.equals("diagnostic") ? 0 : 255), 13, 10});
                    throw new IllegalStateException(new IllegalArgumentException());
                }
            """
            self.prepared_pair(root, jdk, "", {"fixture": methods})
            jar = "fixture/Number.jar"
            (root / "caller").mkdir()
            (root / "caller/PublicCaller.java").write_text("public class PublicCaller {"
                " public static String observe(String[] args) throws Exception { return dep.Number.call(args[0]); } }")
            expected = {"throws": "java.lang.IllegalStateException", "stdoutBytes": "/w0K",
                        "causes": ["java.lang.IllegalStateException", "java.lang.IllegalArgumentException"],
                        "files": {"result.json": None}}
            questions = [{"id": mode, "args": [mode], "basis": "independent stdout and file controls",
                          "expected": {"parent": expected}, "omit": {"fix": "parent control"}}
                         for mode in ["original", "diagnostic", "create"]]
            for mode, outcome in [("throw", {"throws": expected["throws"]}), ("return", {"return": "done"})]:
                questions.append({"id": mode, "args": [mode], "basis": "legacy outcome",
                                  "expected": {"parent": outcome}, "omit": {"fix": "parent control"}})
            for q in questions:
                q["deployment"] = "other" if q["id"] == "return" else "fixture"
            (root / "comparison.json").write_text(json.dumps({"schema": "public-comparison/v1",
                "revisions": {"parent": "old", "fix": "new"}, "questions": questions}))
            (root / "runtime.json").write_text(json.dumps({"cache": "fixture", "jdk": jdk.name,
                "jdkReleaseSha256": upgrade_replay.sha(jdk / "release"), "sha256": {jar: upgrade_replay.sha(root / jar)},
                "deployments": {name: {"classpath": {"parent": [jar], "fix": [jar]}, "providers": {"dep.Number": 0}}
                                for name in ("fixture", "other")}}))
            with patch.dict(os.environ, PUBLIC_COMPARISON_CACHE=str(root), PUBLIC_COMPARISON_JDK=str(jdk)):
                receipt = public_comparison.replay(root, record=True)
            original, diagnostic, created, thrown = receipt["deployments"]["fixture"]["observations"]
            returned, = receipt["deployments"]["other"]["observations"]
            self.assertEqual(thrown["exceptionContext"]["types"], expected["causes"])
            types = ["java.lang.RuntimeException", "java.lang.ClassNotFoundException"]
            records = ["UPGRADE-CAUSE " + t for t in types]
            for message, missing in (("dep/Annotation", "dep.Annotation"), ("a diagnostic message", None)):
                encoded = base64.b64encode(message.encode("utf-16-be")).decode()
                detail = public_comparison.exception_context(records + ["UPGRADE-LAST-CAUSE " + encoded], {"throws": types[0]})
                self.assertEqual(detail.get("missingClass"), missing)
            self.assertEqual((original["prediction"], original["outcome"]), ("matched", expected))
            self.assertEqual((diagnostic["prediction"], diagnostic["outcome"]),
                             ("refuted", dict(expected, stdoutBytes="AA0K")))
            self.assertEqual((created["prediction"], created["outcome"]),
                             ("refuted", dict(expected, files={"result.json": hashlib.sha256(b"").hexdigest()})))
            self.assertEqual((thrown["prediction"], thrown["outcome"]), ("matched", {"throws": expected["throws"]}))
            self.assertEqual((returned["prediction"], returned["outcome"]), ("matched", {"return": "done"}))
            for name in ("../outside", "observed/log", "/absolute"):
                with self.assertRaises(ValueError):
                    public_comparison.validate_effects({"files": {name: None}})
            (root / "link").symlink_to(root / "missing")
            self.assertEqual(public_comparison.observed_file(root, "link"), {"type": "symlink"})

    @cost("tool")
    def test_a_deployment_names_the_default_charset_its_histories_start_with(self):
        jdk_home = runtime_jdk.home("21") or runtime_jdk.home("8")
        if not jdk_home:
            self.skipTest("requires JDK 8 or 21")
        jdk = Path(jdk_home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # One character outside ASCII, written by code unit: its byte count under the default says which charset decoded.
            methods = """
                public static String call(String text) {
                    return java.nio.charset.Charset.defaultCharset().name() + " " + text.getBytes().length + " " + text.length();
                }
            """
            self.prepared_pair(root, jdk, "", {"fixture": methods})
            jar = "fixture/Number.jar"
            (root / "caller").mkdir()
            (root / "caller/PublicCaller.java").write_text("public class PublicCaller {"
                " public static String observe(String[] args) { return dep.Number.call(args[0]); } }")
            answers = {"usual": "UTF-8 2 1", "latin": "ISO-8859-1 1 1"}
            questions = [{"id": name, "args": ["\u00e9"], "basis": "the byte count of one character", "deployment": name,
                          "expected": {side: {"return": answer} for side in ("parent", "fix")}} for name, answer in answers.items()]
            (root / "comparison.json").write_text(json.dumps({"schema": "public-comparison/v1",
                "revisions": {"parent": "old", "fix": "new"}, "questions": questions}))
            deployment = {"classpath": {"parent": [jar], "fix": [jar]}, "providers": {"dep.Number": 0}}

            def register(latin):
                (root / "runtime.json").write_text(json.dumps({"cache": "fixture", "jdk": jdk.name,
                    "jdkReleaseSha256": upgrade_replay.sha(jdk / "release"), "sha256": {jar: upgrade_replay.sha(root / jar)},
                    "deployments": {"usual": deployment, "latin": {**deployment, "fileEncoding": latin}}}))
            for refused in ("ISO-8859-1 -Xmx9g", "", "-Dfile.encoding=UTF-8", 1252):
                register(refused)
                with self.assertRaisesRegex(ValueError, "one charset name"):
                    public_comparison.comparison_plan(root)
            register("ISO-8859-1")
            with patch.dict(os.environ, PUBLIC_COMPARISON_CACHE=str(root), PUBLIC_COMPARISON_JDK=str(jdk)):
                receipt = public_comparison.replay(root, record=True)
            for name, answer in answers.items():
                rows = receipt["deployments"][name]["observations"]
                self.assertEqual([(r["side"], r["outcome"], r["prediction"]) for r in rows],
                                 [(side, {"return": answer}, "matched") for side in ("parent", "fix")])

    @cost("tool")
    def test_a_deployment_names_the_environment_variables_its_histories_start_with(self):
        jdk_home = runtime_jdk.home("21") or runtime_jdk.home("8")
        if not jdk_home:
            self.skipTest("requires JDK 8 or 21")
        jdk = Path(jdk_home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            methods = """
                public static String call(String names) {
                    StringBuilder seen = new StringBuilder();
                    for (String name : names.split(",")) {
                        seen.append(name).append('=').append(System.getenv(name)).append(';');
                    }
                    return seen.toString();
                }
            """
            self.prepared_pair(root, jdk, "", {"fixture": methods})
            jar = "fixture/Number.jar"
            (root / "caller").mkdir()
            (root / "caller/PublicCaller.java").write_text("public class PublicCaller {"
                " public static String observe(String[] args) { return dep.Number.call(args[0]); } }")
            # FIXTURE_MACHINE is set on the machine alone: no history sees it, with or without the option.
            answers = {"plain": "FIXTURE_LIMIT=null;FIXTURE_NOTE=null;FIXTURE_MACHINE=null;",
                       "set": "FIXTURE_LIMIT=0;FIXTURE_NOTE=two words;FIXTURE_MACHINE=null;"}
            questions = [{"id": name, "args": ["FIXTURE_LIMIT,FIXTURE_NOTE,FIXTURE_MACHINE"], "basis": "what the JVM reads from its environment",
                          "deployment": name, "expected": {side: {"return": answer} for side in ("parent", "fix")}}
                         for name, answer in answers.items()]
            (root / "comparison.json").write_text(json.dumps({"schema": "public-comparison/v1",
                "revisions": {"parent": "old", "fix": "new"}, "questions": questions}))
            deployment = {"classpath": {"parent": [jar], "fix": [jar]}, "providers": {"dep.Number": 0}}

            def register(variables):
                (root / "runtime.json").write_text(json.dumps({"cache": "fixture", "jdk": jdk.name,
                    "jdkReleaseSha256": upgrade_replay.sha(jdk / "release"), "sha256": {jar: upgrade_replay.sha(root / jar)},
                    "deployments": {"plain": deployment, "set": {**deployment, "environment": variables}}}))
            for refused in ({"JAVA_TOOL_OPTIONS": "-Xmx9g"}, {"PATH": "/elsewhere"}, {"LD_PRELOAD": "x.so"}, {"LC_ALL": "C"},
                            {"PUBLIC_COMPARISON_PG_PORT": "1"}, {"TWO WORDS": "x"}, {"1ST": "x"}, {"": "x"}):
                register(refused)
                with self.assertRaisesRegex(ValueError, "cannot set"):
                    public_comparison.comparison_plan(root)
            for refused in ({"FIXTURE_LIMIT": 0}, {"FIXTURE_LIMIT": None}, {"FIXTURE_LIMIT": "a" + chr(0) + "b"}):
                register(refused)
                with self.assertRaisesRegex(ValueError, "one text value"):
                    public_comparison.comparison_plan(root)
            for refused in ({}, ["FIXTURE_LIMIT=0"], "FIXTURE_LIMIT=0"):
                register(refused)
                with self.assertRaisesRegex(ValueError, "at least one variable"):
                    public_comparison.comparison_plan(root)
            register({"FIXTURE_LIMIT": "0", "FIXTURE_NOTE": "two words"})
            with patch.dict(os.environ, PUBLIC_COMPARISON_CACHE=str(root), PUBLIC_COMPARISON_JDK=str(jdk),
                            FIXTURE_MACHINE="set outside the launcher"):
                receipt = public_comparison.replay(root, record=True)
            for name, answer in answers.items():
                rows = receipt["deployments"][name]["observations"]
                self.assertEqual([(r["side"], r["outcome"], r["prediction"]) for r in rows],
                                 [(side, {"return": answer}, "matched") for side in ("parent", "fix")])

    # guards: esc-c6003677b2494c97890973133ec26c0c
    @cost("tool")
    def test_loading_a_caller_and_referencing_an_unexecuted_call_cannot_qualify_an_input(self):
        jdk = runtime_jdk.home("21")
        if not jdk:
            self.skipTest("requires JDK 21")
        jdk = Path(jdk)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, dependencies = self.prepared_pair(root, jdk,
                "public static int call() { return dep.Number.value(); } public static int wrapper() { return call(); }",
                {side: "public static int value() { return " + n + "; }" for side, n in (("old", "7"), ("new", "8"))})
            probe = root / "UpgradeProbe.java"
            probe.write_text("public class UpgradeProbe { public static String observe(String[] x) { "
                             "if (x.length == 1) return app.Real.class.getName(); "
                             "return Integer.toString(app.Real.call()); } }")
            spec = root / "scope.json"
            spec.write_text(json.dumps({"entry": "app.Real#call()I", "observer": "returned text", "basis": "control",
                                       "probeClass": "UpgradeProbe", "cases": [{"args": ["skip"], "expected": {"return": "app.Real"}}]}))
            with self.assertRaisesRegex(ValueError, "original caller method was never entered"):
                upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)

            # The genuine wrapper reaches call() on the same stack. An earlier independent
            # call cannot qualify a wrapper that was only referenced in a dormant branch.
            scope = json.loads(spec.read_text())
            scope["invocationVia"] = "app.Real#wrapper()I"
            scope["cases"] = [{"args": ["run"], "expected": {"return": "7"}}]
            spec.write_text(json.dumps(scope))
            probe.write_text("public class UpgradeProbe { public static String observe(String[] x) { "
                             "System.out.println(\"[Loaded app.Real from file:/unrelated.jar]\"); "
                             "System.out.println(\"UPGRADE-OBSERVATION return invalid!\"); "
                             "System.err.println(\"UPGRADE-DETAIL invalid!\"); "
                             "return Integer.toString(app.Real.wrapper()); } }")
            # Limit the debugger's child pipes without changing the machine's pipe limits.
            home = root / "small-pipes"
            (home / "bin").mkdir(parents=True)
            java = home / "bin/java"
            java.write_text(f"""#!{sys.executable}
import fcntl, os, sys
for fd in (1, 2):
    fcntl.fcntl(fd, fcntl.F_SETPIPE_SZ, 8192)
os.execv({str(jdk / 'bin/java')!r}, ["java", *sys.argv[1:]])
""")
            java.chmod(0o700)
            observe = upgrade_replay.run_observation

            def small_pipes(directory, launch, *args):
                self.assertEqual(launch[-1], str(jdk))
                return observe(directory, [*launch[:-1], str(home)], *args)

            with patch.object(upgrade_replay, "run_observation", small_pipes):
                result = upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)
            self.assertEqual((result["status"], result["differences"]), ("changed", [0]))
            probe.write_text("public class UpgradeProbe { public static String observe(String[] x) { "
                             "return Integer.toString(x.length == 1 ? app.Real.call() : app.Real.wrapper()); } }")
            with self.assertRaisesRegex(ValueError, "original caller method was never entered"):
                upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)

    @cost("tool")
    def test_interface_call_site_and_escaping_throwable_are_observed_in_the_live_jvm(self):
        home = runtime_jdk.home("21")
        if not home:
            self.skipTest("requires JDK 21")
        jdk = Path(home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = """public interface Service { int read(); }
                public static class Proxy implements Service { public int read() { return new Real().call(); } }
                private final Object alias = this;
                private Object empty;
                public int call() { return dep.Number.value(); }"""
            prepared, dependencies = self.prepared_pair(root, jdk, client, {
                "old": "public static int value() { return 7; }",
                "new": """public static int value() { IllegalStateException failure = new IllegalStateException();
                    failure.setStackTrace(new StackTraceElement[0]); throw failure; }"""})
            probe = root / "UpgradeProbe.java"
            probe.write_text("""public class UpgradeProbe { public static String observe(String[] x) {
                app.Real.Service service = new app.Real.Proxy();
                return Integer.toString(service.read());
            } }""")
            spec = root / "scope.json"
            spec.write_text(json.dumps({"entry": "app.Real#call()I", "invocationVia": "app.Real$Service#read()I",
                "probeClass": "UpgradeProbe", "observer": "service response", "basis": "control",
                "cases": [{"args": [], "expected": {"return": "7"}}]}))
            result = upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS, inspect_receiver=True)
            self.assertEqual(result["status"], "changed")
            for side in result["sides"].values():
                first, again = side["trials"][0]["receiverAtEntry"]
                self.assertEqual(first, again)
                self.assertEqual(first["entry"]["this"], "Lapp/Real;@0")
                self.assertEqual(first["entry"]["fields"], {"app.Real#alias:Ljava/lang/Object;": "Lapp/Real;@0",
                                                          "app.Real#empty:Ljava/lang/Object;": "null"})
                ctor, = first["observedConstructorEntries"]
                self.assertEqual((ctor["descriptor"], ctor["calledBy"]), ("()V", "app.Real$Proxy#read()I"))
                entries = side["trials"][0]["entryInvocations"]
                self.assertEqual([e["dispatchedTo"] for e in entries], ["app.Real$Proxy#read()I"] * 2)
                self.assertEqual({e["observerCodeIndex"] for e in entries}, set(result["observerInvocation"]["codeIndices"]))
            escapes = result["sides"]["new"]["trials"][0]["escapingExceptions"]
            self.assertEqual([e["entry"] for e in escapes], ["app.Real#call()I"] * 2)
            probe.write_text("""public class UpgradeProbe { public static String observe(String[] x) {
                app.Real.Service service = new app.Real.Proxy();
                service.read();
                RuntimeException fake = new IllegalStateException();
                fake.setStackTrace(new StackTraceElement[]{new StackTraceElement("app.Real", "call", "Real.java", 1)});
                throw fake;
            } }""")
            with self.assertRaisesRegex(ValueError, "outside the declared original caller"):
                upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)
            # A fixture JAR that supplies the upgrade on its own cannot qualify as a runtime operand.
            fixture = json.loads(prepared[0].read_text())
            fixture.update(operandScope="runtime", modulePomSha256="pom",
                           frameworkFixtures={"runtimeCount": 1, "testClassesSha256": dependencies[0]})
            prepared[0].write_text(json.dumps(fixture))
            with self.assertRaisesRegex(ValueError, "original production runtime"):
                upgrade_replay.check_input(prepared[0], "app.Real#call()I", dependencies[0])

    @cost("tool")
    def test_failure_before_entry_is_bound_to_the_escaping_object_and_original_jars(self):
        home = runtime_jdk.home("21")
        if not home:
            self.skipTest("requires JDK 21")
        jdk = Path(home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, dependencies = self.prepared_pair(root, jdk,
                "public static void prepare() { dep.Number.prepare(); } public static int call() { return 7; }",
                {"old": "public static void prepare() {}",
                 "new": "public static void prepare() { IllegalStateException problem = new IllegalStateException(); "
                        "problem.setStackTrace(new StackTraceElement[0]); throw problem; }"})
            probe = root / "UpgradeProbe.java"
            probe.write_text("""public class UpgradeProbe {
                public static String observe(String[] input) {
                    if (input[0].equals("replace")) {
                        try { app.Real.prepare(); }
                        catch (IllegalStateException original) { throw new IllegalStateException("observer"); }
                    } else {
                        try { app.Real.prepare(); } finally { System.nanoTime(); }
                    }
                    return Integer.toString(app.Real.call());
                }
            }""")
            spec = root / "scope.json"
            spec.write_text(json.dumps({"entry": "app.Real#call()I", "observer": "return", "basis": "fixture",
                "probeClass": "UpgradeProbe", "cases": [{"args": [value], "expected": {"return": "7"}}
                                                       for value in ("original", "replace")]}))
            result = upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)
            self.assertEqual(result["status"], "open")
            primary, replaced = result["sides"]["new"]["trials"]
            self.assertEqual(primary["qualifiedMethodEntries"], 0)
            self.assertEqual(primary["observations"], [])
            self.assertTrue(primary["repeatableBeforeEntry"])
            self.assertEqual([(f["entry"], f["artifact"]) for f in primary["beforeEntry"][0]["frames"]],
                             [("dep.Number#prepare()V", "upgrade"), ("app.Real#prepare()V", "client")])
            self.assertEqual(primary["beforeEntry"][0]["subsequentRethrows"][-1]["frames"], [])
            self.assertEqual(replaced["beforeEntry"][0]["frames"], [])
            self.assertEqual([c["status"] for c in result["beforeEntryComparison"]],
                             ["reproduced earlier failure", "unqualified"])
            scope = json.loads(spec.read_text())
            scope["operandScope"] = "provided"
            spec.write_text(json.dumps(scope))
            with self.assertRaisesRegex(ValueError, "declared provided dependency environment"):
                upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)

    def test_only_instructions_from_the_selected_overload_supply_call_evidence(self):
        text = """public class app.Client {
  public java.lang.String read(int);
    descriptor: (I)Ljava/lang/String;
    Code:
       0: invokestatic  #17   // Method dep/Store.read:(I)Ljava/lang/String;
       3: areturn

  public java.lang.String read();
    descriptor: ()Ljava/lang/String;
    Code:
       0: invokevirtual #3    // Method fallback:()Ljava/lang/String;
       3: areturn
}
"""
        edges = upgrade_claims.calls_in_methods(text, "app/Client")
        self.assertEqual(edges["read", "(I)Ljava/lang/String;"], [("dep/Store", "read", "(I)Ljava/lang/String;")])
        self.assertEqual(edges["read", "()Ljava/lang/String;"], [("app/Client", "fallback", "()Ljava/lang/String;")])

    @cost("tool")
    def test_wrapped_field_error_uses_the_live_instruction_and_both_jvm_lookups(self):
        home = runtime_jdk.home("21")
        if not home:
            self.skipTest("requires JDK 21")
        jdk = Path(home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = """public static int call() { return 7; }
                public static int prepare() {
                    try { return (int) dep.Number.flag; }
                    catch (LinkageError e) { e.setStackTrace(new StackTraceElement[0]); throw new IllegalStateException(e); }
                }"""
            prepared, dependencies = self.prepared_pair(root, jdk, client, {
                "old": "public static int flag = 4;", "new": "public static long flag = 4;"})
            # Deploy the same precompiled consumer on both dependency versions.
            new = json.loads(prepared[1].read_text())
            new["classpath"][0] = json.loads(prepared[0].read_text())["classpath"][0]
            prepared[1].write_text(json.dumps(new))
            probe = root / "UpgradeProbe.java"
            probe.write_text("public class UpgradeProbe { public static String observe(String[] x) { "
                             "app.Real.prepare(); return Integer.toString(app.Real.call()); } }")
            spec = root / "scope.json"
            spec.write_text(json.dumps({"entry": "app.Real#call()I", "observer": "service response", "basis": "control",
                "probeClass": "UpgradeProbe", "cases": [{"args": [], "expected": {"return": "7"}}]}))
            result = upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)
            self.assertEqual(result["status"], "open")
            link = result["beforeEntryComparison"][0]["memberLinkage"]
            instruction = link["instruction"]
            self.assertEqual((instruction["opcode"], instruction["name"], instruction["descriptor"]), ("getstatic", "flag", "I"))
            self.assertEqual((link["sides"]["old"]["lookup"], link["sides"]["new"]["lookup"]), ("found", "missing"))
            self.assertEqual(instruction["ownerJarSha256"], dependencies[1])
            loc = instruction["location"]
            raw = (root / "old/app/Real.class").read_bytes()
            self.assertIsNone(runtime_jar.member_at_code_index(raw, "prepare", "()I", loc["codeIndex"],
                              code_sha256=loc["methodCodeSha256"], pool_sha256="different pool"))
            # A changed runtime may appear deeper in a stack whose throwing instruction belongs to the client.
            for attempt in result["sides"]["new"]["trials"][0]["beforeEntry"]:
                attempt["rootThrow"]["frames"].append({"entry": "dep.Number#dispatch()V", "classpathIndex": 1,
                                                       "jarSha256": dependencies[1], "artifact": "upgrade"})
            compared = upgrade_replay.compare_before_entry(result["sides"], result["cases"])
            self.assertNotIn("changedRuntimeCause", compared[0])

    @cost("tool")
    def test_old_loaded_type_is_absent_on_the_new_jvm_and_a_string_is_not_a_type_reference(self):
        home = runtime_jdk.home("21")
        if not home:
            self.skipTest("requires JDK 21")
        jdk = Path(home)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            method = "public static int value() { return 7; }"
            prepared, dependencies = self.prepared_pair(root, jdk, "public static int call() { return dep.Number.value(); }", {
                "old": method + " public static class Gone {} public static Gone[] items() { return null; }",
                "new": method + ' public static String name() { return "dep/Number$Gone"; }'})
            for side, expected in (("old", True), ("new", False)):
                data = (root / side / "dep/Number.class").read_bytes()
                refs = runtime_jar.type_references(data, "dep/Number$Gone")
                kinds = refs["kinds"]
                self.assertEqual(refs["methods"], ["items()[Ldep/Number$Gone;"] if expected else [])
                self.assertEqual("method declaration" in kinds, expected)
                self.assertEqual(bool(kinds), expected)
            probe = root / "UpgradeProbe.java"
            probe.write_text('public class UpgradeProbe { public static String observe(String[] args) { '
                             'return dep.Number.Gone.class.getSimpleName() + "/" + app.Real.call(); } }')
            spec = root / "scope.json"
            spec.write_text(json.dumps({"entry": "app.Real#call()I", "observer": "return", "basis": "fixture",
                "probeClass": "UpgradeProbe", "cases": [{"args": [], "expected": {"return": "Gone/7"}}]}))
            report = upgrade_replay.evaluate(spec, *prepared, probe, jdk, dependencies, SECONDS)
            self.assertEqual(report["status"], "open")
            row = report["beforeEntryComparison"][0]
            self.assertIn("missingClass", row, report.get("missingClassEvidence"))
            self.assertEqual(row["missingClass"]["relationship"], "old upgraded artifact supplied the missing class")
            evidence = report["missingClassEvidence"]["dep.Number$Gone"]
            self.assertEqual(evidence["old"]["lookup"]["jarSha256"], dependencies[0])
            self.assertEqual(evidence["new"]["lookup"], {"outcome": "missing"})
            self.assertEqual(evidence["new"]["providers"], [])

    def test_observations_require_the_original_caller_and_preserve_utf16_and_null(self):
        client, library = Path("/original/client.jar"), Path("/original/library.jar")
        entry = "app.Client#read()Ljava/lang/String;"
        origins = "[Loaded app.Client from file:/original/client.jar]\n[0.01s][info][class,load] dep.Reader source: file:/original/library.jar\n"
        padded = "[0.108s][info   ][class,load ] app.Client source: file:/original/client.jar\n"
        self.assertEqual(upgrade_replay.class_origins(padded), {"app.Client": {client}})
        self.assertEqual(upgrade_replay.class_origins(padded.replace("class,load ", "class,unload ")), {})
        value = "\ud800\0"
        raw = base64.b64encode(value.encode("utf-16-be", "surrogatepass")).decode()
        self.assertEqual(upgrade_replay.parse_output(origins + "UPGRADE-OBSERVATION return " + raw,
                                                     entry, client, library), ({"return": value}, ["dep.Reader"]))
        self.assertEqual(upgrade_replay.parse_output(origins + "UPGRADE-OBSERVATION return -", entry, client, library)[0],
                         {"return": None})
        with self.assertRaisesRegex(ValueError, "bound entry provider"):
            upgrade_replay.parse_output(origins.replace("client.jar", "shadow.jar"), entry, client, library)
        failed = origins + "UPGRADE-OBSERVATION throw java.lang.IllegalStateException\n"
        with self.assertRaisesRegex(ValueError, "outside"):
            upgrade_replay.parse_output(failed, entry, client, library)
        with self.assertRaisesRegex(ValueError, "outside"):
            upgrade_replay.parse_output(failed + "UPGRADE-FRAME app.Client#read", entry, client, library)

    def test_driver_message_from_application_code_cannot_diagnose_a_jdk_connection_failure(self):
        self.assertEqual(upgrade_replay.exception_types("app.Failure", ["app.Failure", "java.lang.ClassNotFoundException"]), "app.Failure")
        self.assertEqual(upgrade_replay.exception_types("app.Failure", ["app.Failure", "java.sql.SQLException"]),
                         "app.Failure,java.sql.SQLException")
        expected = {"return": "row"}
        failed = {"causes": ["java.sql.SQLException"], "lastCauseMessage": "No suitable driver found for jdbc:sample:test",
                  "throwLocation": {"entry": "app.Store#getConnection()V"}}
        old = {"qualifiedMethodEntries": 2, "observations": [expected, expected], "loadedUpgradeOnEachReplay": True}
        new = {"repeatableBeforeEntry": True, "beforeEntry": [failed, failed]}
        report = {"cases": [{"expected": expected}], "beforeEntryComparison": [{"input": 0}],
                  "sides": {"old": {"trials": [old]}, "new": {"trials": [new]}}}
        upgrade_jdbc.diagnose(report, {}, {}, 8, None, None, None, {}, 0)
        self.assertNotIn("jdbcDriverEvidence", report)


if __name__ == "__main__":
    unittest.main()
