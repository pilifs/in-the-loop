"""Whether a finding still happens in the newest release is decided from what the case's own program says there."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import release_check as rc
import held_results
from factory.base.problem import Problem
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

CASE = "verification/projects/acme/tool/7/before-after"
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
        self.write(CASE + "/comparison.json", {"entry": "pr-tool-7"})
        self.write(CASE + "/plan.json", {"url": "https://github.com/acme/tool/pull/7", "revisions": {"parent": "p", "fix": "f"}, "claims": PLAN,
                                         "route": {"kind": "public-comparison", "asset": CASE + "/public"}, "verificationBatch": {"name": "b", "row": "r"}})
        self.write(rc.CARDS, {"projects": {"acme/tool": {"group": "org.acme"}}})

    def write(self, path, value):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(value if isinstance(value, str) else json.dumps(value))

    def test_the_job_names_the_run_it_follows_and_asks_for_its_result_where_it_is_on_another_line(self):
        with self.assertRaisesRegex(Problem, "not measured anything yet"):
            rc.job(self.root, [CASE])
        self.write("verification/batches/b.json", {"rows": {"r": {"history": [{"job": "first"}, {"job": "second"}]}}})
        spec, inputs = rc.job(self.root, [CASE + "/"])
        self.assertEqual((inputs, spec["case"], spec["outputs"], [s["network"] for s in spec["steps"]]), (["second"], "pr-tool-7", [CASE + "/runs"], ["host", "none"]))
        self.assertTrue(all(step["run"].endswith(f" {CASE}@second") for step in spec["steps"]))
        self.write(CASE + "/runs/third/observations.json", {})
        spec, inputs = rc.job(self.root, [CASE, "./" + CASE])
        self.assertEqual((inputs, spec["outputs"]), ([], [CASE + "/runs"]))
        other = CASE + "-another"
        self.write(other + "/plan.json", rc.load(self.root / CASE / "plan.json"))
        self.write(other + "/comparison.json", {"entry": "pr-tool-8"})
        spec, inputs = rc.job(self.root, [CASE, other])
        self.assertEqual((inputs, spec["outputs"]), (["second"], [CASE + "/runs", other + "/runs"]))
        self.assertNotIn("case", spec)
        with mock.patch.dict(os.environ, XDG_STATE_HOME=str(self.root / "state")):
            held_results.add(self.root, CASE, "private synthetic case", sessions=[])
            with self.assertRaisesRegex(Problem, "H1") as caught:
                rc.job(self.root, ["./" + CASE])
            self.assertNotIn("acme", str(caught.exception))

    @cost("tool")
    def test_the_same_program_runs_on_the_published_jar(self):
        jdk = Path.home() / ".sdkman/candidates/java/21.0.13.0+9-tem"
        library = "public class Tool {{ public static String name() {{ return \"{}\"; }} public static int one() {{ return 1; }} }}"
        jars = {}
        for side, name in (("fix", "new"), ("release", "new")):
            self.write(f"src/{side}/Tool.java", library.format(name))
            subprocess.run([jdk / "bin/javac", "-d", self.root / f"src/{side}/classes", self.root / f"src/{side}/Tool.java"], check=True)
            jars[side] = self.root / f"src/{side}.jar"
            subprocess.run([jdk / "bin/jar", "--create", "--file", jars[side], "-C", self.root / f"src/{side}/classes", "."], check=True)
        self.write(CASE + "/public/caller/PublicCaller.java", "public class PublicCaller { public static String observe(String... a) { return a[0].equals(\"name\") ? Tool.name() : \"\" + Tool.one(); } }")
        self.write(CASE + "/public/comparison.json", {"questions": [{"id": q, "args": [a], "expected": {"fix": {}}} for q, a in (("q1", "name"), ("q2", "one"), ("q3", "one"))]})
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        self.write(CASE + "/runs/first/runtime.json", {"jdk": jdk.name, "jdkReleaseSha256": sha(jdk / "release"), "sha256": {"fix/tool-1.1-SNAPSHOT.jar": sha(jars["fix"])},
                                                       "deployments": {"pins": {"classpath": {"fix": ["fix/tool-1.1-SNAPSHOT.jar"]}, "providers": {"Tool": 0}}}})
        seen = {"q1": (OLD, NEW), "q2": (SAME, SAME), "q3": (SAME, SAME)}
        self.write(CASE + "/runs/first/observations.json", {"deployments": {"pins": {"observations": [
            {"id": q, "side": side, "outcome": outcome} for q, pair in seen.items() for side, outcome in zip(("parent", "fix"), pair)]}}})
        # A judgment names two programs. One prints a name and fails, the other one is not Java.
        self.write(CASE + "/report/Shown.java", "public class Shown { public static void main(String... a) { System.out.println(Tool.name()); System.exit(3); } }")
        self.write(CASE + "/report/Broken.java", "nothing")
        self.write(CASE + "/judgments.json", {"results": [{"claim": "q3", "program": "report/Shown.java"}, {"claim": "q2", "program": "report/Broken.java"},
                                                          {"claim": "q1", "program": "../../elsewhere.java"}]})
        built = {"tool-1.1-SNAPSHOT.jar": [jars["fix"]]}
        published = mock.Mock(versions=lambda *_: ["1.0", "1.1", "2.0"], prepared=lambda _, **kept: built if kept else {}, jar=lambda g, a, version, c: {"1.1": jars["release"], "2.0": None}[version])
        with (mock.patch.object(rc, "Published", return_value=published), mock.patch.dict(os.environ, {"VERIFY_JOB_ID": "check"}), contextlib.redirect_stdout(io.StringIO()) as out):
            work = self.root / "out"
            (work / "staging").mkdir(parents=True)
            saved = work / "staging/other"
            saved.write_text("independent")
            rc.fetch(self.root, work, [CASE + "@first"])
            self.assertEqual(saved.read_text(), "independent")
            rc.run(self.root, work, [CASE + "@first"])
            self.assertIn(f"{CASE} q3: still happens in 1.1", out.getvalue())
            found = rc.latest(self.root, CASE)
            self.assertEqual((found["release"], found["was"], found["of"], found["standing"]["comparable"], found["standing"]["hasChange"], found["jars"]),
                             ("1.1", "1.1-SNAPSHOT", "first", True, True, {"org.acme:tool:1.1": sha(jars["release"])}))
            self.assertEqual(found["notes"], ["can't be compared with 2.0: its controls q2 behave differently there"], "the newest one came first")
            ran = {where: found["programs"]["report/Shown.java"][where] for where in ("release", "merge")}
            self.assertEqual(ran, dict.fromkeys(("release", "merge"), {"exit": 3, "output": "new"}))
            self.assertEqual(found["programs"]["report/Shown.java"]["sha256"], sha(self.root / CASE / "report/Shown.java"))
            self.assertIn("does not compile", found["programs"]["report/Broken.java"]["release"]["problem"])
            self.assertNotIn(str(self.root), json.dumps(found["programs"]))
            # A project nobody has written down the group of is said as that, and the job goes on with the others.
            self.write(rc.CARDS, {"projects": {}})
            rc.fetch(self.root, work, [CASE + "@first"])
            rc.run(self.root, work, [CASE + "@first"])
            self.assertIn("write down the Maven group", rc.latest(self.root, CASE)["problem"])
            self.assertEqual(set(rc.latest(self.root, CASE)["programs"]["report/Shown.java"]), {"sha256", "merge"}, "the merge does not need a release")


if __name__ == "__main__":
    unittest.main()
