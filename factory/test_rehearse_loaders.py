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
        self.assertEqual(self.named(CAPTURE.replace("if path.exists():", "path = root / (forward(path) or path)\n    if path:")), [[], [ARCHIVE]])
        self.assertEqual(self.named(CAPTURE.replace("llm-dlc/tools/artifacts.py", MOVED[ARCHIVE])), [[], []])
        self.assertEqual(self.named(CAPTURE, moved={"factory/bundle.py": "b"}), [[], []])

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
                          ("import factory.bundle", False), ("start([python, ROOT / 'factory/bundle.py'])", False)):
            with self.subTest(code):
                self.assertEqual(self.named(code), [["factory/bundle.py"] if hit else [], []])

    def test_what_the_text_does_not_show_is_listed(self):
        bad, good, unseen = loaders.asked({"a.py": LOAD.format("given"), "b.py": LOAD.format("ROOT / 'tools' / name"), "c.py": LOAD.format("ROOT / name / 'layout.py'"),
                                           "test_a.py": LOAD.format("'factory/bundle.py'"), "verification/results/one/d.py": LOAD.format("'factory/bundle.py'"),
                                           "old.py": '"""Moved to x/y.py."""\n' + LOAD.format("'factory/bundle.py'")}, MOVED)
        self.assertEqual((unseen, good), (["a.py line 3", "b.py line 3"], []))
        self.assertEqual(bad, ["c.py line 3 (it loads verification/layout.py by its file, if it means this folder)"])


if __name__ == "__main__":
    unittest.main()
