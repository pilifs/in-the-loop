"""What a passing import doesn't show about a move. Part of `rehearse_move.py`, on its two copies.

An old name that forwards helps an import only. So ask the running programs for the files they watch, read as text what is read as text,
and look at every module that somebody starts."""
from __future__ import annotations

import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tokenize

from build.libs import layout
from factory.services import rehearse_consumers

FORWARD = '"""Moved to {path}. This file keeps the old name working."""\nimport sys\n\nfrom {package} import {name}\n\nsys.modules[__name__] = {name}\n'
# For a module with a start of its own. Under `python3 -m OLD.NAME` the plain form does nothing and exits zero. A file that is started by
# its path finds the checkout from here. The lines that hand out the module are those of the plain form, as the check of the callers
# (build/libs/operation_callers.py) reads them. So the start ends by itself. With the first line of a program it has 13 lines, the most that factory/test_borders.py allows.
STARTS = '''"""Moved to {path}. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[{depth}]))
    runpy.run_module("{package}.{name}", run_name="__main__", alter_sys=True)
    sys.exit()

from {package} import {name}

sys.modules[__name__] = {name}
'''
START = 'if __name__ == "__main__":'


def forward(old: str, new: str, code: str) -> str:
    """The text that stays at OLD for the module that is now at NEW."""
    package, _, name = new.removesuffix(".py").replace("/", ".").rpartition(".")
    text = (STARTS if f"\n{START}" in code else FORWARD).format(path=new, package=package, name=name, depth=old.count("/"))
    if old.startswith("llm-dlc/tools/"):
        # A bare import can start with only the old folder on sys.path. Preserve argv[0] for command usage.
        text = f'''"""Moved to {new}. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[{old.count("/")}])
if root not in sys.path:
    sys.path.insert(0, root)
'''
        if f"\n{START}" in code:
            text += f'''{START}
    import runpy
    runpy.run_module("{package}.{name}", run_name="__main__")
    sys.exit()
'''
        text += f"from {package} import {name}\nsys.modules[__name__] = {name}\n"
    return code.partition("\n")[0] + "\n" + text if code.startswith("#!") else text


def recounted(text: str, folders: int, deeper: int) -> str:
    """The text of a module that lies DEEPER folders further down. Where it counts from its own file to the root, it counts that many more.
    A count that starts from data, such as the folder of a run, stays. So does one inside text that the module writes or runs elsewhere."""
    starts, quoted = [0], []
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type in (tokenize.STRING, tokenize.FSTRING_MIDDLE):
            quoted.append((starts[token.start[0] - 1] + token.start[1], starts[token.end[0] - 1] + token.end[1]))
    return re.sub(rf"(\bPath\(__file__\)(?:\.\w+\(\))*\.parents\[){folders}\]",
                  lambda found: found[0] if any(a <= found.start() < b for a, b in quoted) else f"{found[1]}{folders + deeper}]", text)


def leave(root: Path, old: str, new: str) -> None:
    """Leave the old name of the module that is now at NEW. A program that is started by its path alone stays one there."""
    (root / old).write_text(forward(old, new, (root / new).read_text()))
    if os.access(root / new, os.X_OK):
        (root / old).chmod((root / new).stat().st_mode)


def lost(before: Path, after: Path, names: dict[str, str], held: list[str]) -> list[str]:
    """What a small copy of the tree lacks after a move: a module with an old name, and any other file that the copy had before, such as a
    declaration or a Node program. Pages and service files don't count. A copy took them only because it took the old folder whole."""
    beside = [layout.planned(path) for path in held if (before / path).is_file() and not path.endswith((".md", ".service", ".timer"))]
    return sorted(path for path in {*names.values(), *beside} if not (after / path).is_file())


def programs(here: Path, there: Path, paths: dict[str, str]) -> list[str]:
    """The files of THERE that can't be started by their path, although the code for them in HERE can. PATHS has the code of each."""
    return [path for path, code in paths.items() if os.access(here / code, os.X_OK)
            and not (os.access(there / path, os.X_OK) and (there / path).read_bytes().startswith(b"#!"))]


def borrowed(root: Path, tests: dict[str, str]) -> dict[str, str]:
    """The files in ROOT that name one of the moved TESTS, old place to new, with the text that they need. A test file leaves no old name behind,
    but other tests load its helpers."""
    found = {}
    for path in subprocess.check_output(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "--", "*.py"], text=True).splitlines() if tests else ():
        if not (root / path).is_file():
            continue
        text = before = (root / path).read_text()
        for old, new in ((old, new) for old, new in tests.items() if Path(old).stem in before):
            (here, name), (there, _) = (place.removesuffix(".py").replace("/", ".").rsplit(".", 1) for place in (old, new))
            text = re.sub(rf"(?<![\w./]){re.escape(old)}", new, re.sub(rf"(?<![\w.]){re.escape(here)}\.{name}\b", f"{there}.{name}", text))
            text = re.sub(rf"\bfrom {re.escape(here)} import (?={name}\b)", f"from {there} import ", text)
        if text != before:
            found[path] = text
    return found


# Loads a program as a start by its path does, with its own folder first. Of a block that only a start runs it keeps what sets the search path
# and the imports of Python's own modules, wherever the block stands. All else there is the program's work and is left out. Says which of
# Python's own names it asked for and would have got from that folder, also when something else stopped it.
SHADOWED = """
import ast, importlib.machinery, sys, types
code, folder, names, path = sys.argv[1], sys.argv[2], set(sys.argv[3].split()), sys.argv[4:]
sys.path[:1] = path
got = set()
class Asked:
    def find_spec(name, *rest):
        if name in names:
            spec = importlib.machinery.PathFinder.find_spec(name)
            if spec and spec.origin and spec.origin.startswith(folder + "/"): got.add(name)
sys.meta_path.insert(0, Asked)
for name in names: sys.modules.pop(name, None)
def loads(node):
    if isinstance(node, ast.Import): return all(one.name.partition(".")[0] in sys.stdlib_module_names for one in node.names)
    if isinstance(node, ast.ImportFrom): return not node.level and node.module.partition(".")[0] in sys.stdlib_module_names
    sets = [node.value.func.value] if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) else getattr(node, "targets", [])
    return bool(sets) and all(ast.unparse(one).partition("[")[0] == "sys.path" for one in sets)
tree = ast.parse(open(code, "rb").read())
for node in tree.body:
    if isinstance(node, ast.If) and any(isinstance(one, ast.Name) and one.id == "__name__" for one in ast.walk(node.test)):
        node.body, node.orelse = [one for one in node.body if loads(one)] or [ast.Pass()], []
ast.fix_missing_locations(tree)
main = sys.modules["__main__"] = types.ModuleType("__main__")
main.__file__, sys.argv = code, [code]
try: exec(compile(tree, code, "exec"), main.__dict__)
except BaseException: pass
print("\\nasked", *sorted(got))
"""


def shadowed(root: Path, files) -> dict[tuple[str, str], str]:
    """The programs in the folders of FILES that get a neighbour instead of one of Python's own modules when they are started by their path."""
    found = {}
    for folder in sorted({Path(path).parent.as_posix() for path in files}):
        here = root / folder
        hiding = {path.stem for path in here.glob("*.py")} | {path.parent.name for path in here.glob("*/__init__.py")}
        if not (hiding := hiding & sys.stdlib_module_names):
            continue
        for path in sorted(here.glob("*.py")):
            text = path.read_text()
            if START not in text:
                continue
            # An old name puts the checkout first and then runs the code at its new place. Its own folder stays on the path.
            leads = re.match(r'(?:#!.*\n)?"""Moved to (\S+\.py)\. ', text)
            code, search = (root / leads[1], [root, here]) if leads else (path, [here])
            if not code.is_file():
                continue
            done = subprocess.run([sys.executable, "-B", "-c", SHADOWED, code, here, " ".join(hiding), *search], cwd=root, capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL, timeout=60, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"ITL_UNDER_TEST": "1"})
            for name in done.stdout.rpartition("\nasked")[2].split():
                found[f"{folder}/{path.name}", name] = f"{folder}/{path.name} gets {folder}/{name} instead of Python's own {name}"
    return found


LISTED = """
from factory.base import own_code
from factory.briefs import brief_queue
from factory.operational import revision
from factory.services import writer_service
import pipeline
follower = set(revision._paths(local=True, briefing=True, pairs=True))
def under(path, folders): return any(path == folder or path.startswith(folder + "/") for folder in folders)
lists = {"the queue": lambda path: own_code.belongs(path, brief_queue.OWN_CODE), "the job runner": lambda path: own_code.belongs(path, pipeline.CODE_PARTS),
         "the writer service": lambda path: writer_service.source(path) and under(path, writer_service.FOLDERS),
         "the Pairs follower": lambda path: path in follower or path.endswith(".py") and path.rpartition("/")[0] in revision.FOLDERS}
say = [f"{who} watched {old} and would miss {new}" for who, watches in lists.items() for old, new in asked.items() if watches(old) and not watches(new)]
"""
RECORDS = """
import managed_recording
say = managed_recording.missing_tools(lambda path: (there / path).read_bytes() if (there / path).is_file() else b"")
"""
SNAPSHOT = """
from viewer_snapshot import snapshot_inventory
from unittest.mock import patch
read = Path.read_bytes
seen = set()
def observe(path):
    seen.add(path.resolve().relative_to(there).as_posix())
    return read(path)
with patch.object(Path, "read_bytes", observe):
    snapshot_inventory.readers_digest()
say = sorted(seen)
"""
CAPTURE = """
import os
from verification import capture
os.environ.pop("ITL_ORIGINALS_OFF", None)
os.environ["ITL_ARTIFACTS"] = str(there / "llm-dlc/tools/artifacts.py")
tool = capture.tool(there)
say = [] if callable(tool.Archive) and callable(tool.kick) and Path(tool.__file__) == there / asked else ["wrong archive module"]
"""
LOADS = """
import importlib
say = []
for name in asked:
    try:
        importlib.import_module(name)
    except ImportError as no:
        say.append(f"{name}: {no}")
"""
KEEP = """
from factory import ROOT
from factory.clients import harness_decision
say = harness_decision.freeze("codex", "claude-opus-5-6", "high", root=ROOT)
"""
KEPT = """
from factory import ROOT
from factory.clients import harness_decision
say = [f"{row['name']}: {row['reason']}" for row in harness_decision.recover(asked, ROOT)["gaps"]]
if harness_decision.freeze("codex", "claude-opus-5-6", "high", root=ROOT)["plan"] != asked["plan"]: say.append("a new plan is another one")
"""


def checks(ask, before, after, moved: dict[str, str], names: dict[str, str], borrowers=()) -> dict:
    """MOVED has every file, also those that leave no old name behind. NAMES has the old names and their code. BORROWERS load a moved test."""
    def said(question, asked=None, judge=lambda found: found):
        try:
            return judge(ask(after, after, question, asked)) or True
        except RuntimeError as exc:
            return str(exc).splitlines()[-1]

    silent = programs(after, after, {path: new for old, new in names.items() for path in (old, new)})
    silent += [old for old, new in names.items() if (after / new).is_file() and f"\n{START}" in (after / new).read_text() and START not in (after / old).read_text()]
    known = {(moved.get(path, path), name) for path, name in shadowed(Path(before), moved)}    # it was so before the move
    hidden = [text for (path, name), text in shadowed(Path(after), {*moved, *moved.values()}).items() if (moved.get(path, path), name) not in known]
    lacking = ask(before, before, RECORDS)
    prior = set(ask(before, before, SNAPSHOT))
    capture = {}
    if archive := moved.get("llm-dlc/tools/artifacts.py"):
        capture["the job runner loads the moved archive by file"] = said(CAPTURE, archive)
    return {
        **capture,
        "every running program still watches the files it watched": said(LISTED, moved),
        "a module that can be started still starts under its old name": silent or True,
        "a program that is started by its path still gets Python's own modules": hidden or True,
        "every list of changed paths judges a moved file as before": said(rehearse_consumers.JUDGED, moved),
        "the tests that load a moved test still load": said(LOADS, [path.removesuffix(".py").replace("/", ".") for path in borrowers]),
        "the recording check finds the same tools": said(RECORDS, judge=lambda found: sorted(set(found) - set(lacking))),
        "the viewer's snapshot reads the code and not its old name": said(SNAPSHOT, judge=lambda found: [
            f"the viewer's snapshot read {old} and now misses {new}" for old, new in moved.items() if old in prior and new not in found]),
        "a plan kept before the move can be worked out again, and a new one is the same": said(KEPT, ask(before, before, KEEP)),
    }
