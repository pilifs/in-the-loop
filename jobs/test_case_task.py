#!/usr/bin/env python3
"""The task template's step (jobs/case_task.py): what it decides for a case, shown on a made-up project.

The unit tests are the decisions as functions. The tool-tier ones run whole steps: a bare mirror made here, whose
pins no branch reaches; a stand-in for Maven that writes the reports and the jar a build would; and this machine's
own JDK for the agent that preloads Byte Buddy's, with a made-up `byte-buddy-agent` jar on the class path.

    python3 jobs/test_case_task.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import case_task  # noqa: E402
import template  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

JDKS = [j for j in template.machine_jdks() if j["feature"] >= 17 and j.get("implementor") == "Eclipse Adoptium"]

# What both stand-ins report of a class: each @Test of its file ran as `t`, and all failed where the file says FAILS. A
# line `// LACKS method trace` has that one method fail with that trace, under its own name.
REPORT = r'''
def report(folder, name):
    source = Path("src/test/java") / (name.replace(".", "/") + ".java")
    text = source.read_text() if source.is_file() else ""
    if "// NO TESTS RAN" in text:
        return False
    lacks = re.findall(r"// LACKS (\w+) (.+)", text)
    fails, cases = "FAILS" in text, []
    for n in range(text.count("@Test")):
        method, trace = lacks[n] if n < len(lacks) else ("t", None)
        cases.append(f'<testcase classname="{name}" name="{method}">' + (f"<failure>{trace}</failure>" if trace else "<failure/>" if fails else "") + "</testcase>")
    if cases:
        Path(folder, f"TEST-{name}.xml").write_text(f'<testsuite tests="{len(cases)}" failures="{len(lacks) or int(fails)}" errors="0" skipped="0">' + "".join(cases) + "</testsuite>")
    return "lacks" if lacks else fails and "fails"
'''
# A stand-in for Maven: it "runs" each class of -Dtest by counting the @Test of its file in the tree, writes a
# Surefire report for a class that has one, and packs a jar whose class is the main source's bytes.
MVN = r'''#!/usr/bin/env python3
import hashlib, json, os, re, sys, zipfile
from pathlib import Path
''' + REPORT + r'''
args = sys.argv[1:]
for option in args:
    if option.startswith("-Doutput="):
        Path(option.split("=", 1)[1]).write_text("requested report")
if any(a.endswith(":copy-dependencies") for a in args):      # the declared dependencies of an exact-sources build: one made-up jar each
    to = Path(next(a[len("-DoutputDirectory="):] for a in args if a.startswith("-DoutputDirectory=")))
    for artifact, version in re.findall(r"<artifactId>([^<]+)</artifactId><version>([^<]+)</version></dependency>", Path("pom.xml").read_text()):
        with zipfile.ZipFile(to / f"{artifact}-{version}.jar", "w") as jar:
            jar.writestr(zipfile.ZipInfo("dep/D.class", (2026, 12, 3, 0, 0, 0)), artifact)
    sys.exit(0)
with open(os.environ["STANDIN_LOG"], "a") as log:
    log.write(json.dumps({"args": args, "cwd": os.getcwd(), "options": os.environ.get("JDK_JAVA_OPTIONS"), "java": os.environ.get("JAVA_HOME"),
                          "toolchains": Path(args[args.index("--toolchains") + 1]).read_text(),
                          "resources": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path("src/test/resources").rglob("*")) if p.is_file()}}) + "\n")
selected = next((a[len("-Dtest="):] for a in args if a.startswith("-Dtest=")), "")
Path("target/surefire-reports").mkdir(parents=True, exist_ok=True)
for name in [c for c in selected.split(",") if c and not c.endswith("$*")]:
    if report("target/surefire-reports", name) == "lacks" and "-Dmaven.test.failure.ignore=true" not in args:
        sys.exit(1)      # as Maven does: a module whose tests failed is not packed
with zipfile.ZipFile("target/app-1.0.jar", "w") as jar:
    jar.writestr(zipfile.ZipInfo("META-INF/MANIFEST.MF", (2026, 12, 3, 0, 0, int(os.environ.get("STANDIN_SECOND", "0")))), "Manifest-Version: 1.0\n")
    jar.writestr(zipfile.ZipInfo("g/A.class", (2026, 12, 3, 0, 0, int(os.environ.get("STANDIN_SECOND", "0")))), Path("src/main/java/g/A.java").read_bytes())
if "dependency:build-classpath" in args:
    Path("target/itl-runtime-classpath.txt").write_text(str(Path.home() / ".m2/repository/g/dep/1/dep-1.jar") + "\n")
sys.exit(1 if any("FAILS" in p.read_text() for p in Path("src/main/java").rglob("*.java")) else 0)
'''
# A stand-in for Gradle, as the launcher of a made-up distribution: it "runs" each class of --tests the way the
# Maven stand-in does, packs the jar when :jar is asked for, and ends in failure when a test failed, as Gradle does.
GRADLE = r'''#!/usr/bin/env python3
import hashlib, json, os, re, sys, urllib.request, zipfile
from pathlib import Path
''' + REPORT + r'''
args = sys.argv[1:]
home = Path(os.environ["GRADLE_USER_HOME"])
# What the build's own JVM does with the agent it was started with: a task of the build opens each address the
# agent stands for, and is answered from loopback. (The real agent is shown on a JVM in a test of its own.)
fetched, given = {}, re.search(r"-javaagent:\S+/itl-prepared\.jar=(\S+)", os.environ.get("JDK_JAVA_OPTIONS") or "")
for line in Path(given.group(1)).read_text().splitlines() if given else []:
    address, where = line.split("\t")
    if address != "log":
        fetched[address] = hashlib.sha256(urllib.request.urlopen(where).read()).hexdigest()
if any(a.endswith(":itlRuntimeClasspath") for a in args) and not os.environ.get("STANDIN_NO_RUNTIME"):
    Path("core/build/libs").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile("core/build/libs/core-1.0.jar", "w") as jar:
        jar.writestr(zipfile.ZipInfo("g/Core.class", (2026, 12, 3, 0, 0, 0)), b"the sibling's class")
    (home / "dep-2.0.jar").write_bytes(b"a dependency")
    out = Path(os.environ["ITL_RUNTIME_OUT"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "_.txt").write_text(f"project\t:core\t{Path('core/build/libs/core-1.0.jar').resolve()}\nmodule\tg.dep:dep:2.0\t{home / 'dep-2.0.jar'}\n")
with open(os.environ["STANDIN_LOG"], "a") as log:
    log.write(json.dumps({"args": args, "cwd": os.getcwd(), "home": str(home), "homeSeenBefore": (home / "seen").is_file(), "launcher": sys.argv[0], "fetched": fetched,
                          "jdks": sorted(k for k in os.environ if k.startswith("JDK") and k[3:].isdigit() or k.startswith("JAVA") and k.endswith("_HOME") and k != "JAVA_HOME")}) + "\n")
(home / "seen").write_text("a lookup\n")
failed = False
Path("build/test-results/test").mkdir(parents=True, exist_ok=True)
for name in [args[i + 1] for i, a in enumerate(args) if a == "--tests"]:
    failed = bool(report("build/test-results/test", name)) or failed
if any(a.endswith(":jar") for a in args):      # with --continue a task that failed does not stop the others
    Path("build/libs").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile("build/libs/app-1.0.jar", "w") as jar:
        jar.writestr(zipfile.ZipInfo("g/A.class", (2026, 12, 3, 0, 0, 0)), Path("src/main/java/g/A.java").read_bytes())
    with zipfile.ZipFile("build/libs/app-1.0-test.jar", "w") as jar:
        jar.writestr(zipfile.ZipInfo("g/ATest.class", (2026, 12, 3, 0, 0, 0)), b"a test's class")
sys.exit(1 if failed else 0)
'''
POM = """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion>
<parent><groupId>g</groupId><artifactId>gone-parent</artifactId><version>1.0.5-SNAPSHOT</version></parent>
<artifactId>app</artifactId><version>1.0.5-SNAPSHOT</version>
<properties><javac.target.version>17</javac.target.version><version.dep>2.0.1</version.dep></properties>
<dependencies>
 <dependency><groupId>g.dep</groupId><artifactId>stated</artifactId><version>${version.dep}</version></dependency>
 <dependency><groupId>g.dep</groupId><artifactId>from-the-parent</artifactId></dependency>
 <dependency><groupId>g.dep</groupId><artifactId>sibling</artifactId><version>${project.version}</version></dependency>
 <dependency><groupId>g.dep</groupId><artifactId>for-tests</artifactId><version>1</version><scope>test</scope></dependency>
</dependencies></project>
"""


class TheDecisions(unittest.TestCase):
    def test_maven_executes_the_distribution_pinned_for_each_side(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            by_side = {}
            for side, version in (("fix", "3.10.0"), ("parent", "3.9.16")):
                name = "apache-maven-" + version
                relative = Path("downloads") / name / (name + "-bin.zip")
                archive = root / "view" / relative
                archive.parent.mkdir(parents=True)
                with zipfile.ZipFile(archive, "w") as z:
                    z.writestr(name + "/bin/mvn", "distribution " + version)
                    z.writestr(f"{name}/lib/maven-core-{version}.jar", b"stand-in")
                by_side[side] = {"archive": str(relative), "version": version}
            for side, pin in by_side.items():
                work = root / side
                work.mkdir()
                home = case_task.maven_home({"mavenBySide": by_side}, side, root / "view", root / "scratch", work)
                self.assertEqual((home / "bin/mvn").read_text(), "distribution " + pin["version"])
                self.assertTrue(os.access(home / "bin/mvn", os.X_OK))
                self.assertEqual(case_task.maven_home({"mavenBySide": by_side}, side, root / "view", root / "scratch", work), home)
            self.assertEqual(case_task.maven_home({"maven": str(root)}, "parent", None, root, root), root)

    def test_a_landed_test_class_is_a_changed_test_file_that_exists_at_the_fix(self):
        """VF-097 item 10: Avro #3822 renamed a dormant class away, and the parent's copy of the old name was taken
        for a landed class and run."""
        changed = ["src/test/java/g/ATest.java", "src/test/java/g/OldTest.java", "m/src/test/java/g/NewTests.java", "lucene/core/src/test/org/x/TestY.java",
                   "src/test/java/g/Helper.java", "src/main/java/g/A.java", "src/test/resources/x.json"]
        at_fix = set(changed) - {"src/test/java/g/OldTest.java"}
        self.assertEqual(case_task.landed(changed, at_fix), ["src/test/java/g/ATest.java", "m/src/test/java/g/NewTests.java", "lucene/core/src/test/org/x/TestY.java"])
        self.assertEqual([case_task.test_class(f) for f in changed[:5]],
                         [(".", "g.ATest"), (".", "g.OldTest"), ("m", "g.NewTests"), ("lucene/core", "org.x.TestY"), None])
        self.assertEqual(case_task.modules_of(["src/main/java/g/A.java", "m/src/main/java/h/B.java", "lucene/core/src/java/org/x/Y.java", "m/src/test/java/h/BTest.java"]),
                         ([".", "lucene/core", "m"], ["g/A", "h/B", "org/x/Y"]))

    def test_a_projects_own_source_layout_is_read_from_its_profile(self):
        """Guava #8921 changed guava/src/.../Throwables.java and its android/ copy: by the default layout the landing
        changed no production file at all."""
        changed = ["guava/src/com/google/common/base/Throwables.java", "android/guava/src/com/google/common/base/Throwables.java",
                   "guava-tests/test/com/google/common/base/ThrowablesTest.java", "guava-tests/test/com/google/common/base/Helper.java"]
        self.assertEqual((case_task.modules_of(changed), case_task.landed(changed, set(changed))), (([], []), []))
        self.addCleanup(case_task.use_layout, None)
        case_task.use_layout(template.profile_of("google/guava")["layout"])
        self.assertEqual(case_task.modules_of(changed), (["guava"], ["com/google/common/base/Throwables"]))
        self.assertEqual([case_task.test_class(f) for f in case_task.landed(changed, set(changed))], [("guava-tests", "com.google.common.base.ThrowablesTest")])
        case_task.use_layout(None)
        self.assertEqual(case_task.modules_of(["m/src/main/java/g/A.java"]), (["m"], ["g/A"]))
        # A module the landing changed by a packed resource alone is a changed module for the jars a step keeps and
        # the runtime scopes it records (Tika #3543: tika-core, by its MIME registry), and no production class.
        tika = ["CHANGES.txt", "tika-core/src/main/resources/org/apache/tika/mime/tika-mimetypes.xml", "tika-core/src/test/java/org/apache/tika/mime/MimeTypesReaderTest.java",
                "tika-parsers/m/tika-parser-pkg-module/src/main/java/org/apache/tika/parser/pkg/ZipParser.java", "x/src/test/resources/fixture.zip"]
        self.assertEqual(case_task.modules_of(tika), (["tika-parsers/m/tika-parser-pkg-module"], ["org/apache/tika/parser/pkg/ZipParser"]))
        self.assertEqual(case_task.modules_of(tika, resources=True), (["tika-core", "tika-parsers/m/tika-parser-pkg-module"], ["org/apache/tika/parser/pkg/ZipParser"]))

    def test_the_parent_side_is_build_only_by_itself_where_it_has_no_landed_class_or_its_copies_run_nothing(self):
        """VF-097 item 10: jackson-core #1636 and Avro #3822 were given CASE_PARENT_TESTS=none by hand."""
        files = ["src/test/java/g/NewTest.java"]
        self.assertEqual(case_task.parent_side("parent", files, [], 0)["why"], "absent")
        self.assertEqual(case_task.parent_side("parent", [], [], 0)["said"], "the landing changed no test class")
        self.assertEqual(case_task.parent_side("parent", files, [(".", "g.NewTest")], 0),
                         {"mode": "build-only", "why": "ran-nothing", "said": "the parent's copies of the landed test classes ran no test"})
        self.assertEqual(case_task.parent_side("parent", files, [(".", "g.NewTest")], 3), {"mode": "tests", "ran": 3})
        self.assertIsNone(case_task.parent_side("fix", files, [(".", "g.NewTest")], 0))

    def test_an_abstract_landed_class_is_run_through_its_concrete_subclasses_and_one_the_tree_lacks_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            for name, text in (("BaseTest", "abstract class BaseTest {}"), ("MiddleTest", "abstract class MiddleTest extends BaseTest {}"),
                               ("OneTest", "class OneTest extends MiddleTest { @Test void t() {} }"), ("TwoTest", "class TwoTest extends g.BaseTest {}"),
                               ("PlainTest", "class PlainTest {}")):
                (tree / "src/test/java/g").mkdir(parents=True, exist_ok=True)
                (tree / f"src/test/java/g/{name}.java").write_text(text)
            files = ["src/test/java/g/BaseTest.java", "src/test/java/g/PlainTest.java", "src/test/java/g/GoneTest.java"]
            chosen, absent = case_task.plan(tree, files)
            self.assertEqual((sorted(chosen), absent), ([(".", "g.OneTest"), (".", "g.PlainTest"), (".", "g.TwoTest")], ["g.GoneTest"]))
            self.assertEqual(case_task.plan(tree, files, skip=["g.OneTest"])[0].count((".", "g.OneTest")), 0)
            # A case whose landing changed no test names the classes itself.

    def test_integration_markers_and_surefire_excluded_groups_are_filtered_unless_failsafe_or_explicit(self):
        """A Surefire `<excludes>` pattern is not: the step's -Dtest overrides it, and Surefire runs the class."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "pom.xml").write_text(
                "<project><build><plugins><plugin>"
                "<artifactId>maven-surefire-plugin</artifactId>"
                "<configuration><excludes><exclude>**/*IntegrationTests.java</exclude></excludes>"
                "<excludedGroups>slow-it</excludedGroups></configuration>"
                "</plugin></plugins></build></project>\n"
            )
            (tree / "src/test/java/g").mkdir(parents=True)
            (tree / "src/test/java/g/UnitTests.java").write_text("package g; class UnitTests { @Test void ok() {} }\n")
            (tree / "src/test/java/g/SpringItTests.java").write_text("package g; @SpringIntegrationTest class SpringItTests { @Test void it() {} }\n")
            (tree / "src/test/java/g/TaggedTests.java").write_text('package g; @Tag("integration-test") class TaggedTests { @Test void it() {} }\n')
            (tree / "src/test/java/g/SlowTests.java").write_text('package g; @Tag("slow-it") class SlowTests { @Test void it() {} }\n')
            (tree / "src/test/java/g/FooIntegrationTests.java").write_text("package g; class FooIntegrationTests { @Test void it() {} }\n")
            (tree / "src/test/java/g/CommentedTests.java").write_text("// @SpringIntegrationTest\npackage g; class CommentedTests { @Test void ok() {} }\n")
            (tree / "src/test/java/g/BaseTests.java").write_text("package g; abstract class BaseTests {}\n")
            (tree / "src/test/java/g/SubUnitTests.java").write_text("package g; class SubUnitTests extends BaseTests { @Test void ok() {} }\n")
            (tree / "src/test/java/g/SubIntegrationTests.java").write_text("package g; class SubIntegrationTests extends BaseTests { @Test void it() {} }\n")
            files = [
                "src/test/java/g/UnitTests.java",
                "src/test/java/g/SpringItTests.java",
                "src/test/java/g/TaggedTests.java",
                "src/test/java/g/SlowTests.java",
                "src/test/java/g/FooIntegrationTests.java",
                "src/test/java/g/CommentedTests.java",
                "src/test/java/g/BaseTests.java",
            ]
            skipped = []
            chosen, absent = case_task.plan(tree, files, skipped_integration=skipped)
            self.assertEqual(absent, [])
            self.assertEqual(sorted(chosen), [(".", "g.CommentedTests"), (".", "g.FooIntegrationTests"), (".", "g.SubIntegrationTests"),
                                              (".", "g.SubUnitTests"), (".", "g.UnitTests")])
            skipped_by_cls = {r["class"]: r["marker"] for r in skipped}
            self.assertEqual(skipped_by_cls, {
                "g.SpringItTests": "@SpringIntegrationTest",
                "g.TaggedTests": '@Tag("integration-test")',
                "g.SlowTests": "surefire-excluded-group:slow-it",
            })
            # With failsafe / include_integration=True, all integration tests are kept.
            all_chosen, _ = case_task.plan(tree, files, include_integration=True)
            self.assertIn((".", "g.SpringItTests"), all_chosen)
            self.assertIn((".", "g.SlowTests"), all_chosen)
            self.assertIn((".", "g.TaggedTests"), all_chosen)
            # Explicit tests always bypass integration filtering.
            explicit_chosen, _ = case_task.plan(tree, files, explicit=[".:g.FooIntegrationTests"])
            self.assertEqual(explicit_chosen, [(".", "g.FooIntegrationTests")])
            self.assertEqual(case_task.plan(tree, [], explicit=["guava-tests:com.x.YTest", "ZTest"]), ([("guava-tests", "com.x.YTest"), (".", "ZTest")], []))

    def test_a_profiles_setting_is_applied_where_the_tree_meets_its_condition_and_each_says_what_became_of_it(self):
        """VF-097 item 11: Log4j 2 #4245 needs its two java9 modules named, and the later pins have no such modules."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "log4j-api-java9").mkdir()
            (tree / "log4j-api-java9/pom.xml").write_text("<project/>")
            settings = [{"id": "skip", "set": {"mavenFlags": ["-Dxml.skip=true"], "env": {"A": "1"}}},
                        {"id": "java9", "set": {"alsoModules": ["log4j-api-java9"], "mavenFlags": ["-Dmore"]}, "when": {"pathExists": ["log4j-api-java9/pom.xml"]}},
                        {"id": "later", "set": {"alsoModules": ["never"], "gradleTmp": "project"}, "when": {"pathExists": ["log4j-core-java9/pom.xml"]}},
                        {"id": "generated", "set": {"prepare": [["{java}", "Gen.java"]]}, "when": {"pathAbsent": ["log4j-api-java9"]}}]
            values, said = case_task.settled(settings, tree)
            self.assertEqual(values, {"mavenFlags": ["-Dxml.skip=true", "-Dmore"], "env": {"A": "1"}, "alsoModules": ["log4j-api-java9"]})
            self.assertEqual(said, [{"id": "skip", "applied": True}, {"id": "java9", "applied": True},
                                    {"id": "later", "applied": False, "why": "the tree has no log4j-core-java9/pom.xml"},
                                    {"id": "generated", "applied": False, "why": "the tree has log4j-api-java9"}])

    def test_a_setting_that_is_a_prepared_files_alternative_applies_only_to_a_step_without_the_file(self):
        """VF-097 item 15: leaving Caffeine's download out stays a recorded alternative to answering it."""
        skip = {"id": "skip", "set": {"gradleFlags": ["-x", "download"]}, "when": {"withoutPrepared": ["the-jar"]}}
        tree = Path(tempfile.mkdtemp(prefix="case-task-test-"))
        self.addCleanup(shutil.rmtree, tree, True)
        self.assertEqual(case_task.settled([skip], tree, {"the-jar"}), ({}, [{"id": "skip", "applied": False, "why": "the step is given the prepared file the-jar, and this is its alternative"}]))
        self.assertEqual(case_task.settled([skip], tree), ({"gradleFlags": ["-x", "download"]}, [{"id": "skip", "applied": True}]))

    def test_a_projects_test_classes_need_not_be_java_files_named_as_surefire_takes_them(self):
        """Micronaut Core #14581's landed regression was two Spock specifications, which a pattern over Java files
        named *Test does not see: its setup named them by hand (fast-follow-10 J9)."""
        spec = "inject-java/src/test/groovy/io/m/ConfigurationMetadataSpec.groovy"
        self.assertIsNone(case_task.test_class(spec))
        case_task.use_layout({"main": r"^(?:(.*)/)?src/main/java/(.+)\.java$", "test": r"^(?:(.*)/)?src/test/(?:java|groovy)/(.+)\.(?:java|groovy)$",
                              "names": r"^(Test\w*|\w*Tests?|\w*TestCase|\w*Spec)$"})
        self.addCleanup(case_task.use_layout, None)
        self.assertEqual(case_task.test_class(spec), ("inject-java", "io.m.ConfigurationMetadataSpec"))
        self.assertEqual(case_task.test_class("core/src/test/java/io/m/ATest.java"), ("core", "io.m.ATest"))
        self.assertIsNone(case_task.test_class("core/src/test/groovy/io/m/Helper.groovy"))
        self.assertEqual(case_task.modules_of(["core-processor/src/main/java/io/m/Builder.java", spec]), (["core-processor"], ["io/m/Builder"]))
        # An abstract specification is run through its concrete subclasses, found among the files of its own kind.
        tree = Path(tempfile.mkdtemp(prefix="case-task-test-"))
        self.addCleanup(shutil.rmtree, tree, True)
        for name, text in (("AbstractSpec", "abstract class AbstractSpec extends Specification {}"), ("RealSpec", "class RealSpec extends AbstractSpec {}")):
            (tree / "m/src/test/groovy/g").mkdir(parents=True, exist_ok=True)
            (tree / f"m/src/test/groovy/g/{name}.groovy").write_text(text)
        self.assertEqual(case_task.plan(tree, ["m/src/test/groovy/g/AbstractSpec.groovy"]), ([("m", "g.RealSpec")], []))
        case_task.use_layout(None)
        self.assertIsNone(case_task.test_class(spec))

    def test_a_gradle_project_is_named_as_its_builds_profile_says_and_as_its_folder_otherwise(self):
        """Micronaut Core: `useStandardizedProjectNames`, so ':inject-java:test' was refused (fast-follow-10 J13)."""
        named = {"name": "micronaut-{folder}", "plainPrefixes": ["test-", "benchmarks"]}
        self.assertEqual([case_task.gradle_project(m, named) for m in ("inject-java", "test-suite", "benchmarks", ".")], [":micronaut-inject-java", ":test-suite", ":benchmarks", ""])
        self.assertEqual((case_task.gradle_project("module/spring-boot-r2dbc"), case_task.gradle_project("core", "x-{folder}")), (":module:spring-boot-r2dbc", ":x-core"))

    def test_a_modules_runtime_scope_is_read_as_siblings_modules_and_files_each_with_its_digest(self):
        """A caller's class path was written by hand and left out a jar the bundle held (Tika #3543), or lacked the
        sibling module's jar (Caffeine #2010): the build's own resolved scope names both."""
        work = Path(tempfile.mkdtemp(prefix="case-task-test-"))
        self.addCleanup(shutil.rmtree, work, True)
        m2, tree, keep = work / "m2", work / "tree", work / "keep"
        for path, data in ((m2 / "org/x/dep/2.0/dep-2.0.jar", b"a dependency"), (tree / "core/target/core-1.0.jar", b"the sibling's jar"), (work / "odd/loose.jar", b"a file")):
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
        keep.mkdir()
        listed = work / "classpath.txt"
        listed.write_text(os.pathsep.join(str(p) for p in (m2 / "org/x/dep/2.0/dep-2.0.jar", tree / "core/target/core-1.0.jar", work / "odd/loose.jar", tree / "api/target/classes")) + "\n")
        lines = case_task.maven_runtime(listed, tree, [m2])
        self.assertEqual([(kind, name) for kind, name, _ in lines], [("module", "org.x:dep:2.0"), ("project", "core"), ("file", ""), ("project", "api")])
        rows = case_task.runtime_rows(lines, keep)
        sha = lambda data: hashlib.sha256(data).hexdigest()      # noqa: E731
        self.assertEqual(rows[:3], [{"kind": "module", "coordinates": "org.x:dep:2.0", "file": "dep-2.0.jar", "sha256": sha(b"a dependency")},
                                    {"kind": "project", "project": "core", "jar": "core-1.0.jar", "sha256": sha(b"the sibling's jar")},
                                    {"kind": "file", "file": "loose.jar", "sha256": sha(b"a file")}])
        self.assertEqual(rows[3], {"kind": "project", "project": "api", "path": "classes", "unpacked": True})
        self.assertEqual([p.name for p in keep.glob("*.jar")], ["core-1.0.jar"])
        self.assertEqual((keep / "runtime" / rows[2]["sha256"]).read_bytes(), b"a file")
        written = work / "_core.txt"
        written.write_text(f"project\t:core\t{tree / 'core/target/core-1.0.jar'}\nmodule\torg.x:dep:2.0\t{m2 / 'org/x/dep/2.0/dep-2.0.jar'}\n")
        self.assertEqual([(kind, name) for kind, name, _ in case_task.gradle_runtime(written)], [("project", ":core"), ("module", "org.x:dep:2.0")])

    def test_a_spec_that_is_not_the_one_its_operation_describes_is_told_by_its_digest(self):
        """Micronaut Core #14581's resolution ran a spec of folder names under the key of one of project names, and
        its receipt named a digest nothing had compared (fast-follow-10 J19, J20)."""
        work = Path(tempfile.mkdtemp(prefix="case-task-test-"))
        self.addCleanup(shutil.rmtree, work, True)
        spec = {"schema": case_task.SPEC, "case": "m-1", "settings": []}
        digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
        (work / "verification/readiness").mkdir(parents=True)
        key = "ab" * 32
        (work / f"verification/readiness/{key}.json").write_text(json.dumps({"describes": {"spec": {"path": "cases/m-1.json", "sha256": digest}}}))
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(work)
        with unittest.mock.patch.dict(os.environ, {"ITL_READINESS_KEY": key}):
            self.assertIsNone(case_task.another_spec("cases/m-1.json", spec))
            said = case_task.another_spec("cases/m-1.json", {**spec, "settings": [{"id": "changed-since"}]})
            self.assertRegex(said, r"the spec at cases/m-1.json \([0-9a-f]{12}\) is not the one the operation abababababab describes \(" + digest[:12])
            self.assertIsNone(case_task.another_spec("cases/another.json", {**spec, "case": "other"}))      # not the file the operation names: nothing is claimed
        with unittest.mock.patch.dict(os.environ, {"ITL_READINESS_KEY": ""}):
            self.assertIsNone(case_task.another_spec("cases/m-1.json", {**spec, "settings": [1]}))

    def test_a_jdk_is_offered_to_maven_as_the_version_it_is_and_as_another_only_by_an_alias_of_the_spec(self):
        """VF-097 item 13: a setup's toolchains.xml offered Temurin 25 as the 27 Guava's build selects."""
        homes = {"jdk-17": Path("/jdks/17"), "jdk-25": Path("/jdks/25")}
        releases = {"jdk-17": {"feature": 17}, "jdk-25": {"feature": 25}}
        offered = lambda text: sorted(__import__("re").findall(r"<version>(\d+)</version>.*?<jdkHome>([^<]+)</jdkHome>", text))      # noqa: E731
        self.assertEqual(offered(case_task.toolchains_xml(homes, releases, [])), [("17", "/jdks/17"), ("25", "/jdks/25")])
        aliased = case_task.toolchains_xml(homes, releases, [{"offeredAs": 27, "jdk": "jdk-25", "judgment": 8}, {"offeredAs": 9, "jdk": "not-in-the-spec"}])
        self.assertEqual(offered(aliased), [("17", "/jdks/17"), ("25", "/jdks/25"), ("27", "/jdks/25")])

    def test_a_pom_is_read_for_its_own_coordinates_and_the_dependencies_it_can_state_a_version_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pom.xml").write_text(POM)
            pom = case_task.pom_of(Path(tmp) / "pom.xml")
        self.assertEqual((pom["groupId"], pom["artifactId"], pom["version"], pom["parent"]["artifactId"]), ("g", "app", "1.0.5-SNAPSHOT", "gone-parent"))
        self.assertEqual([(d["artifactId"], d["version"]) for d in pom["dependencies"]], [("stated", "2.0.1"), ("from-the-parent", ""), ("sibling", "1.0.5-SNAPSHOT")])
        self.assertEqual(pom["properties"]["javac.target.version"], "17")

    def test_maven_reactor_filtering_skips_standalone_subprojects_and_keeps_root_in_pl(self):
        """Jackson Core #1775: a standalone jmh/pom.xml not listed in root pom.xml's <modules> must not be
        passed to Maven -pl; when both root `.` and a real reactor module change, `.` stays in -pl."""
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "pom.xml").write_text(
                '<project xmlns="http://maven.apache.org/POM/4.0.0">\n'
                '  <modules>\n'
                '    <!-- <module>commented-out</module> -->\n'
                '    <module>core</module>\n'
                '  </modules>\n'
                '  <profiles>\n'
                '    <profile><id>bench</id><modules><module>jmh</module></modules></profile>\n'
                '    <profile><id>default-extra</id><activation><activeByDefault>true</activeByDefault></activation>'
                '<modules><module>extra</module></modules></profile>\n'
                '  </profiles>\n'
                '</project>\n'
            )
            for mod in ("core", "extra", "jmh", "commented-out"):
                (tree / mod).mkdir()
                (tree / mod / "pom.xml").write_text("<project/>\n")
            self.assertEqual(case_task.maven_reactor_modules(tree), {".", "core", "extra"})
            main_m, chosen, ignored = case_task.filter_reactor_modules(
                tree,
                [".", "core", "jmh", "commented-out"],
                [("core", "a.CoreTest"), ("jmh", "a.BenchTest")],
            )
            self.assertEqual(main_m, [".", "core"])
            self.assertEqual(chosen, [("core", "a.CoreTest")])
            self.assertEqual(ignored, ["commented-out", "jmh"])
            # Explicit jarModules/tests overrides are preserved untouched.
            over_m, over_c, over_ign = case_task.filter_reactor_modules(
                tree, ["jmh"], [("jmh", "a.BenchTest")], explicit_jars=True, explicit_tests=True,
            )
            self.assertEqual((over_m, over_c, over_ign), (["jmh"], [("jmh", "a.BenchTest")], []))
        self.assertEqual(case_task.maven_pl_modules(["."], ["."]), [])
        self.assertEqual(case_task.maven_pl_modules([".", "core"], ["core"]), [".", "core"])
        self.assertEqual(case_task.maven_pl_modules(["core"], ["extra"]), ["core", "extra"])

    def test_gradle_cache_flags_omits_configuration_cache_flag_before_gradle_6_6(self):
        """JSON-java #1078: Gradle < 6.6 rejects --no-configuration-cache."""
        self.assertEqual(case_task.gradle_cache_flags("6.3"), [])
        self.assertEqual(case_task.gradle_cache_flags("6.5.1"), [])
        self.assertEqual(case_task.gradle_cache_flags("6.6"), ["--no-configuration-cache"])
        self.assertEqual(case_task.gradle_cache_flags("8.10.2"), ["--no-configuration-cache"])


@cost("tool")
@unittest.skipUnless(JDKS, "this machine holds no Temurin JDK 17 or later to compile the agent with")
class AStep(unittest.TestCase):
    """Whole steps on a made-up project: a bare mirror whose pins no branch reaches, a stand-in for Maven, a real JDK."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="case-task-test-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        work = self.dir / "work"
        self.git = lambda *args, cwd=work: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=cwd, check=True,  # noqa: E731
                                                          capture_output=True, text=True).stdout.strip()
        work.mkdir()
        self.git("init", "-q", "-b", "main")
        self.lay(work, {"pom.xml": POM, "src/main/java/g/A.java": "package g; public class A { int v = 1; }\n",
                        "src/main/resources/g/a.properties": "k=v\n",
                        "src/main/java/g/PackageVersion.java.in": "package @package@; public class PackageVersion { String v = \"@projectversion@\", a = \"@projectartifactid@\"; }\n",
                        "src/test/java/g/ATest.java": "class ATest { @Test void one() {} }\n", "src/test/java/g/OldTest.java": "class OldTest { @Test void dormant() {} }\n",
                        "src/test/java/g/EmptyTest.java": "class EmptyTest { }\n"})
        self.parent = self.commit("parent")
        fixed = {"src/main/java/g/A.java": "package g; public class A { int v = 2; }\n"}
        self.pins = {}
        for name, files, gone in (("full", {**fixed, "src/test/java/g/ATest.java": "class ATest { @Test void one() {} @Test void two() {} }\n",
                                            "src/test/java/g/NewTest.java": "class NewTest { @Test void added() {} }\n",
                                            "src/test/java/g/EmptyTest.java": "class EmptyTest { @Test void now() {} }\n"}, ["src/test/java/g/OldTest.java"]),
                                  ("added", {**fixed, "src/test/java/g/NewTest.java": "class NewTest { @Test void added() {} }\n"}, ["src/test/java/g/OldTest.java"]),
                                  ("enabled", {**fixed, "src/test/java/g/EmptyTest.java": "class EmptyTest { @Test void now() {} }\n"}, [])):
            self.git("checkout", "-q", self.parent)
            self.lay(work, files)
            for path in gone:
                (work / path).unlink()
            self.pins[name] = self.commit(name)
        self.mirror = self.dir / "mirror.git"
        self.git("clone", "-q", "--bare", str(work), str(self.mirror), cwd=self.dir)
        for name in self.pins:      # each pin fetched by its id alone, as a pin job leaves it: no branch or tag reaches it
            subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), self.pins[name]], check=True, capture_output=True)
        self.assertEqual(self.git("for-each-ref", cwd=self.mirror).count("\n"), 0)
        maven = self.dir / "maven/bin"
        maven.mkdir(parents=True)
        (maven / "mvn").write_text(MVN)
        (maven / "mvn").chmod(0o755)
        self.log = self.dir / "mvn.jsonl"
        self.jdk = sorted(JDKS, key=lambda j: j["feature"])[0]
        self.scratch = self.dir / "scratch"
        self.scratch.mkdir()

    def lay(self, work, files):
        for path, text in files.items():
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            (work / path).write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def spec(self, fix="full", **more):
        spec = {"schema": "itl-case-task/v1", "case": "app-1", "repository": "made-up/app", "mirror": str(self.mirror), "revisions": {"fix": self.pins[fix], "parent": self.parent},
                "tool": "maven", "maven": str(self.dir / "maven"), "jdk": "jdk-a", "jdks": [{"id": "jdk-a", "feature": self.jdk["feature"], "version": self.jdk["version"], "path": self.jdk["path"]}],
                "settings": [{"id": "flag", "set": {"mavenFlags": ["-Dprofile.flag=1"]}, "when": {"pathExists": ["src/main/java/g/A.java"]}},
                             {"id": "not-here", "set": {"alsoModules": ["m9"]}, "when": {"pathExists": ["m9/pom.xml"]}}], **more}
        path = self.dir / f"spec-{fix}.json"
        path.write_text(json.dumps(spec))
        return path

    def step(self, spec, name, out="out", **env):
        self.log.unlink(missing_ok=True)
        ran = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(spec), name, str(self.dir / out)], capture_output=True, text=True,
                             env={**os.environ, "ITL_READINESS_SCRATCH": str(self.scratch), "STANDIN_LOG": str(self.log), "ITL_READINESS_DOOR": "", **env})
        call = json.loads(self.log.read_text().splitlines()[-1]) if self.log.is_file() else None
        record = self.dir / out / f"tests-{name}.json"
        return ran, call, json.loads(record.read_text()) if record.is_file() else None

    @cost("tool")
    def test_the_fix_is_checked_out_by_its_id_built_and_its_landed_classes_run_with_the_agent_asked_for(self):
        """VF-097 items 5, 9, 11 and 14, at the fix."""
        ran, call, record = self.step(self.spec(), "fix")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn(f"revision={self.pins['full']}", ran.stdout)
        # The landed classes are the changed test files that exist at the fix: the deleted one is not among them.
        self.assertEqual((sorted(record["landedClasses"]), record["tests"], record["buildExit"]), (["g.ATest", "g.EmptyTest", "g.NewTest"], 4, 0))
        self.assertIn("-o", call["args"])
        self.assertIn("-Dprofile.flag=1", call["args"])
        self.assertNotIn("-pl", call["args"])
        decisions = record["decisions"]
        self.assertEqual(decisions["profile"], [{"id": "flag", "applied": True}, {"id": "not-here", "applied": False, "why": "the tree has no m9/pom.xml"}])
        self.assertEqual((decisions["checkout"], decisions["buildOn"], decisions["jdks"]["jdk-a"]["version"]), (case_task.CHECKOUT, "jdk-a", self.jdk["version"]))
        # Maven is offered the JDK as the version it is, and its forked JVMs are started with the agent of this file.
        self.assertIn(f"<version>{self.jdk['feature']}</version>", call["toolchains"])
        self.assertRegex(call["options"], r"-javaagent:\S+/itl-preload/itl-preload\.jar=\S+/preload\.log")
        self.assertEqual(decisions["agentPreload"], {"asked": True, "jvms": 0, "agents": []})      # the stand-in forks no JVM
        # The kept jar is recorded at both levels, with every entry, and with the class compiled from the changed source.
        kept = json.loads((self.dir / "out/artifacts-fix.json").read_text())["jars"][0]
        self.assertEqual((kept["name"], kept["entries"]["count"], sorted(kept["members"]), list(kept["changedClasses"])),
                         ("app-1.0.jar", 2, ["META-INF/MANIFEST.MF", "g/A.class"], ["g/A.class"]))
        self.assertEqual((self.dir / "out/classpath-fix/..txt").read_text(), "$M2/g/dep/1/dep-1.jar\n")
        # The control of the entry-level comparison, on this very jar: packed again it is the same entries, and with
        # the changed class altered it is not bound, by that class alone (VF-097 item 14).
        self.assertEqual(json.loads((self.dir / "out/artifacts-fix.json").read_text())["bindingControl"],
                         {"archive": "app-1.0.jar", "entry": "g/A.class", "repacked": "entries", "changed": None, "holds": True,
                          "differences": {"added": [], "removed": [], "changed": ["g/A.class"]}})
        # A second build of the same pin at another time is another file with the same entries: bound at that level.
        self.step(self.spec(), "fix", out="again", STANDIN_SECOND="30")
        again = json.loads((self.dir / "again/artifacts-fix.json").read_text())["jars"][0]
        import archives
        self.assertEqual((again["sha256"] != kept["sha256"], archives.bound(kept, again)), (True, "entries"))

    @cost("tool")
    def test_the_parent_runs_its_own_copies_and_is_build_only_by_itself_where_it_has_none_or_they_run_nothing(self):
        """VF-097 item 10, on three landings: one that changed a class the parent has, one that only added a class,
        one that enabled a class which runs nothing at the parent."""
        ran, call, record = self.step(self.spec("full"), "parent")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual((sorted(record["landedClasses"]), record["tests"], record["decisions"]["parentSide"], record["decisions"]["notAtThisPin"]),
                         (["g.ATest", "g.EmptyTest"], 1, {"mode": "tests", "ran": 1}, ["g.NewTest"]))
        self.assertNotIn("g.OldTest", " ".join(call["args"]))      # the class the landing deleted is not run as if the landing had meant it
        ran, call, record = self.step(self.spec("added"), "parent")
        self.assertEqual((ran.returncode, record["decisions"]["parentSide"]["mode"], record["decisions"]["parentSide"]["why"], record["tests"]), (0, "build-only", "absent", 0), ran.stdout)
        self.assertIn("-DskipTests", call["args"])
        self.assertIsNone(call["options"])      # no test JVM, so no agent
        ran, call, record = self.step(self.spec("enabled"), "parent")
        self.assertEqual((ran.returncode, record["decisions"]["parentSide"]), (0, {"mode": "build-only", "why": "ran-nothing", "said": "the parent's copies of the landed test classes ran no test"}), ran.stdout)
        self.assertTrue(json.loads((self.dir / "out/artifacts-parent.json").read_text())["jars"][0]["changedClasses"])
        # At the fix the same class must run: a fix whose landed classes ran nothing is not build-only, it fails.
        self.git("checkout", "-q", self.pins["enabled"])
        ran, _, record = self.step(self.spec("enabled", tests=[".:g.NoSuchTest"]), "fix")
        self.assertEqual((ran.returncode, record["tests"]), (1, 0), ran.stdout)

    @cost("tool")
    def test_the_landed_tests_are_laid_on_the_parent_byte_for_byte_and_a_job_keeps_nothing_of_the_build_among_its_outputs(self):
        """What an independent reading of the template against the three setups' scripts found: a test resource was
        written as text (one that is no UTF-8 stopped the step, one with CRLF was changed), and a job on the bundle,
        which has no scratch folder, left the step's tools in the folder of its outputs."""
        import hashlib
        work = self.dir / "work"
        data = bytes([0xFF, 0xFE, 0x00]) + b"line\r\nline\r\n" + bytes(range(128, 160))
        self.git("checkout", "-q", self.pins["full"])
        (work / "src/test/resources/g").mkdir(parents=True)
        (work / "src/test/resources/g/data.bin").write_bytes(data)
        self.pins["resource"] = self.commit("a landing with a test resource that is no text")
        subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), self.pins["resource"]], check=True, capture_output=True)
        ran, call, record = self.step(self.spec("resource"), "transplant", out="job", ITL_READINESS_SCRATCH="")
        self.assertEqual((ran.returncode, record["verdict"]), (0, "passes"), ran.stdout + ran.stderr)
        self.assertEqual(call["resources"], {"src/test/resources/g/data.bin": hashlib.sha256(data).hexdigest()})
        self.assertEqual(sorted(p.name for p in (self.dir / "job").iterdir()), ["reports", "tests-transplant.json"])
        # At the fix, in a job: the jar and its records, and nothing of the tools the step made for itself.
        ran, _, _ = self.step(self.spec("resource"), "fix", out="job", ITL_READINESS_SCRATCH="")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual(sorted(p.name for p in (self.dir / "job").iterdir()),
                         ["artifacts", "artifacts-fix.json", "classpath-fix", "reports", "tests-fix.json", "tests-transplant.json"])
        # In a resolution, the compiled agent stays in the scratch folder for the next round.
        self.step(self.spec("resource"), "fix", out="resolved")
        self.assertTrue((self.scratch / "itl-preload/itl-preload.jar").is_file())

    @cost("tool")
    def test_a_job_reads_back_what_the_resolution_built_and_builds_nothing_again(self):
        """The three builds of a case are its resolution's, and the archives it kept are what its job hands on."""
        spec = self.spec(effectivePom=True, activeProfiles=True, pluginReports=["src/main/resources/*/*.properties"])
        for name in ("fix", "parent", "transplant"):
            self.assertEqual(self.step(spec, name)[0].returncode, 0)
        kept = self.dir / "out/artifacts"
        records = [f"{stem}-{side}.{ext}" for side in ("fix", "parent")
                   for stem, ext in (("artifacts", "json"), ("tests", "json"), ("effective-pom", "xml"),
                                     ("active-profiles", "txt"), ("plugin-reports", "json"))] + ["tests-transplant.json"]
        self.assertCountEqual([p.name for p in (kept / "records").iterdir()], records)
        ran, call, _ = self.step(spec, "verify", out="job", ITL_READINESS_SCRATCH="", ITL_RETAINED_JARS=str(kept), ITL_RETAINED_JARS_DIGEST="d" * 64)
        self.assertEqual((ran.returncode, call), (0, None), ran.stdout + ran.stderr)
        self.assertEqual(json.loads((self.dir / "job/kept.json").read_text()), {"archives": {"fix": 1, "parent": 1}, "built": False, "tree": "d" * 64})
        for name in records:
            self.assertEqual((self.dir / "job" / name).read_bytes(), (self.dir / "out" / name).read_bytes())
        (kept / "records/active-profiles-fix.txt").unlink()
        ran, _, _ = self.step(spec, "verify", out="other", ITL_READINESS_SCRATCH="", ITL_RETAINED_JARS=str(kept))
        self.assertEqual(ran.returncode, 2)
        self.assertIn("did not retain active-profiles-fix.txt", ran.stdout)
        shutil.copyfile(kept / "fix/app-1.0.jar", kept / "parent/app-1.0.jar")      # another build in its place
        for given, said in ((str(kept), "the kept parent/app-1.0.jar is not the archive"), ("", "kept no archives on this machine")):
            ran, _, _ = self.step(self.spec(), "verify", out="other", ITL_RETAINED_JARS=given)
            self.assertEqual(ran.returncode, 2)
            self.assertIn(said, ran.stdout)
            self.assertFalse((self.dir / "other").exists())

    def pins_of(self, wrapper=False, **tests):
        """A landing on a class ATest, given as its text at the parent and at the fix. Both are fetched into the mirror."""
        pins = {}
        for side in ("parent", "fix"):
            self.git("checkout", "-q", self.parent)
            self.lay(self.dir / "work", {"src/test/java/g/ATest.java": tests[side], "src/main/java/g/A.java": f"package g; class A {{}} // {side}\n",
                                         **({"gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://x/gradle-9.9.9-bin.zip\n"} if wrapper else {})})
            pins[side] = self.commit(side)
            subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(self.dir / "work"), pins[side]], check=True, capture_output=True)
        self.pins["here"], self.parent = pins["fix"], pins["parent"]

    @cost("tool")
    def test_a_test_that_lacks_a_network_on_both_sides_is_set_aside_and_one_the_landing_changed_is_not(self):
        """VF-135. V03 of boot-v01-v10 was withheld by one of 18 tests, which asks a DNS server."""
        view = self.dir / "view"
        (view / "downloads").mkdir(parents=True)
        with zipfile.ZipFile(view / "downloads/gradle-9.9.9-bin.zip", "w") as packed:
            packed.writestr("gradle-9.9.9/bin/gradle", GRADLE)
        lacks = "\n// LACKS cloud com.mongodb.MongoException: no such name&#10;Caused by: java.net.UnknownHostException: db.example.org&#10;\n"
        old = "class ATest { @Test void cloud() { ask(); } @Test void one() {} }"
        new = "class ATest { @Test void cloud() { ask(); } @Test void one() { more(); } @Test void two() {} }"
        fails = new + "\n// LACKS cloud java.net.UnknownHostException: x&#10;\n// LACKS one org.opentest4j.AssertionFailedError: expected 1&#10;"
        import evidence
        promise = {"reports": ["reports/**/TEST-*.xml"], "min": 1, "setAside": ["tests-fix.json"]}
        for tool in ("maven", "gradle"):
            def run(step, spec, tool=tool):
                return self.step(spec, step, **({"ITL_READINESS_VIEW": str(view)} if tool == "gradle" else {}))

            def landing(parent, fix, tool=tool):
                shutil.rmtree(self.dir / "out", ignore_errors=True)
                self.pins_of(wrapper=tool == "gradle", parent=parent, fix=fix)
                return self.spec("here", tool=tool)
            with self.subTest(tool=tool):
                spec = landing(old + lacks, new + lacks)
                for step in ("fix", "parent", "transplant"):
                    ran, _, record = run(step, spec)
                    self.assertEqual((ran.returncode, record["failing"], record.get("setAside")),
                                     (0, [], [{"test": "g.ATest.cloud", "why": "needs the host db.example.org"}]), ran.stdout + ran.stderr)
                    if step != "transplant":
                        self.assertTrue(json.loads((self.dir / f"out/artifacts-{step}.json").read_text())["jars"][0]["changedClasses"])
                self.assertEqual(record["verdict"], "passes")
                # The receipt counts it neither as run nor as failed, and only while its own report says why.
                shown = evidence.tests(promise, self.dir / "out", self.log)
                self.assertEqual((shown["unmet"], shown["executed"], shown["failed"], [r["test"] for r in shown["setAside"]]), ([], 5, 0, ["g.ATest.cloud"]))
                report = self.dir / "out/reports/parent"
                report = next(report.rglob("TEST-*.xml"))
                report.write_text(report.read_text().replace("UnknownHostException", "IllegalStateException"))
                other = evidence.tests({**promise, "reports": ["reports/parent/**/TEST-*.xml"]}, self.dir / "out", self.log)
                self.assertEqual((other["failing"], other["unmet"]), (["g.ATest.cloud"], ["1 test(s) failed and 0 ended in an error"]))

                if tool == "maven":
                    continue      # what is refused does not depend on the tool
                for parent, fix, step, outcome in (
                        (old + lacks, new.replace("ask()", "ask(2)") + lacks, "fix", "needs-network fix 1 test(s)"),      # the landing changed it
                        (old, "class ATest { @Test void cloud() { ask(); } }" + lacks, "fix", "needs-network fix 1 test(s)"),      # there is no other
                        (old, new + lacks, "parent", "network-at-the-fix-alone parent"),
                        (old + "\n// NO TESTS RAN", new + lacks, "parent", "network-at-the-fix-alone parent"),
                        (old, fails, "fix", "tests-failed fix 1 of 3 test(s): g.ATest.one: org.opentest4j.AssertionFailedError: expected 1")):
                    spec = landing(parent, fix)
                    if step == "parent":
                        self.assertEqual(run("fix", spec)[0].returncode, 0)
                    ran, _, record = run(step, spec)
                    self.assertEqual(ran.returncode, 1, ran.stdout)
                    self.assertIn(f"case_task: {outcome}", ran.stdout)

    @cost("tool")
    def test_a_gradle_build_runs_from_the_views_distribution_with_a_home_of_its_own_that_a_resolution_keeps_and_a_job_does_not(self):
        """VF-097 items 3 and 4 in the step, and what the three setups' scripts did for a Gradle case: the pinned
        distribution unpacked from the view, a home of the step's own, every task asked for though one fails."""
        work = self.dir / "work"
        wrapper = {"gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://services.gradle.org/distributions/gradle-9.9.9-bin.zip\n"}
        self.git("checkout", "-q", self.parent)
        self.lay(work, {**wrapper, "src/test/java/g/ATest.java": "class ATest { @Test void one() {} } // FAILS at the parent\n"})
        parent = self.commit("a Gradle parent whose own copy of the landed class fails")
        self.git("checkout", "-q", self.pins["full"])
        self.lay(work, wrapper)
        fix = self.commit("its fix")
        for pin in (parent, fix):
            subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), pin], check=True, capture_output=True)
        view = self.dir / "view"
        (view / "downloads").mkdir(parents=True)
        with zipfile.ZipFile(view / "downloads/gradle-9.9.9-bin.zip", "w") as packed:
            packed.writestr("gradle-9.9.9/bin/gradle", GRADLE)
        init = self.dir / "door.init.gradle"
        init.write_text("// the view's init script\n")
        self.pins["gradle"] = fix

        def spec(**more):
            path = self.spec("gradle", tool="gradle", **more)
            path.write_text(json.dumps({**json.loads(path.read_text()), "revisions": {"fix": fix, "parent": parent}}))
            return path
        resolving = {"ITL_READINESS_VIEW": str(view), "ITL_READINESS_GRADLE_INIT": str(init), "ITL_READINESS_DOOR": "http://127.0.0.1:9/"}
        # In a resolution: asked through the door (no --offline), from the distribution the view pins, unpacked once.
        ran, call, record = self.step(spec(), "fix", **resolving)
        self.assertEqual((ran.returncode, record["tests"], record["buildExit"]), (0, 4, 0), ran.stdout + ran.stderr)
        args = call["args"]
        self.assertEqual((call["launcher"], call["home"], call["homeSeenBefore"]),
                         (str(self.scratch / "gradle-dist-9.9.9-bin/gradle-9.9.9/bin/gradle"), str(self.scratch / "gradle-home-app-1-fix"), False))
        self.assertNotIn("--offline", args)
        self.assertEqual(args[args.index("-I") + 1], str(init))
        self.assertTrue(args[len(args) - 1 - args[::-1].index("-I") + 1].endswith("/preload.init.gradle"))      # the agent preload, for each test task
        for flag in ("--continue", "--no-daemon", "-Porg.gradle.java.installations.auto-detect=false", "-Porg.gradle.java.installations.auto-download=false",
                     f"-Porg.gradle.java.installations.paths={os.path.expanduser(self.jdk['path'])}"):
            self.assertIn(flag, args)
        self.assertEqual(args[args.index(":test"):], [":test", "--tests", "g.ATest", "--tests", "g.EmptyTest", "--tests", "g.NewTest", ":jar"])
        self.assertEqual(call["jdks"], [f"JAVA{self.jdk['feature']}_HOME", f"JDK{self.jdk['feature']}"])
        self.assertEqual(record["decisions"]["gradleHome"], "the step's own, kept from run to run")
        # The jar is kept; the jar of the tests' own classes is not one of the build's archives.
        self.assertEqual([j["name"] for j in json.loads((self.dir / "out/artifacts-fix.json").read_text())["jars"]], ["app-1.0.jar"])
        # The next round finds the same home (the resolver has cleared its failed lookups, not the home) and unpacks nothing again.
        ran, call, _ = self.step(spec(), "fix", **resolving)
        self.assertEqual((ran.returncode, call["homeSeenBefore"]), (0, True), ran.stdout)
        # With no door the build is told it is offline.
        _, call, _ = self.step(spec(), "fix", ITL_READINESS_VIEW=str(view))
        self.assertIn("--offline", call["args"])
        # A step that only asks for what the build needs: the same tasks, turned off, on the home the build then finds.
        ran, call, _ = self.step(spec(), "resolve-fix", out="asked", **resolving)
        self.assertEqual((ran.returncode, call["home"], call["homeSeenBefore"]), (0, str(self.scratch / "gradle-home-app-1-fix"), True), ran.stdout)
        self.assertEqual(call["args"][call["args"].index(":test"):], [*args[args.index(":test"):], "itlResolve"])
        self.assertEqual(list((self.dir / "asked").iterdir()), [])
        # In the job that runs on the bundle: a home that goes with the step, and nothing of it among the outputs.
        ran, call, record = self.step(spec(), "fix", out="job", ITL_READINESS_VIEW=str(view), ITL_READINESS_SCRATCH="")
        self.assertEqual((ran.returncode, record["decisions"]["gradleHome"], call["homeSeenBefore"]), (0, "the step's own, removed with the step", False), ran.stdout)
        self.assertRegex(call["home"], re.escape(str(self.dir / "job")) + r"/\.build-app-1-fix-[^/]+/gradle-home-app-1-fix$")
        self.assertEqual(sorted(p.name for p in (self.dir / "job").iterdir()), ["artifacts", "artifacts-fix.json", "reports", "tests-fix.json"])
        # A parent whose own copy fails: Gradle ends in failure, and the step with it, unless the case allows failures
        # there; then the tests that ran and the jar that was built all the same decide.
        ran, _, record = self.step(spec(), "parent", **resolving)
        self.assertEqual((ran.returncode, record["buildExit"], record["failing"], record["decisions"]["parentSide"]), (1, 1, ["g.ATest.t"], {"mode": "tests", "ran": 1}), ran.stdout)
        ran, _, record = self.step(spec(parentFailures="allowed"), "parent", **resolving)
        self.assertEqual((ran.returncode, record["buildExit"], record["failing"]), (0, 1, ["g.ATest.t"]), ran.stdout)
        self.assertTrue(json.loads((self.dir / "out/artifacts-parent.json").read_text())["jars"][0]["changedClasses"])

    @cost("tool")
    def test_a_jdk_that_is_not_the_release_the_spec_names_is_not_used_in_its_place(self):
        """VF-097 item 13: Guava #8921 ran on 17.0.21+9 where its claims name 17.0.10+7."""
        other = {"id": "jdk-a", "feature": self.jdk["feature"], "version": "17.0.10+7", "path": self.jdk["path"]}
        ran, call, _ = self.step(self.spec(jdks=[other]), "fix")
        self.assertEqual((ran.returncode, call), (2, None))
        self.assertIn(f"is {self.jdk['version']}, not the 17.0.10+7 the spec names for jdk-a", ran.stdout)
        # An archive of the view is unpacked once into the scratch folder and checked the same way.
        view = self.dir / "view"
        (view / "downloads").mkdir(parents=True)
        home = self.dir / "packed/jdk-99"
        (home / "bin").mkdir(parents=True)
        (home / "release").write_text('JAVA_VERSION="99.0.1"\nJAVA_RUNTIME_VERSION="99.0.1+5"\nIMPLEMENTOR="Made Up"\n')
        (home / "bin/java").write_text("#!/bin/sh\n")
        shutil.make_archive(str(view / "downloads/jdk-made-up-99"), "gztar", self.dir / "packed")
        entry = {"id": "jdk-99", "feature": 99, "version": "99.0.1+5", "archive": "downloads/jdk-made-up-99.tar.gz"}
        found = case_task.jdk_home(entry, view, self.scratch)
        self.assertEqual((found.name, case_task.release_of(found)), ("jdk-99", {"version": "99.0.1+5", "feature": 99, "implementor": "Made Up"}))
        with self.assertRaisesRegex(case_task.Stop, "is 99.0.1\\+5, not the 99.0.2\\+1"):
            case_task.jdk_home({**entry, "version": "99.0.2+1"}, view, self.scratch)
        with self.assertRaisesRegex(case_task.Stop, "is not pinned at downloads/none.tar.gz"):
            case_task.jdk_home({"id": "x", "archive": "downloads/none.tar.gz"}, view, self.scratch)

    @cost("tool")
    def test_the_agent_hands_byte_buddys_own_the_instrumentation_when_the_jvms_class_path_holds_it(self):
        """VF-097 item 9: Byte Buddy 1.15.10 could not attach to its own JVM in the sandbox, and seven Mockito tests of
        jackson-databind #6241 failed until its agent was loaded at JVM start by a hand-set argLine."""
        java = Path(os.path.expanduser(self.jdk["path"]))
        agent = case_task.preload_agent(java, self.scratch)
        self.assertEqual((agent.name, case_task.preload_agent(java, self.scratch)), ("itl-preload.jar", agent))
        # A made-up byte-buddy-agent: its Installer says what it was handed, as the real one keeps it.
        src = self.dir / "bb/net/bytebuddy/agent"
        src.mkdir(parents=True)
        (src / "Installer.java").write_text("package net.bytebuddy.agent; public class Installer { public static volatile java.lang.instrument.Instrumentation got; "
                                            "public static void premain(String a, java.lang.instrument.Instrumentation i) { got = i; } }\n")
        (self.dir / "bb/Main.java").write_text("public class Main { public static void main(String[] a) throws Exception { Object got = null; "
                                               "try { got = Class.forName(\"net.bytebuddy.agent.Installer\").getField(\"got\").get(null); } catch (ClassNotFoundException e) { } "
                                               "System.out.println(got == null ? \"not installed\" : \"installed, can retransform: \" + "
                                               "((java.lang.instrument.Instrumentation) got).isRetransformClassesSupported()); } }\n")
        subprocess.run([java / "bin/javac", "-d", self.dir / "bb/classes", src / "Installer.java", self.dir / "bb/Main.java"], check=True, capture_output=True)
        lib = self.dir / "repository/net/bytebuddy/byte-buddy-agent/1.15.10"
        lib.mkdir(parents=True)
        with zipfile.ZipFile(lib / "byte-buddy-agent-1.15.10.jar", "w") as jar:
            jar.write(self.dir / "bb/classes/net/bytebuddy/agent/Installer.class", "net/bytebuddy/agent/Installer.class")
        with zipfile.ZipFile(self.dir / "main.jar", "w") as jar:
            jar.write(self.dir / "bb/classes/Main.class", "Main.class")
        # As Surefire starts a forked JVM: one booter jar whose manifest names the class path.
        with zipfile.ZipFile(self.dir / "booter.jar", "w") as jar:
            jar.writestr("META-INF/MANIFEST.MF", f"Manifest-Version: 1.0\nClass-Path: {(self.dir / 'main.jar').as_uri()} {(lib / 'byte-buddy-agent-1.15.10.jar').as_uri()}\nMain-Class: Main\n")
        log = self.dir / "preload.log"

        def start(*args):
            return subprocess.run([java / "bin/java", *args], capture_output=True, text=True,
                                  env={**os.environ, "JDK_JAVA_OPTIONS": f"-javaagent:{agent}={log}"}).stdout.strip()
        self.assertEqual(start("-jar", str(self.dir / "booter.jar")), "installed, can retransform: true")
        self.assertEqual(start("-cp", f"{self.dir / 'main.jar'}:{lib / 'byte-buddy-agent-1.15.10.jar'}", "Main"), "installed, can retransform: true")
        said = case_task.preloads(log)
        self.assertEqual((said["jvms"], [a["jar"] for a in said["agents"]], len(said["agents"][0]["sha256"])), (2, ["byte-buddy-agent-1.15.10.jar"], 64))
        # A JVM whose class path holds no such agent is started as it would have been, and says nothing.
        self.assertEqual((start("-cp", str(self.dir / "main.jar"), "Main"), case_task.preloads(log)["jvms"]), ("not installed", 2))

    @cost("tool")
    def test_a_builds_own_download_is_answered_on_loopback_with_the_prepared_file_by_an_agent_of_its_jvm(self):
        """VF-097 item 15: Caffeine's downloadCaffeine opens Maven Central with URI.toURL().openStream(), outside
        dependency resolution; behind a door it failed with an unknown host, and its setup left the task out."""
        java = Path(os.path.expanduser(self.jdk["path"]))
        view, root, work = self.dir / "view", self.dir / "tree", self.dir / "stepwork"
        (view / "downloads/prepared/lib/1.0").mkdir(parents=True)
        root.mkdir()
        work.mkdir()
        (view / "downloads/prepared/lib/1.0/lib-1.0.jar").write_bytes(b"the released jar, pinned by its checksum")
        address = "https://repo1.example.invalid/maven2/g/lib/1.0/lib-1.0.jar"
        rows = [{"id": "lib", "tool": "prepared-lib-1.0", "opens": address, "path": "downloads/prepared/lib/1.0/lib-1.0.jar", "sides": ["fix"], "serve": True, "at": ["build/held/lib-1.0.jar"]}]
        env = {}
        said, server, asked = case_task.lay_prepared(rows, view, root, java, self.scratch, work, env)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        digest = hashlib.sha256(b"the released jar, pinned by its checksum").hexdigest()
        self.assertEqual(said, [{"id": "lib", "opens": address, "from": None, "sha256": digest, "bytes": 40, "laidAt": ["build/held/lib-1.0.jar"]}])
        self.assertEqual((root / "build/held/lib-1.0.jar").read_bytes(), b"the released jar, pinned by its checksum")
        self.assertRegex(env["JDK_JAVA_OPTIONS"], r"^-javaagent:\S+/itl-prepared/itl-prepared\.jar=\S+/prepared\.map$")
        # The task as Caffeine's build has it: an address of its own, opened from the build's JVM.
        (self.dir / "Download.java").write_text(
            "import java.net.URI; import java.nio.file.*; public class Download { public static void main(String[] a) throws Exception { "
            "try (java.io.InputStream in = URI.create(a[0]).toURL().openStream()) { Files.copy(in, Paths.get(a[1]), StandardCopyOption.REPLACE_EXISTING); } "
            "System.out.println(\"copied\"); } }\n")
        subprocess.run([java / "bin/javac", "-d", self.dir / "dl", self.dir / "Download.java"], check=True, capture_output=True)

        def download(url, **more):
            return subprocess.run([java / "bin/java", "-cp", self.dir / "dl", "Download", url, self.dir / "got.jar"], capture_output=True, text=True, env={**os.environ, **more})
        ran = download(address, **env)
        self.assertEqual((ran.returncode, ran.stdout.strip(), (self.dir / "got.jar").read_bytes()), (0, "copied", b"the released jar, pinned by its checksum"), ran.stderr)
        self.assertEqual(asked, [address])
        self.assertRegex((work / "prepared.log").read_text(), r"^jvm \d+ opened " + re.escape(address) + r"\n$")
        # Any other address is the JDK's own handler's, as without the agent: here nothing listens, and it says so itself.
        other = download("https://127.0.0.1:9/elsewhere.jar", **env)
        self.assertNotEqual(other.returncode, 0)
        self.assertIn("ConnectException", other.stderr)
        self.assertNotIn("is not a prepared file", other.stderr)
        self.assertEqual(asked, [address])
        # Without the agent the task fails as it did behind a door: nobody answers for that host.
        self.assertNotEqual(download(address).returncode, 0)
        # A file the view does not hold stops the step, by name.
        with self.assertRaisesRegex(case_task.Stop, "the prepared file gone is not pinned at downloads/none.jar in the view"):
            case_task.lay_prepared([{"id": "gone", "opens": address, "path": "downloads/none.jar", "sides": ["fix"], "serve": True}], view, root, java, self.scratch, work, {})

    @cost("tool")
    def test_a_step_answers_the_builds_download_keeps_a_modules_runtime_closure_and_records_both(self):
        """The Caffeine replay in small: a Gradle build whose own task fetches a jar, for a case that asks for its
        runtime closure. Nothing is set by hand: the spec is what the profile gives."""
        work = self.dir / "work"
        wrapper = {"gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://services.gradle.org/distributions/gradle-9.9.9-bin.zip\n"}
        self.git("checkout", "-q", self.pins["full"])
        self.lay(work, wrapper)
        fix = self.commit("a Gradle fix")
        subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), fix], check=True, capture_output=True)
        view = self.dir / "view"
        (view / "downloads/prepared/lib/1.0").mkdir(parents=True)
        (view / "downloads/prepared/lib/1.0/lib-1.0.jar").write_bytes(b"the released jar")
        with zipfile.ZipFile(view / "downloads/gradle-9.9.9-bin.zip", "w") as packed:
            packed.writestr("gradle-9.9.9/bin/gradle", GRADLE)
        address = "https://repo1.example.invalid/maven2/g/lib/1.0/lib-1.0.jar"
        self.pins["gradle"] = fix
        path = self.spec("gradle", tool="gradle", runtime=True, prepared=[{"id": "lib", "tool": "prepared-lib-1.0", "opens": address, "path": "downloads/prepared/lib/1.0/lib-1.0.jar",
                                                                              "sides": ["fix"], "serve": True}],
                         settings=[{"id": "skip-the-download", "set": {"gradleFlags": ["-x", "download"]}, "when": {"withoutPrepared": ["lib"]}},
                                   {"id": "names", "set": {"gradleProject": "app-{folder}"}}])
        ran, call, record = self.step(path, "fix", ITL_READINESS_VIEW=str(view), ITL_READINESS_DOOR="http://127.0.0.1:9/")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        digest = hashlib.sha256(b"the released jar").hexdigest()
        # The build's JVM was given the agent, opened the address it was written with, and got the pinned bytes.
        self.assertEqual(call["fetched"], {address: digest})
        self.assertNotIn("download", call["args"])
        self.assertEqual(record["decisions"]["prepared"], [{"id": "lib", "opens": address, "from": None, "sha256": digest, "bytes": 16, "served": 1}])
        self.assertEqual(record["decisions"]["profile"][0], {"id": "skip-the-download", "applied": False, "why": "the step is given the prepared file lib, and this is its alternative"})
        self.assertIn(f"prepared file lib: the build asked for {address} 1 time(s), and was answered with the pinned file", ran.stdout)
        # Its runtime closure: the sibling's jar is kept beside its own, the dependency is named with its digest.
        self.assertIn(":itlRuntimeClasspath", call["args"])
        kept = json.loads((self.dir / "out/artifacts-fix.json").read_text())
        self.assertEqual(sorted(j["name"] for j in kept["jars"]), ["app-1.0.jar", "core-1.0.jar"])
        scope = kept["runtime"]["."]
        self.assertEqual((scope["own"], [(r["kind"], r.get("project") or r.get("coordinates"), r.get("jar") or r.get("file")) for r in scope["entries"]]),
                         (["app-1.0.jar"], [("project", ":core", "core-1.0.jar"), ("module", "g.dep:dep:2.0", "dep-2.0.jar")]))
        self.assertEqual(record["decisions"]["runtime"], {".": {"entries": 2, "siblings": ["core-1.0.jar"]}})
        # A case that goes without the file takes the recorded alternative, and its record says so.
        path.write_text(json.dumps({**json.loads(path.read_text()), "prepared": [], "withoutPrepared": ["lib"]}))
        ran, call, record = self.step(path, "fix", ITL_READINESS_VIEW=str(view), ITL_READINESS_DOOR="http://127.0.0.1:9/")
        self.assertEqual((ran.returncode, call["fetched"], record["decisions"]["withoutPrepared"], record["decisions"]["profile"][0]),
                         (0, {}, ["lib"], {"id": "skip-the-download", "applied": True}), ran.stdout + ran.stderr)
        self.assertEqual(call["args"][call["args"].index("-x") + 1], "download")
        self.assertNotIn("prepared", record["decisions"])
        # A case that asked for a closure the build did not give is not ready.
        ran, _, _ = self.step(path, "fix", ITL_READINESS_VIEW=str(view), ITL_READINESS_DOOR="http://127.0.0.1:9/", STANDIN_NO_RUNTIME="1")
        self.assertEqual(ran.returncode, 1, ran.stdout)

    @cost("tool")
    def test_a_module_is_built_from_its_exact_sources_with_its_version_template_and_says_what_it_is_not(self):
        """VF-097 item 12: the Jackson Core class paths were built so by hand, when their SNAPSHOT parent had gone."""
        settings = [{"id": "package-version-template", "set": {"sourceTemplate": {"suffix": ".java.in", "tokens": {
            "@package@": "{package}", "@projectversion@": "{version}", "@projectartifactid@": "{artifactId}"}}}}]
        # The made-up POM states one dependency's version itself, which the stand-in Maven brings as a made-up jar; the
        # two whose version only the gone parent or the project's own version could state are named, not guessed.
        ran = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(self.spec(settings=settings)), "source-fix", str(self.dir / "out")], capture_output=True, text=True,
                             env={**os.environ, "ITL_READINESS_SCRATCH": str(self.scratch), "STANDIN_LOG": str(self.log)})
        built = json.loads((self.dir / "out/artifacts-fix.json").read_text())
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual([j["name"] for j in built["jars"]], ["app-1-exact.jar", "stated-2.0.1.jar"])
        jar = built["jars"][0]
        self.assertEqual((jar["name"], sorted(jar["members"]), list(jar["changedClasses"])),
                         ("app-1-exact.jar", ["g/A.class", "g/PackageVersion.class", "g/a.properties"], ["g/A.class"]))
        exact = built["exactSources"]
        self.assertEqual((exact["coordinates"], exact["generated"], exact["dependencies"], exact["sources"]),
                         ({"groupId": "g", "artifactId": "app", "version": "1.0.5-SNAPSHOT"}, ["g/PackageVersion.java"], ["g.dep:stated:2.0.1"], 1))
        self.assertIn("javac of " + self.jdk["version"] + ", --release 17", built["how"])
        self.assertTrue(any("states no version for them: g.dep:from-the-parent:(no version), g.dep:sibling:1.0.5-SNAPSHOT" in c for c in exact["conditions"]), exact["conditions"])
        self.assertTrue(any("the project's own build did not run" in c for c in exact["conditions"]))
        # Packed the same way twice, it is the same file: its entries carry no time of their own.
        again = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(self.spec(settings=settings)), "source-fix", str(self.dir / "again")], capture_output=True, text=True,
                               env={**os.environ, "ITL_READINESS_SCRATCH": str(self.scratch), "STANDIN_LOG": str(self.log)})
        self.assertEqual((again.returncode, json.loads((self.dir / "again/artifacts-fix.json").read_text())["jars"][0]["sha256"]), (0, jar["sha256"]))

    @cost("tool")
    def test_a_failing_build_does_not_mask_its_error_with_zero_tests(self):
        work = self.dir / "work"
        self.git("checkout", "-q", self.parent)
        self.lay(work, {"src/main/java/g/A.java": "package g; class A { /* FAILS */ }\n",
                        "src/test/java/g/EmptyOnlyTest.java": "package g; class EmptyOnlyTest {}\n"})
        self.pins["broken"] = self.commit("failing build with unexecuted test")
        subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), self.pins["broken"]], check=True, capture_output=True)
        ran, _, record = self.step(self.spec(fix="broken"), "fix")
        self.assertEqual((ran.returncode, record["buildExit"], record["tests"]), (1, 1, 0))
        self.assertNotIn("case_task: zero-tests", ran.stdout)
        self.assertNotIn("case_task: missing-jar", ran.stdout)
        # When the build exits 0 yet runs no chosen tests, zero-tests is still reported.
        self.lay(work, {"src/main/java/g/A.java": "package g; class A { int ok = 1; }\n"})
        self.pins["empty"] = self.commit("passing build with unexecuted test")
        subprocess.run(["git", "-C", str(self.mirror), "fetch", "-q", str(work), self.pins["empty"]], check=True, capture_output=True)
        ran, _, record = self.step(self.spec(fix="empty"), "fix")
        self.assertEqual((ran.returncode, record["buildExit"], record["tests"]), (1, 0, 0))
        self.assertIn("case_task: zero-tests", ran.stdout)

    @cost("tool")
    def test_multi_release_sources_and_runtime_retention_audit(self):
        # Multi-release source directories (src/main/java17, src/main/java21) map to their module & class prefix.
        modules, classes = case_task.modules_of([
            "core/src/main/java21/org/example/VirtualHelper.java",
            "src/main/java17/org/example/RootHelper.java",
            "core/src/test/java/org/example/VirtualHelperTest.java",
        ])
        self.assertEqual(modules, [".", "core"])
        self.assertEqual(classes, ["org/example/VirtualHelper", "org/example/RootHelper"])

        # inventory() matches META-INF/versions/<N>/... classes inside multi-release JARs.
        with tempfile.TemporaryDirectory() as d:
            keep = Path(d)
            jar = keep / "core-1.0.jar"
            with zipfile.ZipFile(jar, "w") as zf:
                zf.writestr("META-INF/versions/21/org/example/VirtualHelper.class", b"\xca\xfe\xba\xbe")
                zf.writestr("META-INF/versions/21/org/example/VirtualHelper$Inner.class", b"\xca\xfe\xba\xbe")
                zf.writestr("org/example/Other.class", b"\xca\xfe\xba\xbe")
            inv = case_task.inventory("C01", "fix", "a" * 40, keep, ["org/example/VirtualHelper"], "maven")
            self.assertEqual(
                sorted(inv["jars"][0]["changedClasses"]),
                ["META-INF/versions/21/org/example/VirtualHelper$Inner.class",
                 "META-INF/versions/21/org/example/VirtualHelper.class"],
            )

            # audit_runtime_retention catches missing runtime module, empty own JAR, missing sibling JAR, and missing local file bytes.
            sha = "1" * 64
            runtime = {"core": {"own": ["core-1.0.jar"], "entries": [
                {"kind": "project", "jar": "sibling-1.0.jar", "sha256": "2" * 64},
                {"kind": "file", "file": "local.jar", "sha256": sha},
            ]}}
            issues = case_task.audit_runtime_retention(inv, runtime, ["core", "extra"], lambda m: True, ["core", "extra"], keep)
            outcomes = {o for o, _ in issues}
            self.assertEqual(outcomes, {"missing-runtime-module", "missing-retained-bytes"})

            # Supplying sibling JAR, retained local bytes, and the second module's runtime closure passes cleanly.
            (keep / "sibling-1.0.jar").write_bytes(b"sib")
            (keep / "runtime").mkdir()
            (keep / "runtime" / sha).write_bytes(b"local")
            inv["jars"].append({"name": "sibling-1.0.jar"})
            runtime["extra"] = {"own": ["sibling-1.0.jar"], "entries": []}
            self.assertEqual(case_task.audit_runtime_retention(inv, runtime, ["core", "extra"], lambda m: True, ["core", "extra"], keep), [])

    @cost("tool")
    def test_from_sources_supports_gradle_modules_and_explicit_source_subset_evidence_class(self):
        work = self.dir / "gradle-subset-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)
        (work / "gradle.properties").write_text("group=org.example.batch\nversion=4.3.9-SNAPSHOT\n")
        (work / "build.gradle").write_text("sourceCompatibility = JavaVersion.VERSION_17\n")
        (work / "reader-mod/src/main/java/g").mkdir(parents=True)
        (work / "reader-mod/src/main/java/g/Reader.java").write_text("package g; public class Reader { public int v() { return 1; } }\n")
        (work / "reader-mod/src/main/java/g/BrokenOther.java").write_text("package g; public class BrokenOther { MissingExternalType nope; }\n")
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "parent"], check=True)
        parent_rev = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        (work / "reader-mod/src/main/java/g/Reader.java").write_text("package g; public class Reader { public int v() { return 2; } }\n")
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "fix"], check=True)
        fix_rev = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        mirror = self.dir / "gradle-subset.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(work), str(mirror)], check=True)

        view = self.dir / "subset-view"
        (view / "jars").mkdir(parents=True)
        helper_jar = view / "jars/helper-1.0.jar"
        with zipfile.ZipFile(helper_jar, "w") as zf:
            zf.writestr(zipfile.ZipInfo("h/H.class", (1980, 1, 1, 0, 0, 0)), b"\xca\xfe\xba\xbe")

        spec = {
            "schema": case_task.SPEC, "case": "J09", "tool": "gradle", "mirror": str(mirror),
            "revisions": {"fix": fix_rev, "parent": parent_rev},
            "jdk": "jdk-a", "jdks": [{"id": "jdk-a", "feature": self.jdk["feature"], "path": self.jdk["path"]}],
            "settings": [{"id": "this-case", "set": {
                "sourceFiles": ["reader-mod/src/main/java/g/Reader.java"],
                "sourceJars": ["jars/helper-1.0.jar"],
            }}],
        }
        spec_path = self.dir / "subset-spec.json"
        spec_path.write_text(json.dumps(spec))
        out = self.dir / "subset-out"
        ran = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(spec_path), "source-fix", str(out)],
                             capture_output=True, text=True,
                             env={**os.environ, "ITL_READINESS_VIEW": str(view), "ITL_READINESS_SCRATCH": str(self.scratch)})
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        built = json.loads((out / "artifacts-fix.json").read_text())
        exact = built["exactSources"]
        self.assertEqual(exact["evidenceClass"], "source-subset")
        self.assertEqual(exact["buildSystem"], "gradle")
        self.assertEqual(exact["subsetFiles"], ["reader-mod/src/main/java/g/Reader.java"])
        self.assertEqual(exact["sourceJars"], ["helper-1.0.jar"])
        self.assertEqual(exact["coordinates"], {"groupId": "org.example.batch", "artifactId": "reader-mod", "version": "4.3.9-SNAPSHOT"})
        self.assertTrue(any("source-subset build" in c for c in exact["conditions"]), exact["conditions"])
        self.assertTrue(any("Gradle" in c or "gradle" in c for c in exact["conditions"]), exact["conditions"])
        self.assertEqual([j["name"] for j in built["jars"]], ["J09-exact.jar", "helper-1.0.jar"])
        self.assertEqual(list(built["jars"][0]["changedClasses"]), ["g/Reader.class"])

    @cost("tool")
    def test_from_sources_compiles_a_multi_release_root_apart_into_its_versions_folder(self):
        """A versioned root overrides classes of the base root by name: one javac call over both found each a
        duplicate class. Each is compiled on its own, at its release, into META-INF/versions/N of a multi-release jar."""
        work = self.dir / "multi-release-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)
        (work / "gradle.properties").write_text("group=org.example.mr\nversion=1.0\n")
        (work / "build.gradle").write_text("sourceCompatibility = JavaVersion.VERSION_1_8\n")
        base, later = work / "lib/src/main/java/g/Reader.java", work / "lib/src/main/java11/g/Reader.java"
        base.parent.mkdir(parents=True)
        later.parent.mkdir(parents=True)
        base.write_text("package g; public class Reader { public boolean blank(String s) { return s.trim().isEmpty(); } }\n")
        later.write_text("package g; public class Reader { public boolean blank(String s) { return s.isBlank(); } }\n")
        rev = lambda: subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "parent"], check=True)
        parent_rev = rev()
        later.write_text("package g; public class Reader { public boolean blank(String s) { return s == null || s.isBlank(); } }\n")
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-am", "fix"], check=True)
        fix_rev = rev()
        mirror = self.dir / "multi-release.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(work), str(mirror)], check=True)
        spec = {"schema": case_task.SPEC, "case": "M01", "tool": "gradle", "mirror": str(mirror), "revisions": {"fix": fix_rev, "parent": parent_rev},
                "jdk": "jdk-a", "jdks": [{"id": "jdk-a", "feature": self.jdk["feature"], "path": self.jdk["path"]}]}
        spec_path = self.dir / "multi-release-spec.json"
        spec_path.write_text(json.dumps(spec))
        out = self.dir / "multi-release-out"
        ran = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(spec_path), "source-fix", str(out)], capture_output=True, text=True,
                             env={**os.environ, "ITL_READINESS_SCRATCH": str(self.scratch)})
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertNotIn("duplicate class", ran.stdout + ran.stderr)
        built = json.loads((out / "artifacts-fix.json").read_text())
        self.assertEqual(built["exactSources"]["multiRelease"], {"11": 1})
        self.assertEqual(sorted(built["jars"][0]["changedClasses"]), ["META-INF/versions/11/g/Reader.class", "g/Reader.class"])
        with zipfile.ZipFile(out / "artifacts/fix/M01-exact.jar") as jar:
            self.assertIn("Multi-Release: true", jar.read("META-INF/MANIFEST.MF").decode())
            major = lambda name: int.from_bytes(jar.read(name)[6:8], "big")  # noqa: E731
            self.assertEqual((major("g/Reader.class"), major("META-INF/versions/11/g/Reader.class")), (52, 55))

    @cost("tool")
    def test_from_sources_says_when_its_dependencies_came_through_the_machines_maven(self):
        """A Gradle module's sourceDependencies, with no Maven in the setup: resolved by the mvn on the PATH, which
        nobody declared, and the record says so."""
        work = self.dir / "path-maven-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)
        (work / "build.gradle").write_text("group = 'org.example'\n")
        (work / "lib/src/main/java/g").mkdir(parents=True)
        (work / "lib/src/main/java/g/R.java").write_text("package g; public class R { int v = 1; }\n")
        rev = lambda: subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "parent"], check=True)
        parent_rev = rev()
        (work / "lib/src/main/java/g/R.java").write_text("package g; public class R { int v = 2; }\n")
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-am", "fix"], check=True)
        fix_rev = rev()
        mirror = self.dir / "path-maven.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(work), str(mirror)], check=True)
        spec = {"schema": case_task.SPEC, "case": "P01", "tool": "gradle", "mirror": str(mirror), "revisions": {"fix": fix_rev, "parent": parent_rev},
                "jdk": "jdk-a", "jdks": [{"id": "jdk-a", "feature": self.jdk["feature"], "path": self.jdk["path"]}],
                "settings": [{"id": "this-case", "set": {"sourceDependencies": ["g.dep:stated:2.0.1"]}}]}
        spec_path = self.dir / "path-maven-spec.json"
        spec_path.write_text(json.dumps(spec))
        out = self.dir / "path-maven-out"
        ran = subprocess.run([sys.executable, str(HERE / "case_task.py"), str(spec_path), "source-fix", str(out)], capture_output=True, text=True,
                             env={**os.environ, "PATH": f"{self.dir / 'maven/bin'}{os.pathsep}{os.environ.get('PATH', '')}",
                                  "ITL_READINESS_SCRATCH": str(self.scratch), "STANDIN_LOG": str(self.log)})
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        exact = json.loads((out / "artifacts-fix.json").read_text())["exactSources"]
        self.assertEqual(exact["dependencies"], ["g.dep:stated:2.0.1"])
        self.assertEqual(exact["machineMaven"]["path"], str(self.dir / "maven/bin/mvn"))
        self.assertTrue(any("the Maven on the machine's PATH" in c and "neither declared nor pinned" in c for c in exact["conditions"]), exact["conditions"])


if __name__ == "__main__":
    unittest.main()
