#!/usr/bin/env python3
"""What `setup.py expand` writes for a case of the task template (jobs/template.py), and the commands beside it.

In process: the build profiles on file, the JDK a case is given, the reason a task was withheld. On a made-up git
repository (the fixture of jobs/test_setup.py): what a pinned tree says of its own build, a case expanded from it,
a JDK pinned by its publisher's checksum from a repository on loopback, a mirror that cannot serve a pin, the ladder
for a SNAPSHOT parent that has gone, what the record says of the template's decisions, and a fetched JDK held as a
folder. Nothing is built and no JDK runs: the JDKs here are folders with a `release` file.

    python3 jobs/test_template.py
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import readiness  # noqa: E402
import setup  # noqa: E402
import template  # noqa: E402
import test_setup  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FOLDER = "verification/setups/made-up"


def tilde(path) -> str:
    """A path as a request names it: under `~` where it is in the home folder."""
    return str(path).replace(str(Path.home()), "~", 1)

TOOLCHAIN_POM = """<project><modelVersion>4.0.0</modelVersion><groupId>g</groupId><artifactId>app</artifactId><version>3.1.5-SNAPSHOT</version>
<build><plugins><plugin><artifactId>maven-surefire-plugin</artifactId><configuration>
<jdkToolchain><version>27</version></jdkToolchain></configuration></plugin></plugins></build></project>
"""


class OnFile(unittest.TestCase):
    def test_every_build_profile_on_file_is_one_and_each_setting_says_why_where_and_by_which_judgment(self):
        """VF-097 item 11: the settings three setups found in withheld logs lived in each setup's make_request.py."""
        files = sorted(template.PROFILES.glob("*/*.json"))
        self.assertGreaterEqual(len(files), 37)
        for bad in ({"jdk":"8"},{"base":"../bad"},{"testTasks":["/bad"]},{"attachedClassifiers":True},
                    {"runtime":["../sibling"]},{"runtime":"app"},{"classpathScopes":["unknown"]},
                    {"inputRepositories":[{"repository":"invalid"}]},
                    {"inputRepositories": None}, {"jdkRules": 21}, {"jdkRules":[{"when":{}, "jdk":1}]},
                    {"jdkRules":[{"when":{"pomMatches":"("},"jdk":8}]}):
            self.assertTrue(template.profile_problems({"schema":template.PROFILE,"repository":"a/b",**bad}))
        self.assertTrue(template.matches_build({"pomMatches":"artifact","gradleMatches":"plugins","branchMatches":"^3","jdkFeature":17},
                         lambda n:"artifact" if n=="pom.xml" else "plugins","3.2.x",17))
        for path in files:
            repository = f"{path.parent.name}/{path.stem}"
            profile = template.profile_of(repository)       # raises on a profile that is not one
            self.assertEqual(profile["repository"], repository)
        lucene = {s["id"]: s for s in template.profile_of("apache/lucene")["settings"]}
        self.assertEqual(lucene["gradle-tmp-in-tree"]["set"], {"gradleTmp": "project"})
        self.assertIn("J12", lucene["gradle-tmp-in-tree"]["judgment"])
        log4j = {s["id"]: s for s in template.profile_of("apache/logging-log4j2")["settings"]}
        self.assertEqual(log4j["skip-changelog-validation"]["set"], {"mavenFlags": ["-Dxml.skip=true"]})
        self.assertEqual(log4j["java9-modules"]["when"], {"pathExists": ["log4j-api-java9/pom.xml", "log4j-core-java9/pom.xml"]})
        # A project nobody set up before starts from nothing, and a name that is no repository's reads no file.
        self.assertEqual(template.profile_of("nobody/nothing")["settings"], [])
        self.assertEqual(template.profile_of("../../etc/passwd")["settings"], [])
        self.assertEqual(template.repository_of("https://github.com/Apache/Lucene.git"), "apache/lucene")
        self.assertIsNone(template.repository_of("/home/someone/mirrors/made-up.git"))

    def test_the_profiles_hold_what_the_fast_follow_setup_found_and_kept_in_its_cases(self):
        """47's setup made Caffeine #2010, Spring Boot #52368 and Micronaut Core #14581 ready with settings it kept
        in each case's request, because its brief left jobs/ alone; the next setup of each would have found them
        again from a withheld log."""
        caffeine = template.profile_of("ben-manes/caffeine")
        file = caffeine["prepared"][0]
        self.assertEqual((file["id"], file["serve"], file["url"].split("/")[2], file["from"].split("/")[2], file["version"]["path"]),
                         ("caffeine-release-for-error-prone", True, "repo1.maven.org", "repo.maven.apache.org", "gradle/libs.versions.toml"))
        self.assertEqual([(s["set"], s["when"]) for s in caffeine["settings"]],
                         [({"gradleFlags": ["-Plint=false", "-x", "downloadCaffeine"]}, {"withoutPrepared": ["caffeine-release-for-error-prone"]})])
        boot = template.profile_of("spring-projects/spring-boot")
        self.assertEqual([(s["id"], s["set"]) for s in boot["settings"]], [("skip-buildsrc-tests", {"gradleFlags": ["-x", ":buildSrc:test"]})])
        when, = (rule["when"] for rule in boot["jdkRules"] if rule["jdk"] == 17)
        self.assertEqual([template.matches_build(when, {"gradle.properties": f"version={v}-SNAPSHOT\n"}.get, "", 25)
                          for v in ("3.5.15", "3.4.1", "4.0.11")], [True, False, False])
        micronaut = template.profile_of("micronaut-projects/micronaut-core")
        self.assertEqual({k: micronaut["resources"][k] for k in ("memory", "memoryLimit")}, {"memory": "12G", "memoryLimit": "16G"})
        self.assertIn("J19", micronaut["resources"]["judgment"])
        batch = template.profile_of("spring-projects/spring-batch")
        self.assertEqual([rule["jdk"] for rule in batch["jdkRules"]], [17, 25, 8])
        es = template.profile_of("spring-projects/spring-data-elasticsearch")
        self.assertEqual(es["tool"], "maven")
        self.assertEqual([r["repository"] for r in es["inputRepositories"]],
                         ["github.com/spring-projects/spring-data-build", "github.com/spring-projects/spring-data-commons"])
        self.assertEqual(micronaut["settings"][0]["set"], {"gradleProject": {"name": "micronaut-{folder}", "plainPrefixes": ["test-", "benchmarks"]}})
        self.assertRegex("ConfigurationMetadataSpec", micronaut["layout"]["names"])
        # What each of the three cases was given by hand is held by its profile now, and a setting none holds is named.
        self.assertEqual(template.holds(caffeine, {"gradleFlags": ["-Plint=false", "-x", "downloadCaffeine"]}), [])
        self.assertEqual(template.holds(boot, {"gradleFlags": ["-x", ":buildSrc:test"]}), [])
        self.assertEqual(template.holds(boot, {"gradleFlags": ["-x", ":buildSrc:test", "-Pmade.up=1"], "env": {"CI": "true"}, "gradleTmp": "project"}),
                         ["gradleFlags: -Pmade.up=1", 'env: {"CI": "true"}', "gradleTmp: project"])
        self.assertEqual(template.holds({"settings": []}, {}), [])

    def test_a_prepared_file_or_a_cap_on_memory_says_why_it_is_there_like_any_setting(self):
        said = {"reason": "a task of the build fetches it by itself", "seenAt": ["a" * 40], "judgment": "J14 of a made-up setup"}
        good = {"schema": template.PROFILE, "repository": "a/b", "resources": {"cpus": 4, "memory": "12G", "memoryLimit": "16G", **said},
                "prepared": [{"id": "the-jar", "url": "https://repo.example.invalid/x-{version}.jar", "from": "http://127.0.0.1:1/x-{version}.jar",
                              "version": {"path": "versions.toml", "pattern": "^x = \"([^\"]+)\""}, "serve": True, **said}],
                "settings": [{"id": "skip", "set": {"gradleFlags": ["-x", "download"]}, "when": {"withoutPrepared": ["the-jar"]}, **said}]}
        self.assertEqual(template.profile_problems(good, "a/b"), [])
        self.assertEqual(template.profile_problems({**good, "resources": {"cpus": 2, "memory": "6G"}}, "a/b"), [])       # an estimate alone, as before
        wrong = template.profile_problems({**good, "resources": {"memory": "12G", "memoryLimit": "16G"},
                                           "prepared": [{"id": "the-jar", "url": "http://repo.example.invalid/x.jar", "version": {"path": "v", "pattern": "no group"}, "seenAt": ["a" * 40]},
                                                        {"id": "nowhere", "url": "https://repo.example.invalid/y.jar", **said}],
                                           "settings": [{**good["settings"][0], "when": {"withoutPrepared": ["another"]}}]}, "a/b")
        for expected in ("`resources`: `reason` says why it is there", "prepared file the-jar: `judgment` says which judgment call of which setup introduced it",
                         "prepared file the-jar: `url` is the https address the build's own task opens", "prepared file the-jar: `version` is {\"path\"",
                         "prepared file nowhere: it is served on loopback", "setting skip: `withoutPrepared` names prepared files of this profile"):
            self.assertTrue(any(expected in w for w in wrong), (expected, wrong))

    def test_a_profile_with_a_setting_nobody_can_judge_is_refused_with_what_it_lacks(self):
        bad = {"schema": template.PROFILE, "repository": "a/b", "tool": "ant", "settings": [
            {"id": "flag", "set": {"mavenFlags": ["-Dx"]}, "reason": "", "seenAt": ["abc"], "judgment": "J1 of a setup"},
            {"id": "flag", "set": {"mavenFlags": ["-Dy"]}},
            {"id": "other", "set": {"shell": "rm"}, "reason": "r", "seenAt": ["a" * 40], "judgment": "J2", "when": {"jdk": 9}},
            {"id": "typed", "set": {"mavenFlags": "-Dx"}, "reason": "r", "seenAt": ["a" * 40], "judgment": "J2"}]}
        said = "\n".join(template.profile_problems(bad, "a/c"))
        for part in ("`repository` is 'a/b', and the file is a/c's", "`tool` is maven or gradle", "setting flag: `reason` says why it is there",
                     "setting flag: `seenAt` lists the revisions it was seen at", "a setting has an `id` of its own",
                     "setting other: `shell` is not something a step is given", "setting other: `when` is", "setting typed: `mavenFlags` is not of the kind a step expects"):
            self.assertIn(part, said)
        good = {**bad, "repository": "a/c", "tool": "maven", "settings": [{**bad["settings"][3], "set": {"mavenFlags": ["-Dx"]}}]}
        self.assertEqual(template.profile_problems(good, "a/c"), [])
        # A source layout is two expressions with a module and a class each, and its reason.
        layout = {"main": "^(m)/src/(.+)\\.java$", "test": "^(m-tests)/test/(.+)\\.java$", "reason": "its sources are in MODULE/src"}
        self.assertEqual(template.profile_problems({**good, "layout": layout}, "a/c"), [])
        for wrong in ({**layout, "reason": ""}, {**layout, "main": "^m/src/(.+)$"}, {**layout, "test": "("}, {"main": layout["main"]}):
            self.assertIn("`layout` is", "\n".join(template.profile_problems({**good, "layout": wrong}, "a/c")))

    def test_a_jdk_is_the_machines_when_it_holds_that_release_and_is_otherwise_asked_for_by_its_release(self):
        """VF-097 item 13: Temurin 25 offered as 27, two Caffeine cases withheld for want of a 26, 17.0.21+9 in the
        place of the 17.0.10+7 a brief named."""
        held = [{"path": "~/jdks/17.0.21-tem", "version": "17.0.21+9", "feature": 17, "implementor": "Eclipse Adoptium"},
                {"path": "~/jdks/25.0.5-tem", "version": "25.0.5+8-LTS", "feature": 25, "implementor": "Eclipse Adoptium"},
                {"path": "~/jdks/25.0.9-graal", "version": "25.0.9+1", "feature": 25, "implementor": "Another Vendor"},
                {"path": "~/jdks/25.0.2-tem", "version": "25.0.2+10-LTS", "feature": 25, "implementor": "Eclipse Adoptium"}]
        self.assertEqual(template.jdk_for(25, None, held), {"id": "jdk-25.0.5-8-LTS", "kind": "jdk", "path": "~/jdks/25.0.5-tem", "feature": 25, "version": "25.0.5+8-LTS"})
        self.assertEqual(template.jdk_for(25, "25.0.2+10", held)["path"], "~/jdks/25.0.2-tem")
        # The feature version the machine lacks, and the exact release it lacks though it holds another of that version.
        self.assertEqual(template.jdk_for(27, None, held),
                         {"id": "jdk-temurin-27", "kind": "jdk-distribution", "vendor": "temurin", "feature": 27, "as": "downloads/jdk-temurin-27.tar.gz"})
        self.assertEqual(template.jdk_for(17, "17.0.10+7", held), {"id": "jdk-temurin-17.0.10-7", "kind": "jdk-distribution", "vendor": "temurin", "feature": 17,
                                                                 "version": "17.0.10+7", "as": "downloads/jdk-temurin-17.0.10-7.tar.gz"})
        for tool in (template.jdk_for(27, None, held), template.jdk_for(17, "17.0.10+7", held)):
            asked = test_setup.request(tools=[tool, *test_setup.request()["tools"]])
            self.assertEqual(setup.problems(asked), [])
        self.assertIn("a JDK may be named by its release instead",
                      "\n".join(setup.problems(test_setup.request(tools=[{"id": "j", "kind": "jdk-distribution", "vendor": "temurin", "version": "17"}]))))

    def test_the_latest_release_of_a_jdks_version_is_the_one_its_publishers_repository_sends_a_request_for_it_on_to(self):
        """The publisher's API refused this machine's fetcher (HTTP 403, 2026-12-03); its repository of releases, a
        source the machine allows, names the latest by where it sends the request on."""
        tool = {"id": "jdk-temurin-26", "kind": "jdk-distribution", "vendor": "temurin", "feature": 26}
        asked = []

        def led_to(address):
            def download(url, dest, allow, timeout=120, ends=None):
                asked.append(url)
                if isinstance(address, Exception):
                    raise address
                ends[:] = [address]
                return 0
            return unittest.mock.patch.object(readiness, "download", download)
        base = "https://github.com/adoptium/temurin26-binaries/releases/"
        with led_to(base + "tag/jdk-26.0.1%2B8"):
            named = setup.jdk_release(tool, Path("/nonexistent"), [])
        self.assertEqual(asked, [base + "latest"])
        self.assertEqual((named["version"], named["feature"], named["url"]),
                         ("26.0.1+8", 26, base + "download/jdk-26.0.1%2B8/OpenJDK26U-jdk_x64_linux_hotspot_26.0.1_8.tar.gz"))
        self.assertEqual(named["resolvedBy"], "the publisher's latest release of JDK 26 (jdk-26.0.1+8), which " + base + "latest led to")
        self.assertNotIn("sha256", named)      # its checksum is asked for beside the file, as for a release named exactly
        with led_to(base + "tag/jdk-26+35"):      # the first release of a version has no update number
            self.assertEqual(setup.jdk_release(tool, Path("/nonexistent"), [])["url"], base + "download/jdk-26%2B35/OpenJDK26U-jdk_x64_linux_hotspot_26_35.tar.gz")
        # What is no release of that version is a problem of the pin, never a guess: an early-access build, another
        # version's release, a page that is no release's, a publisher that could not be asked.
        for address, said in ((base + "tag/jdk-26+20-ea-beta", "names no release of JDK 26: it led to"), (base + "tag/jdk-25.0.5%2B8", "names no release of JDK 26"),
                              (base, "names no release of JDK 26"), (readiness.Withheld("fetch", "repository-unavailable", "HTTP 403"), "could not be asked for at " + base + "latest (repository-unavailable: HTTP 403)")):
            with led_to(address):
                self.assertIn(said, setup.jdk_release(tool, Path("/nonexistent"), [])["problem"])
        with led_to("https://github.com/adoptium/temurin8-binaries/releases/tag/jdk8u472-b08"):
            self.assertEqual(setup.jdk_release({**tool, "feature": 8}, Path("/nonexistent"), [])["version"], "1.8.0_472-b08")

    def test_an_output_at_a_path_the_repository_ignores_is_read_back_from_the_results_diff_when_it_is_what_the_result_recorded(self):
        """The first replay's record could not say what a passed job's steps decided: a setup's out/ folder is
        ignored, so the collector's commit holds the job's diff and not the files."""
        import difflib
        import gzip
        path, other = "verification/setups/made-up/out/S48/landed-tests/tests-fix.json", "verification/setups/made-up/out/S48/landed-tests/artifacts-fix.json"
        files = {path: b'{"decisions": {"buildOn": "jdk-a"}, "text": "+++ b/not-a-header"}\n', other: b'{\n "jars": [\n  1\n ]\n}\n'}
        diff = "".join("".join(difflib.unified_diff([], data.decode().splitlines(keepends=True), "/dev/null", f"b/{name}")) for name, data in files.items()).encode()
        result = json.dumps({"outputs": [{"path": name, "sha256": hashlib.sha256(data).hexdigest()} for name, data in files.items()]}).encode()
        for name, data in files.items():
            self.assertEqual(setup.from_diff(diff, name, result), data)
            self.assertEqual(setup.from_diff(gzip.compress(diff), name, result), data)
        # Only what the result recorded: another digest, no digest, a diff that was cut, or a file the diff does not add.
        self.assertIsNone(setup.from_diff(diff, path, json.dumps({"outputs": [{"path": path, "sha256": "0" * 64}]}).encode()))
        self.assertIsNone(setup.from_diff(diff, path, json.dumps({"outputs": []}).encode()))
        self.assertIsNone(setup.from_diff(diff[: diff.index(b" 1\n")], other, result))
        self.assertIsNone(setup.from_diff(diff, "verification/setups/made-up/out/S48/landed-tests/tests-parent.json", result))
        self.assertIsNone(setup.from_diff(None, path, result))
        # A result on another head: the commit holds the result and its diff, and not the ignored file.
        job = {"id": "20261203-000000-made-up-s48-landed-tests-0a1b2c3d", "result": {"where": "other-head", "commit": "c0ffee"}}
        folder = "verification/results/2026/12/03/" + job["id"]
        held = {f"{folder}/result.json": json.dumps({"status": "passed", **json.loads(result)}).encode(), f"{folder}/changes.diff": diff}
        with unittest.mock.patch.object(setup, "shown", lambda commit, name: held.get(name)):
            self.assertEqual(setup.output_of(job, path), (files[path], "passed"))
            self.assertEqual(setup.output_of(job, path + ".absent"), (None, "passed"))

    def test_a_jdk_8_is_asked_for_by_its_publishers_own_naming_of_it(self):
        want = "https://github.com/adoptium/temurin8-binaries/releases/download/jdk8u512-b07/OpenJDK8U-jdk_x64_linux_hotspot_8u512b07.tar.gz"
        for said in ("1.8.0_512-b07", "8u512-b07"):
            named = setup.jdk_release({"id": "j", "kind": "jdk-distribution", "version": said}, None, None)
            self.assertEqual((named["url"], named["version"], named["feature"]), (want, "1.8.0_512-b07", 8))
        named = setup.jdk_release({"id": "j", "kind": "jdk-distribution", "version": "17.0.10+7"}, None, None)
        self.assertEqual(named["url"], "https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.10%2B7/OpenJDK17U-jdk_x64_linux_hotspot_17.0.10_7.tar.gz")

    def test_a_task_withheld_because_a_snapshot_has_gone_is_told_from_one_withheld_for_anything_else(self):
        gone = {"stage": "fetch", "outcome": "absent", "why": "no repository of the operation has tools.jackson:jackson-base:3.1.5-SNAPSHOT (asked: 2)"}
        self.assertEqual(template.gone_parent(gone), "tools.jackson:jackson-base:3.1.5-SNAPSHOT")
        self.assertIsNone(template.gone_parent({**gone, "why": "no repository of the operation has g:released:3.1.5"}))
        self.assertIsNone(template.gone_parent({**gone, "outcome": "refused"}))
        self.assertIsNone(template.gone_parent({"stage": "offline", "outcome": "round-limit", "why": "g:a:1-SNAPSHOT"}))


@cost("tool")
class ACaseOfTheTemplate(test_setup.Fixture):
    def setUp(self):
        super().setUp()
        self.write("pom.xml", TOOLCHAIN_POM)
        self.write("src/main/java/g/A.java", "package g; class A {}\n")
        self.maven_parent = self.commit("a Maven build that names a toolchain")
        self.write("src/main/java/g/A.java", "package g; class A { int fixed; }\n")
        self.write("src/test/java/g/ATest.java", "package g; class ATest {}\n")
        self.maven_fix = self.commit("its fix, with the test that lands with it")
        self.git("rm", "-q", "pom.xml")
        self.write("settings.gradle.kts", "rootProject.name = \"app\"\n")
        self.write("gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://services.gradle.org/distributions/gradle-9.9.9-bin.zip\n")
        self.write("gradle/gradle-daemon-jvm.properties", "toolchainVersion=26\n")
        self.write("build.gradle.kts", "java { toolchain { languageVersion = JavaLanguageVersion.of(8) } }\n")
        self.gradle_parent = self.commit("a Gradle build")
        self.write("src/main/java/g/A.java", "package g; class A { int again; }\n")
        self.write("src/test/java/g/ATest.java", "package g; class ATest { int again; }\n")
        self.gradle_fix = self.commit("its fix")
        self.write("src/main/java/g/A.java", "package g; class A { int alone; }\n")
        self.production_alone = self.commit("a landing that changes no test")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        self.jdks = self.dir / "jdks"
        for name, version in (("21.0.13-tem", "21.0.13+9-LTS"), ("25.0.5-tem", "25.0.5+8-LTS")):
            self.jdk(self.jdks / name, version)
        (self.dir / "mavens/3.9.9/bin").mkdir(parents=True)
        (self.dir / "mavens/3.9.9/bin/mvn").write_text("#!/bin/sh\n")
        self.profiles = self.dir / "profiles"
        (self.profiles / "made-up").mkdir(parents=True)
        (self.profiles / "made-up/app.json").write_text(json.dumps({"schema": template.PROFILE, "repository": "made-up/app", "repositories": ["https://snapshots.example.invalid/"],
            "settings": [{"id": "skip-x", "set": {"mavenFlags": ["-Dx.skip=true"]}, "reason": "its x plugin asks the network", "seenAt": [self.maven_fix], "judgment": "J13 of a made-up setup"}]}))
        environ = unittest.mock.patch.dict(os.environ, {"ITL_JDK_HOMES": str(self.jdks), "ITL_MAVEN_HOMES": str(self.dir / "mavens"), "ITL_JDK_STORE": str(self.dir / "held")})
        environ.start()
        self.addCleanup(environ.stop)
        root = unittest.mock.patch.object(setup, "ROOT", self.dir)
        root.start()
        self.addCleanup(root.stop)

    def jdk(self, home, version, implementor="Eclipse Adoptium"):
        (home / "bin").mkdir(parents=True)
        (home / "bin/java").write_text("#!/bin/sh\n")
        (home / "release").write_text(f'IMPLEMENTOR="{implementor}"\nJAVA_VERSION="{version.split("+")[0]}"\nJAVA_RUNTIME_VERSION="{version}"\n')
        return home

    def asked(self, fix, parent, said="landed-tests", **over):
        asked = self.request(sources=[{"name": "made-up", "mirror": str(self.mirror), "url": "https://github.com/Made-Up/app.git"}], tools=[],
                             operation={"base": {"path": "/usr/share/base-files"}, "view": {"env": "CASE_VIEW"}}, **over)
        asked["cases"][0].update(revisions={"fix": fix, "parent": parent}, template=said, pullRequest="https://github.com/made-up/app/pull/7")
        del asked["cases"][0]["jdk"], asked["cases"][0]["tasks"]
        return asked

    def call(self, command, path, **more):
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = command(argparse.Namespace(request=str(path), **more))
        return code, json.loads(printed.getvalue())

    @cost("tool")
    def test_what_a_pinned_tree_says_of_its_own_build_is_read_from_the_mirror_by_its_commit(self):
        self.assertEqual(template.detect(self.mirror, self.maven_fix), {"tool": "maven", "wrapper": None, "toolchains": [27], "daemonJvm": None})
        # A range, and the old way of writing 8: Log4j 2's `[1.8, 9)` was read as a JDK 1.
        self.git("checkout", "-q", "-b", "ranges", self.maven_fix)
        self.write("pom.xml", TOOLCHAIN_POM.replace("<version>27</version>", "<version>[1.8, 9)</version>"))
        ranged = self.commit("a toolchain stated as a range")
        self.git("checkout", "-q", "main")
        self.git("fetch", "-q", str(self.upstream), "ranges:ranges", cwd=self.mirror)
        self.assertEqual(template.detect(self.mirror, ranged)["toolchains"], [8])
        # A Gradle build's daemon JVM criteria are read; the many versions its scripts name for a test matrix are not.
        self.assertEqual(template.detect(self.mirror, self.gradle_fix), {"tool": "gradle", "wrapper": {"version": "9.9.9", "kind": "bin"}, "toolchains": [8, 26], "daemonJvm": 26})
        self.assertEqual(template.root_gradle_jdks("""def toolchainJdk = "26"
            if (experimental) { toolchainJdk = experimental }
            java { toolchain { languageVersion = JavaLanguageVersion.of(toolchainJdk) } }
            tasks.register("matrix") { java { toolchain { languageVersion = JavaLanguageVersion.of(28) } } }
            kotlin { jvmToolchain(21) }
            java.toolchain.languageVersion.set(JavaLanguageVersion.of(17))
            // kotlin.jvmToolchain(31)
        """), {17, 21, 26})
        self.assertEqual(template.maven_java_bounds("""<project><properties><java>17</java>
            <maven.compiler.release>${java}</maven.compiler.release></properties><build><plugins>
            <plugin><artifactId>maven-enforcer-plugin</artifactId><configuration><rules><requireJavaVersion>
            <version>[17,22)</version></requireJavaVersion></rules></configuration></plugin>
            </plugins></build><profiles><profile><properties><maven.compiler.release>30</maven.compiler.release>
            </properties></profile></profiles></project>"""), (17, 21))
        # The JDK its own build logic is compiled on is read, where the settings include that build: Caffeine's
        # gradle/plugins states a 25 beside a daemon on 26, and its profile said nothing of it.
        self.git("checkout", "-q", "-b", "logic", self.gradle_fix)
        self.write("settings.gradle.kts", "pluginManagement {\n  includeBuild(\"gradle/plugins\")\n}\nrootProject.name = \"app\"\n")
        self.write("gradle/plugins/build.gradle.kts", "plugins { `kotlin-dsl` }\njava.toolchain.languageVersion = JavaLanguageVersion.of(25)\n")
        self.write("examples/build.gradle.kts", "java.toolchain.languageVersion = JavaLanguageVersion.of(11)\n")
        logic = self.commit("a build whose logic names its own toolchain")
        self.git("checkout", "-q", "main")
        self.git("fetch", "-q", str(self.upstream), "logic:logic", cwd=self.mirror)
        self.assertEqual(template.detect(self.mirror, logic)["toolchains"], [8, 25, 26])
        self.assertIsNone(template.detect(self.mirror, self.fix)["tool"])
        with self.assertRaisesRegex(template.Problem, "is not in the mirror .*: pin first"):
            template.detect(self.mirror, "0" * 40)

    @cost("tool")
    def test_a_case_is_written_from_the_mirror_the_profile_and_the_machines_jdks_and_asks_for_the_jdk_it_lacks(self):
        """VF-097 items 5, 9, 10, 11 and 13: what three setups' make_request.py wrote by hand, each its own way."""
        asked = self.asked(self.maven_fix, self.maven_parent)
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        # Maven runs on the machine's 21; the 27 its toolchain names is asked for by its release, never offered as another.
        self.assertEqual([(t["id"], t["kind"]) for t in made["tools"]], [("jdk-21.0.13-9-LTS", "jdk"), ("jdk-temurin-27", "jdk-distribution"), ("maven-3.9.9", "tree")])
        spec, task = made["spec"], made["task"]
        self.assertEqual((spec["tool"], spec["jdk"], spec["repository"], spec["viewEnv"]), ("maven", "jdk-21.0.13-9-LTS", "made-up/app", "CASE_VIEW"))
        self.assertEqual(spec["jdks"], [{"id": "jdk-21.0.13-9-LTS", "feature": 21, "version": "21.0.13+9-LTS", "path": tilde(self.jdks / "21.0.13-tem")},
                                        {"id": "jdk-temurin-27", "feature": 27, "archive": "downloads/jdk-temurin-27.tar.gz"}])
        self.assertEqual([s["id"] for s in spec["settings"]], ["skip-x"])
        self.assertEqual((made["case"]["jdk"], made["case"]["tools"], made["case"]["operation"]),
                         ("jdk-21.0.13-9-LTS", ["jdk-21.0.13-9-LTS", "jdk-temurin-27", "maven-3.9.9"],
                          {"door": {"tools": ["maven"], "names": [template.CENTRAL, "https://snapshots.example.invalid/"]},
                           "repositories": [self.url, "https://snapshots.example.invalid/"]}))
        # The task is the product's step on the case's spec, whose digest is part of what the operation is.
        self.assertEqual([s["run"] for s in task["steps"]], [f'python3 jobs/case_task.py {FOLDER}/cases/S48.json {name} "$ITL_READINESS_OUT"' for name in ("fix", "parent", "transplant")])
        self.assertEqual(task["describes"]["spec"], {"path": f"{FOLDER}/cases/S48.json", "sha256": hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()})
        # The step's own code is part of what the operation describes: a step that changed is resolved again, and does
        # not meet the receipt of the step before (Tika #3543's replay, 2026-12-03).
        self.assertEqual(task["describes"]["templateSha256"], template.behavior_digest("maven"))
        allowed = self.asked(self.maven_fix, self.maven_parent, {"task": "landed-tests", "parentFailures": "allowed"})
        protected = template.expanded(allowed, allowed["cases"][0], FOLDER, profiles=self.profiles)
        self.assertEqual(protected["task"]["tests"]["reports"], ["reports/fix/**/TEST-*.xml"])
        self.assertEqual((task["level"], task["describes"]["profile"]), ("tests-run", {"repository": "made-up/app", "settings": ["skip-x"]}))
        # Each side's inventory of archives is an output whose receipt records every archive at both levels, and
        # the built artifacts folder is optionally retained by digest so domain workers can reuse verified JARs.
        self.assertEqual(task["outputs"], [{"path": "tests-fix.json"}, {"path": "artifacts-fix.json", "archives": True},
                                           {"path": "tests-parent.json"}, {"path": "artifacts-parent.json", "archives": True}, {"path": "tests-transplant.json"},
                                           {"path": "artifacts", "tree": True, "optional": True}])
        # The resolution builds the three of them offline. Its fetch run leaves out the transplant, and the job builds nothing.
        runs = lambda steps: [s["run"].split()[3] for s in steps]      # noqa: E731
        self.assertEqual((runs(task["steps"]), runs(task["fetchSteps"]), runs(task["consumer"]["steps"])), (["fix", "parent", "transplant"], ["fix", "parent"], ["verify"]))
        self.assertEqual(task["tests"]["reports"], ["reports/fix/**/TEST-*.xml", "reports/parent/**/TEST-*.xml"])
        self.assertNotIn("CASE_PARENT_TESTS", json.dumps(made))
        self.assertNotIn("argLine", json.dumps(made))
        # A claim that names an exact release gets that release, though the machine holds another of the version.
        exact = self.asked(self.maven_fix, self.maven_parent, {"task": "landed-tests", "jdkExact": {"21": "21.0.2+13"}, "set": {"mavenFlags": ["-Dsurefire.toolchain.version=21"]},
                                                                   "why": "the brief's claims are about JDK 21.0.2+13", "tests": ["app:g.ATest"]})
        made = template.expanded(exact, exact["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual((made["tools"][0], made["spec"]["jdk"], made["spec"]["tests"]),
                         ({"id": "jdk-temurin-21.0.2-13", "kind": "jdk-distribution", "vendor": "temurin", "feature": 21, "version": "21.0.2+13", "as": "downloads/jdk-temurin-21.0.2-13.tar.gz", "autoInstall": True},
                          "jdk-temurin-21.0.2-13", ["app:g.ATest"]))
        self.assertEqual(made["spec"]["settings"][-1], {"id": "this-case", "set": {"mavenFlags": ["-Dsurefire.toolchain.version=21"]}, "reason": "the brief's claims are about JDK 21.0.2+13"})

    @cost("tool")
    def test_a_jdk_is_offered_as_another_version_only_by_a_judgment_on_record_which_the_task_then_carries(self):
        """VF-097 item 13: aliasing stays possible only as a recorded judgment that the run's claims carry."""
        alias = {"offeredAs": 27, "jdk": "jdk-25.0.5-8-LTS", "judgment": 1}
        asked = self.asked(self.maven_fix, self.maven_parent, {"task": "landed-tests", "jdk": 25, "aliases": [alias]})
        for judgments in ([], [{"what": "a call about something", "rely": "may"}]):
            with self.assertRaisesRegex(template.Problem, "offered as another version \\(jdk-25.0.5-8-LTS as 27\\) only by a judgment call on record"):
                template.expanded(asked, asked["cases"][0], FOLDER, judgments, self.profiles)
        made = template.expanded(asked, asked["cases"][0], FOLDER, [{"what": "the 27 its toolchain selects is not released yet", "rely": "may-not"}], self.profiles)
        self.assertEqual(([t["id"] for t in made["tools"]], made["spec"]["aliases"], made["task"]["describes"]["aliases"]), (["jdk-25.0.5-8-LTS", "maven-3.9.9"], [alias], [alias]))

    @cost("tool")
    def test_maven_wrapper_is_selected_per_side_and_an_older_install_does_not_change_the_default(self):
        self.git("checkout", "-q", "-b", "maven-wrapper", self.maven_fix)
        wrapper = "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.zip"
        self.write(".mvn/wrapper/maven-wrapper.properties", f"distributionUrl={wrapper}\ndistributionSha256Sum={'a'*64}\n")
        fix = self.commit("use the pinned Maven distribution")
        self.git("fetch", "-q", str(self.upstream), "maven-wrapper:maven-wrapper", cwd=self.mirror)
        asked = self.asked(fix, self.maven_parent)
        folder = Path(os.environ["ITL_MAVEN_HOMES"])
        for version in ("3.10.0", "3.9.16"):
            binary = folder / version / "bin/mvn"
            binary.parent.mkdir(parents=True)
            binary.touch()
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        tools = [t for t in made["tools"] if t["kind"] == "maven-distribution"]
        self.assertEqual([(t["url"], t["sha256"]) for t in tools], [(wrapper, "a" * 64)])
        self.assertEqual(made["spec"]["mavenBySide"]["fix"]["archive"], tools[0]["as"])
        self.assertTrue(made["spec"]["mavenBySide"]["parent"]["path"].endswith("/3.10.0"))
        self.assertEqual(setup.wrapper_of(self.mirror, fix, "maven"), {"url": wrapper, "sha256": "a"*64})

    @cost("tool")
    def test_a_gradle_case_names_each_pins_own_wrapper_distribution_and_keeps_its_home(self):
        asked = self.asked(self.gradle_fix, self.gradle_parent)
        # The option of setup-three-builds-trial is gone. A request that still has it gets the builds of every other.
        before = {**asked["cases"][0], "template": {"task": "landed-tests", "fetch": "resolve"}}
        self.assertEqual([s["name"] for s in template.expanded(asked, before, FOLDER, [], self.profiles)["task"]["fetchSteps"]], ["fix", "parent"])
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual([(t["id"], t["kind"]) for t in made["tools"]], [("jdk-temurin-8", "jdk-distribution"), ("jdk-temurin-26", "jdk-distribution"), ("gradle-9.9.9", "gradle-distribution")])
        self.assertEqual(made["tools"][-1], {"id": "gradle-9.9.9", "kind": "gradle-distribution", "version": "9.9.9", "wrapperOf": {"source": "made-up", "revision": self.gradle_fix},
                                            "as": "downloads/gradle-9.9.9-bin.zip"})
        self.assertEqual((made["spec"]["tool"], made["task"]["describes"]["gradleHome"], made["case"]["operation"]["door"]),
                         ("gradle", "the step's own, kept between a resolution's rounds", {"tools": ["gradle"], "names": [template.CENTRAL, "https://snapshots.example.invalid/"]}))
        self.assertNotIn('"rounds":', json.dumps(made))      # how long a resolution goes on is the resolver's to decide (VF-097 item 3)
        # A landing that changed no test class, in a case that names none, promises no test: its task builds, and is
        # ready at the level builds (Guava #8921 changed two production files alone). A case that names a class runs it.
        alone = self.asked(self.production_alone, self.gradle_fix)
        made = template.expanded(alone, alone["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual((made["task"]["level"], "tests" in made["task"], [s["name"] for s in made["task"]["consumer"]["steps"] if "promises" in s]), ("builds", False, []))
        self.assertIn("the landing changed no test class and the case names none", made["task"]["describes"]["tests"])
        self.assertEqual(setup.problems({**alone, "tools": made["tools"], "cases": [{**alone["cases"][0], **made["case"], "tasks": [made["task"]]}]}), [])
        named = self.asked(self.production_alone, self.gradle_fix, {"task": "landed-tests", "tests": [".:g.ATest"]})
        made = template.expanded(named, named["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual((made["task"]["level"], made["task"]["tests"]["min"], "tests" in made["task"]["describes"]), ("tests-run", 1, False))
        self.assertNotIn("jarModules", made["spec"])
        # A caller needs an unchanged fixture module alongside the changed production module.
        case = named["cases"][0]
        case["template"]["runtime"] = ["."]
        self.assertNotIn("jarModules", template.expanded(named, case, FOLDER, [], self.profiles)["spec"])
        case["template"]["runtime"] = [".", "fixtures"]
        expanded = template.expanded(named, case, FOLDER, [], self.profiles)
        self.assertEqual(expanded["spec"]["jarModules"], [".", "fixtures"])
        self.assertEqual(expanded["spec"]["runtime"], [".", "fixtures"])
        self.assertNotEqual(expanded["task"]["describes"]["spec"]["sha256"], made["task"]["describes"]["spec"]["sha256"])
        # Spring-01 C09 only changed src/main/java24. Keep its owning JAR even
        # with explicitly chosen tests, and respect a case's explicit override.
        self.write("spring-core/src/main/java24/org/example/Factory.java", "class Factory {}")
        self.write("other/src/test/java24/org/example/FactoryTest.java", "class FactoryTest {}")
        versioned = self.commit("Gradle multi-release change")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        named = self.asked(versioned, self.production_alone, {"task": "landed-tests", "tests": [".:g.ATest"]})
        case = named["cases"][0]
        built = template.expanded(named, case, FOLDER, [], self.profiles)
        self.assertEqual(built["spec"]["jarModules"], ["spring-core"])
        self.assertEqual(built["task"]["level"], "tests-run")
        case["template"]["runtime"] = ["fixtures"]
        self.assertEqual(template.expanded(named, case, FOLDER, [], self.profiles)["spec"]["jarModules"],
                         ["fixtures", "spring-core"])
        case["template"]["jarModules"] = ["explicit"]
        self.assertEqual(template.expanded(named, case, FOLDER, [], self.profiles)["spec"]["jarModules"], ["explicit"])
        self.assertEqual(template.gradle_jar_modules(["src/main/java9/p/F.java", "m/src/main/java/p/A.java",
                         "m/src/main/java21/p/A.java", "r/src/main/resources/lookup", "t/src/test/java24/p/T.java"], True),
                         [".", "m", "r"])
        # A tree that is no build the template knows says so, with what to do.
        plain = self.asked(self.fix, self.parent)
        with self.assertRaisesRegex(template.Problem, "has neither a pom.xml nor a Gradle build"):
            template.expanded(plain, plain["cases"][0], FOLDER, [], self.profiles)

    @cost("tool")
    def test_a_case_starts_from_its_profiles_prepared_file_project_names_and_memory_with_nothing_set_by_hand(self):
        """VF-097 item 15 and the three profiles 47's setup did not write: the address of a prepared file is filled
        from what each pin's tree states, and the file is a tool the pin job pins and a resolution fetches."""
        self.git("checkout", "-q", "-b", "fetches", self.gradle_parent)
        self.write("gradle/libs.versions.toml", "[versions]\nlib = \"1.0\"\n")
        parent = self.commit("a build whose own task fetches the released lib")
        self.write("gradle/libs.versions.toml", "[versions]\nlib = \"1.1\"\n")
        self.write("src/main/java/g/A.java", "package g; class A { int fetched; }\n")
        self.write("src/test/groovy/g/ASpec.groovy", "package g\nclass ASpec extends Specification {}\n")
        fix = self.commit("its fix, with a specification")
        self.git("checkout", "-q", "main")
        self.git("fetch", "-q", str(self.upstream), "fetches:fetches", cwd=self.mirror)
        said = {"reason": "found in a withheld log", "seenAt": [fix], "judgment": "J14 of a made-up setup"}
        (self.profiles / "made-up/app.json").write_text(json.dumps({
            "schema": template.PROFILE, "repository": "made-up/app",
            "layout": {"main": r"^(?:(.*)/)?src/main/java/(.+)\.java$", "test": r"^(?:(.*)/)?src/test/(?:java|groovy)/(.+)\.(?:java|groovy)$", "names": r"^\w*(Test|Spec)$", "reason": "Spock"},
            "resources": {"cpus": 4, "memory": "12G", "memoryLimit": "16G", **said},
            "prepared": [{"id": "the-lib", "url": "https://repo1.example.invalid/g/lib/{version}/lib-{version}.jar", "from": self.url + "g/lib/{version}/lib-{version}.jar",
                          "version": {"path": "gradle/libs.versions.toml", "pattern": "^lib = \"([^\"]+)\""}, "serve": True, "sha256": {"1.1": "a" * 64}, **said}],
            "settings": [{"id": "skip-the-download", "set": {"gradleFlags": ["-x", "download"]}, "when": {"withoutPrepared": ["the-lib"]}, **said},
                         {"id": "names", "set": {"gradleProject": "app-{folder}"}, **said}]}))
        asked = self.asked(fix, parent, {"task": "landed-tests", "runtime": True})
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        files = [t for t in made["tools"] if t["kind"] == "file"]
        self.assertEqual(files, [{"id": "prepared-the-lib-1.1", "kind": "file", "url": self.url + "g/lib/1.1/lib-1.1.jar", "as": "downloads/prepared/the-lib/1.1/lib-1.1.jar", "sha256": "a" * 64},
                                 {"id": "prepared-the-lib-1.0", "kind": "file", "url": self.url + "g/lib/1.0/lib-1.0.jar", "as": "downloads/prepared/the-lib/1.0/lib-1.0.jar"}])
        self.assertEqual(made["spec"]["prepared"], [
            {"id": "the-lib", "tool": "prepared-the-lib-1.1", "opens": "https://repo1.example.invalid/g/lib/1.1/lib-1.1.jar", "from": self.url + "g/lib/1.1/lib-1.1.jar",
             "path": "downloads/prepared/the-lib/1.1/lib-1.1.jar", "sides": ["fix"], "version": "1.1", "serve": True},
            {"id": "the-lib", "tool": "prepared-the-lib-1.0", "opens": "https://repo1.example.invalid/g/lib/1.0/lib-1.0.jar", "from": self.url + "g/lib/1.0/lib-1.0.jar",
             "path": "downloads/prepared/the-lib/1.0/lib-1.0.jar", "sides": ["parent"], "version": "1.0", "serve": True}])
        self.assertTrue(set(t["id"] for t in files) <= set(made["case"]["tools"]))
        task = made["task"]
        # The memory the project needs is the task's, with no word of who said so in what a job is given; the
        # specification is a landed test class; the runtime closure is asked for; and the operation says all three.
        self.assertEqual((task["resources"], task["level"], made["spec"]["runtime"], made["spec"]["layout"]["names"]),
                         ({"cpus": 4, "memory": "12G", "memoryLimit": "16G"}, "tests-run", True, r"^\w*(Test|Spec)$"))
        self.assertEqual([p["how"] for p in task["describes"]["prepared"]], ["answered on loopback at the address the build opens"] * 2)
        self.assertIn("the runtime closure of each changed module is kept", task["describes"]["runtime"])
        self.assertEqual(setup.problems({**asked, "tools": made["tools"], "cases": [{**asked["cases"][0], **made["case"], "tasks": [task]}]}), [])
        # A case may go without the file, by name, and then carries its recorded alternative; a name of nothing is refused.
        without = self.asked(fix, parent, {"task": "landed-tests", "withoutPrepared": ["the-lib"]})
        made = template.expanded(without, without["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(([t for t in made["tools"] if t["kind"] == "file"], "prepared" in made["spec"], made["spec"]["withoutPrepared"], made["task"]["describes"]["withoutPrepared"]),
                         ([], False, ["the-lib"], ["the-lib"]))
        unknown = self.asked(fix, parent, {"task": "landed-tests", "withoutPrepared": ["something"]})
        with self.assertRaisesRegex(template.Problem, "`withoutPrepared` names no prepared file of made-up/app's profile: something"):
            template.expanded(unknown, unknown["cases"][0], FOLDER, [], self.profiles)

    @cost("tool")
    def test_a_file_whose_repository_states_a_sha1_alone_is_fetched_once_by_the_pin_job_and_pinned_by_its_sha256(self):
        """Maven Central states a sha1 beside much of what it holds and no sha256: a prepared file from there is held
        to that sha1 by the pin job, and pinned by the sha256 of those bytes for every fetch after."""
        data = b"the released jar"
        self.publish("g/lib/1.0/lib-1.0.jar", data)
        tool = {"id": "prepared-the-lib-1.0", "kind": "file", "url": self.url + "g/lib/1.0/lib-1.0.jar", "as": "downloads/prepared/the-lib/1.0/lib-1.0.jar"}
        pins = self.pin(self.request(tools=[tool]))
        entry = self.entry(pins, "tool:prepared-the-lib-1.0")
        self.assertEqual((pins["problems"], entry["sha256"], entry["as"]), ([], hashlib.sha256(data).hexdigest(), "downloads/prepared/the-lib/1.0/lib-1.0.jar"))
        self.assertIn("the publisher's sha1 at", entry["pinnedBy"][0])
        self.assertNotIn("checksumAsked", entry)
        # A file that is not what the sha1 beside it says is a problem of the pin, never pinned by what arrived.
        (self.repository / "g/lib/1.0/lib-1.0.jar").write_bytes(b"something else")
        blocked = self.pin(self.request(tools=[tool]))
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("is not the sha1 its repository states beside it", blocked["problems"][0])
        # With no checksum of any kind beside it, nothing pins it, as before.
        self.publish("g/lib/2.0/lib-2.0.jar", data, checksum=False)
        bare = self.pin(self.request(tools=[{**tool, "id": "prepared-the-lib-2.0", "url": self.url + "g/lib/2.0/lib-2.0.jar"}]))
        self.assertIn("nothing pins", bare["problems"][0])

    @cost("tool")
    def test_the_record_flags_a_setting_that_readied_a_task_and_is_in_no_profile(self):
        """47's settings stayed in three cases' records. A stand-in setup whose case is given a setting no profile
        holds is flagged by the record, and is not once the profile holds it."""
        asked = self.asked(self.gradle_fix, self.gradle_parent, {"task": "landed-tests", "set": {"gradleFlags": ["-x", ":buildSrc:test"], "mavenFlags": ["-Dx.skip=true"]},
                                                                   "why": "buildSrc's own tests fail offline"})
        with unittest.mock.patch.object(template, "PROFILES", self.profiles):
            flagged = setup.unprofiled(asked)
            self.assertEqual(flagged, [{"case": "S48", "repository": "made-up/app", "profile": "jobs/profiles/made-up/app.json", "kind": "setting",
                                        "lacking": ["gradleFlags: -x :buildSrc:test"], "why": "buildSrc's own tests fail offline",
                                        "revisions": sorted([self.gradle_fix, self.gradle_parent])}])
            document = setup.record(asked, "verification/setups/made-up/request.json", None, {"jobs": [], "readiness": []}, [])
            self.assertEqual(document["unprofiled"], flagged)
            page = setup.render(document)
            self.assertIn("**Not yet in a build profile:**", page)
            self.assertIn("S48: its own setting is in no build profile (gradleFlags: -x :buildSrc:test): buildSrc's own tests fail offline. Propose the change to "
                          "`jobs/profiles/made-up/app.json` in `profile-proposal.json` with its reason, revisions and judgment", page)
            # Once the profile holds it, nothing is flagged and the page has no such part.
            profile = json.loads((self.profiles / "made-up/app.json").read_text())
            profile["settings"].append({"id": "skip-buildsrc-tests", "set": {"gradleFlags": ["-x", ":buildSrc:test"]}, "reason": "they fail offline",
                                        "seenAt": [self.gradle_fix], "judgment": "J16 of a made-up setup"})
            (self.profiles / "made-up/app.json").write_text(json.dumps(profile))
            document = setup.record(asked, "verification/setups/made-up/request.json", None, {"jobs": [], "readiness": []}, [])
            self.assertNotIn("unprofiled", document)
            self.assertNotIn("Not yet in a build profile", setup.render(document))
            # Per-PR test selectors (`tests`) are specific to a landing and are not flagged as missing from the repository profile.
            with_tests = self.asked(self.maven_fix, self.maven_parent, {"task": "landed-tests", "tests": [".:g.NeighborTest"]})
            self.assertEqual(setup.unprofiled(with_tests), [])
            # A resolution asked for again with more memory than its task states is flagged the same way.
            job = self.dir / "verification/jobs/resolve-1.json"
            job.parent.mkdir(parents=True)
            job.write_text(json.dumps({"resources": {"cpus": 4, "memory": "12G", "memoryLimit": "16G"}}))
            item = {"case": "S48", "task": "landed-tests", "key": "k" * 64, "operation": {"resources": {"cpus": 4, "memory": "6G"}}}
            view = {"jobs": [{"id": "resolve-1", "path": "verification/jobs/resolve-1.json"}], "readiness": [{"key": "k" * 64, "resolvers": ["resolve-1"]}]}
            with unittest.mock.patch.object(setup, "planned", lambda request, lock: [item]):
                more = setup.unprofiled(asked, view, {"state": "pinned"})
                self.assertEqual([(r["kind"], r["lacking"]) for r in more], [("resources", [
                    'resources: the resolution resolve-1 was given memory 12G, memoryLimit 16G, and the task states {"memory": "6G"}'])])
                job.write_text(json.dumps({"resources": {"cpus": 4, "memory": "6G"}}))
                self.assertEqual(setup.unprofiled(asked, view, {"state": "pinned"}), [])

    @cost("tool")
    def test_the_record_says_which_prepared_file_a_build_was_answered_with_and_which_runtime_closure_was_kept(self):
        item = {"case": "S48", "task": "landed-tests", "key": "ab" * 32, "operation": {"describes": {"template": template.SCRIPT, "profile": {"repository": "made-up/app", "settings": ["skip", "this-case"]}}}}
        wrote = {f"{FOLDER}/out/S48/landed-tests/tests-fix.json": {"decisions": {
                     "buildOn": "jdk-26", "jdks": {"jdk-26": {"version": "26.0.2.1+1"}}, "profile": [{"id": "skip", "applied": False, "why": "the step is given the prepared file"}, {"id": "this-case", "applied": True}],
                     "prepared": [{"id": "the-lib", "opens": "https://repo1.example.invalid/lib-1.1.jar", "sha256": "c" * 64, "bytes": 9, "served": 2}],
                     "runtime": {"jcache": {"entries": 5, "siblings": ["caffeine-3.3.0-SNAPSHOT.jar"]}}}},
                 f"{FOLDER}/out/S48/landed-tests/tests-parent.json": {"decisions": {
                     "buildOn": "jdk-26", "jdks": {"jdk-26": {"version": "26.0.2.1+1"}}, "profile": [{"id": "skip", "applied": True}], "withoutPrepared": ["the-lib"],
                     "prepared": [{"id": "unasked", "opens": "https://repo1.example.invalid/other.jar", "sha256": "d" * 64, "bytes": 9, "served": 0}],
                     "specNotTheOperations": "the spec at cases/S48.json (111111111111) is not the one the operation abababababab describes (222222222222)"}}}
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (json.dumps(wrote[name]).encode() if job and name in wrote else None, "passed")):
            decided = setup.template_decisions(item, {"id": "20261203-000000-made-up"}, FOLDER, None)
        may, may_not = "\n".join(decided["may"]), "\n".join(decided["mayNot"])
        self.assertIn("at the fix, the prepared file the-lib (sha256 cccccccccccc, pinned by the lock) was answered on loopback 2 time(s) where the build's own task opened "
                      "https://repo1.example.invalid/lib-1.1.jar: the task that fetches it by itself ran as the build has it, on those bytes.", may)
        self.assertIn("at the fix, the runtime closure was kept: jcache: 5 entries, with the sibling jar(s) caffeine-3.3.0-SNAPSHOT.jar. A caller's class path is made from the receipt "
                      "(`python3 jobs/classpath.py write abababababab --module MODULE`), not by hand.", may)
        self.assertIn("at the parent, the case went without the profile's prepared file(s) the-lib, and their recorded alternative applied (skip)", may_not)
        self.assertIn("at the parent, the prepared file unasked was served and the build never asked for https://repo1.example.invalid/other.jar", may_not)
        self.assertIn("at the parent: the spec at cases/S48.json (111111111111) is not the one the operation", may_not)
        # A case's own setting is not the profile's: the record named a profile file that did not exist (47's Spring Boot).
        self.assertIn("it starts from the build profile of made-up/app (skip);", may)
        self.assertIn("it is given a setting of its own by the request (`this-case`), beside what the repository's profile holds.", may)
        self.assertNotIn("(skip, this-case)", may)

    @cost("tool")
    def test_expand_writes_the_request_and_each_cases_spec_and_says_what_comes_next(self):
        path = self.dir / "request.json"
        path.write_text(json.dumps(self.asked(self.maven_fix, self.maven_parent)))
        with unittest.mock.patch.object(template, "PROFILES", self.profiles):
            code, said = self.call(setup._expand, path)
            self.assertEqual((code, said["changed"], said["specs"], said["toolsAdded"]),
                             (0, True, [f"{FOLDER}/cases/S48.json"], ["jdk-21.0.13-9-LTS", "jdk-temurin-27", "maven-3.9.9"]))
            self.assertIn("pin again", said["next"][0])
            written = json.loads(path.read_text())
            self.assertEqual(([t["name"] for t in written["cases"][0]["tasks"]], written["cases"][0]["template"], setup.problems(written)), (["landed-tests"], "landed-tests", []))
            self.assertEqual(json.loads((self.dir / FOLDER / "cases/S48.json").read_text())["revisions"], {"fix": self.maven_fix, "parent": self.maven_parent})
            # Asked again with nothing changed, it writes nothing; a pin the mirror lacks waits for the pin job.
            self.assertEqual(self.call(setup._expand, path)[1]["changed"], False)
            # Asked again after the profile gained a repository, the case gets it, though the expansion before wrote
            # the case's repositories; one the case names beyond them stays, after them.
            profile = json.loads((self.profiles / "made-up/app.json").read_text())
            (self.profiles / "made-up/app.json").write_text(json.dumps({**profile, "repositories": [*profile["repositories"], "https://more.example.invalid/"]}))
            written["cases"][0]["operation"]["repositories"].append("https://own.example.invalid/")
            path.write_text(json.dumps(written))
            self.assertEqual(self.call(setup._expand, path)[1]["changed"], True)
            written = json.loads(path.read_text())
            # `prepare` expands a case again for what was asked of it, not for a profile or a template that changed since.
            self.assertFalse(setup.unexpanded(written))
            case = written["cases"][0]
            for other in ({"template": {"task": "landed-tests", "runtime": True}}, {"tasks": []}, {"revisions": {**case["revisions"], "fix": "1" * 40}}):
                self.assertTrue(setup.unexpanded({"cases": [{**case, **other}]}), other)
            old = {**case, "tasks": [{k: v for k, v in t.items() if k != "expandedFor"} for t in case["tasks"]]}
            self.assertFalse(setup.unexpanded({"cases": [old]}))
            different = {**old, "revisions": {**old["revisions"], "fix": "1" * 40}}
            self.assertTrue(setup.unexpanded({"cases": [different]}))
            # The door answers under each repository's own name too, for a test that asks one past the build tool.
            named = [f"https://{host}.example.invalid/" for host in ("more", "own")] + [template.CENTRAL, "https://snapshots.example.invalid/"]
            self.assertEqual(written["cases"][0]["operation"], {"door": {"tools": ["maven"], "names": named}, "repositories": [
                self.url, "https://snapshots.example.invalid/", "https://more.example.invalid/", "https://own.example.invalid/"]})
            written["cases"].append({**self.asked("0" * 40, self.maven_parent)["cases"][0], "case": "S49"})
            path.write_text(json.dumps(written))
            code, said = self.call(setup._expand, path)
            self.assertEqual((code, [w["case"] for w in said["waiting"]]), (0, ["S49"]))
            self.assertIn("again, once the pin job has brought the pins 1 case(s) wait for", said["next"][-1])

    @cost("tool")
    def test_a_jdk_distribution_is_pinned_by_its_publishers_checksum_and_a_fetched_one_is_held_as_a_folder(self):
        """VF-097 item 13: fetched by checksum, as a Gradle or a Maven distribution already is."""
        packed = self.dir / "packed"
        self.jdk(packed / "jdk-27.0.1+9", "27.0.1+9")
        with tarfile.open(self.dir / "jdk27.tar.gz", "w:gz") as archive:
            archive.add(packed / "jdk-27.0.1+9", "jdk-27.0.1+9")
        data = (self.dir / "jdk27.tar.gz").read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        self.publish("temurin27/jdk-27.0.1+9/OpenJDK27U_27.0.1_9.tar.gz", data, checksum=False)       # asked for as jdk-27.0.1%2B9, as the publisher's addresses are
        self.publish("latest/27.json", json.dumps([{"release_name": "jdk-27.0.1+9", "binary": {"package": {
            "link": self.url + "temurin27/jdk-27.0.1%2B9/OpenJDK27U_27.0.1_9.tar.gz", "checksum": digest}}}]).encode(), checksum=False)
        by_feature = {"id": "jdk-temurin-27", "kind": "jdk-distribution", "vendor": "temurin", "feature": 27, "as": "downloads/jdk-temurin-27.tar.gz", "latest": self.url + "latest/{feature}.json"}
        by_release = {"id": "jdk-temurin-27.0.1-9", "kind": "jdk-distribution", "vendor": "temurin", "feature": 27, "version": "27.0.1+9", "as": "downloads/jdk-temurin-27.0.1-9.tar.gz"}
        with unittest.mock.patch.object(setup, "TEMURIN", self.url + "temurin{feature}/jdk-{quoted}/OpenJDK{feature}U_{flat}.tar.gz"):
            # Named by its feature version: the publisher's index says which release is the latest, where it is and its checksum.
            pins = self.pin(self.request(tools=[by_feature]))
            entry = self.entry(pins, "tool:jdk-temurin-27")
            self.assertEqual((pins["problems"], entry["version"], entry["sha256"], entry["url"], entry["as"]),
                             ([], "27.0.1+9", digest, self.url + "temurin27/jdk-27.0.1%2B9/OpenJDK27U_27.0.1_9.tar.gz", "downloads/jdk-temurin-27.tar.gz"))
            self.assertIn("the publisher's index of its latest release of JDK 27", entry["pinnedBy"][0])
            # Named by its exact release: its address by the publisher's naming, pinned by nothing until a checksum is beside it.
            blocked = self.pin(self.request(tools=[by_release]))
            self.assertEqual(blocked["state"], "blocked")
            self.assertIn("tool jdk-temurin-27.0.1-9: nothing pins", blocked["problems"][0])
            self.publish("temurin27/jdk-27.0.1+9/OpenJDK27U_27.0.1_9.tar.gz.sha256.txt", f"{digest}  OpenJDK27U_27.0.1_9.tar.gz\n".encode(), checksum=False)
            pins = self.pin(self.request(tools=[by_release]))
            entry = self.entry(pins, "tool:jdk-temurin-27.0.1-9")
            self.assertEqual((pins["problems"], entry["sha256"], entry["version"], entry["feature"], entry["vendor"]), ([], digest, "27.0.1+9", 27, "temurin"))
            self.assertEqual(entry["pinnedBy"], [f"the publisher's checksum at {self.url}temurin27/jdk-27.0.1%2B9/OpenJDK27U_27.0.1_9.tar.gz.sha256.txt"])
            # An index that answers with no release is a problem of the pin, not a guess.
            self.publish("latest/28.json", b"[]", checksum=False)
            none = self.pin(self.request(tools=[{**by_feature, "id": "jdk-temurin-28", "feature": 28}]))
            self.assertIn("names no release of JDK 28", none["problems"][0])
            # A tool whose address could not be learned is an entry that says so, and the lock made of it is a lock,
            # blocked: the first setup's lock could not be written at all for want of the entry's address.
            unknown = self.entry(none, "tool:jdk-temurin-28")
            self.assertEqual((sorted(unknown), "names no release of JDK 28" in unknown["unresolved"]), (["id", "kind", "unresolved"], True))
            self.assertEqual(setup.lock_problems({"schema": setup.LOCK, "batch": "made-up", "state": "blocked", "problems": none["problems"], "entries": none["entries"]}), [])
            self.assertNotEqual(setup.lock_problems({"schema": setup.LOCK, "batch": "made-up", "state": "blocked", "problems": none["problems"],
                                                     "entries": [{"id": "tool:x", "kind": "jdk-distribution"}]}), [])      # neither an address nor why there is none
        # Held as a folder once a resolution has fetched it: the file the runner's pool keeps, against the lock's digest.
        path = self.dir / "request.json"
        path.write_text(json.dumps(self.request(tools=[by_release, {"id": "toolchain-3", "kind": "jdk", "path": str(self.toolchain)}])))
        (self.dir / FOLDER).mkdir(parents=True)
        (self.dir / FOLDER / "input-lock.json").write_text(json.dumps({"schema": setup.LOCK, "entries": [entry]}))
        store = readiness.Store(self.dir / "store")
        with unittest.mock.patch.dict(os.environ, {"ITL_READINESS_STORE": str(store.root)}):
            code, said = self.call(setup.cmd_hold_jdks, path)
            self.assertEqual((code, said["jdks"][0]["state"]), (0, "not fetched on this runner yet: a task that names it fetches it"))
            store.pool(entry["url"], self.dir / "jdk27.tar.gz", "an operation's sha256")
            code, said = self.call(setup.cmd_hold_jdks, path)
            held = self.dir / "held/jdk-temurin-27.0.1-9"
            self.assertEqual((code, said["jdks"]), (0, [{"tool": "jdk-temurin-27.0.1-9", "version": "27.0.1+9", "sha256": digest, "state": "held", "path": tilde(held), "release": "27.0.1+9"}]))
            # The next setup finds it among the machine's JDKs, and names it as a folder pinned by its tree.
            with unittest.mock.patch.dict(os.environ, {"ITL_JDK_HOMES": str(self.dir / "held")}):
                self.assertEqual(template.jdk_for(27, "27.0.1+9", template.machine_jdks()), {"id": "jdk-27.0.1-9", "kind": "jdk", "path": tilde(held), "feature": 27, "version": "27.0.1+9"})
            # A file that is not the one the lock pins is not unpacked, and a folder that is another release is not passed off.
            (self.dir / FOLDER / "input-lock.json").write_text(json.dumps({"schema": setup.LOCK, "entries": [{**entry, "id": "tool:other", "sha256": "0" * 64}, {**entry, "version": "27.0.2+1"}]}))
            code, said = self.call(setup.cmd_hold_jdks, path)
            self.assertEqual(code, 1)
            self.assertIn("is not the one the lock pins", said["jdks"][0]["state"])
            self.assertIn("is 27.0.1+9, not the 27.0.2+1 the lock names", said["jdks"][1]["state"])
            self.assertTrue((held / "release").is_file())      # what was held before this call is not this call's to remove
            # An archive that unpacks to another release than the lock names leaves no folder under that name.
            (self.dir / FOLDER / "input-lock.json").write_text(json.dumps({"schema": setup.LOCK, "entries": [{**entry, "id": "tool:jdk-temurin-27.0.9-1", "version": "27.0.9+1"}]}))
            code, said = self.call(setup.cmd_hold_jdks, path)
            self.assertEqual((code, said["jdks"][0]["state"]), (1, "refused: the archive the lock pins unpacks to 27.0.1+9, not the 27.0.9+1 the lock names; nothing is held"))
            self.assertEqual(sorted(p.name for p in (self.dir / "held").iterdir()), ["jdk-temurin-27.0.1-9"])

    @cost("tool")
    def test_a_mirror_that_cannot_serve_a_pin_says_so_at_the_pin_before_a_task_is_asked_for(self):
        """VF-097 item 5: this machine's commons-codec.git was a partial clone, and a setup found out from its first
        withheld tasks."""
        self.assertEqual(setup.complete(self.mirror, self.maven_fix), 0)
        self.git("config", "uploadpack.allowFilter", "true")
        partial = self.dir / "mirrors/partial.git"
        subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none", f"file://{self.upstream}", str(partial)], check=True, capture_output=True)
        self.assertGreater(setup.complete(partial, self.maven_fix), 0)
        asked = self.asked(self.maven_fix, self.maven_parent)
        asked["sources"][0]["mirror"] = str(partial)
        del asked["cases"][0]["template"]
        asked["cases"][0]["tasks"] = []
        pins = self.pin(asked)
        self.assertEqual(pins["state"], "blocked")
        self.assertRegex(pins["problems"][0], rf"revision {self.maven_fix} of made-up: the mirror .*partial.git lacks \d+ object\(s\) of its tree \(a partial or shallow clone\)")
        self.assertGreater(self.entry(pins, f"revision:made-up@{self.maven_fix}")["missingObjects"], 0)

    @cost("tool")
    def test_a_gradle_build_runs_on_a_jdk_its_own_gradle_runs_on(self):
        """Gradle says which Java it runs on. Four Spring Boot setups each found by a failure that 8.14 doesn't run on 25."""
        for version, feature, runs in (("8.14.4", 25, False), ("8.14.4", 24, True), ("8.14.4", 17, True), ("9.0", 11, False), ("9.8.1", 25, True), ("9.0", 25, False),
                                       ("7.6.1", 21, False), ("5.6.4", 8, True), ("9.9", 28, True), ("9.10", 26, True)):
            self.assertEqual(template.gradle_runs_on(version, feature), runs, (version, feature))
        self.git("checkout", "-q", "-b", "older", self.gradle_parent)
        self.addCleanup(self.git, "checkout", "-q", "main")
        (self.upstream / "gradle/gradle-daemon-jvm.properties").unlink(missing_ok=True)
        self.write("gradle/wrapper/gradle-wrapper.properties", "distributionUrl=https\\://services.gradle.org/distributions/gradle-8.14.4-bin.zip\n")
        parent = self.commit("a build on an older Gradle")
        for hint, feature, source in (("java=17.0.18-librca\n", 17, ".sdkmanrc"), ("java=27.0.1-tem\n", 21, "the newest long-term release it runs on")):
            self.write(".sdkmanrc", hint)
            self.write("src/main/java/g/A.java", f"package g; class A {{}} // {feature}\n")
            fix = self.commit("its fix")
            self.git("fetch", "-q", str(self.upstream), "older:older", cwd=self.mirror)
            asked = self.asked(fix, parent)
            made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.no_toolchains())
            self.assertIn(f"gradle on JDK {feature}", made["task"]["describes"]["build"])
            self.assertEqual(made["task"]["describes"]["jdkFrom"], f"{source}, since Gradle 8.14.4 doesn't run on JDK 25 (JDK {feature})")
            # What the case itself names is taken as it is.
            asked["cases"][0]["template"] = {"task": "landed-tests", "jdk": 25}
            self.assertEqual(template.expanded(asked, asked["cases"][0], FOLDER, [], self.no_toolchains())["task"]["describes"]["build"], "gradle on JDK 25")

    def no_toolchains(self):
        folder = self.dir / "plain-profiles"
        (folder / "made-up").mkdir(parents=True, exist_ok=True)
        (folder / "made-up/app.json").write_text(json.dumps({"schema": template.PROFILE, "repository": "made-up/app", "tool": "gradle", "jdk": 25, "settings": []}))
        return folder

    @cost("tool")
    def test_a_withheld_case_is_asked_for_once_more_with_the_jdk_its_reason_names(self):
        """The reasons are the ones that RxJava, Reactor and Spring Batch gave in December."""
        import setup_prepare
        asked = self.asked(self.maven_fix, self.maven_parent)
        case = asked["cases"][0]
        withheld = lambda outcome, why, stage="consumer": {"case": "S48", "task": "landed-tests", "stage": stage, "outcome": outcome, "why": why}      # noqa: E731
        held = [{"feature": n} for n in (17, 21, 25)]
        with unittest.mock.patch.object(template, "machine_jdks", return_value=held):
            for row, change in (
                    (withheld("toolchain-missing", "step fix exited 1 offline: JDK 26 missing: the build tool found no matching Java installation"), {"jdkFeatures": [26]}),
                    (withheld("toolchain-missing", "Cannot find a Java installation matching {languageVersion=8, vendor=any}"), {"jdkFeatures": [8]}),
                    (withheld("maven-build", "Running NullAway in JSpecify mode requires either JDK 22+ or passing the flag"), {"jdk": 25}),
                    (withheld("unsupported-release", "the build requires JDK 17+ to run on: error_prone has been compiled by a more recent version"), {"jdk": 17}),
                    (withheld("gradle-build", "Dependency requires at least JVM runtime version 21. This build uses a Java 8 JVM."), {"jdk": 21}),
                    (withheld("maven-enforcer", "Rule 1: Detected JDK version 1.8.0-512 is not in the allowed range [17,)."), {"jdk": 17}),
                    (withheld("maven-enforcer", "Detected JDK version 11 is not in the allowed range [18,20)."), {"jdk": 18}),
                    (withheld("maven-enforcer", "Detected JDK version 11 is not in the allowed range (17,21]."), {"jdk": 21}),
                    (withheld("unsupported-release", "the compiler cannot build Java release 26"), {"jdk": 26})):
                self.assertEqual(setup_prepare.repair(setup, case, row)[0], {"task": "landed-tests", **change}, row["why"])
            self.assertEqual(setup_prepare.repair(setup, case, withheld("absent", "g:gone-parent:1.0-SNAPSHOT: no repository has it", "fetch"))[0], {})
            for row in (withheld("tests-failed", "tests-failed fix 1 of 3: needs JDK 22"), withheld("maven-build", "COMPILATION ERROR"), withheld("absent", "g:a:1.0", "fetch")):
                self.assertIsNone(setup_prepare.repair(setup, case, row)[0])
            for bounds in ("[17,18),[21,)", "[17.0.5,18)", "[18,18)"):
                row = withheld("maven-enforcer", f"Detected JDK version 11 is not in the allowed range {bounds}")
                self.assertIsNone(setup_prepare.repair(setup, case, row)[0])
            pinned = dict(case, planPins=[{"role": "compile", "jdkId": "ours"}])
            self.assertIsNone(setup_prepare.repair(setup, pinned, withheld("unsupported-release", "requires JDK 21"))[0])
            # Once for each case, with a judgment call. What the agent then finds withheld is the agent's.
            path = self.dir / "request.json"
            path.write_text(json.dumps(asked))
            document = {"withheld": [withheld("toolchain-missing", "JDK 26 missing")]}
            args = argparse.Namespace(request=str(path))
            with unittest.mock.patch.object(setup, "ROOT", self.dir):
                self.assertEqual([setup_prepare.repaired(setup, args, document) for _ in range(2)], [True, False])
                call, = setup.read_judgments(setup.load(path))
            written = json.loads(path.read_text())
            self.assertEqual((written["cases"][0]["template"]["jdkFeatures"], written["cases"][0]["repaired"]), ([26], "its build asks for a JDK 26 beside the one it runs on"))
            self.assertEqual((call["case"], call["rely"]), ("S48", "may"))
            self.assertIn("toolchain-missing: JDK 26 missing", call["why"])
            self.assertEqual(setup.problems(written), [])

    @cost("tool")
    def test_an_open_proposal_for_a_profile_is_shown_until_it_is_taken_or_declined(self):
        folder = self.dir / "verification/setups/earlier"
        folder.mkdir(parents=True)
        profiles = self.no_toolchains()
        proposal = {"schema": template.PROFILE, "repository": "made-up/app", "note": "why", "tool": "gradle", "jdk": 25, "settings": [], "jdkRules": [{"when": {"gradleMatches": "x"}, "jdk": 17}]}
        (folder / "profile-proposal.json").write_text(json.dumps([proposal, {**proposal, "repository": "made-up/other"}]))
        with unittest.mock.patch.object(template, "HERE", self.dir / "jobs"):
            where = "verification/setups/earlier/profile-proposal.json"
            self.assertEqual(template.open_proposals("made-up/app", profiles), [{"key": "jdkRules", "value": proposal["jdkRules"][0], "from": where}])
            (profiles / "declined.json").write_text(json.dumps({where: "one pin alone"}))
            self.assertEqual(template.open_proposals("made-up/app", profiles), [])
            (profiles / "declined.json").unlink()
            (profiles / "made-up/app.json").write_text(json.dumps(proposal))
            self.assertEqual(template.open_proposals("made-up/app", profiles), [])

    @cost("tool")
    def test_the_ladder_for_a_snapshot_parent_that_has_gone_is_exact_sources_first_and_released_inputs_only_after(self):
        """VF-097 item 12: jackson-core #1619's build parent, jackson-base 3.1.5-SNAPSHOT, had expired."""
        path = self.dir / "request.json"
        path.write_text(json.dumps(self.asked(self.maven_fix, self.maven_parent)))
        with unittest.mock.patch.object(template, "PROFILES", self.profiles):
            self.call(setup._expand, path)
        with self.assertRaisesRegex(setup.Problem, "write the setup record first"):
            setup._fallback(argparse.Namespace(request=str(path)))
        record = self.dir / FOLDER / "setup-record.json"
        gone = {"case": "S48", "task": "landed-tests", "stage": "fetch", "outcome": "absent", "why": "no repository has g:gone-parent:3.1.5-SNAPSHOT"}
        # Withheld for another reason, the case is the agent's: the ladder adds nothing.
        record.write_text(json.dumps({"withheld": [{**gone, "outcome": "refused"}]}))
        code, said = self.call(setup._fallback, path)
        self.assertEqual((said["steps"], said["judgments"]), ([], []))
        # Step one: the module from its exact pinned sources, before any release, with the condition recorded.
        record.write_text(json.dumps({"withheld": [gone]}))
        # Automatic repair of another case must leave this one alone, even though both were withheld.
        self.assertEqual(self.call(setup._fallback, path, repair_cases={"S49"})[1]["steps"], [])
        code, said = self.call(setup._fallback, path)
        self.assertEqual((said["steps"], said["judgments"]), ([{"case": "S48", "step": "exact-sources", "gone": "g:gone-parent:3.1.5-SNAPSHOT"}], ["J1"]))
        self.assertIn("setup.py tasks", said["next"][0])
        written = json.loads(path.read_text())
        task = written["cases"][0]["tasks"][-1]
        self.assertEqual((task["name"], task["level"], [s["run"].split()[3] for s in task["steps"]], "released" in written["cases"][0]), ("exact-sources", "builds", ["source-fix", "source-parent"], False))
        call = json.loads((self.dir / FOLDER / "judgments.json").read_text())[0]
        self.assertEqual((call["case"], call["rely"]), ("S48", "may-not"))
        self.assertIn("built from its exact pinned sources", call["what"])
        self.assertIn("the first step of the ladder, before any release", call["why"])
        # While that task has not been withheld, asking again adds nothing: no release is reached for early.
        self.assertEqual(self.call(setup._fallback, path)[1]["steps"], [])
        # Step two, only where the exact-sources build was withheld as well: the releases beside the pin's own version.
        record.write_text(json.dumps({"withheld": [gone, {"case": "S48", "task": "exact-sources", "stage": "offline", "outcome": "task-failed", "why": "javac: 3 errors"}]}))
        code, said = self.call(setup._fallback, path)
        self.assertEqual(said["steps"], [{"case": "S48", "step": "released-inputs", "gone": "g:gone-parent:3.1.5-SNAPSHOT", "candidates": ["g:app:3.1.4", "g:app:3.1.5", "g:app:3.1.6"]}])
        self.assertIn("pin again", said["next"][0])
        written = json.loads(path.read_text())
        self.assertEqual(([c["case"] for c in written["cases"]], written["cases"][0]["released"]["candidates"][1]["sources"]),
                         (["S48", "S48-parent-release"], ["https://repo.maven.apache.org/maven2/g/app/3.1.5/app-3.1.5-sources.jar"]))
        call = json.loads((self.dir / FOLDER / "judgments.json").read_text())[1]
        self.assertEqual(call["rely"], "may-not")
        self.assertIn("is not a build of the revision", call["what"])
        self.assertIn("the user's standing decision of 2026-11-26", call["why"])

    @cost("tool")
    def test_the_record_says_what_the_template_decided_from_what_the_tasks_own_job_wrote(self):
        """VF-097 items 9, 10, 11 and 13: decisions nobody made by hand are read where a domain agent reads."""
        item = {"case": "S48", "task": "landed-tests", "operation": {"describes": {"template": template.SCRIPT, "profile": {"repository": "made-up/app", "settings": ["skip-x", "java9"]}}}}
        wrote = {f"{FOLDER}/out/S48/landed-tests/tests-fix.json": {"decisions": {
                     "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.13+9-LTS"}, "jdk-temurin-17.0.10-7": {"version": "17.0.10+7"}},
                     "profile": [{"id": "skip-x", "applied": True}, {"id": "java9", "applied": False}],
                     "agentPreload": {"asked": True, "jvms": 2, "agents": [{"jar": "byte-buddy-agent-1.15.10.jar", "sha256": "1" * 64}]}}},
                 f"{FOLDER}/out/S48/landed-tests/tests-parent.json": {"decisions": {
                     "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.13+9-LTS"}}, "profile": [{"id": "skip-x", "applied": True}],
                     "parentSide": {"mode": "build-only", "why": "absent", "said": "the parent has none of the landed test classes"},
                     "aliases": [{"offeredAs": 27, "jdk": "jdk-25", "judgment": 8}]}},
                 f"{FOLDER}/out/S48/landed-tests/artifacts-fix.json": {
                     "exactSources": {"conditions": ["the project's own build did not run"]},
                     "jars": [{"name": "app.jar", "sha256": "a" * 64, "members": {"g/A.class": "1" * 64, "g/B.class": "2" * 64}},
                              {"name": "same.jar", "sha256": "c" * 64, "members": {"g/C.class": "3" * 64}}],
                     "bindingControl": {"archive": "app.jar", "entry": "g/A.class", "repacked": "entries", "changed": None, "holds": True, "differences": {}}},
                 f"{FOLDER}/out/S48/landed-tests/artifacts-parent.json": {"jars": [{"name": "app.jar", "sha256": "d" * 64, "members": {"g/A.class": "9" * 64, "g/B.class": "2" * 64}}]}}
        # What the resolution's offline run built, as its receipt records it: at the fix another file with the same
        # entries and one with the same bytes; at the parent an archive whose class is another one.
        import archives
        proved = lambda members: archives.entries_of(members)      # noqa: E731
        receipt = {"offline": {"outputs": [
            {"path": "artifacts-fix.json", "archives": [{"name": "app.jar", "sha256": "b" * 64, "entries": proved({"g/A.class": "1" * 64, "g/B.class": "2" * 64})},
                                                        {"name": "same.jar", "sha256": "c" * 64, "entries": proved({"g/C.class": "3" * 64})}]},
            {"path": "artifacts-parent.json", "archives": [{"name": "app.jar", "sha256": "e" * 64, "entries": proved({"g/A.class": "8" * 64, "g/B.class": "2" * 64}),
                                                           "members": {"g/A.class": "8" * 64, "g/B.class": "2" * 64}}]}]}}
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (json.dumps(wrote[name]).encode() if job and name in wrote else None, "passed")):
            decided = setup.template_decisions(item, {"id": "20261203-000000-made-up"}, FOLDER, receipt)
            before = setup.template_decisions(item, {}, FOLDER)
        # VF-097 item 14: two builds of one pin are bound by their entries where their bytes differ, and the level is said.
        self.assertEqual(decided["said"]["fix"]["binding"], {"bound": True, "archives": 2, "levels": {"archive": 1, "entries": 1}})
        self.assertEqual(decided["said"]["fix"]["bindingControl"], {"archive": "app.jar", "entry": "g/A.class", "repacked": "entries", "changed": None, "holds": True})
        self.assertIn("the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 1 by their entries", "\n".join(decided["may"]))
        self.assertEqual((decided["said"]["parent"]["binding"]["bound"], decided["said"]["parent"]["binding"]["unbound"][0]["name"]), (False, "app.jar"))
        self.assertIn("the job's build of the parent is not the build its resolution proved: app.jar: its entries differ", "\n".join(decided["mayNot"]))
        # The receipt keeps each entry's digest, so the entry that differs is named.
        self.assertIn("g/A.class", decided["said"]["parent"]["binding"]["unbound"][0]["why"])
        self.assertNotIn("g/B.class", decided["said"]["parent"]["binding"]["unbound"][0]["why"])
        # VF-097 item 13: the record says which releases the builds were offered, and that none stood in for another;
        # where one did (the parent here), the alias is what it says.
        self.assertEqual(decided["said"]["fix"]["jdks"], {"jdk-21": "21.0.13+9-LTS", "jdk-temurin-17.0.10-7": "17.0.10+7"})
        self.assertIn("at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.10+7, 21.0.13+9-LTS. "
                      "None was offered as another version.", decided["may"])
        self.assertNotIn("at the parent, the build was offered each JDK as the release it is", "\n".join(decided["may"]))
        self.assertEqual((decided["said"]["fromJob"], decided["said"]["fix"]["profile"], decided["said"]["fix"]["jdk"], decided["said"]["parent"]["parentSide"]["mode"]),
                         (True, ["skip-x"], "21.0.13+9-LTS", "build-only"))
        may, may_not = "\n".join(decided["may"]), "\n".join(decided["mayNot"])
        self.assertIn("at the fix, Byte Buddy's agent (byte-buddy-agent-1.15.10.jar) was loaded at the start of 2 test JVM(s), by the task template", may)
        self.assertIn("it starts from the build profile of made-up/app (skip-x, java9); each side's record says which of its settings applied", may)
        self.assertIn("its parent side is build-only, decided by the task template and not set by hand: the parent has none of the landed test classes", may_not)
        self.assertIn("at the parent, the JDK jdk-25 was offered to the build as version 27 (judgment J8)", may_not)
        self.assertIn("its fix is an exact-sources build: the project's own build did not run.", may_not)
        # Before the task's job has run, the record says what the task was given, and that the step decides.
        self.assertEqual((before["said"]["fromJob"], before["mayNot"]), (False, []))
        self.assertIn("which of its settings apply to a tree is decided by the step", before["may"][0])
        # A task that is not the template's has nothing of the kind.
        self.assertIsNone(setup.template_decisions({**item, "operation": {"describes": {}}}, {}, FOLDER))

    @cost("tool")
    def test_case_template_can_exclude_or_replace_batch_repositories_idempotently(self):
        central = "https://repo.maven.apache.org/maven2/"
        bad = "https://repo.spring.io/plugins-release/"
        asked = self.asked(self.maven_fix, self.maven_parent, resolveFrom=[central, bad],
                           said={"task": "landed-tests", "excludeRepositories": [bad.rstrip("/")]})
        first = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(first["case"]["operation"]["repositories"], [central, "https://snapshots.example.invalid/"])
        # Re-expanding after writing case.operation keeps the excluded repo out.
        asked["cases"][0]["operation"] = first["case"]["operation"]
        second = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(second["case"]["operation"]["repositories"], [central, "https://snapshots.example.invalid/"])
        # Explicit template.repositories replaces request.resolveFrom and profile.repositories.
        only_central = self.asked(self.maven_fix, self.maven_parent, resolveFrom=[central, bad],
                                  said={"task": "landed-tests", "repositories": [central]})
        replaced = template.expanded(only_central, only_central["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(replaced["case"]["operation"]["repositories"], [central])
        # Both at once or non-URL values are refused.
        both = self.asked(self.maven_fix, self.maven_parent, resolveFrom=[central, bad],
                          said={"task": "landed-tests", "repositories": [central], "excludeRepositories": [bad]})
        with self.assertRaisesRegex(template.Problem, "not both"):
            template.expanded(both, both["cases"][0], FOLDER, [], self.profiles)
        invalid = self.asked(self.maven_fix, self.maven_parent, resolveFrom=[central],
                             said={"task": "landed-tests", "excludeRepositories": ["not-a-url"]})
        with self.assertRaisesRegex(template.Problem, "non-empty list of repository URLs"):
            template.expanded(invalid, invalid["cases"][0], FOLDER, [], self.profiles)

    @cost("tool")
    def test_extra_jar_modules_supports_maven_unchanged_runtime_modules_and_multi_release_paths(self):
        # Maven and Gradle both include unchanged requested runtime modules and multi-release source modules.
        self.assertEqual(
            template.extra_jar_modules(["core/src/main/java/g/A.java"], ["starter"]),
            ["starter", "core"],
        )
        self.assertEqual(
            template.extra_jar_modules(["core/src/main/java21/g/Virtual.java"], False),
            ["core"],
        )
        self.assertEqual(
            template.extra_jar_modules(["core/src/main/java/g/A.java"], False),
            [],
        )
        # Expanding a Maven case with an explicit unchanged runtime module populates spec["jarModules"].
        asked = self.asked(self.maven_fix, self.maven_parent, said={"task": "landed-tests", "runtime": ["other-mod"]})
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(made["spec"]["jarModules"], ["other-mod", "."])

    @cost("tool")
    def test_ci_jdk_heuristic_reads_java_version_sdkmanrc_and_github_workflows_as_fallback_only(self):
        # 1. .java-version selects JDK 17 when no profile/override/daemon sets JDK.
        work = self.dir / "ci-jdk-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)

        def commit_files(files, msg):
            for rel, text in files.items():
                p = work / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text)
            subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", msg], check=True)
            return subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

        base_pom = "<project><modelVersion>4.0.0</modelVersion><groupId>g</groupId><artifactId>a</artifactId><version>1</version></project>\n"
        c_jv = commit_files({"pom.xml": base_pom, ".java-version": "temurin-17.0.10\n", "src/main/java/g/A.java": "package g; class A {}\n"}, "java-version")
        self.assertEqual(template.ci_jdk_hint(work, c_jv), {"feature": 17, "source": ".java-version"})

        (work / ".java-version").unlink()
        c_sdk = commit_files({".sdkmanrc": "java=17.0.10-tem\n"}, "sdkmanrc")
        self.assertEqual(template.ci_jdk_hint(work, c_sdk), {"feature": 17, "source": ".sdkmanrc"})

        (work / ".sdkmanrc").unlink()
        c_wf = commit_files({".github/workflows/ci.yml": "jobs:\n  build:\n    steps:\n      - uses: actions/setup-java@v4\n        with:\n          java-version: '17'\n"}, "workflow")
        self.assertEqual(template.ci_jdk_hint(work, c_wf), {"feature": 17, "source": ".github/workflows/ci.yml"})

        # Expanded Maven case with no profile JDK picks JDK 17 from ci.yml and records jdkFrom.
        mirror = self.dir / "ci-mirror.git"
        subprocess.run(["git", "clone", "-q", "--mirror", str(work), str(mirror)], check=True)
        req = {
            "schema": "itl-setup-request/v1", "batch": "ci",
            "sources": [{"name": "ci-app", "url": "https://github.com/unprofiled/ci-app.git", "mirror": str(mirror)}],
            "cases": [{"case": "C1", "source": "ci-app", "revisions": {"fix": c_wf, "parent": c_jv}, "template": "landed-tests"}],
        }
        made = template.expanded(req, req["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(made["task"]["describes"]["build"], "maven on JDK 17")
        self.assertEqual(made["task"]["describes"]["jdkFrom"], ".github/workflows/ci.yml (JDK 17)")

        # Explicit case jdk override takes precedence over CI hint and does not emit jdkFrom.
        req_override = {**req, "cases": [{**req["cases"][0], "template": {"task": "landed-tests", "jdk": 21}}]}
        over = template.expanded(req_override, req_override["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(over["task"]["describes"]["build"], "maven on JDK 21")
        self.assertNotIn("jdkFrom", over["task"]["describes"])

    @cost("tool")
    def test_declared_snapshots_detects_external_maven_and_gradle_snapshots_excluding_own_version(self):
        work = self.dir / "snap-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)
        (work / "pom.xml").write_text(
            "<project><modelVersion>4.0.0</modelVersion>"
            "<parent><groupId>org.springframework.data.build</groupId><artifactId>spring-data-parent</artifactId><version>4.0.0-SNAPSHOT</version></parent>"
            "<groupId>org.example</groupId><artifactId>app</artifactId><version>1.0.0-SNAPSHOT</version>"
            "<properties><spring-framework.version>7.0.0-SNAPSHOT</spring-framework.version></properties>"
            "<dependencies><dependency><groupId>org.springframework</groupId><artifactId>spring-core</artifactId><version>${spring-framework.version}</version></dependency></dependencies>"
            "</project>\n"
        )
        (work / "gradle.properties").write_text("version=2.0.0-SNAPSHOT\nspringBootVersion=4.0.0-SNAPSHOT\n")
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "snaps"], check=True)
        rev = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        snaps = template.declared_snapshots(work, rev)
        self.assertTrue(any(s.get("role") == "parent" and s.get("coordinates") == "org.springframework.data.build:spring-data-parent:4.0.0-SNAPSHOT" for s in snaps), snaps)
        self.assertTrue(any(s.get("role") == "property" and s.get("property") == "spring-framework.version" for s in snaps), snaps)
        self.assertTrue(any(s.get("role") == "dependency" and s.get("coordinates") == "org.springframework:spring-core:7.0.0-SNAPSHOT" for s in snaps), snaps)
        self.assertTrue(any(s.get("role") == "property" and s.get("property") == "springBootVersion" for s in snaps), snaps)
        # Own project versions are never reported as external snapshots.
        self.assertFalse(any(s.get("version") in ("1.0.0-SNAPSHOT", "2.0.0-SNAPSHOT") for s in snaps), snaps)

    @cost("tool")
    def test_expanded_filters_surefire_excluded_integration_tests_and_keeps_them_with_failsafe(self):
        work = self.dir / "it-work"
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", str(work), "config", k, v], check=True)
        (work / "pom.xml").write_text(
            "<project><modelVersion>4.0.0</modelVersion><groupId>g</groupId><artifactId>a</artifactId><version>1</version>"
            "<build><plugins><plugin><artifactId>maven-surefire-plugin</artifactId>"
            "<configuration><excludedGroups>slow-it</excludedGroups></configuration>"
            "</plugin></plugins></build></project>\n"
        )
        (work / "src/main/java/g").mkdir(parents=True)
        (work / "src/main/java/g/A.java").write_text("package g; class A { int v = 1; }\n")
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "parent"], check=True)
        parent = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        (work / "src/main/java/g/A.java").write_text("package g; class A { int v = 2; }\n")
        (work / "src/test/java/g").mkdir(parents=True)
        (work / "src/test/java/g/AIntegrationTests.java").write_text('package g; @Tag("slow-it") class AIntegrationTests { @Test void it() {} }\n')
        (work / "src/test/java/g/BTests.java").write_text("package g; @SpringIntegrationTest class BTests { @Test void it() {} }\n")
        subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "fix"], check=True)
        fix = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        mirror = self.dir / "it-mirror.git"
        subprocess.run(["git", "clone", "-q", "--mirror", str(work), str(mirror)], check=True)

        req = {
            "schema": "itl-setup-request/v1", "batch": "it",
            "sources": [{"name": "it-app", "url": "https://github.com/unprofiled/it-app.git", "mirror": str(mirror)}],
            "cases": [{"case": "IT1", "source": "it-app", "revisions": {"fix": fix, "parent": parent}, "template": "landed-tests"}],
        }
        made = template.expanded(req, req["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(made["task"]["level"], "builds")
        self.assertEqual(len(made["task"]["describes"]["skippedIntegrationTests"]), 2)
        self.assertIn("only changed integration tests excluded from unit runs", made["task"]["describes"]["tests"])

        # Enabling failsafe keeps the integration tests and sets level to tests-run.
        req_fs = {**req, "cases": [{**req["cases"][0], "template": {"task": "landed-tests", "failsafe": True}}]}
        made_fs = template.expanded(req_fs, req_fs["cases"][0], FOLDER, [], self.profiles)
        self.assertEqual(made_fs["task"]["level"], "tests-run")
        self.assertNotIn("skippedIntegrationTests", made_fs["task"]["describes"])

    @cost("tool")
    def test_calibrated_default_resource_durations_preserve_generous_timeouts(self):
        # Unprofiled Maven defaults to 15m duration (with 3600s timeout), Gradle to 20m (with 5400s timeout),
        # and exact-sources to 10m (with 1800s timeout).
        empty_profiles = self.dir / "no-profiles"
        empty_profiles.mkdir()
        maven_req = self.asked(self.maven_fix, self.maven_parent)
        maven_made = template.expanded(maven_req, maven_req["cases"][0], FOLDER, [], empty_profiles)
        self.assertEqual(maven_made["task"]["resources"], {"cpus": 2, "memory": "4G", "duration": "15m"})
        self.assertEqual(maven_made["task"]["timeout"], 3600)

        gradle_req = self.asked(self.gradle_fix, self.gradle_parent)
        gradle_made = template.expanded(gradle_req, gradle_req["cases"][0], FOLDER, [], empty_profiles)
        self.assertEqual(gradle_made["task"]["resources"], {"cpus": 4, "memory": "6G", "duration": "20m"})
        self.assertEqual(gradle_made["task"]["timeout"], 5400)

        exact = template.exact_sources_task(maven_req["cases"][0], FOLDER, "g:parent:1-SNAPSHOT")
        self.assertEqual(exact["resources"], {"cpus": 2, "memory": "4G", "duration": "10m"})
        self.assertEqual(exact["timeout"], 1800)


if __name__ == "__main__":
    unittest.main()
