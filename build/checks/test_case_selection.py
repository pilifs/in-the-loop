"""Which cases a change can affect, by what each used when it passed."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/tools"))
import case_selection
import code_units
import run_evidence
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

HERE = Path(__file__).resolve().parent


class Made(case_selection.Tree):
    """Made-up files, whose text stands for itself."""
    def read(self, texts):
        return ((text, text) for text in texts)


class Choosing(unittest.TestCase):
    FILES = {"tools/shop.py": "import json\nLIMIT = 3\ndef price(): return LIMIT\ndef other(): return 1",
             "tools/run.py": "import shop\nshop.price()", "data/prices.json": "{}", "data/more.json": "{}"}
    CASES = {"T.test_price": {("ran", "tools/shop.py", "price")}, "T.test_other": {("ran", "tools/shop.py", "other")},
             "T.test_data": {("reads", "data/prices.json")}, "T.test_folder": {("reads", "data/")},
             "T.test_script": {("loads", "tools/shop.py", "tools/run.py"), ("ran", "tools/shop.py", code_units.LOAD)}}
    TIMES = {"tools/test_a.py": {case: [n + 1.0] for n, case in enumerate(CASES)}}

    def setUp(self):
        self.store = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.records, self.units = case_selection.Records(self.store), mock.Mock(known={})
        self.units.load = lambda tree, blobs: None
        self.units.of = lambda text: code_units.units(text) if text else {}
        shared = {"": {("loads", "tools/shop.py", case_selection.MAIN)}}
        self.records.add("tools/test_a.py", Made("/repo", self.FILES), {**shared, **self.CASES}, set(self.CASES))

    def chosen(self, *lines_of_work, **changed):
        """The cases that run when files have another text: `shop=...` for tools/shop.py."""
        files = {**self.FILES, **{next(f for f in [*self.FILES, "data/new.json"] if Path(f).stem == name): text for name, text in changed.items()}}
        tree = Made("/repo", {f: text for f, text in files.items() if text is not None})
        got = case_selection.Choice(tree, self.units, self.records).of(["tools/test_a.py"], self.TIMES)["tools/test_a.py"]
        return {case.removeprefix("T.test_"): why for case, why in got.items() if why}

    def test_a_case_runs_again_when_something_it_used_has_changed(self):
        shop = self.FILES["tools/shop.py"]
        self.assertEqual(self.chosen(), {})
        self.assertEqual(self.chosen(shop=shop.replace("return 1", "return 2")), {"other": "it ran tools/shop.py: other"})
        self.assertEqual(self.chosen(shop=shop + "\n# a comment"), {})
        self.assertEqual(self.chosen(shop=shop.replace("LIMIT = 3", "LIMIT = 4")), {"price": "it ran tools/shop.py: price"})
        self.assertEqual(self.chosen(prices="[]"), {"data": "it read data/prices.json"})
        self.assertEqual(self.chosen(more="[]"), {})
        self.assertEqual(self.chosen(new="{}"), {"folder": "it listed data/"})
        self.assertEqual(set(self.chosen(prices=None)), {"data", "folder"})
        self.assertEqual(self.chosen(shop=None), {**dict.fromkeys(("price", "other"), "it ran code of tools/shop.py, which is gone"),
                                                  "script": "it loads tools/shop.py, whose import lines changed"})
        self.assertEqual(self.chosen(shop=shop + "\nprint(price())"), {"script": "it ran tools/shop.py: <load>"})

    def test_other_import_lines_need_one_quick_case_of_each_test_file_and_script_that_loads_the_file(self):
        self.assertEqual(self.chosen(shop="import os\n" + self.FILES["tools/shop.py"]),
                         dict.fromkeys(("price", "script"), "it loads tools/shop.py, whose import lines changed"))
        # Not where another case that runs loads it as well.
        self.assertEqual(self.chosen(shop="import os\n" + self.FILES["tools/shop.py"].replace("return 1", "return 2")),
                         {"other": "it ran tools/shop.py: other", "script": "it loads tools/shop.py, whose import lines changed"})

    def test_a_pass_on_another_line_of_work_does_not_replace_the_one_that_still_holds(self):
        # A workspace using another record format must leave our previous passes available.
        with mock.patch.object(code_units, "FORMAT", code_units.FORMAT + 1):
            newer = case_selection.Records(self.store)
            self.assertFalse(newer.read("tools/test_a.py"))
            newer.add("tools/test_a.py", Made("/repo", self.FILES), self.CASES, {"T.test_other"})
        self.records = case_selection.Records(self.store)
        self.assertEqual(set(self.records.read("tools/test_a.py")[0]["cases"]), set(self.CASES))

        other = self.FILES["tools/shop.py"].replace("return 1", "return 2")
        self.records.add("tools/test_a.py", Made("/repo", {**self.FILES, "tools/shop.py": other}), self.CASES, {"T.test_other"})
        self.assertEqual(self.chosen(), {})
        self.assertEqual(self.chosen(shop=other), {})
        for n in range(3):  # but only the last three are kept
            self.records.add("tools/test_a.py", Made("/repo", {**self.FILES, "tools/shop.py": other + f"0{n}".replace("0", "")}), self.CASES, {"T.test_other"})
        self.assertEqual(set(self.chosen()), {"other"})

    def test_a_case_that_surely_needs_a_file_checks_its_import_lines(self):
        """The others can pass without it, as only some cases load it."""
        loads, reads = ("loads", "tools/shop.py", case_selection.MAIN), ("reads", "data/prices.json")
        # The newest run was on another line of work. It alone says who needs the file.
        for prices, sure in ("{}", set()), ("[]", {(*loads, case_selection.SURE)}):
            cases = {"T.test_price": set(), "T.test_data": {reads} | sure, "T.test_script": sure}
            self.records.add("tools/test_a.py", Made("/repo", {**self.FILES, "data/prices.json": prices}), {"": {loads}, **cases}, set(cases))
        shop = "import os\n" + self.FILES["tools/shop.py"]
        self.assertEqual(self.chosen(shop=shop), {"data": "it loads tools/shop.py, whose import lines changed"})
        self.assertEqual(self.chosen(shop=shop, prices="[1]"), {"data": "it read data/prices.json"})  # and it checks that, too

        # A quick run omits the one case known to need the import. Another case can still import a constant.
        target = "tools/test_a.py"
        choice = case_selection.Choice(Made("/repo", {**self.FILES, "tools/shop.py": shop}), self.units, self.records)
        run = {"id": "r", "started": "2026-12-23", "scope": "changed-quick", "workers": {"python": 2}}
        cases = [{"name": "test_a.T.test_price", "status": "passed", "seconds": 0.01},
                 {"name": "test_a.T.test_other", "status": "error", "seconds": 0.1}]
        for skipped in ([], [{"name": "test_a.T.test_data", "status": "skipped", "seconds": 0.01}]):
            attempt = {"target": target, "number": 1, "log": "output.log", "cases": cases + skipped}
            said = case_selection.compare(run, [attempt], choice, self.TIMES)
            self.assertFalse(said["failed"][0]["leftOut"])

    def test_the_wait_counts_long_files_in_parts_as_they_run(self):
        self.assertEqual(case_selection.wait([100, 10, 10], 4), 35)  # 30 s are a fair share, so the long one runs in four parts
        self.assertEqual(case_selection.wait([100, 10, 10], 1), 120)

    def test_a_file_that_becomes_a_folder_is_another_entry(self):
        before, after = Made("/repo", {"data/a": "x"}), Made("/repo", {"data/a/b": "x"})
        for thing in ("data/", "data/a" + case_selection.LOOK):
            self.assertNotEqual(before.version(thing), after.version(thing))
        self.assertEqual(before.version("data" + case_selection.LOOK), after.version("data" + case_selection.LOOK))
        empty = Made("/repo", {})
        self.assertNotEqual(empty.version("data"), before.version("data"))
        self.assertNotEqual(empty.version("data/a/"), before.version("data/a/"))
        self.assertEqual(Made("/repo", {"data/a?": "text"}).version("data/a?"), "text")

    def test_script_arguments_can_reach_different_branches(self):
        script = "tools/cli.py"
        text = "import sys\nif __name__ == '__main__' and 'slow' in sys.argv: sys.exit(0)"
        users = dict.fromkeys(("T.test_fast", "T.test_slow"), {("loads", script, case_selection.UNKNOWN), ("ran", script, code_units.LOAD)})
        self.records.add("test_cli.py", Made("/repo", {script: text}), users, set(users))
        tree = Made("/repo", {script: text.replace("exit(0)", "exit(1)")})
        answer = case_selection.Choice(tree, self.units, self.records).of(["test_cli.py"], {})["test_cli.py"]
        self.assertEqual({case for case, why in answer.items() if why}, set(users))

        # Nobody knows what these programs are. One can ignore an import failure that fails another.
        tree = Made("/repo", {script: text.replace("import sys", "import sys, absent")})
        answer = case_selection.Choice(tree, self.units, self.records).of(["test_cli.py"], {})["test_cli.py"]
        self.assertEqual({case for case, why in answer.items() if why}, set(users))

    def test_reordering_assignments_can_break_an_import_without_changing_any_one_name(self):
        file = "tools/defaults.py"
        users = {"T.test_it": {("ran", file, code_units.LOAD)}}
        self.records.add("test_defaults.py", Made("/repo", {file: "X = 1\nY = X"}), users, set(users))
        tree = Made("/repo", {file: "Y = X\nX = 1"})
        answer = case_selection.Choice(tree, self.units, self.records).of(["test_defaults.py"], {})
        self.assertTrue(answer["test_defaults.py"]["T.test_it"])

    def test_the_comparison_names_a_failure_that_the_choice_by_use_would_have_left_out(self):
        case = lambda name, status: {"name": "test_a." + name, "status": status, "seconds": 2.0}
        first = {"target": "tools/test_a.py", "number": 1, "log": "x/output.log", "setup": {"test_a.T": 0.5},
                 "cases": [case("T.test_price", "failed"), case("T.test_other", "failed"), case("T.test_data", "passed"), case("T.test_new", "passed")]}
        again = {**first, "number": 2, "cases": [case("T.test_price", "failed"), case("T.test_other", "passed")]}
        tree = Made("/repo", {**self.FILES, "data/prices.json": "[]"})
        run = {"id": "r", "started": "2026-12-23", "scope": "changed", "workers": {"python": 2}}
        said = case_selection.compare(run, [first, again], case_selection.Choice(tree, self.units, self.records), self.TIMES)
        self.assertEqual((said["cases"], said["withoutRecord"], said["seconds"], said["needed"]), (4, 1, 10.0, 5.0))
        self.assertEqual([(f["case"], f["leftOut"], f["stayed"]) for f in said["failed"]], [("T.test_price", True, True), ("T.test_other", True, False)])
        for retry in (dict(complete=False, cases=[]), dict(complete=True, cases=[case("T.test_price", "skipped")])):
            said = case_selection.compare(run, [first, {**again, **retry}], case_selection.Choice(tree, self.units, self.records), self.TIMES)
            self.assertTrue(all(f["stayed"] for f in said["failed"]))


class Recording(unittest.TestCase):
    """One real run of a made-up repository."""
    FILES = {"shop.py": "LIMIT = 3\ndef price(): return LIMIT\ndef total(): return 2 * price()\ndef unused(): return 0",
             "till.py": "import shop\ndef unused(): return 0\nprint(shop.total())", "data.json": "{}", "stock/a.txt": "a",
             "start.sh": '. "${0%/*}/common.sh"\necho $WORD', "common.sh": "WORD=done",
             "tables.py": "def table(): return [1]\nTABLE = table()",
             "closes.py": "import os\nos.closerange(3, 200)\nown = open('own.txt', 'w')\ndef after(): own.write('its text')\nafter()",
             "late.py": "import functools\n_kept = None\n@functools.cache\ndef once(): return inner()\ndef inner(): return 1\n"
                        "def by_hand():\n    global _kept\n    if _kept is None: _kept = made()\n    return _kept\ndef made(): return 1\n"
                        "_table = {'seed': 0, 'b': None}\ndef looked_up(key):\n    if _table.get(key) is None: _table[key] = filled() if key == 'a' else more()\n    return _table[key]\n"
                        "def filled(): return 1\ndef more(): return 1\n"
                        "_slots = [None]\n_zero = None\ndef populate():\n    global _zero\n"
                        "    if _slots[0] is None: _slots[0] = slot()\n    if _zero is None: _zero = zero()\n"
                        "def slot(): return 1\ndef zero(): return 0\n"
                        "class Handle:\n    def __bool__(self): raise RuntimeError('do not test this handle')\n"
                        "def install():\n    global handle\n    handle = Handle()\n"
                        "NAMES = {'x': 1}\ndef reads():\n    out = []\n    out.append(NAMES['x'])\n    return own()\ndef own(): return 1\n"
                        "MODE = 1\ndef switch():\n    global MODE\n    MODE = 2\n"
                        "import os\n@functools.cache\ndef asks(): return os.path.exists(os.path.join(os.path.dirname(__file__), 'kept.txt'))",
             "lone.py": "print('alone')", "only.py": "import json\ndef value(): return 1", "given.txt": "x", "../top.py": "# top",
             "linked.json": "[1]", "early.py": "def step(): return 1\nstep()",
             "runner.py": "from sitecustomize import case\ndef step(): return 1\ncase('Made.test_up')\nstep()\ncase('')",
             "optional.py": "import json\ndef available(): return True", "part.py": "import json", "starts.py": "import part",
             "setup_runner.py": "from sitecustomize import case\ndef prepare(): return 1\ncase('Made.test_setup')\nprepare()\ncase('')",
             "test_it.py": """
                import hashlib, os, shutil, subprocess, sys, tempfile, unittest
                from os import stat as properties
                from pathlib import Path
                import shop
                def size_of(query, path): return query(path).st_size
                HERE = Path(__file__).parent
                subprocess.run([sys.executable, HERE / "setup_runner.py"], check=True)
                ENV = dict(os.environ)
                class T(unittest.TestCase):
                    def test_an_early_copy_of_the_environment(self): subprocess.run([sys.executable, HERE / "early.py"], env=ENV, check=True)
                    def test_here(self): self.assertEqual(shop.price(), 3)
                    def test_here_too(self): self.assertEqual(shop.price(), 3)
                    def test_script(self): self.assertEqual(subprocess.check_output([sys.executable, HERE / "till.py"], text=True), "6\\n")
                    def test_alone(self): self.assertEqual(subprocess.check_output([sys.executable, "-I", HERE / "lone.py"], text=True), "alone\\n")
                    def test_runs_a_runner(self): subprocess.run([sys.executable, HERE / "runner.py"], check=True)  # with a case of its own
                    def test_shell(self): self.assertEqual(subprocess.check_output(["sh", HERE / "start.sh"], text=True), "done\\n")
                    def test_reads(self):
                        with (HERE / "data.json").open("r+") as data:
                            self.assertEqual(data.read(), "{}")
                        with self.assertRaises(FileNotFoundError):
                            Path("settings.json").read_text()
                        with self.assertRaises(FileNotFoundError):
                            Path("optional/settings.json").read_text()
                    def test_lists(self):
                        self.assertEqual(len(list((HERE / "stock").iterdir())), 1)
                        with self.assertRaises(FileNotFoundError):
                            list(Path("optional").iterdir())
                    def test_asks_exists(self): self.assertFalse((HERE / "later.txt").exists())
                    def test_asks_is_dir(self): self.assertTrue(os.path.isdir(HERE / "stock"))
                    def test_asks_is_file(self): self.assertTrue(Path("code/data.json").is_file())
                    def test_asks_path(self): self.assertEqual((HERE / "data.json").stat().st_size, 2)
                    def test_asks_resolved(self): self.assertEqual((HERE / "data.json").resolve(strict=True).name, "data.json")
                    def test_asks_size(self): self.assertEqual(os.path.getsize(HERE / "data.json"), 2)
                    def test_asks_stat(self): self.assertEqual(os.stat("code/data.json").st_size, 2)
                    def test_asks_alias(self): self.assertEqual(properties("code/data.json").st_size, 2)
                    def test_asks_indirect(self): self.assertEqual(size_of(os.stat, "code/data.json"), 2)
                    def test_asks_in_turn(self):
                        stand_in = lambda path: os.stat_result([3] * 10)
                        self.assertEqual([size_of(query, "code/data.json") for query in (stand_in, os.stat)], [3, 2])
                    def test_asks_access(self): self.assertFalse(os.access(HERE / "start.sh", os.X_OK))
                    def test_asks_entries(self):
                        with os.scandir(HERE / "stock") as entries: self.assertEqual([entry.stat().st_size for entry in entries], [1])
                    def test_linked_file(self):
                        with tempfile.TemporaryDirectory() as folder:
                            (Path(folder) / "mine.json").symlink_to(HERE / "linked.json")
                            self.assertEqual((Path(folder) / "mine.json").read_text(), "[1]")
                    def test_linked_folder(self):
                        with tempfile.TemporaryDirectory() as folder:
                            (Path(folder) / "mine").symlink_to(HERE / "stock")
                            self.assertFalse((Path(folder) / "mine/linked.json").exists())
                            (Path(folder) / "mine").unlink()
                            (Path(folder) / "mine").symlink_to(HERE)
                            self.assertTrue((Path(folder) / "mine/linked.json").exists())
                            self.assertEqual((Path(folder) / "mine/linked.json").read_text(), "[1]")
                            self.assertFalse((Path(folder) / "mine/later.txt").exists())
                    def test_custom_path(self):
                        class Once:
                            calls = 0
                            def __fspath__(self):
                                self.calls += 1
                                return "code/data.json"
                        path = Once()
                        self.assertEqual(os.stat(path).st_size, 2)
                        self.assertEqual(path.calls, 1)
                    def test_loader(self): self.assertEqual(shop.__loader__.get_data(str(HERE / "linked.json")), b"[1]")
                    def test_opens_a_folder(self):
                        folder = os.open(HERE / "stock", os.O_RDONLY | os.O_DIRECTORY)
                        try: os.close(os.open("a.txt", os.O_RDONLY, dir_fd=folder))
                        finally: os.close(folder)
                    def test_lists_the_root(self): self.assertIn("lib", [path.name for path in HERE.parent.iterdir()])
                    def test_given(self):
                        self.assertEqual(subprocess.check_output(["cat", HERE / "given.txt"]), b"x")
                        self.assertEqual(subprocess.check_output(["cat", "a.txt"], cwd="code/stock"), b"a")
                    def test_asks_git(self): self.assertIn(b"shop.py", subprocess.check_output(["git", "ls-files"], cwd="code"))
                    def test_closes_files(self):
                        with tempfile.TemporaryDirectory() as folder:
                            subprocess.run([sys.executable, HERE / "closes.py"], cwd=folder, check=True)
                            self.assertEqual((Path(folder) / "own.txt").read_text(), "its text")  # and none of our notes
                    def copy(self, *place):
                        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).joinpath(*place)
                        folder.mkdir(exist_ok=True)
                        for name in ("shop.py", "till.py"): shutil.copy(HERE / name, folder)
                        return folder
                    def test_copy(self): self.assertEqual(subprocess.check_output([sys.executable, self.copy("code") / "till.py"], text=True), "6\\n")
                    def test_copy_unused(self): self.copy("code")
                    def test_through_a_link(self): self.assertEqual((HERE / "link.json").read_text(), "[1]")
                    def test_copy_elsewhere(self): self.assertEqual(subprocess.check_output([sys.executable, self.copy() / "till.py"], text=True), "6\\n")
                    def test_copy_hashed(self):
                        copied = (self.copy("code") / "till.py").read_bytes()
                        expected = b"import shop\\ndef unused(): return 0\\nprint(shop.total())"
                        self.assertEqual(hashlib.sha256(copied).digest(), hashlib.sha256(expected).digest())
                    def test_copy_read(self): self.assertIn("shop", (self.copy("code") / "till.py").read_text())
                    def test_copy_cat(self): self.assertIn(b"shop", subprocess.check_output(["cat", self.copy("code") / "till.py"]))
                    def test_copy_local(self):
                        with tempfile.TemporaryDirectory(dir=HERE) as folder:
                            dest = Path(folder) / "code"
                            dest.mkdir()
                            shutil.copy(HERE / "till.py", dest)
                            self.assertIn("shop", (dest / "till.py").read_text())
                    def test_copy_top(self):
                        with tempfile.TemporaryDirectory() as folder:
                            shutil.copy(HERE.parent / "top.py", folder)
                            self.assertIn("top", (Path(folder) / "top.py").read_text())
                    def test_relative(self):
                        with self.assertRaises(FileNotFoundError):
                            os.listdir("optional")
                        with tempfile.TemporaryDirectory() as name:
                            (Path(name) / "b.txt").write_text("")
                            folder = os.open(name, os.O_RDONLY)
                            os.close(os.open("b.txt", os.O_RDONLY, dir_fd=folder))
                            os.close(folder)
                    def test_asks_for_history(self): subprocess.run(["git", "log"], cwd=HERE, capture_output=True)
                    def late(self):
                        import tables
                        import late
                        late.populate()
                        self.assertEqual(late.once() + late.by_hand() + late.looked_up("a"), 3)
                    test_late_2 = late
                    def test_imports_1(self): import only
                    def test_imports_2(self): import only
                    def test_imports_3(self):
                        import only
                        only.value()
                    def test_imports_4(self): subprocess.run([sys.executable, "-c", "import only; only.value()"], cwd=HERE, check=True)
                    def start(self, *arguments, **options): subprocess.run([sys.executable, *arguments], cwd=HERE, check=True, **options)
                    def test_starts_1(self): self.start("starts.py")
                    def test_starts_2(self): self.start(HERE / "starts.py", "argument")
                    def test_starts_command_1(self): self.start("-c", "import part")
                    def test_starts_command_2(self): subprocess.run([sys.executable, "-c", "import part"], cwd=HERE)  # whatever comes of it
                    def test_starts_module_1(self): self.start("-m", "starts")
                    def test_starts_module_2(self): self.start("-m", "starts", "argument")
                    def test_starts_unknown_1(self): self.start(input=b"import part")
                    def test_starts_unknown_2(self): self.start("-", input=b"import part")
                    def test_required(self):
                        import optional
                        self.assertTrue(optional.available())
                    def test_tolerant(self):
                        try:
                            import optional
                            optional.available()
                        except ImportError:
                            pass
                    def test_tolerant_of_all(self):
                        try:
                            import optional
                            optional.available()
                        except Exception:
                            pass
                    def test_late_1(self):
                        import tables
                        import late
                        late.inner()  # also before the function whose result is kept
                        late.switch()
                        late.install()
                        self.late()
                        late.reads()
                    def test_late_3(self):
                        import late
                        late.looked_up("b")
                    test_late_4 = test_late_3
                    def test_late_5(self):
                        import late
                        self.assertFalse((HERE / "kept.txt").exists())  # also before the function whose answer is kept
                        self.assertFalse(late.asks())
                    def test_late_6(self):
                        import late
                        self.assertFalse(late.asks())
                """}

    def test_arguments_and_missing_inputs_count_for_the_case(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "notes").write_text(
            "C\tT.data\nR\t/repo/future.json\nS\t1\t/repo\tcat\x1fcode.py\n"
            "C\tT.module\nS\t0\t/repo\tpython3\x1f-m\x1fcode\n"
            "C\tT.normal\nS\t1\t/repo\tenv\x1fpython3\x1fcode.py\n"
            "C\tT.wrapped\nS\t0\t/repo\tenv\x1fpython3\x1f-m\x1fcode\n"
            "C\tT.clean\nS\t1\t/repo\tenv\x1f-i\x1fpython3\x1fcode.py\n"
            "C\tT.no_path\nS\t1\t/repo\tenv\x1f-u\x1fPYTHONPATH\x1fpython3\x1fcode.py\n"
            "C\tT.sandbox\nS\t1\t/repo\tbwrap\x1f--clearenv\x1f--\x1fpython3\x1fcode.py\n"
            "C\tT.isolated\nS\t1\t/repo\tenv\x1fpython3\x1f-I\x1fcode.py\n"
            "C\tT.list\nS\t1\t/elsewhere\tjj\x1f--repository\x1f/repo\x1fstatus\n"
            "C\tT.own\nS\t1\t/repo\tgit\x1f-C\x1f/elsewhere\x1flog\n"
            "C\tT.chain\nS\t1\t/elsewhere\tgit\x1f-C\x1f..\x1f-C\x1frepo\x1flog\n"
            "C\tT.metadata\nS\t1\t/elsewhere\tgit\x1f--git-dir=/repo/.git\x1flog\n"
            "C\tT.bare\nS\t1\t/repo\tgit\x1f--git-dir\x1f/elsewhere/a.git\x1frev-parse\x1fHEAD\n"
            "C\tT.files_here\nS\t1\t/repo\tgit\x1f--git-dir=/elsewhere/a.git\x1fstatus\n"
            "C\tT.applies\nS\t1\t/repo\tgit\x1fapply\x1f--check\x1f/elsewhere/a.patch\n"
            "C\tT.applies_there\nS\t1\t/repo\tgit\x1f-C\x1f/elsewhere\x1fapply\x1fa.patch\n"
            "C\tT.work\nS\t1\t/elsewhere\tgit\x1f--work-tree\x1f/repo\x1fstatus\n"
            "C\tT.tree\nS\t1\t/repo\tgit\x1fls-tree\x1fHEAD\n"
            "C\tT.head\nS\t1\t/repo\tgit\x1frev-parse\x1fHEAD\n"
            "C\tT.blob\nS\t1\t/repo\tgit\x1fshow\x1fHEAD:code.py\n"
            f"C\tT.fixed\nS\t1\t/repo\tgit\x1fshow\x1f{'a' * 40}:code.py\n"
            f"C\tT.diff\nS\t1\t/repo\tgit\x1fdiff\x1f{'a' * 40}\n"
            f"C\tT.since\nS\t1\t/repo\tgit\x1flog\x1f{'a' * 40}..HEAD\n"
            f"C\tT.open\nS\t1\t/repo\tgit\x1frev-list\x1f{'a' * 40}..\n"
            f"C\tT.refs\nS\t1\t/repo\tgit\x1flog\x1f{'a' * 40}\x1ffeature\n"
            f"C\tT.tags\nS\t1\t/repo\tgit\x1flog\x1f--format=%D\x1f{'a' * 40}\n"
            f"C\tT.pair\nS\t1\t/repo\tgit\x1frev-list\x1f{'a' * 40}..{'b' * 40}\n"
            f"C\tT.path\nS\t1\t/repo\tgit\x1fls-tree\x1f-z\x1f{'a' * 40}\x1f--\x1fcode.py\n"
            f"C\tT.jj\nS\t1\t/repo\tjj\x1ffile\x1fshow\x1f-r\x1f{'a' * 40}\x1fcode.py\n"
            f"C\tT.object\nS\t1\t/repo\tgit\x1fcat-file\x1f-e\x1f{'a' * 40}^{{commit}}\n"
            "C\tT.objects\nS\t1\t/repo\tgit\x1fcat-file\x1f--batch\n"
            "C\tT.ignored\nS\t1\t/repo\tgit\x1fcheck-ignore\x1fcode.py\n"
            "C\tT.clone\nS\t1\t/elsewhere\tgit\x1fclone\x1f-q\x1ffile:///repo\x1fcopy\n"
            "C\tT.clone_other\nS\t1\t/repo\tgit\x1fclone\x1f/elsewhere/a.git\x1f/elsewhere/b\n"
            "C\tT.own_fetch\nS\t1\t/repo\tgit\x1f--git-dir\x1f/elsewhere/a.git\x1ffetch\x1f/elsewhere/b\x1frefs/heads/main:refs/heads/main\n"
            "C\tT.clone_far\nS\t1\t/repo\tgit\x1fclone\x1fhttp://127.0.0.1/a.git\x1f/elsewhere/b\n"
            f"C\tT.verified\nS\t1\t/repo\tgit\x1frev-parse\x1f--verify\x1f{'a' * 40}^{{commit}}\n"
            "C\tT.relative\nS\t1\t/\tgit\x1fclone\x1frepo\x1fcopy\n"
            "C\tT.from_parent\nS\t1\t/elsewhere\tgit\x1f-C\x1f..\x1fclone\x1frepo\x1fcopy\n"
            f"C\tT.describe\nS\t1\t/repo\tgit\x1fdescribe\x1f{'a' * 40}\n"
            f"C\tT.branch\nS\t1\t/repo\tgit\x1frev-list\x1f{'a' * 40}\x1ftree\n"
            "C\tT.long\nS\t1\t/elsewhere\tjj\x1f--repository=/repo\x1flog\n"
            "C\tT.short\nS\t1\t/elsewhere\tjj\x1f-R/repo\x1flog\n"
            "C\tT.folder\nS\t1\t/repo\tcp\x1f-r\x1ftools\x1f/elsewhere\n"
            "C\tT.folder_for_python\nS\t1\t/repo\tpython3\x1fcode.py\x1ftools\n"
            "C\tT.link_named\nS\t1\t/repo\tcat\x1flink.py\n"
            "C\tT.link_read\nR\t/repo/linked/shop.py\n"
            "C\tT.link_ran\nF\t/repo/link.py\t1\t<module>\n"
            "C\tT.copy\nR\t/repo-sibling/tools/shop.py\n")
        links = dict.fromkeys(("link.py", "linked"), case_selection.LINK)
        reader = case_selection.Reader(Made("/repo", {"code.py": "pass", "tools/shop.py": "pass", "link.py": "code.py", "linked": "tools"}, links), mock.Mock())
        uses, unsure = reader.uses(folder)
        self.assertEqual(uses["T.data"], {("reads", "code.py"), ("reads", "future.json")})
        self.assertEqual(uses["T.copy"], {("reads", "tools/shop.py")})
        self.assertEqual(unsure, {"T.module", "T.files_here", "T.applies", "T.objects", "T.ignored", "T.clone", "T.diff", "T.since",
                                  "T.wrapped", "T.clean", "T.no_path", "T.sandbox", "T.isolated",
                                  "T.list", "T.chain", "T.metadata", "T.work", "T.tree", "T.relative", "T.from_parent", "T.describe", "T.branch",
                                  "T.head", "T.blob", "T.long", "T.short", "T.open", "T.refs", "T.tags",
                                  "T.folder", "T.link_named", "T.link_read", "T.link_ran"})
        (folder / "short.incomplete").touch()
        self.assertIn("", reader.uses(folder)[1])

    def test_a_missing_record_or_a_skip_cannot_establish_a_pass(self):
        store = Path(self.enterContext(tempfile.TemporaryDirectory()))
        slot = store / "attempt"
        (slot / "uses").mkdir(parents=True)
        cases = [{"name": f"T.{name}", "status": status, "seconds": 1}
                 for name, status in (("skipped", "skipped"), ("unseen", "passed"), ("ok", "passed"))]
        run_evidence.save(slot / "attempt.json", dict(number=1, log="attempt/output.log", target="test_a.py", cases=cases, complete=True))
        run = dict(id="one", tree="tree", root="/repo", started="today", scope="changed", workers={"python": 1})
        records = case_selection.Records(store)
        tree = Made("/repo", {"test_a.py": "def ok(): pass"})
        with mock.patch.object(case_selection.Tree, "committed", return_value=tree):
            case_selection.take_in(store, run, records, mock.Mock())
            self.assertFalse(records.read("test_a.py"))
            (slot / "uses" / "notes").write_text("C\tT.ok\nF\t/repo/test_a.py\t1\tok\nC\tT.skipped\nF\t/repo/test_a.py\t1\tok\n")
            units = mock.Mock()
            units.of.return_value = code_units.units(tree.files["test_a.py"])
            case_selection.take_in(store, run, records, units)
        self.assertEqual(set(records.read("test_a.py")[0]["cases"]), {"T.ok"})

    @cost("tool")
    def test_what_a_run_notes_decides_which_cases_a_later_change_needs(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        root, store = top / "repo", top / "store"
        for name, text in self.FILES.items():
            (root / "code" / name).parent.mkdir(parents=True, exist_ok=True)
            (root / "code" / name).write_text(textwrap.dedent(text))
        (root / "code/link.json").symlink_to("linked.json")
        (root / "code/till.py").chmod(0o755)
        for name in ("sitecustomize.py",):  # the recorder takes the repository it lies in for ours
            (root / "lib/tools/test_uses").mkdir(parents=True)
            shutil.copy(HERE / "test_uses" / name, root / "lib/tools/test_uses" / name)

        def tree():
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            return subprocess.check_output(["git", "write-tree"], cwd=root, text=True).strip()

        subprocess.run(["git", "init", "-q", str(root)], check=True)
        self.enterContext(mock.patch.dict(run_evidence.os.environ, ITL_TEST_RUNS=str(top / "runs")))
        self.enterContext(mock.patch.multiple(run_evidence, keeps_uses=lambda *_: True, learn_later=mock.DEFAULT, TEST_USES=root / "lib/tools/test_uses",
                                              print=lambda *_, **__: None, create=True))
        run = run_evidence.Run(root, "changed", ["code/test_it.py"], tree(), {"python": 1})
        row, output = run.attempt("code/test_it.py", [sys.executable, "-m", "unittest", "test_it"], {"PYTHONPATH": str(root / "code")}, root, python=True)
        self.assertEqual({c["status"] for c in row["cases"]}, {"passed"}, output)
        run.finish([], [], [])
        case_selection.learn(top / "runs", store)
        notes = "".join(file.read_text() for file in (top / "runs").glob("*/*/uses/*"))  # another checkout's run is left to that checkout
        self.assertIn("\tprice\n", notes)
        self.assertNotIn("\tcase\n", notes)  # the recorder's own functions would only cost time
        case_selection.learn(top / "runs", store, root)
        self.assertEqual(list((top / "runs").glob("*/*/uses")), [])  # the raw notes are gone

        def chosen(name, old, new, quickest=""):
            file = root / "code" / name
            before = file.read_text() if file.exists() else None
            mode = file.stat().st_mode if before is not None else None
            if new is None:
                file.unlink()
            elif new == "may be run":
                file.chmod(0o755)
            else:
                file.write_text(before.replace(old, new) if before else new)
            choice = case_selection.Choice(case_selection.Tree.committed(root, tree()), case_selection.Units(store), case_selection.Records(store))
            got = choice.of(["code/test_it.py"], {"code/test_it.py": {"T.test_" + quickest: [0.1]}})["code/test_it.py"]
            if before is None:
                file.unlink()
            else:
                file.write_text(before)
                file.chmod(mode)
            return sorted(case.removeprefix("T.test_") for case, why in got.items() if why)

        self.assertEqual(chosen("shop.py", "2 * price()", "3 * price()"), ["copy", "copy_elsewhere", "script"])
        self.assertEqual(chosen("shop.py", "LIMIT = 3", "LIMIT = 4"), ["copy", "copy_elsewhere", "here", "here_too", "script"])
        self.assertEqual(chosen("shop.py", "return 0", "return 1"), ["copy_elsewhere"])  # its path doesn't say what it is a copy of
        # Python itself reads the script it starts, which is no use of its text.
        self.assertEqual(chosen("till.py", "return 0", "return 1"), ["copy_cat", "copy_elsewhere", "copy_hashed", "copy_local", "copy_read"])
        self.assertEqual(chosen("till.py", "", None), ["copy", "copy_cat", "copy_elsewhere", "copy_hashed", "copy_local", "copy_read", "copy_unused", "script"])
        self.assertEqual(chosen("../top.py", "top", "new"), ["copy_top"])
        self.assertEqual(chosen("common.sh", "done", "over"), ["shell"])
        self.assertEqual(chosen("data.json", "{}", "[]"), ["asks_alias", "asks_in_turn", "asks_indirect", "asks_path", "asks_size", "asks_stat", "reads"])
        self.assertEqual(chosen("data.json", "", None), ["asks_alias", "asks_in_turn", "asks_indirect", "asks_is_file", "asks_path",
                                                        "asks_resolved", "asks_size", "asks_stat", "reads"])
        self.assertEqual(chosen("start.sh", "", "may be run"), ["asks_access", "shell"])
        self.assertEqual(chosen("later.txt", "", "x"), ["asks_exists", "linked_folder"])
        self.assertEqual(chosen("linked.json", "1", "2"), ["linked_file", "linked_folder", "loader"])
        self.assertEqual(chosen("stock/linked.json", "", "{}"), ["asks_entries", "linked_folder", "lists"])
        self.assertEqual(chosen("stock/a.txt", "", None), ["asks_entries", "asks_is_dir", "given", "lists"])
        self.assertEqual(chosen("../settings.json", "", "{}"), ["lists_the_root", "reads"])
        (root / "optional").mkdir()
        self.assertEqual(chosen("../optional/settings.json", "", "{}"), ["lists", "lists_the_root", "reads", "relative"])
        self.assertEqual(chosen("../optional/other", "", "x"), ["lists", "lists_the_root", "relative"])
        self.assertEqual(chosen("given.txt", "x", "y"), ["given"])
        self.assertEqual(chosen("stock/a.txt", "a", "b"), ["asks_entries", "given"])
        self.assertEqual(chosen("stock/b.txt", "", "b"), ["asks_entries", "lists"])
        self.assertEqual(chosen("../b.txt", "", "b"), ["lists_the_root"])
        # What runs only for the first case that needs it serves the others too: loading a module, and results that are kept.
        questions = ("access", "alias", "entries", "exists", "in_turn", "indirect", "is_dir", "is_file", "path", "resolved", "size", "stat")
        recorded = ["an_early_copy_of_the_environment", *(f"asks_{what}" for what in questions),
                    "copy", "copy_cat", "copy_elsewhere", "copy_hashed", "copy_local", "copy_read", "copy_top", "copy_unused", "given", "here", "here_too", "imports_1", "imports_2", "imports_3", "imports_4",
                    "late_1", "late_2", "late_3", "late_4", "late_5", "late_6", "linked_file", "linked_folder", "lists", "lists_the_root", "loader", "reads", "relative", "required", "runs_a_runner", "script", "shell",
                    *(f"starts_{what}" for what in ("1", "2", "command_1", "command_2", "module_1", "module_2", "unknown_1", "unknown_2")), "tolerant", "tolerant_of_all"]
        for file, name in (("tables", "table"), ("late", "once"), ("late", "inner"), ("late", "made"),
                           ("late", "filled"), ("late", "more"), ("late", "slot"), ("late", "zero")):
            self.assertEqual(chosen(f"{file}.py", f"def {name}(): return", f"def {name}(): return 0 *"), recorded, name)
        self.assertEqual(chosen("kept.txt", "", "x"), recorded)
        # Two cases check that it still loads: one that loaded it first or ran a function of it, and one that starts a process for it.
        for quickest, checks in (("imports_2", "imports_1"), ("imports_3", "imports_3"), ("imports_4", "imports_1")):
            self.assertEqual(chosen("only.py", "import json", "import json, os", quickest), [checks, "imports_4"])
        self.assertEqual(chosen("only.py", "", None), ["imports_1", "imports_2", "imports_3", "imports_4"])
        # The same script is checked once, however it was started. Whoever starts a program without a name checks for itself:
        # of two tests that start the same command, one can ignore the failure.
        for quickest, checks in (("starts_2", "starts_2"), ("starts_command_2", "starts_1")):
            self.assertEqual(chosen("part.py", "import json", "import json, os", quickest),
                             [checks, *(f"starts_{what}" for what in ("command_1", "command_2", "module_1", "module_2", "unknown_1", "unknown_2"))])
        for quickest in ("tolerant", "tolerant_of_all"):
            self.assertEqual(chosen("optional.py", "import json", "import json, absent", quickest), ["required"])
        self.assertEqual(chosen("runner.py", "return 1", "return 2"), ["runs_a_runner"])
        self.assertEqual(chosen("setup_runner.py", "return 1", "return 2"), recorded)
        self.assertEqual(chosen("early.py", "return 1", "return 2"), recorded)
        self.assertEqual(chosen("late.py", "MODE = 2", "MODE = 3"), ["late_1"])  # nothing was kept here
        self.assertEqual(chosen("late.py", "def own(): return", "def own(): return 0 *"), ["late_1"])  # nor here: it only reads a table
        now = case_selection.Tree.committed(root, tree())
        given = now.files["code/given.txt"]
        self.assertEqual(list(now.read(["0" * 40, given])), [(given, "x")])  # Git can have cleared an old version away
        # Without a record, a case always runs. This includes Git queries, unobserved children, a folder descriptor,
        # a read through a link and the user-defined path conversion.
        kept = case_selection.Records(store).read("code/test_it.py")[0]["cases"]
        self.assertEqual(sorted(kept), ["T.test_" + case for case in recorded])

    def test_a_run_that_cannot_be_read_is_reported_and_does_not_stop_the_others(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        broken = top / "runs/bad"
        (broken / "1/uses").mkdir(parents=True)
        (broken / "run.json").write_text("{")
        for name in ("a", "b"):
            (top / f"runs/{name}/1/uses").mkdir(parents=True)
            run_evidence.save(top / f"runs/{name}/run.json", {"id": name, "started": "2026-12-23", "scope": "changed", "result": "clean-pass",
                                                              "root": str(top), "tree": "gone", "workers": {"python": 1}})
        with mock.patch.object(case_selection.traceback, "print_exc"):
            case_selection.learn(top / "runs", top / "store", top)
        self.assertEqual(list((top / "runs").glob("*/*/uses")), [broken / "1/uses"])
        self.assertIn("Runs that could not be compared: 2", case_selection.report(top / "runs"))


if __name__ == "__main__":
    unittest.main()
