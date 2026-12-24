#!/usr/bin/env python3
"""Tests of the route for an input a pinned revision takes from a build its project never released: the revision of
the input's own repository chosen by one rule and pinned, the task that rebuilds it (jobs/rebuild.py), the tree the
case's other tasks then read, and what every record says of it. And of what a profile may now tell a door (a pin of
a file its repository serves with no checksum, an Ivy repository), and of the conditions a setup carries into the
review that uses it.

    python3 jobs/test_rebuild.py

On made-up git repositories (the fixture of jobs/test_setup.py) and a stand-in `mvn` that installs what a POM names:
nothing is built and nothing leaves the machine. Two of guided-java-pr-calibration-10's ten cases were withheld for
want of such inputs (Jackson Dataformats Binary #905: a parent POM and a sibling repository's jar at
`3.4.0-SNAPSHOT`, gone from every repository), and its setup ran one build with its own verification off and one
with a line of its settings deleted, which only the setup record said. Each test here fails on the code before.
"""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["VERIFY_MACHINE_CONFIG"] = ""
os.environ.setdefault("ITL_ORIGINALS_OFF", "1")
import case_task  # noqa: E402
import readiness  # noqa: E402
import rebuild  # noqa: E402
import setup  # noqa: E402
import template  # noqa: E402
import test_setup  # noqa: E402

sys.path.append(str(HERE.parent / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402

FOLDER = "verification/setups/made-up"
POM = """<project><modelVersion>4.0.0</modelVersion>
<parent><groupId>g</groupId><artifactId>base</artifactId><version>3.4.0-SNAPSHOT</version></parent>
<artifactId>app</artifactId></project>
"""
RELEASED = b"the project's own release, which a task of its build downloads by itself\n"
INPUT_POM = "<project><modelVersion>4.0.0</modelVersion><groupId>g</groupId><artifactId>base</artifactId><version>{version}</version><packaging>pom</packaging></project>\n"
# A stand-in for Maven's `install`: it downloads one module and installs what the POM in its folder names, each into
# the local repository it is told, with the notes a local repository keeps of where a file came from.
MVN = r'''#!/usr/bin/env python3
import re, sys
from pathlib import Path
local = Path(next(a.split("=", 1)[1] for a in sys.argv if a.startswith("-Dmaven.repo.local=")))
pom = Path("pom.xml").read_text()
if "<fails/>" in pom or sys.argv[-1] != "install":
    sys.exit(print("[ERROR] the build failed") or 1)
artifact, version = re.search(r"<artifactId>(.*?)</artifactId>", pom).group(1), re.search(r"<version>(.*?)</version>", pom).group(1)
got = local / "org/dep/dep/1.0"
got.mkdir(parents=True, exist_ok=True)
(got / "dep-1.0.jar").write_text("downloaded, not built here\n")
(got / "_remote.repositories").write_text("#NOTE\ndep-1.0.jar>itl-readiness-door=\n")
made = local / "g" / artifact / version
made.mkdir(parents=True, exist_ok=True)
(made / f"{artifact}-{version}.pom").write_text(pom)
(made / "maven-metadata-local.xml").write_text("<metadata/>\n")
(made / "_remote.repositories").write_text(f"#NOTE\n{artifact}-{version}.pom>=\n")
print(f"[INFO] Installing {artifact} {version}")
'''


class InProcess(unittest.TestCase):
    def test_the_version_a_pom_states_is_its_own_or_its_parents_and_no_dependencys(self):
        self.assertEqual(rebuild.stated_version(INPUT_POM.format(version="3.4.0-SNAPSHOT")), "3.4.0-SNAPSHOT")
        self.assertEqual(rebuild.stated_version(POM), "3.4.0-SNAPSHOT")      # it has none of its own: its parent's
        nested = "<project><artifactId>a</artifactId><dependencies><dependency><version>9</version></dependency></dependencies></project>"
        self.assertIsNone(rebuild.stated_version(nested))
        own = "<project><parent><version>1</version></parent><artifactId>a</artifactId><version>2-SNAPSHOT</version></project>"
        self.assertEqual(rebuild.stated_version(own), "2-SNAPSHOT")
        self.assertEqual(rebuild.stated_version("<project><version>$"+"{revision}</version><properties><revision>2-SNAPSHOT</revision></properties></project>"),"2-SNAPSHOT")
        self.assertEqual(rebuild.gradle_version(["version=4.0-SNAPSHOT"]),"4.0-SNAPSHOT")

    def test_a_profile_pins_a_file_its_repository_serves_with_no_checksum_and_names_an_ivy_repository_each_with_its_reason(self):
        said = {"reason": "the build names it, and its repository serves no checksum", "seenAt": ["a" * 40], "judgment": "J1 of a made-up setup"}
        good = {"schema": template.PROFILE, "repository": "made-up/app", "settings": [],
                "pins": [{"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": "ab" * 32, **said}],
                "ivy": [{"url": "https://dist.example.org/", **said}]}
        self.assertEqual(template.profile_problems(good, "made-up/app"), [])
        for bad in ({"pins": [{"path": "x.pom", "sha256": "ab" * 32}]},                       # nobody said why
                    {"pins": [{"path": "x.pom", "sha256": "abc", **said}]}, {"pins": [{"sha256": "ab" * 32, **said}]},
                    {"ivy": [{"url": "http://dist.example.org/", **said}]}, {"ivy": [{"url": "https://dist.example.org/"}]}):
            self.assertNotEqual(template.profile_problems({**good, **bad}, "made-up/app"), [], bad)

    def test_a_flag_that_turns_a_builds_own_verification_off_is_a_fact_of_the_build_that_ran(self):
        settings = [{"id": "verification-off", "set": {"gradleFlags": ["--dependency-verification", "off", "-x", "lint"]}},
                    {"id": "lax", "set": {"mavenFlags": ["-c"]}}, {"id": "strict", "set": {"gradleFlags": ["--dependency-verification=strict"]}},
                    {"id": "quiet", "set": {"gradleFlags": ["-q"]}}]
        applied = [{"id": "verification-off", "applied": True}, {"id": "lax", "applied": False}, {"id": "strict", "applied": True}, {"id": "quiet", "applied": True}]
        self.assertEqual(case_task.verification_off(settings, applied), {"flags": ["--dependency-verification=off"], "by": ["verification-off"]})
        self.assertIsNone(case_task.verification_off(settings[2:], applied))

    def test_the_record_carries_what_a_review_must_say_of_the_setup_it_rests_on(self):
        """guided-java-pr-calibration-10 J11 and J13: only the setup record said them."""
        item = {"case": "S48", "task": "landed-tests", "key": "k" * 64, "operation": {"describes": {
            "template": template.SCRIPT, "profile": {"repository": "made-up/app", "settings": ["verification-off", "drop-a-line"]},
            "rebuilt": {"receipt": "r" * 64, "tree": "t" * 64, "rule": template.REBUILD_RULE,
                        "inputs": [{"source": "input", "commit": "c" * 40, "version": "3.4.0-SNAPSHOT"}]}}}}
        wrote = {f"{FOLDER}/out/S48/landed-tests/tests-fix.json": {"decisions": {
            "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.13+9-LTS"}},
            "profile": [{"id": "verification-off", "applied": True}, {"id": "drop-a-line", "applied": True}],
            "verificationOff": {"flags": ["--dependency-verification=off"], "by": ["verification-off"]},
            "preparation": {"modified": ["settings.gradle"], "created": ["gradle.properties"], "by": ["drop-a-line"]}}},
                 f"{FOLDER}/out/S48/landed-tests/tests-parent.json": {"decisions": {
                     "buildOn": "jdk-21", "jdks": {"jdk-21": {"version": "21.0.13+9-LTS"}}, "profile": [],
                     "preparation": {"modified": [], "created": ["gradle.properties"], "by": ["generate-properties"]}}}}
        with unittest.mock.patch.object(setup, "output_of", lambda job, name: (json.dumps(wrote[name]).encode() if job and name in wrote else None, "passed")):
            decided = setup.template_decisions(item, {"id": "20261203-000000-made-up"}, FOLDER, {})
        self.assertEqual([(c["kind"], c["side"], c["by"]) for c in decided["conditions"]],
                         [("verification-off", "fix", ["verification-off"]), ("build-edited", "fix", ["drop-a-line"])])
        may_not = "\n".join(decided["mayNot"])
        self.assertIn("at the fix, the project's own verification of its inputs was turned off (--dependency-verification=off; setting verification-off)", may_not)
        self.assertIn("at the fix, the build ran on a tree that differs from the pin: settings.gradle changed before the build (setting drop-a-line)", may_not)
        # A preparation that only made a file the pin does not have (a generated gradle.properties) edited nothing of the pin.
        self.assertNotIn("at the parent, the build ran on a tree that differs", may_not)
        conditions, lines = setup.rebuilt_conditions(item)
        self.assertEqual((conditions[0]["kind"], conditions[0]["side"]), ("reconstructed-input", "both"))
        self.assertIn(f"an unreleased input is a reconstruction: input at {'c' * 12} (3.4.0-SNAPSHOT)", conditions[0]["what"])
        self.assertIn("It is not what the project published under that version", lines[0])
        self.assertEqual(setup.rebuilt_conditions({"operation": {"describes": {}}}), ([], []))


@cost("tool")
class OnMadeUpRepositories(test_setup.Fixture):
    """A Maven project whose POM takes its parent from another repository at a SNAPSHOT version, and that repository."""

    def setUp(self):
        super().setUp()
        self.now = int(time.time())
        self.write("pom.xml", POM)
        self.write("src/main/java/g/A.java", "package g; class A {}\n")
        self.case_parent = self.commit("a build whose parent POM is another repository's snapshot")
        self.write("src/main/java/g/A.java", "package g; class A { int fixed; }\n")
        self.write("src/test/java/g/ATest.java", "package g; class ATest {}\n")
        self.case_fix = self.commit("its fix, with the test that lands with it")
        self.git("fetch", "-q", str(self.upstream), "main:main", cwd=self.mirror)
        # The input's own repository: its line 3.x, of which the mirror on this machine holds the first commit alone.
        self.input = self.dir / "input-upstream"
        self.input.mkdir()
        self.git("init", "-q", "-b", "3.x", cwd=self.input)
        self.first = self.input_commit("3.4.0-SNAPSHOT", -3 * 86400)
        self.input_mirror = self.dir / "mirrors/input.git"
        subprocess.run(["git", "clone", "-q", "--mirror", str(self.input), str(self.input_mirror)], check=True)
        self.second = self.input_commit("3.4.0-SNAPSHOT", -2 * 86400, note="a fix on the way to 3.4.0")
        self.release = self.input_commit("3.4.0", -86400)
        self.next_line = self.input_commit("3.4.1-SNAPSHOT", -43200)
        self.later = self.input_commit("3.4.1-SNAPSHOT", 86400, note="committed after the case's fix")
        self.jdks = self.dir / "jdks"
        home = self.jdks / "21.0.13-tem"
        (home / "bin").mkdir(parents=True)
        (home / "bin/java").write_text("#!/bin/sh\n")
        (home / "release").write_text('IMPLEMENTOR="Eclipse Adoptium"\nJAVA_VERSION="21.0.13"\nJAVA_RUNTIME_VERSION="21.0.13+9-LTS"\n')
        (self.dir / "mavens/3.9.9/bin").mkdir(parents=True)
        (self.dir / "mavens/3.9.9/bin/mvn").write_text(MVN)
        (self.dir / "mavens/3.9.9/bin/mvn").chmod(0o755)
        self.profiles = self.dir / "profiles"
        said = {"reason": "the build names it", "seenAt": [self.case_fix], "judgment": "J1 of a made-up setup"}
        (self.profiles / "made-up").mkdir(parents=True)
        (self.profiles / "made-up/app.json").write_text(json.dumps({
            "schema": template.PROFILE, "repository": "made-up/app", "settings": [],
            "pins": [{"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": "ab" * 32, **said}], "ivy": [{"url": "https://dist.example.org/", **said}],
            "prepared": [{"id": "its-release", "url": "https://repo1.example.org/m2/g/app/1.0/app-1.0.jar", "from": self.url + "g/app/1.0/app-1.0.jar",
                          "serve": True, "sha256": {"": hashlib.sha256(RELEASED).hexdigest()}, **said}]}))
        self.publish("g/app/1.0/app-1.0.jar", RELEASED)
        for patch in (unittest.mock.patch.dict(os.environ, {"ITL_JDK_HOMES": str(self.jdks), "ITL_MAVEN_HOMES": str(self.dir / "mavens")}),
                      unittest.mock.patch.object(setup, "ROOT", self.dir)):
            patch.start()
            self.addCleanup(patch.stop)

    def input_commit(self, version, offset, note=""):
        (self.input / "pom.xml").write_text(INPUT_POM.format(version=version) + (f"<!-- {note} -->\n" if note else ""))
        when = f"{self.now + offset} +0000"
        self.git("add", "-A", cwd=self.input)
        self.git("commit", "-q", "-m", f"{version} {note}".strip(), cwd=self.input, env={**os.environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
        return self.git("rev-parse", "HEAD", cwd=self.input)

    def asked(self, **rebuild_row):
        asked = self.request(sources=[{"name": "made-up", "mirror": str(self.mirror), "url": "https://github.com/Made-Up/app.git"},
                                      {"name": "input", "mirror": str(self.input_mirror), "url": str(self.input)}], tools=[],
                             operation={"base": {"path": "/usr/share/base-files"}})
        asked["cases"][0].update(revisions={"fix": self.case_fix, "parent": self.case_parent}, template="landed-tests", pullRequest="https://github.com/made-up/app/pull/7",
                                 rebuild=[{"source": "input", "branch": "3.x", "version": "3.4.0-SNAPSHOT", "provides": ["g:base"],
                                           "why": "the parent POM g:base:3.4.0-SNAPSHOT is in no repository the request names", **rebuild_row}])
        del asked["cases"][0]["jdk"], asked["cases"][0]["tasks"]
        return asked

    def expanded(self, asked):
        """The request as `setup.py expand` leaves it, and what the template made of its case."""
        made = template.expanded(asked, asked["cases"][0], FOLDER, [], self.profiles)
        case = {**asked["cases"][0], **made["case"], "tasks": [made["task"], *made["tasks"]]}
        return {**asked, "tools": made["tools"], "cases": [case]}, made

    def lock_of(self, asked):
        pins = self.pin(asked)
        self.assertEqual((pins["state"], pins["problems"]), ("pinned", []))
        return {"schema": setup.LOCK, "batch": asked["batch"], "state": "pinned", "entries": pins["entries"], "problems": []}

    @cost("tool")
    def test_the_revision_of_an_unreleased_input_is_the_last_on_its_branch_before_the_fix_that_states_the_version(self):
        at = self.now
        choose = lambda version, when=at: setup.chosen_revision(self.input, "3.x", when, version)      # noqa: E731
        # Passed over: the first commit of the next line and the release commit, which state other versions.
        self.assertEqual((choose("3.4.0-SNAPSHOT")["commit"], choose("3.4.0-SNAPSHOT")["walked"]), (self.second, 2))
        self.assertEqual((choose("3.4.1-SNAPSHOT")["commit"], choose("3.4.1-SNAPSHOT")["walked"]), (self.next_line, 0))      # never one committed after the fix
        self.assertEqual(choose("3.4.0-SNAPSHOT", self.now - 2 * 86400 - 3600)["commit"], self.first)
        self.assertIsNone(choose("9.9-SNAPSHOT"))
        self.assertIsNone(choose("3.4.0-SNAPSHOT", self.now - 10 * 86400))      # before the branch began
        self.assertIsNone(setup.chosen_revision(self.input, "no-such-branch", at, "3.4.0-SNAPSHOT"))

    @cost("tool")
    def test_the_pin_job_brings_the_branch_up_to_date_chooses_by_the_rule_and_pins_the_choice_as_a_revision_of_the_case(self):
        asked = self.asked()
        self.assertEqual(setup.problems(asked), [])
        self.assertEqual(subprocess.run(["git", "-C", str(self.input_mirror), "cat-file", "-e", self.second], capture_output=True).returncode, 1)      # the mirror ends before it
        pins = self.pin(asked)
        self.assertEqual((pins["state"], pins["problems"]), ("pinned", []))
        entry = self.entry(pins, f"revision:input@{self.second}")
        self.assertEqual((entry["kind"], entry["inMirror"], entry["cases"], entry["signature"]), ("revision", True, [{"case": "S48", "as": "rebuild:input"}], {"state": "missing"}))
        how = entry["chosen"][0]
        self.assertEqual((how["for"], how["rule"], how["branch"], how["branchHead"], how["version"], how["atCommit"], how["walked"]),
                         ("S48", template.REBUILD_RULE, "3.x", self.later, "3.4.0-SNAPSHOT", self.case_fix, 2))
        self.assertEqual(how["commitTime"], setup.iso_of(self.now - 2 * 86400))
        # What is to be rebuilt is part of what is pinned; a request that names none has the digest it always had.
        plain = self.request()
        cases = [{k: c.get(k) for k in ("case", "source", "revisions", "pullRequest", "released")} for c in plain["cases"]]
        self.assertEqual(setup.inputs_digest(plain), setup.sha256(json.dumps({"sources": plain["sources"], "keys": None, "tools": plain["tools"], "cases": cases}, sort_keys=True).encode()))
        self.assertNotEqual(setup.inputs_digest(asked), setup.inputs_digest(self.asked(version="3.4.1-SNAPSHOT")))
        # A version no commit before the fix states blocks the pin, and says where the branch is.
        nowhere = self.pin(self.asked(version="9.9-SNAPSHOT"))
        self.assertEqual(nowhere["state"], "blocked")
        self.assertIn(f"no commit of input on 3.x at or before {setup.iso_of(int(self.git('show', '-s', '--format=%ct', self.case_fix)))}", nowhere["problems"][0])
        self.assertIn(f"the branch is at {self.later[:12]} in the mirror", nowhere["problems"][0])
        for wrong in ([], [{"source": "input", "version": "3.4.0-SNAPSHOT", "why": "x"}], [{"source": "made-up", "branch": "3.x", "version": "1", "why": "x"}],
                      [{"source": "input", "branch": "3.x", "version": "1"}]):
            bad = self.asked()
            bad["cases"][0]["rebuild"] = wrong
            self.assertIn("`rebuild` lists the unreleased inputs", " ".join(setup.problems(bad)), wrong)

    @cost("tool")
    def test_a_case_gets_the_task_that_rebuilds_its_inputs_and_its_other_tasks_wait_for_the_tree_and_then_read_it_at_their_door(self):
        asked, made = self.expanded(self.asked())
        task = made["tasks"][0]
        self.assertEqual((task["name"], task["level"], task["outputs"]), (template.REBUILD, "builds", [{"path": "rebuilt.json"}, {"path": "rebuilt", "tree": True}]))
        self.assertEqual(task["steps"][0]["run"], f'python3 jobs/rebuild.py {FOLDER}/cases/S48.rebuild.json "$ITL_READINESS_OUT"')
        self.assertEqual(task["describes"]["templateSha256"], template.behavior_digest(template.REBUILD))
        # Its own job writes the inventory alone: the tree it builds is not a file of the checkout.
        self.assertEqual((task["consumer"]["outputs"], "jobs/rebuild.py --verify" in task["consumer"]["steps"][0]["run"]), ([f"{FOLDER}/out/S48/{template.REBUILD}/rebuilt.json"], True))
        spec = made["specs"][f"{FOLDER}/cases/S48.rebuild.json"]
        self.assertEqual((spec["schema"], spec["lock"], spec["inputs"]), ("itl-rebuild/v1", f"{FOLDER}/input-lock.json", [
            {"source": "input", "mirror": str(self.input_mirror), "version": "3.4.0-SNAPSHOT", "branch": "3.x", "provides": ["g:base"]}]))
        # The profile's pins, a prepared file the build also asks a repository for, and its Ivy repository are the door's.
        self.assertEqual(asked["cases"][0]["operation"]["door"], {"tools": ["maven"], "names": [template.CENTRAL], "pins": [
            {"path": "com/x/r8/8.1/r8-8.1.pom", "sha256": "ab" * 32}, {"path": "g/app/1.0/app-1.0.jar", "sha256": hashlib.sha256(RELEASED).hexdigest()}], "ivy": ["https://dist.example.org/"]})
        lock = self.lock_of(asked)
        by_name = {t["name"]: t for t in asked["cases"][0]["tasks"]}
        rebuilds = setup.operation_of(asked, asked["cases"][0], by_name[template.REBUILD], lock)
        self.assertIn(f"revision:input@{self.second}", rebuilds["lock"]["entries"])
        self.assertIn(str(self.input_mirror), rebuilds["reads"])
        sibling = json.loads(json.dumps(rebuilds))
        sibling["describes"].update(batch="sibling", case="another", revisions={"fix":"a"*40})
        sibling["lock"]["file"] = "verification/setups/sibling/input-lock.json"
        self.assertEqual(readiness.key(rebuilds),readiness.key(sibling))
        sibling["describes"]["revisionInputs"][0]["commit"] = "b"*40
        self.assertNotEqual(readiness.key(rebuilds),readiness.key(sibling))
        rebuild.check_selection(spec, lock, rebuilds["describes"])
        with self.assertRaisesRegex(rebuild.Stop, "selection changed"):
            rebuild.check_selection(spec, lock, sibling["describes"])
        with self.assertRaisesRegex(rebuild.Stop, "recipe changed"):
            rebuild.check_selection({**spec,"jdk":"another"}, lock, rebuilds["describes"])
        self.assertEqual((rebuilds["door"], rebuilds["describes"]["chosen"][0]["commit"]), (asked["cases"][0]["operation"]["door"], self.second))
        # Until that task is ready there is no tree to name: the case's other task is not asked for, and says why.
        with self.assertRaises(setup.Waiting) as waits:
            setup.operation_of(asked, asked["cases"][0], by_name["landed-tests"], lock)
        self.assertIn(f"the task {template.REBUILD} (operation {readiness.key(rebuilds)[:12]}) is not resolved yet", str(waits.exception))
        self.assertEqual([i["task"] for i in setup.planned(asked, lock)], [template.REBUILD])
        self.assertEqual([(w["case"], w["task"]) for w in setup.waiting_tasks(asked, lock)], [("S48", "landed-tests")])
        # Its receipt names the tree its resolution kept. From then on the other task reads that tree, by its digest,
        # and its door serves it ahead of every repository; its operation says what the tree is.
        tree = self.dir / "store/produced/tree"
        (tree / "g/base/3.4.0-SNAPSHOT").mkdir(parents=True)
        (tree / "g/base/3.4.0-SNAPSHOT/base-3.4.0-SNAPSHOT.pom").write_text(INPUT_POM.format(version="3.4.0-SNAPSHOT"))
        digest = readiness.read_digest(tree)[0]
        receipt = self.dir / readiness.FOLDER / "receipts" / f"{readiness.key(rebuilds)}.json"
        receipt.parent.mkdir(parents=True)
        receipt.write_text(json.dumps({"schema": readiness.RECEIPT, "key": readiness.key(rebuilds), "state": "ready", "level":"builds",
                                       "rounds":[{"result":"passed"}], "bundle":{"digest":"a"*64},
                                       "offline": {"outputs": [{"path": "rebuilt.json", "sha256": "1" * 64},
                                                               {"path": "rebuilt", "sha256": None, "tree": {"sha256": digest, "files": 1, "bytes": 10, "kept": str(tree)}}]}}))
        reads = setup.operation_of(asked, asked["cases"][0], by_name["landed-tests"], lock)
        self.assertIn({"path": str(tree), "sha256": digest}, reads["reads"])
        self.assertEqual(reads["door"]["held"], [{"layout": "maven", "read": str(tree), "owns": True}])
        self.assertEqual(reads["door"]["pins"], asked["cases"][0]["operation"]["door"]["pins"])
        said = reads["describes"]["rebuilt"]
        self.assertEqual((said["receipt"], said["tree"], said["rule"], said["inputs"][0]["commit"]), (readiness.key(rebuilds), digest, template.REBUILD_RULE, self.second))
        self.assertIn("a reconstruction", said["is"])
        self.assertEqual([i["task"] for i in setup.planned(asked, lock)], ["landed-tests", template.REBUILD])
        self.assertEqual(setup.waiting_tasks(asked, lock), [])
        manifest = setup.tasks_manifest(asked, "request.json", setup.planned(asked,lock))
        self.assertEqual([r["row"] for r in manifest["rows"]],["S48-landed-tests"])
        # A tree that is not on this machine is not read as an empty one.
        receipt.write_text(receipt.read_text().replace(str(tree), str(self.dir / "gone")))
        with self.assertRaises(setup.Waiting) as gone:
            setup.operation_of(asked, asked["cases"][0], by_name["landed-tests"], lock)
        self.assertIn("not on this machine", str(gone.exception))

    @cost("tool")
    def test_the_step_builds_what_the_lock_chose_and_leaves_what_the_builds_installed_and_nothing_they_downloaded(self):
        asked, made = self.expanded(self.asked())
        lock = self.lock_of(asked)
        (self.dir / FOLDER / "cases").mkdir(parents=True)
        (self.dir / FOLDER / "input-lock.json").write_text(json.dumps(lock))
        spec_path = f"{FOLDER}/cases/S48.rebuild.json"
        (self.dir / spec_path).write_text(json.dumps(made["specs"][spec_path]))

        def run(out, spec=spec_path, **env):
            here = os.getcwd()
            os.chdir(self.dir)
            try:
                with unittest.mock.patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()) as printed:
                    return rebuild.main([spec, str(out)]), printed.getvalue()
            finally:
                os.chdir(here)
        out = self.dir / "out"
        code, printed = run(out)
        self.assertEqual(code, 0, printed)
        inventory = json.loads((out / "rebuilt.json").read_text())
        self.assertEqual(inventory["inputs"], [{"source": "input", "commit": self.second, "version": "3.4.0-SNAPSHOT", "installed": ["g:base:3.4.0-SNAPSHOT"],
                                                "commitTime": setup.iso_of(self.now - 2 * 86400)}])
        self.assertEqual([f["path"] for f in inventory["files"]], ["g/base/3.4.0-SNAPSHOT/base-3.4.0-SNAPSHOT.pom"])
        self.assertEqual(sorted(p.relative_to(out / "rebuilt").as_posix() for p in (out / "rebuilt").rglob("*") if p.is_file()), ["g/base/3.4.0-SNAPSHOT/base-3.4.0-SNAPSHOT.pom"])
        self.assertEqual(inventory["tree"]["sha256"], readiness.read_digest(out / "rebuilt")[0])
        self.assertIn("a fix on the way to 3.4.0", (out / "rebuilt/g/base/3.4.0-SNAPSHOT/base-3.4.0-SNAPSHOT.pom").read_text())      # the chosen revision's, not the branch head's
        self.assertEqual([p.name for p in out.iterdir() if p.name.startswith(".rebuild-")], [])      # its work is gone with the step
        # A job that keeps no tree builds it elsewhere and writes the inventory alone, with the same digest.
        elsewhere, kept = self.dir / "out-2", self.dir / "tmp-tree"
        self.assertEqual(run(elsewhere, REBUILT_TREE_TO=str(kept))[0], 0)
        self.assertEqual((sorted(p.name for p in elsewhere.iterdir()), json.loads((elsewhere / "rebuilt.json").read_text())["tree"]), (["rebuilt.json"], inventory["tree"]))
        # A build that does not install what the case says it provides is no input of the case.
        other = {**made["specs"][spec_path], "inputs": [{**made["specs"][spec_path]["inputs"][0], "provides": ["g:core"]}]}
        (self.dir / FOLDER / "cases/other.rebuild.json").write_text(json.dumps(other))
        code, printed = run(self.dir / "out-3", spec=f"{FOLDER}/cases/other.rebuild.json")
        self.assertEqual(code, 2)
        self.assertIn("installed no g:core at 3.4.0-SNAPSHOT (it installed: g:base:3.4.0-SNAPSHOT)", printed)
        # And a lock that chose no revision for this case is not built from the branch's head.
        (self.dir / FOLDER / "input-lock.json").write_text(json.dumps({**lock, "entries": [e for e in lock["entries"] if not e.get("chosen")]}))
        code, printed = run(self.dir / "out-4")
        self.assertEqual(code, 2)
        self.assertIn("names no revision of input chosen for this case's rebuild", printed)

    @cost("tool")
    def test_gradle_rebuild_publishes_from_the_pinned_wrapper_to_its_private_repository(self):
        import zipfile
        asked, made = self.expanded(self.asked())
        lock = self.lock_of(asked)
        spec = made["specs"][f"{FOLDER}/cases/S48.rebuild.json"]
        spec["inputs"][0]["tool"] = "gradle"
        entry = rebuild.chosen(lock, spec["case"], "input")
        entry["buildTool"] = "wrapper"
        lock["entries"].append({"id":"tool:wrapper", "as":"gradle-8.0-all.zip","version":"8.0"})
        spec["lock"] = str(self.dir/"lock.json")
        Path(spec["lock"]).write_text(json.dumps(lock))
        view, work, out = self.dir/"view", self.dir/"wrk", self.dir/"output"
        for p in (view,work,out):
            p.mkdir()
        with zipfile.ZipFile(view/"gradle-8.0-all.zip","w") as packed:
            packed.writestr("gradle-8.0/bin/gradle","stand-in")
        def checkout(mirror, commit, tree):
            self.assertEqual(commit, self.second)
            tree.mkdir(parents=True)
            (tree/"gradle.properties").write_text("version=3.4.0-SNAPSHOT")
        def publish(cmd, cwd, env):
            self.assertEqual(cmd[-1],"publishToMavenLocal")
            self.assertEqual(cmd[0].read_text(), "stand-in")
            self.assertIn("prepared.init.gradle",cmd)
            self.assertNotIn("--offline",cmd)
            local = next(Path(s.split("=",1)[1]) for s in map(str,cmd) if s.startswith("-Dmaven.repo.local="))
            target = local / "g/base/3.4.0-SNAPSHOT"
            target.mkdir(parents=True)
            (target/"base-3.4.0-SNAPSHOT.jar").write_bytes(b"sample")
            (target/"maven-metadata-local.xml").write_text("local")
            return subprocess.CompletedProcess(cmd,0)
        with unittest.mock.patch.dict(os.environ, {"ITL_READINESS_DOOR":"local","ITL_READINESS_GRADLE_INIT":"prepared.init.gradle"}), \
                unittest.mock.patch.object(case_task, "checkout", side_effect=checkout), \
                unittest.mock.patch.object(case_task, "run", side_effect=publish), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rebuild.rebuilt(spec, out, view, work, work), 0)
        self.assertEqual((out/"rebuilt/g/base/3.4.0-SNAPSHOT/base-3.4.0-SNAPSHOT.jar").read_bytes(), b"sample")

    @cost("tool")
    def test_inputs_that_pin_different_maven_versions_are_built_each_with_its_own(self):
        """Jackson Databind #6473 (proof-02-collections, 2026-12-24): the second version stopped the rebuild with a FileExistsError."""
        import zipfile
        asked, made = self.expanded(self.asked())
        lock = self.lock_of(asked)
        spec = made["specs"][f"{FOLDER}/cases/S48.rebuild.json"]
        first, entry = spec["inputs"][0], rebuild.chosen(lock, spec["case"], "input")
        view, work, out = self.dir/"view", self.dir/"wrk", self.dir/"output"
        for p in (view,work,out):
            p.mkdir()
        wanted = {"base":"3.9.6", "app":"3.9.11", "core":"3.9.6"}
        for version in set(wanted.values()):
            home = "apache-maven-"+version
            with zipfile.ZipFile(view/(home+"-bin.zip"),"w") as packed:
                packed.writestr(home+"/bin/mvn", version)
                packed.writestr(f"{home}/lib/maven-core-{version}.jar", "stand-in")
            lock["entries"].append({"id":"tool:"+home, "as":home+"-bin.zip", "version":version})
        lock["entries"] += [{**entry, "source":name, "buildTool":"apache-maven-"+version, "cases":[{"case":spec["case"], "as":"rebuild:"+name}]}
                            for name, version in wanted.items()]
        spec["inputs"] = [{**first, "source":name, "provides":["g:"+name]} for name in wanted]
        spec["lock"] = str(self.dir/"lock.json")
        Path(spec["lock"]).write_text(json.dumps(lock))
        used = {}
        def checkout(mirror, commit, tree):
            tree.mkdir(parents=True)
            (tree/"pom.xml").write_text(INPUT_POM.format(version=first["version"]))
        def install(cmd, cwd, env):
            used[cwd.name] = Path(cmd[0]).read_text()
            local = next(Path(s.split("=",1)[1]) for s in map(str,cmd) if s.startswith("-Dmaven.repo.local="))
            made = local/"g"/cwd.name/first["version"]
            made.mkdir(parents=True)
            (made/f"{cwd.name}-{first['version']}.pom").write_text("sample")
            (made/"maven-metadata-local.xml").write_text("local")
            return subprocess.CompletedProcess(cmd,0)
        with unittest.mock.patch.object(case_task, "checkout", side_effect=checkout), \
                unittest.mock.patch.object(case_task, "run", side_effect=install), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rebuild.rebuilt(spec, out, view, work, work), 0)
        self.assertEqual(used, wanted)

    @cost("tool")
    def test_what_a_preparation_changed_in_the_pins_own_files_is_told_from_what_it_only_created(self):
        tree = self.dir / "tree"
        case_task.checkout(str(self.mirror), self.case_fix, tree)
        before = case_task.tree_state(tree)
        (tree / "pom.xml").write_text(POM.replace("<artifactId>app</artifactId>", ""))      # as a profile's `sed -i` does
        (tree / "generated.properties").write_text("made by the project's own generator\n")
        self.assertEqual(case_task.edits_since(tree, before), {"modified": ["pom.xml"], "created": ["generated.properties"]})
        self.assertEqual(case_task.edits_since(tree, case_task.tree_state(tree)), {"modified": [], "created": []})


if __name__ == "__main__":
    unittest.main()
