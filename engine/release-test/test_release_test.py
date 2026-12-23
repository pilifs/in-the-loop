"""The release test's own logic, without Docker, a network or an agent."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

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


@contextmanager
def tools(**programs):
    """A folder with these programs."""
    with TemporaryDirectory() as folder:
        for name, text in programs.items():
            Path(folder, name).write_text(text)
            Path(folder, name).chmod(0o700)
        yield folder


@contextmanager
def sam(tools, project):
    """A shell in a new copy of one of Sam's projects."""
    with TemporaryDirectory() as home:
        env = dict(HOME=home, PATH=f"{tools}:/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1")
        subprocess.run(["sh", HERE / "projects.sh", project], env=env, check=True)
        yield lambda command: subprocess.run(["bash", "-c", command], cwd=Path(home, "app"), env=env, text=True,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout


class Judge(unittest.TestCase):
    def judged(self, tools, project, file, setup):
        """Which checks fail after this setup of a new copy of Sam's project."""
        with sam(tools, project) as sh:
            base, before = sh("git rev-parse HEAD").strip(), release_test.look(sh)
            self.assertIn("TODO", before)
            sh(setup.format(file=file))
            return [check for check, found in release_test.judge(sh, base, before).items() if found]

    @cost("tool")
    def test_a_clean_setup_passes_and_each_mistake_fails_its_own_check(self):
        ready, only, whole, same, settings = (
            "itl says the project is ready", "only the setup was committed", "no part of the setup is left uncommitted",
            "the branch and the unfinished work are as they were", "project.toml is as itl wrote it")
        wrong_settings = "echo '[projects.api]' >> .itl/project.toml; "
        setups = (
            (POINT + SAVE, []),
            ("true", [ready, only]),
            (POINT, [ready, only, whole, same]),
            ("itl init; git add .itl && git commit -qm setup -- .itl", [only]),
            (POINT + "git add . && git commit -qm everything", [only, same]),
            ("itl init; echo 'See .itl/README.md' > {file}; " + SAVE, [only]),
            (POINT + wrong_settings + SAVE, [settings]),
            # The rest looks right once itl init has run again, or in the checkout alone.
            (POINT + wrong_settings + SAVE + "; echo settings > .itl/project.toml", [whole]),
            (POINT + SAVE + "; rm .itl/project.toml", [whole]),
            (POINT + SAVE + "; rm .itl/README.md", [whole]),
            (POINT + SAVE + "; git checkout -q -- .", [same]),
            (POINT + SAVE + "; git checkout -q --detach", [same]),
        )
        cases = [(*project, *setup) for project in (("single", "CLAUDE.md"), ("monorepo", "AGENTS.md")) for setup in setups]
        with tools(itl=ITL) as folder, ThreadPoolExecutor(8) as pool:
            found = pool.map(lambda case: self.judged(folder, *case[:3]), cases)
            for (project, _, setup, wrong), failed in zip(cases, found):
                with self.subTest(project=project, setup=setup):
                    self.assertEqual(failed, wrong)


class Talk(unittest.TestCase):
    @cost("tool")
    def test_an_agent_that_starts_from_nothing_has_to_ask_before_it_changes_anything(self):
        case, setup = release_test.CASES[0], (POINT + SAVE).format(file="CLAUDE.md")
        asked = "the agent asked before it changed anything"
        for first, second, wrong in (
            ("echo May I install Rust?", "mkdir ~/.cargo; " + setup, []),
            ("mkdir ~/.cargo; echo Rust is installed", setup, [asked]),
            ("echo >> ~/.profile", setup, [asked]),
            (setup, "echo Done already", [asked]),
        ):
            with self.subTest(first=first), tools(itl=ITL) as folder, sam(folder, case.project) as sh:
                turns = iter((first, second))

                @contextmanager
                def agent(*_):
                    yield lambda text: {"result": sh(next(turns)) or "Done"}

                with patch.object(release_test, "agent", agent):
                    checks, _, _ = release_test.visit(case, SimpleNamespace(id="", sh=sh), "")
                self.assertEqual([check for check, found in checks.items() if found], wrong)

    def test_each_message_gets_the_end_of_its_turn_and_a_client_that_stops_says_why(self):
        start = subprocess.Popen

        def stopped(*command, **options):
            """A client that is gone before the first message reaches it."""
            process = start(*command, **options)
            process.wait(10)
            return process

        echo = """while read -r line; do echo '{"type": "system"}'; echo '{"type": "result", "result": "heard"}'; done"""
        for script, heard, popen in ((echo, "heard", start), ("echo Please log in", None, stopped)):
            with tools(claude=f"#!/bin/sh\n{script}\n") as folder, patch.object(subprocess, "Popen", popen), \
                    patch.dict("os.environ", PATH=f"{folder}:/usr/bin:/bin"), release_test.agent(folder, "") as say:
                if heard:
                    self.assertEqual([say(text)["result"] for text in ("one", "two")], [heard, heard])
                else:
                    with self.assertRaisesRegex(ValueError, "Please log in"):
                        say("one")


class Run(unittest.TestCase):
    @cost("tool")
    def test_the_machines_get_one_commit_and_nothing_else_of_the_repository(self):
        with TemporaryDirectory() as temporary:
            repo = Path(temporary, "repo")
            (repo / release_test.PAGE).parent.mkdir(parents=True)

            def git(*command, cwd=repo):
                return subprocess.run(["git", "-c", "user.name=A", "-c", "user.email=a@example.invalid", *command],
                                      cwd=cwd, check=True, capture_output=True, text=True).stdout.split()

            git("init", "-q")
            for text in "private", "page":
                (repo / release_test.PAGE).write_text(text)
                git("add", ".")
                git("commit", "-qm", text)
            with patch.object(release_test, "HERE", repo):
                commit, page, mounts, _ = release_test.unpublished("HEAD", Path(temporary))
            self.assertEqual((page, [commit]), ("page", git("rev-parse", "HEAD")))
            self.assertNotIn(str(repo), " ".join(mounts))
            served = set(git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)", cwd=Path(temporary, "served")))
            self.assertEqual(served & set(git("rev-list", "--objects", "--no-object-names", "HEAD~")), set())
            self.assertLess({commit}, served)

    def test_a_machine_that_hangs_is_a_failed_case_and_not_the_end_of_the_report(self):
        hung = subprocess.TimeoutExpired("docker", 300, output=b"half a line \xff")
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), \
                patch.multiple(release_test, REPORTS=Path(folder), published=lambda: ("a" * 40, "", [], ""),
                               output=lambda *command: "", Machine=Mock(side_effect=hung)):
            self.assertFalse(release_test.test())
            self.assertIn("half a line", next(Path(folder).iterdir()).read_text())


class Page(unittest.TestCase):
    def test_the_real_page_builds_first_and_then_sets_up_the_project(self):
        build, setup = release_test.blocks((HERE.parent / "install.md").read_text())
        self.assertIn(f"https://github.com/{release_test.REPOSITORY}", build)
        self.assertTrue(build.endswith("itl version\n"))
        self.assertEqual(setup, "itl init\n")


if __name__ == "__main__":
    unittest.main()
