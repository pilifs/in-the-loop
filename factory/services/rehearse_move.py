"""Rehearse the move of one folder to its planned place, in a disposable copy (restructure.md#before-a-move).

  python3 factory/services/rehearse_move.py factory/base [--rev REV] [--json]

It copies the tools of a commit, moves the folder there and leaves the old names behind as forwards. Then it asks the code
before the move and the code after it. It ends with what the moving commit has to edit by hand. Nothing outside the copy
changes, and the copy is deleted at the end.
"""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools")]

from factory.base import layout
from factory.base.places import scratch

# What the tools read of a checkout when they are imported or list their own code. No evidence, no examples, no records.
COPIED = (".gitignore", ".itl", "engine/python", "factory", "jobs", "lib/tools", "llm-dlc/tools", "llm-dlc/retired.md",
          "verification/capture.py", "verification/layout.py", "verification/pipeline.py")
RULES = "factory/deprecations"
FORWARD = '"""Moved to {path}. This file keeps the old name working."""\nimport sys\n\nfrom {package} import {name}\n\nsys.modules[__name__] = {name}\n'

# Each question runs in a process of its own, with the code of one copy and a checkout to look at.
LISTS = """
import subprocess
from factory.base import own_code
from factory.briefs import brief_queue
from factory.services import writer_service
import pipeline
class authority:
    root = there
    ref = staticmethod(lambda _: git("rev-parse", "HEAD").decode().strip())
    call = staticmethod(lambda *a: git(*a))
def git(*a): return subprocess.run(["git", "-C", str(there), *a], check=True, capture_output=True).stdout
actual, admitted = writer_service.code(authority)
say = dict(service=admitted, clean=actual == admitted, queue=pipeline.code_digest(there, own_code.files(there, brief_queue.OWN_CODE)),
           runner=pipeline.code_digest(there, own_code.files(there, pipeline.CODE_PARTS)))
"""
ADMIT = """
from factory.landing import writer_checks
from factory.landing.commit_writer import WriterError
import subprocess
class authority:
    root = there
    call = staticmethod(lambda *a: subprocess.run(["git", "-C", str(there), *a], check=True, capture_output=True).stdout)
old, new = asked
changed = authority.call("diff", "--name-only", "--no-renames", old, new).decode().split()
try:
    said = writer_checks._deprecations(authority, old, new, changed)
    # Without a report nothing was compared, which looks like an acceptance to whoever reads no further.
    say = dict(ok=True, rules=said["deprecations"]["rules"]) if said else dict(ok=False, why="no rule was checked")
except WriterError as exc: say = dict(ok=False, why=str(exc))
"""
NAMES = """
import importlib
say = {}
for old, new in asked:
    try: say[old] = importlib.import_module(old) is importlib.import_module(new)
    except Exception as exc: say[old] = f"{type(exc).__name__}: {exc}"
"""
BORDERS = """
from factory import borders
say = dict(wrong=sorted(borders.wrong(there)), known=sorted(borders.KNOWN), homeless=sorted(n for n, (area, _) in borders.modules(there).items() if area is None),
           areas={n: area for n, (area, _) in borders.modules(there).items()})
"""


def ask(code: Path, there: Path, question: str, asked=None):
    start = ("import json, sys\nfrom pathlib import Path\nthere, asked = Path(sys.argv[1]), json.loads(sys.argv[2])\n"
             "sys.path[:0] = [str(Path.cwd()), *(str(Path.cwd() / p) for p in ('llm-dlc/tools', 'jobs', 'lib/tools'))]\n")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"ITL_UNDER_TEST": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    said = subprocess.run([sys.executable, "-c", start + question + "\nprint(json.dumps(say))", str(there), json.dumps(asked)], cwd=code,
                          env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    if said.returncode:
        raise RuntimeError(said.stderr.strip()[-1500:])
    return json.loads(said.stdout.splitlines()[-1])


def git(root: Path, *args: str) -> str:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=Rehearsal", "-c", "user.email=rehearsal@example.invalid", *args],
                          check=True, capture_output=True, text=True, env=env).stdout.strip()


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def closed(root: Path) -> set[str]:
    """Modules that a rule keeps inside their folder. An old name for one, left outside the new folder, would open it again."""
    rules = [json.loads((root / path).read_text()) for path in git(root, "ls-files", RULES).splitlines()]
    return {path for rule in rules if rule["mode"] == "visibility" for path in rule["targets"].get("files", ())}


def by_hand(root: Path, folder: str) -> list[str]:
    """The tools that name a file of the folder in a string. A list of exact files doesn't follow a move by itself."""
    found = subprocess.run(["git", "-C", str(root), "grep", "-cE", f"""["']{folder}/""", "--", "*.py", ":!*/test_*"], capture_output=True, text=True)
    todo = [f"{path} ({count})" for path, _, count in (line.rpartition(":") for line in found.stdout.splitlines()) if path != "factory/base/layout.py"]
    if folder.count("/") != layout.PLANNED[folder].count("/"):    # a module that finds the checkout by counting folders finds another one
        deeper = subprocess.run(["git", "-C", str(root), "grep", "-lE", r"parents\[[0-9]+\]", "--", folder], capture_output=True, text=True)
        todo += [f"{path} (it counts the folders above it)" for path in deeper.stdout.splitlines()]
    return todo


def move(root: Path, folder: str, place: str) -> dict[str, str]:
    """Move the folder, with the rules where it holds their checker. Answers the old module names with the new ones."""
    names, dotted, inner = {}, (folder.replace("/", "."), place.replace("/", ".")), closed(root)
    (root / place).mkdir(parents=True)
    for path in sorted(p for p in git(root, "ls-files", folder).splitlines()):
        new = root / layout.planned(path)
        new.parent.mkdir(parents=True, exist_ok=True)
        (root / path).rename(new)
        inside = Path(path).relative_to(folder)
        if path.endswith(".py") and not inside.name.startswith("test_") and path not in inner:
            package = ".".join([dotted[1], *inside.parent.parts])
            if inside.name == "__init__.py":    # the package stays a package, or its modules would load twice
                (root / path).write_text(f'"""The old names of {place}."""\n')
            else:
                (root / path).write_text(FORWARD.format(path=layout.planned(path), package=package, name=inside.stem))
                names[".".join([dotted[0], *inside.with_suffix("").parts])] = f"{package}.{inside.stem}"
    if folder == "factory/base":
        for path in git(root, "ls-files", RULES).splitlines():
            new = root / layout.planned(path)
            new.parent.mkdir(parents=True, exist_ok=True)
            new.write_text((root / path).read_text().replace(folder + "/", place + "/").replace(dotted[0] + ".", dotted[1] + "."))
            (root / path).unlink()
    return names


def rehearse(folder: str, rev: str) -> dict:
    place = layout.PLANNED.get(folder)
    if not place or not folder.startswith(("factory/", "jobs")):
        raise ValueError(f"no whole-folder move of Python tools is planned for {folder}")
    with scratch("rehearse-move-") as tmp:
        before, after = Path(tmp) / "before", Path(tmp) / "after"
        before.mkdir()
        exported = subprocess.run(["git", "-C", str(ROOT), "archive", rev, *COPIED], check=True, capture_output=True).stdout
        with tarfile.open(fileobj=io.BytesIO(exported)) as tar:
            tar.extractall(before, filter="data")
        git(before, "init", "-q")
        base = commit(before, "Before")
        subprocess.run(["git", "clone", "-q", str(before), str(after)], check=True, capture_output=True)
        held = len(git(after, "ls-files", folder).splitlines())
        was = ask(before, before, BORDERS)
        areas, todo = was["areas"], by_hand(before, folder)
        names = move(after, folder, place)
        moved = commit(after, "Move")
        now = ask(after, after, BORDERS)
        (after / "factory/commands/rehearsed.py").write_text(f"from {(place if folder == 'factory/base' else 'factory/base').replace('/', '.')} import dependencies\n")
        misuse = commit(after, "Use an internal module")
        git(after, "reset", "-q", "--hard", moved)
        old, new = ask(before, after, LISTS), ask(after, after, LISTS)
        back = {new: old for old, new in names.items()}
        wrong = {tuple(back.get(name, name) for name in link) for link in now["wrong"]} - {tuple(link) for link in was["known"]}
        renamed = sum(folder.replace("/", ".") in name for link in was["known"] for name in link)
        if renamed:
            todo.append(f"factory/borders.py ({renamed} old names in KNOWN)")
        loaded = ask(after, after, NAMES, sorted(names.items()))
        first, second = ask(before, after, ADMIT, [base, moved]), ask(after, after, ADMIT, [moved, misuse])
        checks = {
            "every moved file is tracked": len(git(after, "ls-files", place).splitlines()) == held,
            "the old names load the moved modules": [f"{n}: {said}" for n, said in loaded.items() if said is not True] or True,
            "each module keeps its area": [f"{o}: {areas.get(o)} is now {now['areas'].get(n)}" for o, n in names.items() if areas.get(o) != now["areas"].get(n)]
            or now["homeless"] or True,
            "no new link breaks the order of the areas": sorted(wrong) or True,
            "the code before and after the move lists the same files": [k for k in old if old[k] != new[k] or not old["clean"]] or True,
            "admission accepts the move": first["ok"] or first["why"],
            "the next admission still refuses a closed module": not second["ok"] and "dependencies" in second["why"] or second,
        }
        return {"folder": folder, "place": place, "rev": rev, "files": held, "names": len(names), "ok": all(v is True for v in checks.values()),
                "checks": checks, "byHand": todo}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", help="a folder of today's layout that moves whole (factory/base/layout.py)")
    parser.add_argument("--rev", default="HEAD")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        said = rehearse(args.folder.rstrip("/"), args.rev)
    except (ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"the rehearsal could not be made: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(said, indent=1))
    else:
        print(f"{said['folder']} to {said['place']} · {said['files']} files, {said['names']} old names · {'ok' if said['ok'] else 'NOT READY'}")
        for name, answer in said["checks"].items():
            print(f"  {'ok  ' if answer is True else 'STOP'}  {name}" + ("" if answer is True else f": {answer if isinstance(answer, str) else json.dumps(answer)[:600]}"))
        if said["byHand"]:
            print("  The moving commit also edits: " + ", ".join(said["byHand"]))
    return 0 if said["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
