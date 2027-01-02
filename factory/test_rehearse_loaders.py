"""Who loads a moved module by its file (services/rehearse_loaders.py), on made-up code."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import rehearse_loaders as loaders  # noqa: E402

ARCHIVE = "llm-dlc/tools/artifacts.py"
MOVED = {ARCHIVE: "build/publication/archive/artifacts.py", "verification/layout.py": "build/jobs/layout.py", "factory/bundle.py": "build/orchestration/pairs/bundle.py"}
CAPTURE = '''import importlib.util, os, sys
from pathlib import Path
def tool(root):
    path = Path(os.environ.get("ITL_ARTIFACTS") or Path(root) / "llm-dlc/tools/artifacts.py")
    if path.exists():
        spec = importlib.util.spec_from_file_location("itl_artifacts", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["itl_artifacts"] = module
        spec.loader.exec_module(module)
        return module
'''
LOAD = "import importlib.util, sys\nfrom pathlib import Path\nspec = importlib.util.spec_from_file_location('x', {})\nm = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(m)\n"


class Loaders(unittest.TestCase):
    def named(self, code, file="verification/tool.py", moved=MOVED):
        return [[row.partition(" (it loads ")[2].partition(" by its file")[0] for row in rows[:1]] for rows in loaders.asked({file: code}, moved)[:2]]

    # guards: esc-adf36d197d1140e4ad173007ae109dcc
    def test_the_archive_as_the_job_runner_loads_it_is_named(self):
        self.assertEqual(self.named(CAPTURE, "verification/capture.py"), [[ARCHIVE], []])
        for repaired in (CAPTURE.replace("return module", 'return sys.modules["itl_artifacts"]'), CAPTURE.replace("return module", 'return sys.modules.pop("itl_artifacts")')):
            self.assertEqual(self.named(repaired), [[], [ARCHIVE]])
        found = "from factory.operational import revision\n" + CAPTURE.replace("if path.exists():", "path = root / (revision.forward(path) or path)\n    if path:")
        self.assertEqual(self.named(found), [[], [ARCHIVE]])
        self.assertEqual(self.named(found.replace("factory.operational import", "somewhere import")), [[ARCHIVE], []], "a forward of another module proves nothing")
        self.assertEqual(self.named(CAPTURE.replace("llm-dlc/tools/artifacts.py", MOVED[ARCHIVE])), [[], []])
        self.assertEqual(self.named(CAPTURE, moved={"factory/bundle.py": "b"}), [[], []])

    def test_only_the_real_module_counts_and_only_if_it_is_what_leaves_the_loader(self):
        """in-r's cases: any use of sys.modules and any function named forward made a wrong load look right."""
        after = "spec.loader.exec_module(module)\n"
        for name, code in (("a clean-up", CAPTURE.replace(after, after + '        _module = module\n        sys.modules.pop("itl_artifacts", None)\n')),
                           ("another module", CAPTURE.replace(after, after + '        report = sys.modules["os"]\n')),
                           ("fetched and not used", CAPTURE.replace(after, after + '        real = sys.modules["itl_artifacts"]\n')),
                           ("put away before", CAPTURE.replace("        spec.loader", "        KEPT[root] = module\n        spec.loader").replace("return module", 'return sys.modules["itl_artifacts"]')),
                           ("only on one way", CAPTURE.replace(after, after + '        if root:\n            module = sys.modules["itl_artifacts"]\n')),
                           ("a call named forward", CAPTURE.replace(after, after + "        mail.forward(path)\n"))):
            with self.subTest(name):
                self.assertEqual(self.named(code), [[ARCHIVE], []])
        for name, code in (("the same name", CAPTURE.replace(after, after + '        module = sys.modules["itl_artifacts"]\n')),
                           ("by its spec", CAPTURE.replace("return module", "return sys.modules[spec.name]")),
                           ("with a fallback", CAPTURE.replace("return module", 'return sys.modules.get("itl_artifacts", module)'))):
            with self.subTest(name):
                self.assertEqual(self.named(code), [[], [ARCHIVE]])

    def test_a_path_is_worked_out_from_its_parts(self):
        for path in ("Path(__file__).resolve().parents[1] / 'llm-dlc' / 'tools' / 'artifacts.py'", "str(ROOT / 'llm-dlc/tools/artifacts.py')", "f'{ROOT}/llm-dlc/tools/artifacts.py'",
                     "ROOT.joinpath('llm-dlc', 'tools', 'artifacts.py')", "ROOT + '/llm-dlc/tools/artifacts.py'", "Path(ROOT, 'llm-dlc/tools', 'artifacts.py')",
                     "Path(__file__).parent.parent / 'llm-dlc/tools/doctor.py' if ROOT else ROOT / 'llm-dlc/tools/artifacts.py'"):
            with self.subTest(path):
                self.assertEqual(self.named(LOAD.format(path)), [[ARCHIVE], []])
        for path, there in (("Path(__file__).with_name('layout.py')", True), ("Path(__file__).parent / 'layout.py'", True), ("Path(__file__).parents[1] / 'jobs/layout.py'", False)):
            with self.subTest(path):
                self.assertEqual(self.named(LOAD.format(path)), [["verification/layout.py"] if there else [], []])
        helper = "def load(name, path):\n    spec = importlib.util.spec_from_file_location(name, path)\n    spec.loader.exec_module(importlib.util.module_from_spec(spec))\n"
        self.assertEqual(self.named(helper + "TOOLS = ROOT / 'llm-dlc/tools'\nload('a', TOOLS / 'artifacts.py')\n"), [[ARCHIVE], []])
        self.assertEqual(self.named(helper + "load('a', path=ROOT / 'factory/bundle.py')\n"), [["factory/bundle.py"], []])

    def test_the_other_ways_to_load_and_a_start(self):
        for code, hit in (("build = runpy.run_path(str(ROOT / 'factory/bundle.py'))['build']", True), ("runpy.run_path(str(ROOT / 'factory/bundle.py'), run_name='__main__')", False),
                          ("m = SourceFileLoader('b', str(ROOT / 'factory/bundle.py')).load_module()", True), ("exec(compile((ROOT / 'factory/bundle.py').read_text(), 'b', 'exec'), space)", True),
                          ("text = (ROOT / 'factory/bundle.py').read_bytes()\nexec(text, {})", True), ("exec('import x')", False), ("connection.exec('factory/bundle.py')", False),
                          ("exec(Path('factory/bundle.py').open('r').read())", True), ("exec(open('factory/bundle.py').read())", True), ("import io\nexec(io.open('factory/bundle.py').read())", True),
                          ("runpy.run_path ('factory/bundle.py')", True), ("from runpy import run_path as start\nstart('factory/bundle.py')", True),
                          ("runpy.run_path('/srv/work/factory/bundle.py')", True), ("runpy.run_path('/srv/work/build/orchestration/pairs/bundle.py')", False),
                          ("runpy.run_path(Path(__file__).parent / '../factory/bundle.py')", True), ("def start(path='factory/bundle.py'):\n    runpy.run_path(path)\nstart()", True),
                          ("path = 'factory/bundle.py'\npath = 'factory/other.py'\nrunpy.run_path(path)", False),
                          ("path = 'factory/other.py'\nif given:\n    path = 'factory/bundle.py'\nrunpy.run_path(path)", True),
                          ("import factory.bundle", False), ("start([python, ROOT / 'factory/bundle.py'])", False)):
            with self.subTest(code):
                self.assertEqual(self.named(code), [["factory/bundle.py"] if hit else [], []])

    def test_a_shared_helper_is_asked_for_what_the_other_modules_give_it(self):
        helper = "import importlib.util\ndef load(name, path):\n    spec = importlib.util.spec_from_file_location(name, path)\n    module = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(module)\n    return module\n"
        for call in ("from jobs import records\nrecords.load('b', ROOT / 'factory/bundle.py')", "from jobs.records import load\nload('b', path=ROOT / 'factory/bundle.py')"):
            with self.subTest(call):
                bad, good, unseen = loaders.asked({"jobs/records.py": helper, "jobs/other.py": "import json\njson.load(open('factory/bundle.py'))  # records\n", "verification/tool.py": call}, MOVED)
                self.assertEqual((bad, good, unseen), (["verification/tool.py line 2, through jobs/records.py line 3 (it loads factory/bundle.py by its file)"], [], []))

    def test_what_the_text_does_not_show_is_listed(self):
        bad, good, unseen = loaders.asked({"a.py": LOAD.format("given"), "b.py": LOAD.format("ROOT / 'tools' / name"), "c.py": LOAD.format("ROOT / name / 'layout.py'"),
                                           "test_a.py": LOAD.format("'factory/bundle.py'"), "verification/results/one/d.py": LOAD.format("'factory/bundle.py'"),
                                           "d.py": "import runpy\nrunpy.run_path(Path(os.getenv('source')))\n",
                                           "old.py": '"""Moved to x/y.py."""\n' + LOAD.format("'factory/bundle.py'")}, MOVED)
        self.assertEqual((unseen, good), (["a.py line 3", "b.py line 3", "d.py line 2"], []))
        self.assertEqual(bad, ["c.py line 3 (it loads verification/layout.py by its file, if it means this folder)"])


if __name__ == "__main__":
    unittest.main()
