"""Rehearse the move of one folder to its planned place, in a disposable copy (restructure.md#before-a-move).

  python3 factory/services/rehearse_move.py factory/deprecations [--rev REV] [--json]
  python3 factory/services/rehearse_move.py factory/commands [--rev REV] [--json]
  python3 factory/services/rehearse_move.py factory/base [--rev REV] [--json]
  python3 factory/services/rehearse_move.py planning/briefs|planning/intake [--rev REV] [--json]
  python3 factory/services/rehearse_move.py FOLDER:PLACE [--rev REV] [--json]
  python3 factory/services/rehearse_move.py briefs [--rev REV] [--json]
  python3 factory/services/rehearse_move.py engine [--rev REV] [--json]
  python3 factory/services/rehearse_move.py loops/pelican-swarm-benchmark[/runs] --rev REV [--before BASE] [--json]
  python3 factory/services/rehearse_move.py loops --rev REV [--before BASE] [--json]

For the Pelican reader, use the pre-move revision to try today's host on relocated sources,
or the moving commit to check both launchers. For a series supply its unmoved base with --before.
Use only trusted local revisions.
For loops, move only the shared review files. Compare both projects with the prior host,
including a Pelican call from before the adapter move. No live queue is needed.
For engine, compare Cargo metadata, discovery, literal inputs and release routes without compiling. Then ask the host's
Python readers, with the code of that revision.
Use a pre-move commit to simulate the move, or the moving commit to check it against its first parent.
FOLDER:PLACE takes the files that one place of a split folder gets, as factory/rules:build/landing/rules.
For planning/briefs and planning/intake, move only the files of factory/briefs that the table sends there.
For briefs, move no file. Try the cutover of the inbox and of new definitions, and the way back, on a made-up checkout.
For factory/deprecations, compare policy bytes and decisions on the same caller changes.
For factory/commands, compare registrations, launchers, a stand-in selection and interrupted calls.
For lib/tools, try the launchers in scratch or check the actual moving commit.
Start a made-up test, its child and the help of every launcher.
For factory/base, try the move with the rules retargeted in place or compare the actual moving
revision with its parent. Check startup, a small copy, both import orders and both checkers.
For Python, it copies the tools of a commit, moves the folder there and leaves the old names behind as forwards. Then it asks the code
before the move and the code after it. It ends with what the moving commit has to edit by hand. Nothing outside the copy
changes, and the copy is deleted at the end.
"""
from __future__ import annotations

import os
import sys
if __name__ == "__main__":    # its own folder comes first on the path, and in build/commands a neighbour is called like Python's own queue
    sys.path[:] = [folder for folder in sys.path if os.path.realpath(folder) != os.path.dirname(os.path.realpath(__file__))]

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "llm-dlc/tools")]

from factory import copies, dispatch_bundle
from factory.base import area_map, layout
from factory.base.places import scratch
from factory.base.refs import LINE
from factory.services import rehearse_checks, rehearse_commands, rehearse_consumers, rehearse_loaders, rehearse_readers, rehearse_rules

# What the tools read of a checkout when they are imported or list their own code. No evidence, no examples, no records.
# A path that a revision lacks is left out.
COPIED = (".gitignore", ".itl", "engine/README.md", "engine/python", "core/engine/README.md", "core/engine/python", "factory", "jobs", "lib/tools", "llm-dlc/tools", "llm-dlc/retired.md",
          "loops/plugin_review.py", "loops/review_cases.py", "loops/run_html.py", "loops/run_review.py",
          "projects/README.md", "projects/plugin_review.py", "projects/review_cases.py", "projects/run_html.py", "projects/run_review.py",
          "verification/capture.py", "verification/layout.py", "verification/pipeline.py",
          *layout.BUILD_ENTRIES, "build/libs", "build/checks", "build/commands", "build/jobs", *copies.PARTS, *copies.RUNTIME_FILES, "core/engine/work", "engine/work",
          "llm-dlc/site/policy.json", "planning/briefs", "planning/intake",
          "projects/java-proof-workflow/workloads")
RULES = rehearse_rules.OLD
CATALOG = ".itl/plugins.toml"
# A file that only the commit that moves the folder brings to its new place. A part of a split folder has its rows for that.
MARKERS = {"factory/base": "deprecation.py", rehearse_checks.OLD: "test_costs.py", rehearse_commands.OLD: "catalog.py", RULES: "doc-links-short-name.json",
           "factory/campaign_evidence": "audit.py", "factory/campaign_rehearsal": "scenarios.py", "factory/clients": "agent_client.py", "factory/landing": "commit_writer.py", "factory/operational": "revision.py"}
FORWARD = rehearse_readers.FORWARD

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
say["unwatched"] = [path for path in ("build/__init__.py", "build/__main__.py")
                    if path not in writer_service.FOLDERS or
                    not all(own_code.belongs(path, parts) for parts in (brief_queue.OWN_CODE, pipeline.CODE_PARTS))]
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
    try:
        one, two = importlib.import_module(old), importlib.import_module(new)
        say[old] = one is two or ("loads twice, by its bare name and as " + new if one.__file__ == two.__file__ else f"loads {one.__file__}")
    except Exception as exc: say[old] = f"{type(exc).__name__}: {exc}"
"""
START = """
import importlib, sys
from pathlib import Path
import re
root, entry, other = map(Path, sys.argv[1:])
sys.path[:0] = [str(entry), str(other)]
if entry == root / 'lib/tools':
    import cost_observations  # adds jobs, whose shim supplies factory
from factory import ROOT
from factory.base import refs
assert ROOT == root
assert refs is importlib.import_module('build.libs.refs')
assert Path(refs.__file__) == root / 'build/libs/refs.py'
assert importlib.import_module('build').ROOT == ROOT
"""
BORDERS = """
from factory import borders
areas = {name: area for name, (area, _) in borders.modules(there).items()}
listed = {name for names in borders.AREAS.values() for name in names.split()}
say = dict(wrong=sorted(borders.wrong(there)), known=sorted(borders.KNOWN), homeless=sorted(n for n, area in areas.items() if area is None),
           areas=areas, missing=sorted(listed - areas.keys()))
"""
# ASKED gives every module, the ones that move and all that planning gets. What it uses elsewhere stays a dependency on the host.
USES = """
from factory import borders
say = {}
for user, used in borders.links(there):
    if user in asked[1] and used in asked[0] and used not in asked[2] and not borders.modules(there)[used][0] == "base":
        say.setdefault(user, []).append(used)
say = {user: sorted(set(used)) for user, used in sorted(say.items())}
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


def export(repo: Path, rev: str, into: Path) -> None:
    """The tools of a revision, without its history."""
    there = git(repo, "ls-tree", "--name-only", rev, "--", *COPIED).splitlines()
    exported = subprocess.run(["git", "-C", str(repo), "archive", rev, *there], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(exported)) as tar:
        tar.extractall(into, filter="data")


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def closed(root: Path) -> set[str]:
    """Modules that a rule keeps inside their folder. An old name for one, left outside the new folder, would open it again."""
    homes = [p for p in layout.places(RULES) if (root / p).is_dir()]
    if len(homes) > 1:
        raise ValueError("two rule folders")
    rules = [json.loads((root / path).read_text()) for home in homes for path in git(root, "ls-files", home).splitlines()]
    return {path for rule in rules if rule["mode"] == "visibility" for path in rule["targets"].get("files", ())}


def by_hand(root: Path, folder: str, part: list[str] | None = None) -> list[str]:
    """The tools that name a file of the folder in a string. A list of exact files doesn't follow a move by itself.
    PART gives the files if only some of them move."""
    names = f"({'|'.join(Path(path).name.replace('.', '[.]') for path in part)})" if part else ""
    found = subprocess.run(["git", "-C", str(root), "grep", "-cE", f"""["']{folder}/{names}""", "--", "*.py", ":!*/test_*"], capture_output=True, text=True)
    todo = [f"{path} ({count})" for path, _, count in (line.rpartition(":") for line in found.stdout.splitlines()) if path != "factory/base/layout.py"]
    if deeper := [path for path in part or git(root, "ls-files", folder).splitlines() if (layout.planned(path) or path).count("/") != path.count("/")]:
        # A module that finds the checkout by counting folders finds another one. `move` does the plain case, where it counts to the root.
        deeper = subprocess.run(["git", "-C", str(root), "grep", "-lE", r"parents\[[0-9]+\]", "--", *deeper], capture_output=True, text=True)
        todo += [f"{path} (it counts the folders above it)" for path in deeper.stdout.splitlines()]
    return todo


def taken(root: Path, rev: str, name: str) -> list[str]:
    """Live tools that import another module by the bare name of the new root folder. Once one is loaded, Python finds
    nothing below that folder in the same process. Records and saved experiments are never run beside the moved code."""
    found = subprocess.run(["git", "-C", str(root), "grep", "-E", rf"^\s*(import {name}(\s|,|$)|from {name} import)", rev, "--", "*.py",
                            ":!verification", ":!lib/benchmark"], capture_output=True, text=True)
    if found.returncode not in (0, 1):
        raise ValueError(f"cannot check imports of {name} at {rev}")
    return sorted({path for row in found.stdout.splitlines() for path, _, text in [row.partition(":")[2].partition(":")]
                   if (path, text) != ("factory/__init__.py", "from build import ROOT")})


def name_of(path: str) -> str:
    """How borders calls the module of a file. A flat folder's modules go by their bare names."""
    folder, _, stem = path.removesuffix(".py").rpartition("/")
    return area_map.module(folder, stem)


def chosen(root: Path, folder: str, place: str) -> list[str]:
    """The tracked files of the folder that go to this place. A folder that is split moves one place at a time. Of factory itself
    only the files that lie directly in it: each folder below moves by itself and can go to the same place."""
    return [path for path in git(root, "ls-files", folder).splitlines() if (layout.planned(path) or "").startswith(place + "/")
            and (folder != "factory" or path.count("/") == 1)]


def tests_in(files) -> dict[str, str]:
    """The moved test files with their new places."""
    return {path: layout.planned(path) for path in files if path.endswith(".py") and Path(path).name.startswith("test_")}


def declared(root: Path, folder: str, catalog: str) -> list[str]:
    """The files of FOLDER that the catalog of plugins names and that are at their planned place in ROOT."""
    return sorted({path for path in re.findall(r'"([^"]+)"', catalog) if path.startswith(folder + "/") and (at := layout.planned(path)) and (root / at).is_file()})


def move(root: Path, folder: str, place: str) -> dict[str, str]:
    """Return each old name left behind with its new file. Only edit the disposable tree."""
    names, dotted, inner = {}, (folder.replace("/", "."), place.replace("/", ".")), closed(root)
    if (root / place).resolve() != root / place:
        raise ValueError(f"indirect destination: {place}")
    (root / place).mkdir(parents=True, exist_ok=True)
    if folder == rehearse_commands.OLD:
        return rehearse_commands.move(root, sorted(chosen(root, folder, place)), FORWARD)
    files = sorted(chosen(root, folder, place))
    for path in files:
        new = root / layout.planned(path)
        if new.resolve() != new or new.exists() or new.is_symlink():
            raise ValueError(f"already occupied: {new.relative_to(root)}")
        new.parent.mkdir(parents=True, exist_ok=True)
        (root / path).rename(new)
        if path.endswith(".py") and (deeper := layout.planned(path).count("/") - path.count("/")):    # it finds the checkout by counting folders
            new.write_text(rehearse_readers.recounted(new.read_text(), path.count("/"), deeper))
        inside = Path(path).relative_to(folder)
        if folder == rehearse_checks.OLD:
            if text := rehearse_checks.left(path, new.read_text() if path.endswith(".py") else ""):
                (root / path).write_text(text)
                (root / path).chmod(new.stat().st_mode)    # an old command line can start the file itself
                names[path] = layout.planned(path)
        elif path.endswith(".py") and not inside.name.startswith("test_") and path not in inner:
            package = ".".join([dotted[1], *inside.parent.parts])
            if inside.name == "__init__.py":    # the package stays a package, or its modules would load twice
                (root / path).write_text(f'"""The old names of {place}."""\n')
            else:
                rehearse_readers.leave(root, path, layout.planned(path))
                names[path] = layout.planned(path)
    for path, text in rehearse_readers.borrowed(root, tests_in(files)).items():
        (root / path).write_text(text)
    catalog = root / CATALOG
    if catalog.is_file():    # it names the declarations of the providers by path, and a declaration leaves no old name behind
        text = catalog.read_text()
        for path in declared(root, folder, text):
            text = text.replace(f'"{path}"', f'"{layout.planned(path)}"')
        catalog.write_text(text)
    if place.startswith("planning/"):    # a part of a package gets its own. The root folder holds data and needs none
        (root / place / "__init__.py").write_text(f'"""Moved here from {folder}, which keeps the old names (restructure.md#planning)."""\n')
    if place.startswith("build/") and place not in area_map.BARE:    # an import runs the initializer of every package on the way
        for package in [root / place, *(root / place).parents][:place.count("/")]:
            if not (package / "__init__.py").exists():
                (package / "__init__.py").write_text(f'"""{package.relative_to(root).as_posix()} (restructure.md#build)."""\n')
    if place.startswith("build/"):    # it comes with the first package there, and every later one relies on it
        init = root / "build/__init__.py"
        if init.is_symlink():
            raise ValueError("indirect build initializer")
        if not init.exists():
            init.write_text("from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n")
    if folder == "factory/base":
        old = root / "factory/__init__.py"
        old.write_text(old.read_text().replace("ROOT = Path(__file__).resolve().parents[1]", "from build import ROOT"))
        for path in git(root, "ls-files", RULES).splitlines():
            rule = root / path
            rule.write_text(rule.read_text().replace(folder + "/", place + "/").replace(dotted[0] + ".", dotted[1] + "."))
    return names


def startup(after, scratch_root):
    """Run without the checkout on the initial search path, with a competing build package."""
    own = Path(tempfile.mkdtemp(prefix="startup-", dir=scratch_root))    # other questions make a small copy there too
    other = own / "unrelated"
    (other / "build").mkdir(parents=True)
    (other / "build/__init__.py").write_text("raise ImportError('wrong build package')\n")
    small = own / "small"
    for folder in ("jobs", "llm-dlc/tools"):
        (small / folder).mkdir(parents=True)
    ask(after, small, "from factory import copies\ncopies.bring(there)\nsay = True")
    failures = []
    for root, entry in ((after, "jobs"), (after, "llm-dlc/tools"), (after, "lib/tools"),
                        (small, "jobs"), (small, "llm-dlc/tools")):
        child = subprocess.run([sys.executable, "-ISB", "-c", START, root, root / entry, other],
                               cwd=other, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10)
        if child.returncode:
            failures.append(f"{root.name}/{entry}: {child.stderr.strip().splitlines()[-1:]}")
    return failures or True


def base_trials(root, folder, tip):
    """Two changes from the same admitted tree, using its checker and rules in isolation."""
    module = folder.replace("/", ".")
    caller = root / "factory/commands/rehearsed.py"
    if caller.exists():
        raise ValueError("rehearsal caller already exists")
    caller.write_text(f"from {module} import dependencies\n")
    bad = commit(root, "Use an internal module")
    caller.write_text(f"from {module} import refs\n")
    repaired = commit(root, "Use the public module instead")
    git(root, "reset", "-q", "--hard", tip)
    return bad, repaired


def rehearse(folder: str, rev: str, before_rev: str | None = None) -> dict:
    if folder == "loops":
        from factory.services import rehearse_review
        return rehearse_review.shared(ROOT, rev, before_rev)
    if folder == "loops/pelican-swarm-benchmark/runs":
        from factory.services import rehearse_review
        return rehearse_review.rehearse(ROOT, rev, before_rev)
    if folder in ("loops/pelican-swarm-benchmark", "loops/discovery"):
        from factory.services import rehearse_projects
        return rehearse_projects.rehearse(ROOT, folder, rev, before_rev)
    if folder == "projects/java-proof-workflow/workloads":
        from factory.services import rehearse_workloads
        return rehearse_workloads.rehearse(ROOT, rev, before_rev)
    if folder == "jobs":
        from factory.services import rehearse_runner
        return rehearse_runner.rehearse(ROOT, rev, before_rev)
    if before_rev:
        raise ValueError("--before is only for moves to projects/")
    if folder == "briefs":
        from factory.services import rehearse_planning
        return rehearse_planning.rehearse(ROOT, rev)
    if folder == "engine":
        from factory.services import rehearse_engine, rehearse_engine_host
        said = rehearse_engine.rehearse(ROOT, rev)
        host, names = rehearse_engine_host.rehearse(ROOT, said["base"], said["rev"])
        said["checks"].update(host)
        return {**said, "names": names, "ok": all(answer is True for answer in said["checks"].values())}
    place = layout.PLANNED.get(folder)
    if folder in ("planning/briefs", "planning/intake"):
        folder, place = "factory/briefs", folder
    if ":" in folder:    # one place of a folder that is split
        folder, _, place = folder.partition(":")
        if not any(old.rpartition("/")[0] == folder and new.rpartition("/")[0] == place for old, new in layout.PLANNED.items()):
            raise ValueError(f"no file of {folder} is planned for {place}")
    factory = f"{folder}/".startswith("factory/")    # a folder below it, or the files that lie directly in it
    if not place or folder.endswith(".py") or folder not in ("lib/tools", "llm-dlc/tools") and not factory:
        raise ValueError(f"no whole-folder move of Python tools is planned for {folder}")
    with scratch("rehearse-move-") as tmp:
        before, after = Path(tmp) / "before", Path(tmp) / "after"
        rev = git(ROOT, "rev-parse", "--verify", rev + "^{commit}")
        marker = MARKERS.get(folder) or next((new.rpartition("/")[2] for old, new in layout.PLANNED.items()
                                              if (old.rpartition("/")[0], new.rpartition("/")[0]) == (folder, place) and new.endswith(".py")), None)
        candidate = bool(marker and git(ROOT, "ls-tree", rev, "--", f"{place}/{marker}"))
        prior = git(ROOT, "rev-parse", rev + "^") if candidate else rev
        if candidate and git(ROOT, "ls-tree", prior, "--", f"{place}/{marker}"):
            raise ValueError(f"select the commit that moves {folder}")
        export(ROOT, prior, before)
        git(before, "init", "-q")
        base = commit(before, "Before")
        held = chosen(before, folder, place)
        if not held:
            raise ValueError(f"no tracked files in {folder} at {rev}")
        was = ask(before, before, BORDERS)
        todo = by_hand(before, folder, held if folder in layout.SPLIT or folder == "factory" else None)
        git(before, "clone", "-q", *(["--no-checkout"] if candidate else []), str(before), str(after))
        if candidate:
            export(ROOT, rev, after)
            if folder == rehearse_checks.OLD:
                names = {path: layout.planned(path) for path in held if rehearse_checks.left(path)}
            else:
                private = closed(before)
                names = {path: layout.planned(path) for path in held if path.endswith(".py") and path not in private
                         and Path(path).name != "__init__.py" and not Path(path).name.startswith("test_")}
        else:
            names = move(after, folder, place)
        moved = commit(after, "Move")
        checker = "build.libs" if (after / "build/libs/dependencies.py").is_file() else "factory.base"
        if folder == "factory/base":
            old_misuse, old_repair = base_trials(before, folder, base)
            misuse, allowed = base_trials(after, place, moved)
        else:
            caller = after / "factory/commands/rehearsed.py"
            caller.write_text(f"from {checker} import dependencies\n")
            misuse = commit(after, "Use an internal module")
            git(after, "reset", "-q", "--hard", moved)

        def answered(question):
            """A moved tool that doesn't even start is an answer too, and the other questions still get theirs."""
            try:
                return ask(*question)
            except RuntimeError as exc:
                return str(exc).splitlines()[-1]

        def check(said, judge):
            return said if isinstance(said, str) else judge(said) or True

        loads = sorted((name_of(old), new.removesuffix(".py").replace("/", ".")) for old, new in names.items())
        with ThreadPoolExecutor(3) as pool:    # each is a process of its own and only reads
            now, old, new, loaded, first, second = pool.map(answered, (
                (after, after, BORDERS), (before, after, LISTS), (after, after, LISTS), (after, after, NAMES, loads),
                (before, after, ADMIT, [base, moved]), (after, after, ADMIT, [moved, misuse])))
        back, known = {name_of(new): name_of(old) for old, new in names.items()}, {tuple(link) for link in was["known"]}
        root_name = place.partition("/")[0]
        tracked = set(git(after, "ls-files", place).splitlines())
        checks = {
            "every moved file is tracked": all(layout.planned(path) in tracked for path in held),
            f"no other module is called {root_name}": taken(ROOT, rev, root_name) or True,
            "the old names load the moved modules": check(loaded, lambda said: [f"{name}: {ok}" for name, ok in said.items() if ok is not True]),
            "each module keeps its area": check(now, lambda said: said["homeless"] or [
                f"{b}: {was['areas'].get(b)} is now {said['areas'].get(a)}" for a, b in back.items() if was["areas"].get(b) != said["areas"].get(a)]),
            # A sparse export may omit unrelated modules. Flag entries that this move left without code.
            "no old area entry lost its implementation": check(now, lambda said: sorted(was["areas"].keys() & set(said["missing"]))),
            "no new link breaks the order of the areas": check(now, lambda said: sorted(
                {tuple(back.get(name, name) for name in link) for link in said["wrong"]} - known)),
            "the code before and after the move lists the same files": old if isinstance(old, str) else check(new, lambda said: [
                part for part in old if old[part] != said[part] or not old["clean"]]),
            "admission accepts the move": check(first, lambda said: not said["ok"] and said["why"]),
            "the next admission still refuses a closed module": check(second, lambda said: (said["ok"] or "dependencies" not in said["why"]) and said),
        }
        if folder == rehearse_checks.OLD:
            checks.update(rehearse_checks.checks(ask, before, after, [Path(path).stem for path in names]))
            todo = [*rehearse_checks.by_hand(ROOT, rev, held, names), "lib/tests/costs.json (the tests' new places, by estimate)"]
        if folder == rehearse_commands.OLD:
            checks["the catalogue is tracked"] = f"{place}/catalog.py" in tracked
            checks.update(rehearse_commands.checks(ask, before, after, sorted(Path(path).stem for path in names)))
            todo += ["factory/__main__.py", "build/__main__.py", "build/commands/catalog.py"]
        if folder == RULES:
            checks.update(rehearse_rules.checks(before, after, base, moved))
        if factory:
            from factory.operational import revision
            from factory.services import rehearse_engine_host as host
            # The folder's modules that the services and the bundle use today, by their old names.
            git(after, "update-ref", LINE, moved)
            used = [path for path in names if path in revision._paths(local=True, briefing=True, pairs=True) or Path(path).parent.as_posix() in revision.FOLDERS]
            carried = [path for path in names if path.removesuffix(".py") in dispatch_bundle.MODULES]

            def loaded_from(paths):
                return {path.removesuffix(".py").replace("/", "."): names[path] for path in paths}

            checks.update(host.answers(after, host.services(
                after, "after", loads=loaded_from(used),
                watched=["build/__init__.py", f"{place}/__init__.py", *[at for path in used for at in (path, names[path])][:12]] if used
                else [next(path for path in reversed(layout.places("factory/base/refs.py")) if (after / path).is_file())],    # it lists none of them
                bundled=loaded_from(carried),
                problem=next(path for path in reversed(layout.places("factory/base/problem.py")) if (after / path).is_file()))))
        if folder == "factory/base":
            for side, answer in (("old", old), ("new", new)):
                checks[f"the {side} service lists cover both build entry points"] = check(answer, lambda said: said["unwatched"])
            reverse = answered((after, after, NAMES, [(new, old) for old, new in loads]))
            checks["the moved modules load first too"] = check(reverse, lambda said: [k for k, ok in said.items() if ok is not True])
            checks["tool folders and small copies start locally"] = startup(after, Path(tmp))
            checks["rules stay in place"] = git(before, "ls-files", RULES) == git(after, "ls-files", RULES)
            private = {path for path in closed(before) if path.startswith(folder + "/")}
            checks["internal modules have no aliases"] = bool(private) and not any((after / path).exists() for path in private)
            forbidden = answered((before, before, ADMIT, [base, old_misuse]))
            checks["the original checker refuses a closed module"] = check(
                forbidden, lambda said: (said["ok"] or "dependencies" not in said["why"]) and said)
            for side, tree, bad, repair in (("original", before, old_misuse, old_repair), ("moved", after, misuse, allowed)):
                result = answered((tree, tree, ADMIT, [bad, repair]))
                checks[f"the {side} checker accepts a public call"] = check(result, lambda said: not said["ok"] and said["why"])
            following = answered((after, after, ADMIT, [moved, allowed]))
            checks["the next admission accepts a public call"] = check(following, lambda said: not said["ok"] and said["why"])
            todo += ["factory/__init__.py", "build/__init__.py", "factory/deprecations (retarget rules in place)"]
        new_name = {name_of(old): name_of(new) for old, new in names.items()}
        renamed = sum(new_name.get(name, name) != name for link in was["known"] for name in link)
        if named := declared(after, folder, (before / CATALOG).read_text()) if (before / CATALOG).is_file() else []:
            todo.append(f"{CATALOG} ({len(named)} declarations)")
        if renamed:
            todo.append(f"factory/borders.py ({renamed} old names in KNOWN)")
        said = {"folder": folder, "place": place, "rev": rev, "base": prior, "candidate": candidate,
                "files": len(held), "names": len(names), "ok": all(v is True for v in checks.values()),
                "checks": checks, "byHand": todo}
        if place.startswith("build/") and (factory or folder == "llm-dlc/tools"):
            places = {path: layout.planned(path) for path in held}
            borrowers = rehearse_readers.borrowed(before, tests_in(held))
            todo += [f"{path} (it names a moved test)" for path in borrowers if path not in places]
            checks.update(rehearse_readers.checks(ask, before, after, places, names, [places.get(path, path) for path in borrowers if path.startswith("factory/")]))
            left, texts = rehearse_consumers.left(after, ROOT, rev, places), rehearse_consumers.rewritten(before, after, places)
            misled, _, unseen = rehearse_loaders.asked(rehearse_loaders.production(after), {old: new for old, new in places.items() if old.endswith(".py")})
            named, kept = rehearse_consumers.claims(ROOT, rev, places)
            todo += kept + rehearse_consumers.tested(after, places)
            if candidate:    # a person can have changed a text on purpose. The reviewer should see which
                checks["no test strategy names a moved file by its old path"] = named or True
                checks["nobody takes a moved file by its old path"] = left or True
                checks["nobody loads a moved module by its old file"] = misled or True
                todo += texts
            else:
                checks["no text in quotes changes apart from moved paths"] = texts or True
                todo += left + misled + named
            if unseen:    # also for a finished move, which can bring a loader of its own
                todo.append(f"look by hand at what these load by file, their text doesn't show it: {' · '.join(unseen)}")
            said["ok"] = all(v is True for v in checks.values())
        if folder in layout.SPLIT or factory:
            earlier, small = Path(tmp) / "small-before", Path(tmp) / "small"
            for code, copy in ((before, earlier), (after, small)):
                for part in ("jobs", "llm-dlc/tools"):
                    (copy / part).mkdir(parents=True)
                ask(code, copy, "from factory import copies\ncopies.bring(there)\nsay = True")
            if folder == "llm-dlc/tools":
                # Callers of copies.bring supply their own selection of flat tools.
                for path in names:
                    copies.place(after / path, small / path)
                reverse = answered((after, after, NAMES, [(new, old) for old, new in loads]))
                checks["the moved modules load first too"] = check(reverse, lambda said: [k for k, ok in said.items() if ok is not True])
            checks["a small test copy brings the moved code"] = rehearse_readers.lost(earlier, small, names, held) or (
                rehearse_readers.programs(after, small, {path: new for old, new in names.items() for path in (old, new)}) or True)
            # A flat old name finds the checkout by itself. Nothing else put it on the path.
            flat = [name for name in (Path(path).stem for path in names) if (after / f"llm-dlc/tools/{name}.py").is_file()]
            checks["the flat old names load from their own folder"] = [name for name in flat if subprocess.run(
                [sys.executable, "-IB", "-c", "import sys; sys.path.insert(0, sys.argv[1]); __import__(sys.argv[2])",
                 str(after / "llm-dlc/tools"), name], capture_output=True).returncode] or True
            said["ok"] = all(v is True for v in checks.values())
        if folder in layout.SPLIT:
            said["uses"] = ask(before, before, USES, [sorted(was["areas"]), [name_of(path) for path in held],
                                                      [name_of(old) for old, new in layout.PLANNED.items() if new.startswith("planning/")]])
        return said


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", help="a whole tool folder, planning/briefs, planning/intake, briefs (data), engine, loops (shared review only), loops/discovery, loops/pelican-swarm-benchmark (its active workflow) or its runs, projects/java-proof-workflow/workloads (the Java side of jobs), jobs (the runner)")
    parser.add_argument("--rev", default="HEAD")
    parser.add_argument("--before", help="unmoved revision for a series moving review files")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        said = rehearse(args.folder.rstrip("/"), args.rev, args.before)
    except (ValueError, RuntimeError, OSError, SyntaxError, subprocess.SubprocessError) as exc:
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
        for user, used in said.get("uses", {}).items():
            print(f"  {user} still uses: " + ", ".join(used))
    return 0 if said["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
