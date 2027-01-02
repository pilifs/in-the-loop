"""The Pairs services, their bundle and the offline worker find code at its old and its planned place (base/layout.py)."""
import ast
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import ROOT, dispatch_bundle  # noqa: E402
from factory.base import layout  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from factory.clients import managed_worker, offline_policy  # noqa: E402
from factory.operational import pairs_checkpoint, revision  # noqa: E402
from factory.services import pairs_unit, rehearse_engine_host, rehearse_move, rehearse_workloads, writer_service  # noqa: E402
from cost_tier import cost  # noqa: E402

INIT = "from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n"
JAVA = layout.JAVA


def under(path, folders):
    return any(path == folder or path.startswith(folder + "/") for folder in folders)


class Tree(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def put(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def move(self, *names):
        """What a moving commit leaves for these files of factory/base."""
        self.put("build/__init__.py", INIT)
        self.put("build/libs/__init__.py")
        for name in names:
            old = self.root / f"factory/base/{name}.py"
            self.put(f"build/libs/{name}.py", old.read_text())
            old.write_text(rehearse_move.FORWARD.format(path=f"build/libs/{name}.py", package="build.libs", name=name))

    def land(self, message="one"):
        if not (self.root / ".git").exists():
            # Called here and not through the helper, so that the estimate of the test tiers sees a process.
            subprocess.run(["git", "init", "-q", "--template=", self.root], check=True, capture_output=True)
        tip = rehearse_move.commit(self.root, message)
        rehearse_move.git(self.root, "update-ref", pairs_unit.LINE, tip)
        return tip


class Lists(unittest.TestCase):
    def test_the_loader_reads_the_planned_places_of_its_folders_and_nothing_else(self):
        today = [path for path in pairs_unit.SOURCES if not path.startswith(tuple(f"{root}/" for root in layout.ROOTS))]
        rows = [path for path in (*layout.PLANNED, *layout.SPLIT, *today) if under(path, today)]
        # Applications and evidence. A tool of these services that goes there needs its own row, and a new launcher.
        outside = (f"{JAVA}/verification", f"{JAVA}/workflow")
        planned = {place for row in rows for place in layout.places(row)[1:] if place not in outside} | set(layout.BUILD_ENTRIES)
        new = set(pairs_unit.SOURCES) - set(today)
        self.assertEqual({place for place in planned if not under(place, new)}, set())
        self.assertEqual({source for source in new if not any(under(place, [source]) for place in planned)}, set())

    def test_the_follower_names_every_place_that_the_table_gives_its_files(self):
        listed = revision._paths(local=True, briefing=True, pairs=True)
        self.assertLessEqual({place for path in listed if (place := layout.planned(path))}, set(listed))
        self.assertLessEqual(set(layout.BUILD_ENTRIES), set(listed))
        # No edit elsewhere restarts it.
        self.assertEqual({path for path in listed if path.startswith(("build/", "core/"))} - {place for path in listed for place in layout.places(path)[1:]},
                         {*layout.BUILD_ENTRIES, *(f"build/{name}/__init__.py" for name in ("commands", "jobs", "landing", "libs", "orchestration",
                                                                                      "orchestration/pairs", "orchestration/pairs/rules",
                                                                                      "orchestration/queue", "orchestration/runs"))})

    @cost("tool")
    def test_every_old_name_in_this_checkout_leads_to_code_that_its_reader_has(self):
        revision.present(ROOT, revision._paths(local=True, briefing=True, pairs=True))
        managed_worker.mounted(ROOT, offline_policy.SOURCES)
        found = subprocess.run(["git", "grep", "-hoE", r'^"""Moved to [A-Za-z0-9_./-]+[.]py[.]', "--", *pairs_unit.SOURCES], cwd=ROOT,
                               capture_output=True, text=True).stdout
        targets = re.findall(r"Moved to (\S+)[.]", found)
        self.assertEqual([path for path in targets if under(path, pairs_unit.SOURCES) and not (ROOT / path).is_file()], [])

    # guards: esc-1be34fe37fb94d728277ce976a8fdbe9
    def test_a_copy_that_takes_an_old_name_takes_the_code_behind_it(self):
        for copied in (rehearse_move.COPIED, rehearse_workloads.COPIED, writer_service.FOLDERS, pairs_unit.SOURCES):
            files = [file for path in copied for file in ((ROOT / path).rglob("*.py") if (ROOT / path).is_dir() else [ROOT / path]) if file.suffix == ".py" and file.is_file()]
            moved = {file: found[1].decode() for file in files if (found := pairs_unit.MOVED.match(file.read_bytes()[:400]))}
            self.assertTrue(moved)
            self.assertEqual(sorted(str(file) for file, place in moved.items() if not under(place, copied)), [])


    # guards: esc-01930e2876ba4296bc862a62a404db15
    def test_a_copy_holds_what_its_files_import(self):
        line = re.compile(r"^[ \t]*(?:from|import) (?:build|core|planning)[. ]", re.M)
        wanted = {}
        for file in {file for path in {*rehearse_move.COPIED, *rehearse_workloads.COPIED} for file in (ROOT / path).rglob("*.py")}:
            if not file.name.startswith("test_") and line.search(text := file.read_text()):
                nodes = list(ast.walk(ast.parse(text)))
                names = {name.name for node in nodes if isinstance(node, ast.Import) for name in node.names}
                names |= {name for node in nodes if isinstance(node, ast.ImportFrom) and not node.level
                          for name in (node.module, *(f"{node.module}.{part.name}" for part in node.names))}
                wanted[file.relative_to(ROOT).as_posix()] = {at for name in names if name.partition(".")[0] in ("build", "core", "planning")
                                                             if (ROOT / (at := name.replace(".", "/") + ".py")).is_file()}

        def missing(copied):
            return {at for file, places in wanted.items() if under(file, copied) for at in places if not under(at, copied)}

        for copied in (rehearse_move.COPIED, rehearse_workloads.COPIED):
            self.assertEqual(missing(copied), set())
            self.assertEqual(missing([path for path in copied if not path.startswith("core/orchestration")]), {"core/orchestration/cycle_decision.py"})


class Follower(Tree):
    @cost("tool")
    def test_a_move_an_edit_a_missing_part_and_a_move_back(self):
        files = ("factory/__init__.py", "factory/base/refs.py", "factory/operational")
        self.put("factory/__init__.py", INIT)
        self.put("factory/base/__init__.py")
        self.put("factory/base/refs.py", "LINE = 1\n")
        self.put("factory/operational/pairs.py")
        self.put("build/__main__.py")    # new code can land before any old name leads there

        def ready(tip):
            try:
                revision._code(self.root, tip, revision.both(files))
                return True
            except revision.database.Error:
                return False

        first = self.land()
        self.assertTrue(ready(first))
        self.move("refs")
        self.assertFalse(ready(first))    # not landed
        moved = self.land()
        self.assertTrue(ready(moved))
        for name in ("build/__init__.py", "build/libs/__init__.py", "build/libs/refs.py", "factory/base/refs.py"):
            with self.subTest(name):
                path = self.root / name
                text = path.read_text()
                path.write_text(text + "# edited\n")
                self.assertFalse(ready(moved))
                path.unlink()
                self.assertFalse(ready(self.land("gone")))    # the checkout agrees with it and could still not start
                path.write_text(text)
                moved = self.land("back")
                self.assertTrue(ready(moved))
        self.put("build/libs/other.py")
        self.put("build/reports/made.py")
        self.assertTrue(ready(moved))
        rehearse_move.git(self.root, "checkout", "-q", first)
        self.assertTrue(ready(first))    # taken back, with the code that knows both places
        for name in ("build/__init__.py", "build/libs/__init__.py", "build/libs/refs.py", "build/libs/decided.py", "build/elsewhere/refs.py"):
            self.put(name)
        for name, good in (("libs/refs", True), ("elsewhere/refs", False), ("libs/decided", False)):    # no list, or another file's place
            self.put("factory/base/refs.py", f'"""Moved to build/{name}.py. This file keeps the old name working."""\n')
            self.assertEqual(ready(self.land(name)), good)


class Beside(Tree):
    @cost("tool")
    def test_a_listed_folder_is_its_own_python_files_in_git_as_on_disk(self):
        for name in ("factory/__init__.py", "factory/operational/pairs.py", "factory/operational/kinds.toml", "factory/operational/recording/tool.py"):
            self.put(name)
        files = revision.both(("factory/__init__.py", "factory/rules/pairs.py", "factory/operational"))
        self.put("factory/rules/pairs.py")
        tip = self.land()
        self.assertEqual(set(revision._code(self.root, tip, files)), {"factory/__init__.py", "factory/rules/pairs.py", "factory/operational/pairs.py"})
        self.put("factory/operational/pairs.py", "edited")
        self.assertRaises(revision.database.Error, revision._code, self.root, tip, files)


class Nested(Tree):
    """A package two levels down, and a schema, which leaves no old name behind."""
    def test_each_package_on_the_way_counts_and_a_schema_is_read_where_it_is(self):
        old, new = "factory/briefs/queue_state.py", "build/orchestration/queue/queue_state.py"
        schema, place = "factory/briefs/queue.schema.json", "build/orchestration/queue/queue.schema.json"
        packages = ["build/orchestration/__init__.py", "build/orchestration/queue/__init__.py"]
        for name in ("factory/briefs/__init__.py", old, schema, *revision.BUILD, *packages):
            self.put(name)

        def read():
            return [path.relative_to(self.root).as_posix() for path in revision.present(self.root, revision.both((old, schema)))]

        self.assertEqual(read(), sorted((old, schema, *revision.BUILD, *packages)))
        (self.root / schema).rename(self.root / place)
        self.put(new)
        self.put(old, f'"""Moved to {new}. This file keeps the old name working."""\n')
        self.assertEqual(read(), sorted((old, new, place, *revision.BUILD, *packages)))
        for name in (*packages, new):
            with self.subTest(name):
                (self.root / name).rename(self.root / "aside")
                self.assertIn(name, read())    # so reading it fails
                (self.root / "aside").rename(self.root / name)
        (self.root / place).unlink()
        self.assertIn(schema, read())


class Rehearsed(Tree):
    # guards: esc-b0e6e02c0d714858858da7974e48366f
    @cost("tool")
    def test_an_edit_is_asked_about_as_the_restart_list_says(self):
        """Only some of the follower's files belong to an unfinished reading. The question takes them from the list."""
        listed = revision.FILES + revision.LOCAL_FILES + revision.BRIEFING_FILES + revision.PAIR_FILES
        for name in listed:
            if name not in revision.FOLDERS:
                self.put(name, name)
        self.put("factory/operational/observe.py", "one")
        self.land()
        asked = ["factory/base/brief_paths.py", "factory/base/refs.py"]    # of the follower alone, and of both
        kept = {path.relative_to(self.root).as_posix() for path in revision.checkpoint(self.root)}
        self.assertEqual([name in kept for name in asked], [False, True])
        with patch("factory.ROOT", self.root), patch.object(revision, "_itl", return_value="made up"):
            for unnoticed, wrong in (((), []), (asked[1:], ["an unfinished reading survives an edit of factory/base/refs.py"])):
                real = pairs_checkpoint.implementation
                before = real()
                answer = (lambda: before) if unnoticed else real
                with patch.object(pairs_checkpoint, "implementation", answer):
                    said = {"there": self.root, "asked": asked}
                    exec(rehearse_engine_host.RESTART, said)
                self.assertEqual(said["say"], wrong)


class Loader(Tree):
    def copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            pairs_unit.landed(self.root, Path(tmp))
            return {path.relative_to(tmp).as_posix() for path in Path(tmp).rglob("*.py")}

    @cost("tool")
    def test_it_takes_a_moved_package_whole_or_not_at_all(self):
        self.put("factory/base/refs.py", "LINE = 1\n")
        self.put("factory/base/__init__.py")
        self.land()
        self.assertEqual(self.copied(), {"factory/base/refs.py", "factory/base/__init__.py"})
        self.move("refs")
        for name in ("build/reports/made.py", "build/libs/test_refs.py", f"{JAVA}/verification/proof.py"):
            self.put(name)
        self.put("factory/base/gone_elsewhere.py", '"""Moved to loops/tool.py. This file keeps the old name working."""\n')    # not its business
        self.land()
        self.assertEqual(self.copied(), {"factory/base/refs.py", "factory/base/__init__.py", "factory/base/gone_elsewhere.py", "build/__init__.py",
                                         "build/libs/__init__.py", "build/libs/refs.py"})
        for name in ("build/__init__.py", "build/libs/__init__.py", "build/libs/refs.py"):
            (self.root / name).unlink()
            self.land()
            self.assertRaisesRegex(ValueError, "incomplete package", self.copied)
            self.put(name)


class Copies(Tree):
    @cost("tool")
    def test_a_bundle_takes_the_moved_file_and_its_package_and_nothing_beside_it(self):
        entry = "factory/services/dispatch_entry"
        for module in dispatch_bundle.MODULES:
            self.put(module + ".py")
        self.put(entry + ".py", "def main():\n    from build import ROOT\n    from factory.base import refs\n    print(refs.__file__.removeprefix(str(ROOT)))\n")
        self.move("refs")
        self.put("build/libs/secret.py")
        made = self.root / "dispatch"
        with patch.object(dispatch_bundle, "ROOT", self.root):
            dispatch_bundle.build(made)
            done = subprocess.run([sys.executable, "-ISB", str(made)], cwd="/", capture_output=True, text=True)
            self.assertEqual((done.stdout, done.stderr), ("/build/libs/refs.py\n", ""))
            (self.root / "build/libs/refs.py").unlink()
            self.assertRaisesRegex(ValueError, "refs.py needs its code", dispatch_bundle.build, self.root / "other")
            self.put("build/libs/person.py", "")    # the code of another module, which is no planned place of this one
            self.put("factory/base/refs.py", '"""Moved to build/libs/person.py. This file keeps the old name working."""\n')
            self.assertRaisesRegex(ValueError, "needs its code", dispatch_bundle.build, self.root / "other")
        self.assertNotIn(b"secret", made.read_bytes())

    def test_an_offline_worker_sees_one_more_file_for_an_approved_one_that_moved(self):
        approved = ("factory/__init__.py", "factory/base/problem.py")
        for name in approved:
            self.put(name)
        self.assertEqual(managed_worker.mounted(self.root, approved), list(approved))
        self.move("problem")
        self.put("build/libs/refs.py")
        self.assertEqual(managed_worker.mounted(self.root, approved),
                         [*approved, "build/libs/problem.py", "build/libs/__init__.py", "build/__init__.py"])
        # The older trial shows whole folders. There it is the folder's planned place, and no output beside it.
        self.put("build/reports/made.py")
        self.put(f"{JAVA}/workflow/rules.py")
        self.assertEqual(managed_worker.mounted(self.root, ("factory",)), ["factory", "build/libs", "build/__init__.py"])
        (self.root / "build/libs/problem.py").unlink()
        self.assertRaisesRegex(Problem, "problem.py is missing", managed_worker.mounted, self.root, approved)
        self.put("factory/base/problem.py", '"""Moved to build/libs/refs.py. This file keeps the old name working."""\n')
        self.assertRaisesRegex(Problem, "not its own", managed_worker.mounted, self.root, approved)


class Replacement(Tree):
    """The commands for the operator, as they stand in the guide. A made-up home folder and a stand-in for systemctl."""
    def setUp(self):
        super().setUp()
        self.home, self.root = self.root, self.root / "code/in-the-loop"
        guide = (ROOT / "factory/operational/pairs.md").read_text().partition("## Replace the installed launcher\n")[2].partition("\n## ")[0]
        self.compare, self.install, self.check, self.back = re.findall(r"```sh\n(.*?)```", guide, re.S)
        for name, text in {"factory/__init__.py": INIT, "factory/base/refs.py": f"LINE = {pairs_unit.LINE!r}\n", "jobs/job_events.py": "",
                           "factory/operational/__init__.py": "", "factory/services/__init__.py": "", "factory/operational/follow.py": "",
                           "factory/operational/pairs_read.py": "", "factory/operational/pairs_capture.py": "", "factory/services/pairs_provider.py": "",
                           "factory/operational/database.py": "from types import SimpleNamespace\nconfig = lambda root: SimpleNamespace(sources=())\n",
                           "factory/operational/revision.py": "import subprocess\nclass Code:\n    def __init__(self, root, **_):\n"
                           "        from factory.base.refs import LINE\n        self.revision = subprocess.check_output(['git', 'rev-parse', LINE], text=True).strip()\n",
                           "factory/__main__.py": "print('store')\n"}.items():
            self.put(name, text)
        for name in ("pairs_unit.py", "itl-pairs@.service"):
            shutil.copyfile(ROOT / "build/orchestration/pairs" / name, self.put("build/orchestration/pairs/" + name))
        self.tip = self.land()
        self.installed = self.home / ".local/lib/itl/pairs_unit.py"
        self.old = (ROOT / "build/orchestration/pairs/pairs_unit.py").read_text().replace('"build/libs", ', "") + "# the older copy\n"
        for path, text in ((self.installed, self.old),
                           (self.home / ".config/systemd/user/itl-pairs@.service", (ROOT / "build/orchestration/pairs/itl-pairs@.service").read_text()),
                           (self.home / "bin/sleep", "#!/bin/sh\n"),
                           # Starts nothing that stays. It loads the code as a start would, and says what came of it.
                           (self.home / "bin/systemctl", '#!/bin/sh\necho "$@" >> ~/asked\n[ "$2" = restart ] || { cat ~/state; exit; }\n'
                            'cd ~/code/in-the-loop && RUNTIME_DIRECTORY="$XDG_RUNTIME_DIR" python3 -IB ~/.local/lib/itl/pairs_unit.py check > ~/state 2>&1 || :\n')):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            path.chmod(0o700)
        (self.home / "run").mkdir()

    def type(self, *blocks):
        env = dict(HOME=str(self.home), PATH=f"{self.home}/bin:/usr/bin:/bin", XDG_RUNTIME_DIR=str(self.home / "run"),
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
        return subprocess.run(["bash", "-c", "".join(blocks)], cwd=self.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)

    @cost("tool")
    def test_compare_install_check_and_go_back(self):
        said = self.type(self.compare)
        self.assertEqual((said.returncode, said.stderr), (0, ""))
        self.assertIn("# the older copy", said.stdout)
        self.assertEqual(said.stdout.splitlines()[-2:], ["same unit", f"ready at {self.tip}"])
        self.assertEqual(self.installed.read_text(), self.old)
        self.assertFalse((self.home / "asked").exists())
        said = self.type(self.compare, self.install, self.install, self.check)
        self.assertEqual((said.returncode, said.stderr, said.stdout.count(f"ready at {self.tip}\n")), (0, "", 5))
        self.assertEqual(said.stdout.count("restarted\n"), 2)
        self.assertEqual(self.installed.read_text(), (ROOT / "build/orchestration/pairs/pairs_unit.py").read_text())
        self.assertEqual(oct(self.installed.stat().st_mode & 0o777), "0o600")
        # A second installation by mistake has not replaced the copy to go back to.
        self.assertEqual(self.type(self.back, self.check).stdout.count("ready at"), 2)
        self.assertEqual(self.installed.read_text(), self.old)

    @cost("tool")
    def test_a_step_that_fails_leaves_a_whole_launcher_and_restarts_nothing(self):
        before = self.installed.with_name("pairs_unit.py.before")
        new = self.home / "code/in-the-loop/build/orchestration/pairs/pairs_unit.py"
        for tool, block, kept in (("cp", self.install, None), ("install", self.install, self.old), ("cp", self.back, self.old)):
            # It writes half of the file first, as a full disk would leave it.
            broken = self.home / "bin" / tool
            broken.write_text('#!/bin/sh\nfor to; do :; done\necho half > "$to"\nexit 1\n')
            broken.chmod(0o700)
            current = self.installed.read_text()
            said = self.type(self.compare, block)
            self.assertNotEqual(said.returncode, 0)
            self.assertNotIn("restarted", said.stdout)
            self.assertFalse((self.home / "asked").exists())
            self.assertEqual(self.installed.read_text(), current)
            self.assertEqual(before.read_text() if before.exists() else None, kept)
            broken.unlink()
            if tool == "install":    # now it works, and there is something to go back from
                self.assertIn("restarted", self.type(self.compare, block).stdout)
                (self.home / "asked").unlink()
        self.assertEqual(self.installed.read_text(), new.read_text())
        # In a new terminal the first step is missing. Nothing may happen then either.
        self.assertNotIn("restarted", self.type(self.install).stdout)
        self.assertFalse((self.home / "asked").exists())

    @cost("tool")
    def test_the_new_copy_starts_after_a_move_and_the_old_one_says_that_it_cannot(self):
        self.type(self.compare, self.install)
        self.move("refs")
        moved = self.land()
        self.assertIn(f"ready at {moved}", self.type("systemctl --user restart\n", self.check).stdout)
        said = self.type(self.back, self.check)
        self.assertNotIn("ready at", said.stdout)
        self.assertIn("not ready: ModuleNotFoundError", said.stdout)


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
