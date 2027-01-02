"""Both layouts of the restructure, before anything moves (base/layout.py)."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory import borders  # noqa: E402
from factory.base import area_map, deprecation, layout, own_code  # noqa: E402
from cost_tier import cost  # noqa: E402


TAKEN = re.compile(rf"^\s*(import ({'|'.join(layout.ROOTS)})(\s*,|\s*$|\s*#|\s+as\b)|from ({'|'.join(layout.ROOTS)}) import)", re.M)
TOPS = ("examples/tools", "factory", "jobs", "lib/tools", "llm-dlc/tools", "loops", "engine/python", *sorted(layout.ROOTS))    # the old places and the new


def taking(root):
    """How many Python files of the live tools there are, and which import a module by the name of a planned root folder."""
    live = sorted({path for top in TOPS for path in (root / top).rglob("*.py")})
    text = {path.relative_to(root).as_posix(): path.read_text() for path in live}
    if "factory/__init__.py" in text:
        text["factory/__init__.py"] = text["factory/__init__.py"].replace("from build import ROOT\n", "")
    return len(live), sorted(path for path, source in text.items() if TAKEN.search(source))


class Ignores(unittest.TestCase):
    def setUp(self):
        # Only the rules of this checkout. The machine's own excludes must not decide.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, env=self.env)
        shutil.copy(ROOT / ".gitignore", self.root)

    def ignored(self, paths):
        said = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=self.root, env=self.env,
                              input="\0".join(paths).encode(), capture_output=True)
        self.assertIn(said.returncode, (0, 1), said.stderr)
        return set(filter(None, said.stdout.decode().split("\0")))

    @cost("tool")
    def test_every_tracked_file_is_as_visible_at_its_planned_place(self):
        listed = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", "HEAD"], cwd=ROOT).decode().split("\0")
        moves = {path: places for path in listed if (places := layout.places(path)[1:])}
        self.assertGreater(len(moves), 10_000)
        hidden = self.ignored([*moves, *(place for places in moves.values() for place in places)])
        self.assertEqual([place for path, places in moves.items() for place in places if (path in hidden) != (place in hidden)][:20], [])
        whole = [places[0] for path, places in moves.items() if layout.planned(path)]
        self.assertEqual(len(set(whole)), len(whole), "two files get one place")

    @cost("tool")
    def test_private_notes_and_outputs_stay_out_and_the_source_folder_is_no_output(self):
        for old in ("briefs/inbox/note.md", "briefs/inbox/manual/draft.md", "briefs/artifacts/.pending-1/file",
                    "examples/.checkpoints/kept", "jobs/build/out", "engine/target/debug/itl", "factory/base/__pycache__/a.pyc"):
            self.assertGreater(len(layout.places(old)), 1)
            self.assertEqual(self.ignored(layout.places(old)), set(layout.places(old)))
        # A build tool that writes to the root folder leaves nothing to track.
        outputs = {"build/classes/A.txt", "build/reports/tests.html", "build/tmp/x"}
        self.assertEqual(self.ignored(outputs), outputs)
        # prune_workspaces asks about the folder itself, and looks no further for lost work in an ignored one.
        (self.root / "build/jobs").mkdir(parents=True)
        self.assertEqual(self.ignored(["build/", "build/jobs/", "build/jobs/build/"]), {"build/jobs/build/"})

    @cost("tool")
    def test_the_planned_roots_are_no_strays(self):
        from factory.older.sync_commands import check
        for name in (*layout.ROOTS, "stray"):
            (self.root / name).mkdir()
        self.assertEqual([line.split("`")[1] for line in check.stray_root_folders(self.root)], ["stray/"])


class Places(unittest.TestCase):
    def test_the_nearest_folder_decides_and_each_place_is_used_once(self):
        self.assertEqual(layout.planned("lib/tools/replay.py"), "build/checks/replay.py")
        self.assertEqual(layout.planned("lib/src/lib.rs"), "projects/java-proof-workflow/jvmcontract/src/lib.rs")
        self.assertIsNone(layout.planned("library/x.py"))
        self.assertEqual(layout.planned("factory/briefs/run_record.py"), "build/orchestration/runs/run_record.py")
        self.assertIsNone(layout.planned("factory/briefs/without_a_row.py"))
        self.assertEqual(layout.places("factory/briefs/without_a_row.py")[:2], ("factory/briefs/without_a_row.py", "build/orchestration/queue/without_a_row.py"))
        self.assertEqual(layout.places("verification/jobs/2026/a.json"), ("verification/jobs/2026/a.json",))
        self.assertEqual(layout.planned("jobs/workloads/verification.py"), "projects/java-proof-workflow/workloads/verification.py")
        self.assertEqual(layout.places("jobs/workloads/generic.py")[1:],
                         ("build/jobs/workloads/generic.py", "projects/java-proof-workflow/workloads/generic.py"))
        self.assertFalse(layout.PLANNED.keys() & layout.SPLIT.keys())

    # guards: esc-eecbcd1f7be54bd3acce972f8d720955 esc-780586c199b34e0ea63c9da1b6146da6
    def test_every_row_keeps_a_module_known_to_both_readers_with_and_without_its_old_name(self):
        """One small file for each folder and place that can hold tools, all in one tree. A new row is covered by being there."""
        files, moved = {}, []
        for folder in (*(folder for folder in area_map.FOLDERS if not folder.startswith(("build/", "planning/"))), area_map.FLAT):
            for place in layout.places(folder)[1:]:
                if place not in area_map.FOLDERS:
                    continue    # its area comes with the change that splits it, and borders names a module without one
                for left in (True, False):
                    old, new = (f"{at}/m{len(moved)}.py" for at in (folder, place))
                    files[new] = ""
                    if left:
                        files[old] = f'"""Moved to {new}. This file keeps the old name working."""\n'
                    moved.append((old, new, left))
        self.assertGreater(len(moved), 30)
        self.assertLessEqual({"jobs", "lib/tools", "factory/base", "llm-dlc/tools"}, {old.rpartition("/")[0] for old, _, _ in moved})

        def dotted(path):
            return path.removesuffix(".py").replace("/", ".")

        def called(path):
            folder, _, stem = path.removesuffix(".py").rpartition("/")
            return area_map.module(folder, stem)

        words = {word: new for old, new, left in moved for word in {dotted(new), called(new), *([called(old)] if left else [])}}
        user = "factory/older/user.py"
        files[user] = "".join(f"import {word}\n" for word in words)
        files[deprecation.MAP] = Path(area_map.__file__).read_text()
        tree = deprecation.snapshot("made up", files)
        (_, refs, problem), = tree.references([user])
        self.assertEqual((problem, len(refs)), ("", len(words)))
        self.assertEqual([(ref.spelling, *tree.resolve(ref)) for ref in refs if tree.resolve(ref)[1:] != (words[ref.spelling], "")], [])
        with tempfile.TemporaryDirectory() as tmp:
            for path, text in files.items():
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_text(text)
            links = borders.links(Path(tmp))
        self.assertEqual({called(new) for _, new, _ in moved} - {name for who, name in links if who == "factory.older.user"}, set())


class LongRunning(unittest.TestCase):
    """The old code and the code that takes over each list their files. A file that only one of them lists stops the handover."""

    def test_the_queue_and_the_runner_list_their_files_at_every_place(self):
        from factory.briefs import brief_queue
        import pipeline
        for parts in (brief_queue.OWN_CODE, pipeline.CODE_PARTS):
            names = [path.relative_to(ROOT).as_posix() for path in own_code.files(ROOT, parts)]
            self.assertGreater(len(names), 50)
            self.assertEqual([place for name in names for place in layout.places(name) if not own_code.belongs(place, parts)], [])
        self.assertFalse(own_code.belongs("build/jobs/test_pipeline.py", pipeline.CODE_PARTS))
        self.assertFalse(own_code.belongs("build/landing/landing.py", pipeline.CODE_PARTS))    # the queue's, not the runner's

    def test_the_writer_service_watches_every_place_outside_the_projects(self):
        from factory.services import watcher_gate_paths, writer_service
        folders = [path for path in (*layout.PLANNED, *layout.SPLIT) if watcher_gate_paths.under(path, writer_service.FOLDERS)
                   and path != "factory/deprecations"]    # rules, no code: the service never read them
        self.assertGreater(len(folders), 8)
        for folder in (*folders, "jobs/workloads"):
            for place in layout.places(folder):
                if place != f"{layout.JAVA}/verification":    # evidence. A tool that goes there needs its own row
                    self.assertTrue(watcher_gate_paths.under(place, writer_service.FOLDERS), place)
        for path in ("planning/accepted/a.md", "planning/inbox/auto/a.md", "build/jobs/pipeline.py", "build/checks/replay.py",
                     "build/checks/deprecations/a.json", "projects/java-proof-workflow/workloads/verification.py", "core/engine/python/itl_work.py", "build/landing/new.py"):
            self.assertIsNotNone(watcher_gate_paths.reason(path, [("000000", "100644")], []), path)
        # A guide or folder that goes to a place without a row would leave the closed list behind without a word.
        lost = [path for path in watcher_gate_paths.RESERVED if not path.startswith(tuple(f"{root}/" for root in layout.ROOTS))
                and not any((ROOT / place).exists() for place in layout.places(path))]
        self.assertEqual(lost, [], "these moved: give them a row in factory/base/layout.py")

    @cost("tool")
    def test_the_writer_service_asks_for_a_restart_over_a_move_and_misses_no_required_file(self):
        from factory.landing.commit_writer import WriterError
        from factory.services import writer_service
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                      check=True, capture_output=True).stdout

            def commit():
                git("add", "-A")
                git("commit", "-qm", "one")
                return writer_service.code(authority)

            class authority:
                call = staticmethod(git)
                ref = staticmethod(lambda _: git("rev-parse", "HEAD").decode().strip())
            authority.root = root
            for name in writer_service.REQUIRED:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(name)
            git("init", "-q")
            before, admitted = commit()
            self.assertEqual(before, admitted)
            (root / "build/jobs").mkdir(parents=True)
            moved = (root / "jobs/pipeline.py").rename(root / "build/jobs/pipeline.py")
            self.assertNotEqual(*writer_service.code(authority))    # under way, not landed yet
            after, admitted = commit()
            self.assertEqual(after, admitted)
            self.assertNotEqual(before, after)
            moved.write_text("edited")
            self.assertNotEqual(*writer_service.code(authority))
            moved.unlink()
            with self.assertRaisesRegex(WriterError, "incomplete"):
                commit()


class Rehearsal(unittest.TestCase):
    @cost("tool")
    def test_mock_package_keeps_public_imports_and_refuses_a_collision(self):
        """Use a four-file stand-in checkout with real Git tracking and Python imports."""
        from factory.services import rehearse_move as moves

        folder = "factory/operational"
        place = layout.PLANNED[folder]
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        subprocess.run(["git", "init", "-q", "--template="], cwd=root, check=True)
        (root / folder).mkdir(parents=True)
        (root / "factory/__init__.py").touch()
        (root / folder / "__init__.py").touch()
        name = folder + "/sample.py"
        (root / name).write_text("marker = object()\n")
        (root / "reader.py").write_text(f'SOURCE = "{name}"\n')
        moves.git(root, "add", ".")
        self.assertEqual(moves.by_hand(root, folder), ["reader.py (1)"])
        # A collision must leave the existing file intact.
        occupied = root / place / "__init__.py"
        occupied.parent.mkdir(parents=True)
        occupied.write_text("existing")
        with self.assertRaisesRegex(ValueError, "already occupied"):
            moves.move(root, folder, place)
        self.assertEqual(occupied.read_text(), "existing")
        occupied.unlink()
        self.assertEqual(moves.move(root, folder, place), {name: place + "/sample.py"})
        old, new = moves.name_of(name), moves.name_of(place + "/sample.py")
        self.assertEqual(moves.ask(root, root, moves.NAMES, [(old, new)]), {old: True})
        self.assertEqual(moves.ask(root, root, moves.NAMES, [(new, old)]), {new: True})

    @cost("tool")
    def test_the_rehearsal_starts_by_its_own_path_and_by_its_old_one(self):
        from factory.services import rehearse_move
        for path in {Path(rehearse_move.__file__), ROOT / "factory/services/rehearse_move.py"}:
            for where, called in ((ROOT, path.relative_to(ROOT)), ("/", path)):
                with self.subTest(path=path, where=where):
                    said = subprocess.run([sys.executable, "-B", called, "--help"], cwd=where, capture_output=True, text=True)
                    self.assertEqual((said.returncode, said.stderr), (0, ""))

    # guards: esc-6a28243015ad4b5c9b2d8ef41699a956
    @cost("tool")
    def test_a_whole_folder_of_this_checkout_can_move(self):
        from factory.services import rehearse_move
        # One that is still at its old place. The tool refuses a folder whose move lies further back than the last commit.
        folder = next((f for f in ("factory/landing", "factory/clients") if not (ROOT / layout.PLANNED[f] / rehearse_move.MARKERS[f]).exists()), None)
        if folder:
            said = rehearse_move.rehearse(folder, "HEAD")
            stops = {name: answer for name, answer in said["checks"].items() if answer is not True}
            stops.pop("no other module is called build", None)    # that is about the last commit, and the next test asks the files here
            self.assertEqual(stops, {})
            self.assertGreater(said["names"], 20)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", "--template="], cwd=root, check=True)
            reader = root / "reader.py"
            reader.write_text('SOURCE = "factory/operational/revision.py"\n')
            subprocess.run(["git", "add", "reader.py"], cwd=root, check=True)
            self.assertEqual(rehearse_move.by_hand(root, "factory/operational"), ["reader.py (1)"])
            reader.write_text("from factory.operational import revision\n")
            self.assertEqual(rehearse_move.by_hand(root, "factory/operational"), [])
        with self.assertRaisesRegex(ValueError, "no whole-folder move"):
            rehearse_move.rehearse("factory/briefs", "HEAD")

    def test_no_live_tool_imports_a_module_by_the_name_of_a_planned_root_folder(self):
        """Once such a module is loaded, Python finds nothing below the folder of that name in the same process."""
        for text, hit in (("    import build  # noqa", True), ("from build import x", True), ("import example_build as build", False), ("import build.libs.x", False)):
            self.assertEqual(bool(TAKEN.search(text)), hit, text)
        read, found = taking(ROOT)
        self.assertGreater(read, 900)
        self.assertEqual(found, [])

    # guards: esc-56037ffba49a404491e35fdd193d1fa2
    def test_a_planted_import_by_the_name_of_a_root_folder_is_found_at_every_place(self):
        folders = ("factory/briefs", "factory/commands", "jobs", "engine/python", "lib/tools", "loops/discovery", "examples/tools", "llm-dlc/tools")
        planted = sorted({f"{place}/planted.py" for folder in folders for place in layout.places(folder)})
        with tempfile.TemporaryDirectory() as tmp:
            for path in planted:
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_text("import build\n")
            self.assertEqual(taking(Path(tmp))[1], planted)
        self.assertEqual({path.partition("/")[0] for path in planted} & layout.ROOTS, layout.ROOTS, "a place below every new root folder")


class NoOwner(unittest.TestCase):
    # guards: esc-79f474094e2b4bb5a2dc8c7e67fe0aaf
    def test_a_forbidden_link_into_a_folder_without_an_owner_is_stopped_by_one_check_or_the_other(self):
        """test_borders.py asks this checkout both questions, and it runs whole with every change."""
        for folder in ("build/landing/new", "build/observability/new", "build/publication/new", "build/orchestration/new", "build/orchestration/pairs/new"):
            with self.subTest(folder), tempfile.TemporaryDirectory() as tmp:
                name, user = folder.replace("/", ".") + ".reader", "build.libs.refs"
                for path, text in (("build/libs/refs.py", f"from {folder.replace('/', '.')} import reader\n"), (f"{folder}/reader.py", "")):
                    (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                    (Path(tmp) / path).write_text(text)
                self.assertEqual([who for who, (area, _) in borders.modules(Path(tmp)).items() if area is None], [name])
                self.assertEqual((borders.links(Path(tmp)), borders.wrong(Path(tmp))), ({(user, name)}, set()))
                with patch.dict(borders.FOLDERS, {folder: "commands"}):    # the entry that the first check asks for uncovers the link
                    self.assertEqual([who for who, (area, _) in borders.modules(Path(tmp)).items() if area is None], [])
                    self.assertEqual(borders.wrong(Path(tmp)), {(user, name)})


class TestSupport(unittest.TestCase):
    # guards: esc-b572314e3e5c4dc79c5da7daf86a01ae
    def test_production_cannot_use_a_test_support_module(self):
        uses = {"jobs/bare.py": "from fixtures import live", "jobs/inside.py": "def go():\n    from fixtures.deep.more import run", "jobs/whole.py": "import jobs.fixtures.live as x",
                "build/landing/land.py": "from build.checks.fixtures import run", "build/checks/near.py": "from .fixtures.run import go",
                "factory/started.py": 'PROGRAM = "jobs/fixtures/live.py"', "factory/named.py": "load('fixtures.live')"}
        fine = {"jobs/test_view.py": "from fixtures import live", "jobs/fixtures/other.py": "from fixtures import live", "jobs/data.py": 'ROOT / "jobs/fixtures/batch.json"',
                "factory/clients/own.py": "from .fixtures import live", "factory/clients/fixtures/live.py": "", "build/checks/words.py": "# fixtures.live is for tests"}
        with tempfile.TemporaryDirectory() as tmp:
            for path, text in {**uses, **fine, "jobs/fixtures/live.py": "", "jobs/fixtures/deep/more.py": "", "build/checks/fixtures/run.py": ""}.items():
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_text(text + "\n")
            self.assertEqual({user for user, _ in borders.borrowed(Path(tmp))}, set(uses))

    # guards: esc-fb11b08ba262445f88c8d5f818e42758
    def test_the_layout_of_a_statement_does_not_hide_a_use_of_test_support(self):
        checks, jobs, later = "build/checks/fixtures/dates.py", "jobs/fixtures/dates.py", "build/jobs/fixtures/dates.py"
        uses = {"jobs/inner.py": ("def setup(): import jobs.fixtures.dates", {jobs}), "jobs/next.py": ("from jobs.fixtures import \\\n    dates", {jobs}),
                "jobs/both.py": ("import os; from fixtures import (  # one of them\n    dates)", {checks, jobs, later}), "jobs/all.py": ("from jobs.fixtures import *", {"jobs/fixtures"}),
                "build/jobs/moved.py": ("from .fixtures import dates", {later}), "factory/run_it.py": ('RUN = f"{ROOT}/build/jobs/fixtures/dates.py"', {later}),
                "factory/broken.py": ("import fixtures.dates as", {"not readable as Python"})}
        fine = {"jobs/ok.py": '# Replaces "jobs.fixtures.dates"', "jobs/told.py": '"""jobs.fixtures.dates"""', "jobs/similar.py": 'NAME = "other_jobs/fixtures/dates.py"',
                "factory/glob.py": 'FILES = "fixtures.*"'}
        with tempfile.TemporaryDirectory() as tmp:
            for path, text in {**{path: text for path, (text, _) in uses.items()}, **fine, checks: "", jobs: "", later: ""}.items():
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_text(text + "\n")
            found = borders.borrowed(Path(tmp))
        self.assertEqual({user: {file for who, file in found if who == user} for user in {who for who, _ in found}}, {path: files for path, (_, files) in uses.items()})


if __name__ == "__main__":
    unittest.main()
