"""Try the move of the active Pelican workflow or of the discovery reader, and compare what the commands say before and after it.

The files move with unchanged bytes. Studies, run records and pinned packets stay under loops/, and the old commands and imports
lead to the moved files. Nothing here calls a model, reads a private run or starts a test."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from factory.base import layout
from factory.base.git_pinned import GitPinned
from factory.base.places import scratch

PELICAN, DISCOVERY = "loops/pelican-swarm-benchmark", "loops/discovery"
# The modules behind the commands of the guide. None of them imports a study, and most studies import some of them.
COMMANDS = ("dialogue", "gallery", "issue", "meter", "panel", "pilot", "press", "press_history", "replay", "revisit", "serial_review", "studio",
            "workshop")
LIBRARIES = ("art", "packet", "production", "providers")
PAGES = ("ballot.html", "live_view.html", "revisit.html", "viewer.html")
TESTS = ("art", "dialogue", "gallery", "meter", "panel", "pelican", "press_history", "production", "replay", "serial_review")
MOVES = {
    PELICAN: (*(name + ".py" for name in (*COMMANDS, *LIBRARIES)), *PAGES, *(f"test_{name}.py" for name in TESTS)),
    DISCOVERY: ("review.py", "review.js", "review.html.in", "test_discovery.py"),
}
COPIED = ("loops", "projects", "engine/python", "core/engine/python", ".itl")
# No search path names the new folder, as its name can't be a package. So the old file loads the new one by its path.
FORWARD = '''"""Moved to {path}. This file keeps the old name working."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

new = Path(__file__).resolve().parents[2] / "{path}"
if __name__ == "__main__":
    import runpy
    runpy.run_path(str(new), run_name="__main__")
else:
    spec = spec_from_file_location(__name__, new)
    sys.modules[__name__] = module = module_from_spec(spec)
    spec.loader.exec_module(module)
'''

# What each module is when everything in the old folder is imported in one process, and each page as the reader serves it.
LOADED = """
import hashlib, importlib, json, pathlib, sys
here, folder = pathlib.Path.cwd(), sys.argv[1]
sys.path.insert(0, folder)
names = sorted(p.stem for p in pathlib.Path(folder).glob("*.py") if not p.name.startswith("test_"))
if sys.argv[2] == "back":
    names.reverse()
found = {}
for name in names:
    module = importlib.import_module(name)
    file = pathlib.Path(module.__file__).resolve()
    found[name] = [file.name, hashlib.sha256(file.read_bytes()).hexdigest(), module is sys.modules[name]]
files = [str(getattr(m, "__file__", None)) for m in list(sys.modules.values())]
twice = sorted({f for f in files if f.startswith(str(here)) and "/engine/" not in f and files.count(f) > 1})
pages = {}
if "replay" in found:
    for page in sorted(p.name for top in (folder, sys.argv[3]) for p in pathlib.Path(top).glob("*.html")):
        pages[page] = hashlib.sha256(sys.modules["replay"]._template(page).encode()).hexdigest()
    sys.path.insert(0, "loops/java-formal-verification")
    import pool_trial
    pages["adapter of the Pool trial"] = sorted(pool_trial.live_providers().STOP_ERRORS)
print(json.dumps([found, twice, pages]))
"""


def _tree(pin, root):
    """The parts of a revision that the commands read, without its history."""
    there = [path for path in COPIED if pin.list_paths(path)]
    packed = subprocess.run(["git", "-C", str(pin.repo_root), "archive", pin.sha, *there], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
        tar.extractall(root, filter="data")


def move(root, folder):
    """Move the files of FOLDER in a checkout and leave the old names. Only for a disposable copy or the moving change itself."""
    for name in MOVES[folder]:
        old, new = root / folder / name, root / layout.planned(f"{folder}/{name}")
        if new.exists() or new.is_symlink():
            raise ValueError(f"already occupied: {new.relative_to(root)}")
        new.parent.mkdir(parents=True, exist_ok=True)
        old.rename(new)
        if name.endswith(".py") and not name.startswith("test_"):
            old.write_text(FORWARD.format(path=new.relative_to(root).as_posix()))


def _ask(root, *args):
    done = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=root, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                          env={**os.environ, "PYTHONPATH": str(root / "engine/python")})    # as the guide starts the studio
    return [done.returncode, *(text.replace(str(root), "") for text in (done.stdout, done.stderr))]


def _files(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()}


def _report(root, script, out):
    """A scripted studio with its editorial decisions. Everything but the time it took."""
    said = _ask(root, script, "--seed", 17, "--out", out)
    if said[0]:
        raise ValueError(f"{script}: {said[2][-300:]}")
    report = json.loads((out / "results.json").read_bytes())
    return {key: value for key, value in report.items() if not key.endswith(("_seconds", "_ms", "_kib"))}


def _pelican(before, after, tmp, new):
    old_dir, checks = PELICAN, {}
    for name in COMMANDS:
        was = _ask(before, f"{old_dir}/{name}.py", "--help")
        checks.setdefault("the help of every command", []).extend(
            f"{folder}/{name}.py" for folder in (old_dir, new) if _ask(after, f"{folder}/{name}.py", "--help") != was)
    for plan in (("--profile", "mixed", "--size", 1000), ("--size", 10)):
        was = _ask(before, f"{old_dir}/press.py", "plan", *plan)
        checks.setdefault("the planned production", [] if was[0] == 0 else ["the plan before the move failed"]).extend(
            folder for folder in (old_dir, new) if _ask(after, f"{folder}/press.py", "plan", *plan) != was)
    reports = {label: _report(root, f"{folder}/dialogue.py", tmp / label)
               for label, root, folder in (("before", before, old_dir), ("old", after, old_dir), ("new", after, new))}
    checks["the scripted decisions"] = [label for label in ("old", "new") if reports[label] != reports["before"]]
    # Each layout recounts the report that the other one saved.
    for label, check in (("before", "a report from before the move, recounted by both layouts"), ("new", "a report from after it, recounted by both")):
        saved = tmp / label / "results.json"
        asked = ("--ballots", saved, "--pin", hashlib.sha256(saved.read_bytes()).hexdigest())
        here, there = _ask(before, f"{old_dir}/dialogue.py", *asked), _ask(after, f"{new}/dialogue.py", *asked)
        checks[check] = here == there and here[0] == 0 or f"{here[2][-300:]} | {there[2][-300:]}"
    return {name: answer if isinstance(answer, (bool, str)) else not answer or answer for name, answer in checks.items()}


def _discovery(before, after, tmp, new):
    checks, pages = {}, []
    for label, root, folder in (("before", before, DISCOVERY), ("old", after, DISCOVERY), ("new", after, new)):
        page = tmp / f"{label}.html"
        said = _ask(root, f"{folder}/review.py", "--browse", page)
        pages.append([said[0], said[1].replace(page.as_uri(), ""), said[2], page.read_text() if page.is_file() else ""])
    checks["both project examples and their page"] = pages[0] == pages[1] == pages[2] and pages[0][0] == 0 and bool(pages[0][3]) or pages[0][2][-300:]
    return checks


def rehearse(repo, folder, rev, before_rev=None):
    """Try the move on a revision before it, or check the moving commit itself against its parent or BEFORE_REV."""
    new, selected = layout.planned(folder), GitPinned(repo, rev)
    first = f"{new}/{MOVES[folder][0]}"
    moved = bool(selected.list_paths(first))
    if before_rev and not moved:
        raise ValueError("--before needs a revision that contains the move")
    base = GitPinned(repo, before_rev or selected.sha + "^") if moved else selected
    if base.list_paths(first):
        raise ValueError("select the moving commit itself or give its unmoved base with --before")
    with scratch("rehearse-projects-") as tmp:
        tmp = Path(tmp).resolve()
        before, after, out = tmp / "before", tmp / "after", tmp / "out"
        out.mkdir()
        for root, pin in ((before, base), (after, selected)):
            root.mkdir()
            _tree(pin, root)
        if not moved:
            move(after, folder)
        was, now, there = _files(before / folder), _files(after / folder), _files(after / new)
        guides = {"README.md", "live-view.md"}    # a guide says where things are, so it may change
        checks = {
            "unchanged bytes": [name for name in MOVES[folder] if there.get(name) != was[name]] or True,
            "everything else stays": [name for name in was if name not in MOVES[folder] and name not in guides and now.get(name) != was[name]] or True,
        }
        loads = [json.loads(said[1]) if not said[0] else said[2][-600:] for said in (
            _ask(root, "-c", LOADED, folder, way, new) for root, way in ((before, "on"), (after, "on"), (after, "back")))]
        checks["one module for each file, and the same source in every receipt"] = (
            loads[0] == loads[1] == loads[2] and not loads[0][1] or [x if isinstance(x, str) else x[1] for x in loads])
        checks.update((_pelican if folder == PELICAN else _discovery)(before, after, out, new))
    return dict(folder=folder, place=new, rev=selected.sha, base=base.sha, candidate=moved, files=len(MOVES[folder]),
                names=sum(n.endswith(".py") and not n.startswith("test_") for n in MOVES[folder]), checks=checks,
                ok=all(answer is True for answer in checks.values()), byHand=["loops/check.sh", f"{folder}/README.md", f"{new}/README.md"])
