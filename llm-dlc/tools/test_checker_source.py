"""Where a commit keeps the checker's source: the rule, the builder and the review that grades its evidence."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools"), str(ROOT / "jobs"), str(ROOT / "lib/tools")]
import checker_source  # noqa: E402
import project_first_evidence  # noqa: E402
from cost_tier import cost  # noqa: E402
from factory.base import layout  # noqa: E402

OLD, NEW = checker_source.PLACES
CRATE = '[package]\nname = "jvmcontract"\n'
ANOTHER = '[workspace]\nmembers = []\n'


class Places(unittest.TestCase):
    def test_the_places_are_those_of_the_plan(self):
        self.assertEqual(checker_source.PLACES, layout.places("lib"))

    def test_a_job_that_builds_no_checker_works_without_the_rule(self):
        """The job tools also run from a copy without llm-dlc/. Loading the workload is what every submission does."""
        import pipeline
        with mock.patch.dict(sys.modules, {"checker_source": None}):    # an import of it raises
            adapter = pipeline.records.load("workload_without_the_rule", ROOT / "jobs/workloads/verification.py")
            runner = types.SimpleNamespace(runner={"build_memory": 9})
            self.assertEqual(adapter.reservation(runner, {"requires": ["java"]}, {"memoryLimit": 1}, "HEAD"), 1)
            adapter.prepare(runner, {"requires": ["java"]}, "HEAD", None, {}, {})


@cost("tool")
class Commits(unittest.TestCase):
    """One repository whose commits hold the checker in every way a move can leave it."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name) / "repository"
        cls.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", str(cls.root)], check=True, env=cls.env)
        crate = {"Cargo.toml": CRATE, "src/main.rs": "fn main() {}\n"}
        at = lambda place, files: {f"{place}/{name}": text for name, text in files.items()}
        changed = {**crate, "src/main.rs": "fn main() { changed() }\n"}
        cls.commits = {name: cls.commit(files) for name, files in {
            "before": at(OLD, crate), "after": at(NEW, crate), "changed": at(NEW, changed),
            "notes left": at(NEW, crate) | {f"{OLD}/README.md": "Moved.\n", f"{OLD}/tools/old.py": "\n"},
            "manifest left": at(NEW, crate) | {f"{OLD}/Cargo.toml": ANOTHER},
            "two": at(OLD, crate) | at(NEW, changed), "unreadable": at(NEW, crate) | {f"{OLD}/Cargo.toml": "[package\n"},
            "another alone": {f"{OLD}/Cargo.toml": ANOTHER}, "none": {"README.md": "\n", f"{OLD}/README.md": "\n"}}.items()}
        (cls.root / OLD).symlink_to(NEW)
        (cls.root / NEW).mkdir(parents=True)
        (cls.root / NEW / "Cargo.toml").write_text(CRATE)
        cls.commits["link left"] = cls.saved()
        for name, places in (("manifest is a link", (OLD,)), ("a linked manifest left", (OLD, NEW))):
            for place in places:
                (cls.root / place).mkdir(parents=True)
                (cls.root / place / "Cargo.toml").write_text(CRATE)
            (cls.root / OLD / "Cargo.toml").unlink()
            (cls.root / OLD / "Cargo.toml").symlink_to("name = jvmcontract")
            cls.commits[name] = cls.saved()

    @classmethod
    def git(cls, *args, check=False):
        return subprocess.run(["git", "-C", str(cls.root), "-c", "user.name=T", "-c", "user.email=t@example.invalid", *args],
                              capture_output=True, text=True, env=cls.env, check=check)

    @classmethod
    def commit(cls, files):
        for name, text in files.items():
            (cls.root / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.root / name).write_text(text)
        return cls.saved()

    @classmethod
    def saved(cls):
        cls.git("add", "-A", check=True)
        cls.git("commit", "-qm", "State", check=True)
        said = cls.git("rev-parse", "HEAD", check=True).stdout.strip()
        cls.git("rm", "-rqf", ".", check=True)
        cls.root.mkdir(exist_ok=True)
        return said

    def find(self, name):
        return checker_source.find(self.git, self.commits[name])

    def tree(self, name, place):
        return self.git("rev-parse", f"{self.commits[name]}:{place}", check=True).stdout.strip()

    @cost("tool")
    def test_an_old_job_and_a_new_one_each_find_their_own(self):
        self.assertEqual(self.find("before"), (OLD, self.tree("before", OLD)))
        for name in ("after", "changed", "notes left", "manifest left", "link left", "a linked manifest left"):
            with self.subTest(name):
                self.assertEqual(self.find(name), (NEW, self.tree(name, NEW)))
        self.assertEqual(self.find("before")[1], self.find("after")[1], "the same bytes are the same checker, so a kept build still serves")
        self.assertNotEqual(self.find("after")[1], self.find("changed")[1])

    @cost("tool")
    def test_two_checkers_are_refused_and_none_is_no_answer(self):
        for name in ("two", "unreadable"):
            with self.subTest(name), self.assertRaisesRegex(checker_source.Unclear, f"{OLD} and {NEW}"):
                self.find(name)
        for name in ("none", "another alone", "manifest is a link"):
            with self.subTest(name):
                self.assertIsNone(self.find(name))
        self.assertIsNone(checker_source.find(self.git, "0" * 40))

    @cost("tool")
    def test_the_builder_uses_the_place_and_the_cache_of_the_jobs_own_commit(self):
        import pipeline
        adapter = pipeline.workload("verification")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pipeline, "ROOT", self.root):
            state, ran = Path(folder), []

            class Step:
                def __init__(self, *_): pass

                def run(self, command, *_):
                    ran.append(command)
                    built = state / "cargo-target/release/jvmcontract"
                    built.parent.mkdir(parents=True, exist_ok=True)
                    built.write_text(command)
                    return {"exitCode": 0, "oomKills": 0}

            runner = types.SimpleNamespace(state=state, isolation="none", wrapper=[], step_record=lambda step, *_: dict(step),
                                           runner={"build_memory": 1, "stall_window": 1, "max_timeout": 1, "job_oom_score_adj": 0})
            (state / "tools").mkdir()

            def build(name):
                work = state / name
                for place in checker_source.PLACES:
                    (work / place).mkdir(parents=True)
                result = {"id": name, "steps": [], "attention": []}
                entry = {"attempt": types.SimpleNamespace(run_dir=work), "cpus": 1, "memory": 1, "steps": []}
                adapter.build_jvmcontract(runner, self.commits[name], work, result, entry)
                return result["jvmcontract"]

            cached = lambda name: adapter.jvmcontract_cached(runner, self.commits[name])
            with mock.patch.object(pipeline, "Step", Step):
                self.assertFalse(cached("before"))
                self.assertEqual((build("before")["built"], build("after")["built"]), (True, False))
                self.assertTrue(cached("after"))
                self.assertFalse(cached("changed"), "a kept build of other bytes")
                said = build("changed")
                self.assertEqual((said["built"], said["libTree"]), (True, self.tree("changed", NEW)))
                self.assertEqual([command.rpartition(" ")[2] for command in ran], [f"{OLD}/Cargo.toml", f"{NEW}/Cargo.toml"])
                for name, why in (("two", "both hold"), ("none", "no source of jvmcontract")):
                    self.assertFalse(cached(name), "the scheduler asks this for every job, so it never raises")
                    with self.assertRaisesRegex(RuntimeError, why):
                        build(name)
            self.assertEqual(len(ran), 2)

    @cost("tool")
    def test_the_review_accepts_only_the_tree_of_the_jobs_own_commit(self):
        origin = lambda name, tree: project_first_evidence.checker_origin(
            self.root, self.commits[name], {"jvmcontract": {"libTree": tree, "path": "/tool"}},
            dict.fromkeys(("property", "falseControl"), {"libTree": tree, "argv": ["/tool"], "binarySha256": "a" * 64}))
        with mock.patch.object(project_first_evidence, "git_root", lambda root: root):
            for name, place in (("before", OLD), ("after", NEW), ("notes left", NEW)):
                with self.subTest(name):    # the tree is right, so it goes on to ask for the fixes, which this repository never had
                    self.assertIn("dispatch fix", origin(name, self.tree(name, place))[1])
            self.assertIn("matching library tree", origin("changed", self.tree("after", NEW))[1])
            self.assertIn("matching library tree", origin("none", "")[1])
            self.assertIn("both hold", origin("two", self.tree("two", OLD))[1])


if __name__ == "__main__":
    unittest.main()
