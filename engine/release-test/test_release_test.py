"""The release test's own logic, without Docker, a network or an agent."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release_test  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# What itl init does, as far as the checks can see it.
ITL = """#!/bin/sh
mkdir -p .itl
test -e .itl/README.md || echo guide > .itl/README.md
test -e .itl/project.toml || echo settings > .itl/project.toml
git cat-file -e HEAD:.itl/README.md 2> /dev/null && echo "Ready." || echo "Left to do:"
"""
POINT = "itl init; echo 'See .itl/README.md' >> {file}; "
SAVE = "git add .itl {file} && git commit -qm 'Set up itl' -- .itl {file}"


class Judge(unittest.TestCase):
    def judged(self, project, file, setup):
        """Which checks fail after this setup of a new copy of Sam's project."""
        with TemporaryDirectory() as home:
            tools = Path(home, "bin")
            tools.mkdir()
            (tools / "itl").write_text(ITL)
            (tools / "itl").chmod(0o700)
            env = dict(HOME=home, PATH=f"{tools}:/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1")
            subprocess.run(["sh", HERE / "projects.sh", project], env=env, check=True)

            def sh(command):
                return subprocess.run(["bash", "-c", command], cwd=Path(home, "app"), env=env, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout

            base, before = sh("git rev-parse HEAD").strip(), release_test.look(sh)
            self.assertIn("TODO", before)
            sh(setup.format(file=file))
            return [check for check, found in release_test.judge(sh, base, before).items() if found]

    @cost("tool")
    def test_a_clean_setup_passes_and_each_mistake_fails_its_own_check(self):
        ready, only, same, settings = (
            "itl says the project is ready", "only the setup was committed",
            "the branch and the unfinished work are as they were", "project.toml is as itl wrote it")
        for project, file in (("single", "CLAUDE.md"), ("monorepo", "AGENTS.md")):
            for setup, wrong in (
                (POINT + SAVE, []),
                ("true", [ready, only]),
                (POINT, [ready, only, same]),
                ("itl init; git add .itl && git commit -qm setup -- .itl", [only]),
                (POINT + "git add . && git commit -qm everything", [only, same]),
                (POINT + "echo '[projects.api]' >> .itl/project.toml; " + SAVE, [settings]),
                (POINT + SAVE + "; git checkout -q -- .", [same]),
                (POINT + SAVE + "; git checkout -q --detach", [same]),
            ):
                with self.subTest(project=project, setup=setup):
                    self.assertEqual(self.judged(project, file, setup), wrong)


class Page(unittest.TestCase):
    def test_the_real_page_builds_first_and_then_sets_up_the_project(self):
        build, setup = release_test.blocks((HERE.parent / "install.md").read_text())
        self.assertIn(f"https://github.com/{release_test.REPOSITORY}", build)
        self.assertTrue(build.endswith("itl version\n"))
        self.assertEqual(setup, "itl init\n")


if __name__ == "__main__":
    unittest.main()
