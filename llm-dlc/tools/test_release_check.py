"""Whether a finding still happens in the newest release is decided from what the case's own program says there."""
import contextlib
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

import release_check as rc
import held_results
from factory.base.problem import Problem
from factory.rules import files, landings
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
import readiness  # noqa: E402
import sandbox  # noqa: E402
import test_delayed_setup  # noqa: E402

CASE, OTHER = "verification/projects/acme/tool/7/before-after", "verification/projects/acme/other/8/before-after"
BESIDE = "verification/noticed/acme/tool"
PLAN = [{"id": "q1", "role": "Intent"}, {"id": "q2", "role": "Control"}, {"id": "q3", "role": "Remaining defect"}]
OLD, NEW, SAME = {"return": "old"}, {"return": "new"}, {"return": "1"}


class Versions(unittest.TestCase):
    def test_the_newest_release_is_stable_and_never_a_date_from_long_ago(self):
        self.assertIsNone(rc.newest(["1.0-snapshot", "1.0-20261204.102030-1"], "1.0-SNAPSHOT"))
        for versions, like, line, wanted in (
                (["1.6.4", "1.6.8", "1.7.0-rc0"], "1.6.4-SNAPSHOT", 0, "1.6.8"), (["2.22.0", "20030203.000550"], "2.23.0-SNAPSHOT", 0, "2.22.0"),
                (["20250517", "20260522", "1.0"], "20260814", 0, "20260522"), (["1.0.0-alpha5", "1.0.0-alpha6"], "1.0.0-alpha7-SNAPSHOT", 0, "1.0.0-alpha6"),
                (["7.0.9", "7.1.0", "7.0.10-SNAPSHOT"], "7.0.10-SNAPSHOT", 2, "7.0.9"), (["6.2.7"], "7.0.0-M1", 1, None), (["33.5.0-jre", "33.4.0-jre"], "33.5.1-jre", 0, "33.5.0-jre")):
            self.assertEqual(rc.newest(versions, like, line), wanted, like)

    def test_a_jars_name_says_which_artifact_it_is(self):
        said = {name: tuple(rc.BUILT.fullmatch(name).groups()) for name in (
            "log4j-1.2-api-2.27.0-SNAPSHOT.jar", "commons-text-1.15.1-SNAPSHOT-tests.jar", "jackson-core-2.24.0-20261130.012943-6.jar", "json-20260814.jar")}
        self.assertEqual(list(said.values()), [("log4j-1.2-api", "2.27.0-SNAPSHOT", None), ("commons-text", "1.15.1-SNAPSHOT", "tests"),
                                               ("jackson-core", "2.24.0-20261130.012943-6", None), ("json", "20260814", None)])
        card = {"group": {"jackson-core-3": "tools.jackson.core", "jackson-": "com.fasterxml.jackson.core"}}
        self.assertEqual([rc.group_of(card, name) for name in ("jackson-core-3.3.1-SNAPSHOT.jar", "jackson-core-2.24.0-SNAPSHOT.jar", "other-1.jar")],
                         ["tools.jackson.core", "com.fasterxml.jackson.core", None])
        self.assertEqual(rc.group_of({"group": "org.json"}, "json-20260814.jar"), "org.json")


class ClassPath(unittest.TestCase):
    def test_a_timestamped_jar_keeps_its_digest_and_a_damaged_copy_cannot_stand_in(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            jar = work / "acme-2.0-20261203.102030-1.jar"
            jar.write_bytes(b"fixture")
            sha = rc.digest(jar.read_bytes())
            prepared = {"acme-2.0-SNAPSHOT.jar": [jar]}
            for name in ("acme-2.0-SNAPSHOT.jar", jar.name):
                self.assertEqual(rc.kept({"file": name, "sha256": sha}, prepared, None), jar)
            relative, actual = rc.laid(jar, work)
            self.assertEqual(actual, sha)
            self.assertEqual(rc.laid(jar, work), (relative, sha))
            (work / relative).write_bytes(b"interrupted")
            with self.assertRaisesRegex(Problem, "staged copy"):
                rc.laid(jar, work)

    def test_the_release_takes_the_place_of_the_build_and_of_snapshots_and_nothing_else_changes(self):
        published = {("org.dep", "lib"): ["7.0.8", "7.0.9", "7.1.0"]}
        rows = rc.swapped([{"file": "fix/tool-core-1.6.4-SNAPSHOT.jar", "sha256": "a", "own": True}, {"file": "dependencies/lib-7.0.10-SNAPSHOT.jar", "sha256": "b", "own": False,
                            "coordinates": "org.dep:lib:7.0.10-SNAPSHOT"}, {"file": "dependencies/kept-2.0.jar", "sha256": "c", "own": False, "coordinates": "org.dep:kept:2.0"},
                           {"file": "dependencies/never-1.0-SNAPSHOT.jar", "sha256": "d", "own": False, "coordinates": "org.dep:never:1.0-SNAPSHOT"}],
                          {"group": "org.acme"}, "1.6.8", lambda group, artifact: published.get((group, artifact), []))
        self.assertEqual([row.get("use") or row.get("without") or row.get("keep") for row in rows],
                         [["org.acme", "tool-core", "1.6.8", ""], ["org.dep", "lib", "7.0.9", ""], True, "it was never released"])
        self.assertIn("without", rc.swapped([{"file": "fix/tool-core-1.0-SNAPSHOT.jar", "sha256": "a", "own": True}], {}, "1.0", None)[0])
        ours, card = {"file": "fix/tool-7-exact.jar", "sha256": "a", "own": True}, {"group": "org.acme"}
        self.assertIn("without", rc.swapped([ours], card, "1.6.8", None)[0])
        self.assertEqual(rc.swapped([ours], {**card, "called": {"tool-7-exact.jar": "tool-core-1.6.4-SNAPSHOT.jar"}}, "1.6.8", None)[0]["use"], ["org.acme", "tool-core", "1.6.8", ""])
        with self.assertRaisesRegex(Problem, '"called": {"tool-7-exact.jar"'):
            rc.prepare({"entries": {"": [ours]}}, card, None, Path())


class Standing(unittest.TestCase):
    def test_each_claim_needs_its_own_control_even_when_another_control_is_stable(self):
        claims = [*PLAN[:2], {**PLAN[2], "control": "second"}, {"id": "second", "role": "Control"}]
        tested = {"q2": {"fix": SAME, "parent": SAME}, "q3": {"fix": NEW, "parent": OLD}, "second": {"fix": NEW}}
        released = {"q2": SAME, "q3": NEW, "second": NEW}
        for side in ({"fix": NEW}, {"parent": OLD, "fix": NEW}):
            tested["second"] = side
            self.assertEqual(rc.standing(claims, tested, released)["claims"]["q3"], "same")
            for failed in (OLD, {"problem": "missing"}):
                checked = rc.standing(claims, tested, {**released, "second": failed})
                self.assertEqual(checked["claims"]["q3"], "not comparable")
                self.assertIn("control second", rc.worded(checked, "q3", "1.0"))

    def said(self, **released):
        tested = {"q1": {"parent": OLD, "fix": NEW}, "q2": {"parent": SAME, "fix": SAME}, "q3": {"parent": SAME, "fix": {"return": "broken"}}}
        found = rc.standing(PLAN, tested, {"q1": NEW, "q2": SAME, "q3": {"return": "broken"}, **released})
        return found["hasChange"], rc.worded(found, "q3", "1.6.8")

    def test_the_controls_and_the_change_itself_say_what_an_outcome_means(self):
        self.assertEqual(self.said(), (True, "still happens in 1.6.8"))
        self.assertEqual(self.said(q1=OLD), (False, "still happens in 1.6.8"))
        self.assertEqual(self.said(q1=OLD, q3=SAME), (False, "1.6.8 does not have the change yet"))
        self.assertEqual(self.said(q3=SAME), (True, "1.6.8 behaves as before the change"))
        self.assertEqual(self.said(q3={"return": "repaired"}), (True, "1.6.8 behaves differently"))
        self.assertEqual(self.said(q3={"problem": "no such class"}), (True, "could not be run on 1.6.8"))
        self.assertEqual(self.said(q2=OLD)[1], "can't be compared with 1.6.8: its controls q2 behave differently there")
        self.assertIn("no control", rc.worded(rc.standing([PLAN[2]], {"q3": {"parent": SAME, "fix": SAME}}, {"q3": SAME}), "q3", "1.6.8"))


class OnAMachine(unittest.TestCase):
    """A case with a program of its own, below a throwaway root."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.write(CASE + "/plan.json", {"url": "https://github.com/acme/tool/pull/7", "revisions": {"parent": "p", "fix": "f"}, "claims": PLAN,
                                         "route": {"kind": "public-comparison", "asset": CASE + "/public"}, "verificationBatch": {"name": "b", "row": "r"}})
        self.write(rc.CARDS, {"projects": {"acme/tool": {"group": "org.acme"}}})

    def write(self, path, value):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(value if isinstance(value, str) else json.dumps(value))

    def test_the_job_names_the_run_it_follows_and_asks_for_its_result_where_it_is_on_another_line(self):
        self.write(CASE + "/handoff.json", {"jdk": {"path": "~/jdks/21"}})
        with self.assertRaisesRegex(Problem, "not measured anything yet"):
            rc.job(self.root, [CASE])
        self.write("verification/batches/b.json", {"rows": {"r": {"history": [{"job": "first"}, {"job": "second"}]}}})
        spec, operation, inputs = rc.job(self.root, [CASE + "/"])
        self.assertEqual((inputs, spec["outputs"], readiness.problems(operation)), (["second"], [CASE + "/runs"], []))
        self.assertTrue(all(step["run"].endswith(f" {CASE}@second") for step in spec["steps"] + operation["task"]["steps"]))
        self.write(CASE + "/runs/third/observations.json", {})
        for job, jdk in (("third", "17"), ("unrelated", "8")):
            (self.root / jdk).mkdir()
            self.write(CASE + f"/runs/{job}/runtime.json", {"jdk": jdk})
        with mock.patch.object(rc, "JDKS", self.root):
            spec, operation, inputs = rc.job(self.root, [CASE, "./" + CASE])
        self.assertEqual((inputs, spec["outputs"], [Path(read).name for read in operation["reads"]]), ([], [CASE + "/runs"], ["17"]))
        # A later run repeated the measurement, and the review still stands on the earlier one.
        self.write(CASE + "/review.json", {"claims": [{"evidence": {"fix": "runs/second/observations.json"}}]})
        self.assertTrue(rc.job(self.root, [CASE])[0]["steps"][0]["run"].endswith("@second"))
        stopped = {"evidence": "runs/third/observations.json"}
        self.write(CASE + "/review.json", {"claims": [{"sides": {"fix": {"receipt": "runs/second/observations.json"}}}],
                                           "attempts": [{"operationalStops": {"parent": stopped, "fix": stopped}}]})
        self.assertEqual(rc.measuring_job(self.root, CASE, {}), "second")
        (self.root / CASE / "review.json").unlink()
        other = CASE + "-another"
        self.write(other + "/plan.json", rc.load(self.root / CASE / "plan.json"))
        self.write(other + "/handoff.json", {"jdk": {"path": "~/jdks/21"}})
        spec, _, inputs = rc.job(self.root, [CASE, other])
        self.assertEqual((inputs, spec["outputs"]), (["second"], [CASE + "/runs", other + "/runs"]))
        with mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.root / "state")):
            held_results.add(self.root, CASE, "private synthetic case", sessions=[])
            with self.assertRaisesRegex(Problem, "H1") as caught:
                rc.job(self.root, ["./" + CASE])
            self.assertNotIn("acme", str(caught.exception))

    def test_a_folder_without_a_case_names_its_jars_and_one_without_a_version_is_the_newest_release(self):
        folder = "verification/noticed/acme/tool"
        self.write(folder + "/judgments.json", {"noticed": [{"name": "small", "program": "report/Shown.java"}]})
        with self.assertRaisesRegex(Problem, "has no program"):
            rc.job(self.root, [folder])
        self.write(folder + "/report/Shown.java", "public class Shown { }")
        for about in (None, {"jdk": "21", "jars": []}, {"jdk": "../21", "jars": ["org.acme:tool"]}, {"jdk": "21", "jars": ["org/acme/tool.jar"]},
                      {"jdk": 21, "jars": ["org.acme:tool"]}, {"jdk": "..", "jars": ["org.acme:tool"]}):
            self.write(folder + "/judgments.json", {"about": about, "noticed": [{"name": "small", "program": "report/Shown.java"}]})
            with self.assertRaisesRegex(Problem, 'needs "about"'):
                rc.job(self.root, [folder])
        self.write(folder + "/judgments.json", {"about": {"jdk": "21", "jars": ["org.acme:tool", "org.dep:lib:1.0"]}, "noticed": [{"name": "small", "program": "report/Shown.java"}]})
        spec, operation, inputs = rc.job(self.root, [folder])
        self.assertEqual((inputs, spec["outputs"], readiness.problems(operation)), ([], [folder + "/runs"], []))
        about = operation["describes"]["about"][folder]
        self.assertEqual(rc.unable(self.root, folder, "-", "not available")["about"], about)
        for other in ({**about, "jdk": "17"}, {**about, "jars": list(reversed(about["jars"]))}):
            self.write(folder + "/judgments.json", {"about": other, "noticed": [{"name": "small", "program": "report/Shown.java"}]})
            self.assertNotEqual(readiness.key(rc.job(self.root, [folder])[1]), readiness.key(operation))
        jar = self.root / "any.jar"
        jar.write_bytes(b"bytes")
        central = mock.Mock(versions=lambda *_: ["1.0", "2.0", "3.0-M1"], jar=lambda group, artifact, version, _: None if version == "9" else jar)
        laid = rc.fetched(["org.acme:tool", "org.dep:lib:1.0"], central, self.root)
        self.assertEqual((laid["artifact"], laid["release"], list(laid["jars"])), ("org.acme:tool", "2.0", ["org.acme:tool:2.0", "org.dep:lib:1.0"]))
        with self.assertRaisesRegex(Problem, "has no org.acme:tool:9"):
            rc.fetched(["org.acme:tool:9"], central, self.root)

    def test_a_retry_reads_its_own_versions_and_needs_a_new_final_answer(self):
        source = {"plan": {"url": "https://github.com/acme/tool/pull/7"}, "held": ([], []),
                  "entries": {"pins": [{"file": "tool-1.1-SNAPSHOT.jar", "own": True}]}}
        self.write(CASE + "/runs/first/observations.json", {})
        folder = self.root / "out"
        folder.mkdir()
        with (mock.patch.object(rc, "tested", return_value=source), contextlib.redirect_stdout(io.StringIO()),
              mock.patch.dict(os.environ, ITL_READINESS_DOOR="http://local.invalid/"),
              mock.patch.object(rc.urllib.request, "build_opener") as opener):
            for version in ("1.1.1", "1.1.2"):
                index = f"<versions><version>{version}</version></versions>"
                opener.return_value.open.side_effect = [io.BytesIO(index.encode()), io.BytesIO(b"jar"), io.BytesIO(b"<project/>")]
                self.assertEqual(rc.fetch(self.root, folder, [CASE + "@first"]), 0)
                attempt = rc.load(folder / rc.CHOSEN)[CASE]["attempts"][0]
                self.assertEqual(attempt["release"], version)
                self.assertEqual((folder / attempt["paths"]["pins"][0]).read_bytes(), b"jar")
            missing = rc.urllib.error.HTTPError("http://local.invalid/", 404, "missing", {}, io.BytesIO())
            opener.return_value.open.side_effect = [io.BytesIO(index.encode()), io.BytesIO(b"jar"), missing]
            with self.assertRaisesRegex(Problem, "did not answer"):
                rc.fetch(self.root, folder, [CASE + "@first"])
        self.assertFalse(list(folder.glob("central-*")))
        self.assertTrue(missing.closed)


class AfterwardsOnTheLine(unittest.TestCase):
    def test_a_returned_check_renews_the_list_and_is_no_new_evidence_for_a_review(self):
        receipt = "verification/results/undated/check/result.json"
        for name, reviews in (("release.json", []), ("observations.json", [CASE])):
            output = f"{CASE}/runs/check/{name}"
            read = {"trees": {}, "blobs": {"tip:" + receipt: {"id": "check", "outputs": [{"path": output}]}}}
            asked, pages, _ = landings.wanted(files.Recorded(read), {"after": "tip", "evidence": {"changedPaths": [receipt, output]}})
            self.assertEqual(([row["case"] for row in asked], "candidate-page" in pages), (reviews, not reviews))


CODE = ("factory", "llm-dlc/tools/factory", "llm-dlc/tools/release_check.py", "llm-dlc/tools/held_results.py",
        "llm-dlc/tools/experiment_results.py", "llm-dlc/tools/git_objects.py", "llm-dlc/tools/measure.py", "llm-dlc/tools/cache_files.py",
        "examples/tools/targets")
JDK = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
LIBRARY = """public class Tool { public static String name() { return "old"; } public static int one() { return 1; } }"""
CALLER = """public class PublicCaller { public static String observe(String... a) { return a[0].equals("name") ? Tool.name() : "" + Tool.one(); } }"""


@cost("tool")
@unittest.skipUnless(sandbox.probe()["enforced"], "this host cannot take a step's network away (bubblewrap)")
class AsAJob(unittest.TestCase):
    """The whole way of a check: a stand-in for Maven Central, the readiness that asks it, and the job that runs on what came."""
    setUp, publish, staged, stop = (getattr(test_delayed_setup.DelayedSetup, name) for name in ("setUp", "publish", "staged", "stop"))

    def write(self, path, value):
        place = self.repo.dir / path
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(value if isinstance(value, str) else json.dumps(value))

    def jars(self):
        """The library as it was merged, whose name() says "new", and as it was released, where it says "old"."""
        (self.dir / "Tool.java").write_text(LIBRARY)
        subprocess.run([JDK / "bin/javac", self.dir / "Tool.java"], check=True)
        compiled, places = (self.dir / "Tool.class").read_bytes(), [self.dir / name / "tool-1.1-SNAPSHOT.jar" for name in ("new", "old")]
        for place in places:
            place.parent.mkdir()
            with zipfile.ZipFile(place, "w") as jar:
                jar.writestr("Tool.class", compiled.replace(b"old", place.parent.name.encode()))
        return places

    @cost("tool")
    def test_the_programs_run_on_what_the_readiness_fetched_and_on_what_the_setup_built(self):
        for part in CODE:
            source, place = rc.ROOT / part, self.repo.dir / part
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, place, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "test_*")) if source.is_dir() else shutil.copy(source, place)
        merge, release = self.jars()
        dropped, answers = [], test_delayed_setup.Quiet.do_GET

        def drops_once(request):
            if request.path.endswith("/tool-1.1.jar") and not dropped:
                dropped.append(request.path)
                request.close_connection = True    # the download fails, which is not the same as a file that isn't there
            else:
                answers(request)
        self.enterContext(mock.patch.object(test_delayed_setup.Quiet, "do_GET", drops_once))
        self.publish(rc.LAST, b"<project/>")
        # 2.0 is listed and has no JAR, 1.1 has one, and nobody has said who publishes the other project.
        versions = "".join(f"<version>{v}</version>" for v in ("1.0", "1.1", "2.0"))
        self.publish("org/acme/tool/maven-metadata.xml", f"<metadata><versioning><versions>{versions}</versions></versioning></metadata>".encode())
        self.publish("org/acme/tool/1.1/tool-1.1.jar", release.read_bytes())
        self.write(rc.CARDS, {"projects": {"acme/tool": {"group": "org.acme"}}})
        self.write("receipt.json", {"offline": {"outputs": [{"path": "artifacts", "tree": {"kept": str(merge.parent)}}]}})
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        for case, url in ((CASE, "https://github.com/acme/tool/pull/7"), (OTHER, "https://github.com/acme/other/pull/8")):
            self.write(case + "/plan.json", {"url": url, "revisions": {}, "claims": PLAN, "route": {"kind": "public-comparison", "asset": case + "/public"}})
            self.write(case + "/handoff.json", {"jdk": {"path": str(JDK)}, "tasks": [{"receipt": "receipt.json"}]})
            self.write(case + "/public/caller/PublicCaller.java", CALLER)
            self.write(case + "/public/comparison.json", {"questions": [{"id": q, "args": [a], "expected": {"fix": {}}} for q, a in (("q1", "name"), ("q2", "one"), ("q3", "one"))]})
            self.write(case + "/runs/first/runtime.json", {"jdk": JDK.name, "jdkReleaseSha256": sha(JDK / "release"), "sha256": {"fix/tool-1.1-SNAPSHOT.jar": sha(merge)},
                                                           "deployments": {"pins": {"classpath": {"fix": ["fix/tool-1.1-SNAPSHOT.jar"]}, "providers": {"Tool": 0}}}})
            seen = {"q1": ({"return": "old"}, {"return": "new"}), "q2": (SAME, SAME), "q3": (SAME, SAME)}
            self.write(case + "/runs/first/observations.json", {"deployments": {"pins": {"observations": [
                {"id": q, "side": side, "outcome": outcome} for q, pair in seen.items() for side, outcome in zip(("parent", "fix"), pair)]}}})
        # One program prints a name and fails. The others are not there and outside the case.
        self.write(CASE + "/report/Shown.java", "public class Shown { public static void main(String... a) { System.out.println(Tool.name()); System.exit(3); } }")
        self.write(CASE + "/judgments.json", {"results": [{"claim": q, "program": name} for q, name in (
            ("q3", "report/Shown.java"), ("q1", "report/Gone.java"), ("q4", "../elsewhere.java"))]})
        # Somebody noticed a thing in the first project that no case has the JARs of.
        self.write(BESIDE + "/report/Alone.java", "public class Alone { public static void main(String... a) { System.out.println(Tool.name()); } }")
        self.write(BESIDE + "/judgments.json", {"about": {"jdk": JDK.name, "jars": ["org.acme:tool:1.1"]}, "noticed": [{"name": "small", "program": "report/Alone.java"}]})
        spec, operation, inputs = rc.job(self.repo.dir, [CASE, OTHER, BESIDE])
        self.assertEqual((inputs, {Path(read).expanduser() for read in operation["reads"]}), ([], {JDK, merge.parent}))
        small = {"cpus": 1, "memory": "1G", "duration": "1m"}
        self.write("job.json", {**spec, "resources": small})
        self.write("operation.json", {**operation, "repositories": [self.url], "resources": small})
        said = self.repo.pipeline("submit", "--from-file", "job.json", "--needs-readiness", "operation.json", env=self.env).stdout
        check = said.split("verification/jobs/")[1].split(".json")[0].rsplit("/", 1)[-1]
        self.repo.commit("ask for the newest release")
        self.repo.pipeline("resolve", "--json", env=self.env)
        self.repo.commit("admit its readiness")
        self.assertIn(f"{check}: passed", self.repo.pipeline("run", "--rev", "HEAD", env=self.env).stdout)
        self.assertEqual(len(dropped), 1)
        outputs = self.repo.dir / "verification/.state/results" / check / "outputs"
        first, second, alone = (rc.load(outputs / case / "runs" / check / "release.json") for case in (CASE, OTHER, BESIDE))
        self.assertEqual((first["release"], first["standing"]["hasChange"], first["observations"]["q1"]), ("1.1", False, {"return": "old"}))
        self.assertEqual(first["notes"], ["can't be compared with 2.0: its controls q2 behave differently there; "
                                          "without tool-1.1-SNAPSHOT.jar: org.acme:tool:2.0 is not published"])
        shown = {name: (ran["release"], ran["merge"]) for name, ran in first["programs"].items()}
        self.assertEqual(shown, {"report/Shown.java": ({"exit": 3, "output": "old"}, {"exit": 3, "output": "new"})})
        self.assertIn("write down the Maven group", second["problem"])
        self.assertEqual((alone["release"], alone["jdk"], alone["programs"]["report/Alone.java"]["release"]), ("1.1", JDK.name, {"exit": 0, "output": "old"}))
        self.assertEqual(alone["about"], {"jdk": JDK.name, "jars": ["org.acme:tool:1.1"]})


if __name__ == "__main__":
    unittest.main()
