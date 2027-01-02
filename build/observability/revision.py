"""Limit supervisor restarts to changes in the landed follower and the inputs to its decisions."""
import os
from pathlib import Path
import re
import subprocess
import time

from factory.base.refs import LINE
import git_objects
from factory.operational import database

# Only code in the follower's path and its declaration. Unrelated edits in the main checkout are normal.
FILES = (".itl/operational-store.toml", "factory/__init__.py", "factory/__main__.py", "factory/run.py",
         "factory/commands/store.py", "factory/operational", "factory/base/refs.py", "factory/base/decided.py",
         "factory/landing/commit_writer.py", "factory/landing/writer_ledger.py", "factory/landing/writer_window.py",
         "factory/landing/landing_record.py", "factory/landing/held_line.py", "llm-dlc/tools/git_objects.py", "llm-dlc/tools/held_results.py",
         "llm-dlc/tools/local_tree.py", "llm-dlc/tools/upstream_results.py", "jobs/records.py",
         "factory/base/git_pinned.py", "verification/layout.py")
LOCAL_FILES = tuple(f"jobs/{name}.py" for name in (
    "pipeline", "readiness", "attempts", "attempt_observer", "batch", "brief_source", "lifecycle",
    "scheduling", "job_report", "setup_permits", "job_events", "storage", "job_times", "job_attention",
    "claim_owner", "staged_workspaces", "project_inputs", "admission_history", "result_inputs", "immutable",
    "assembly_records", "storage_copy"
)) + ("engine/python/itl_events.py", "factory/base/own_code.py", "factory/base/brief_record.py",
       "factory/base/brief_paths.py", "factory/base/layout.py", "factory/base/problem.py")
BRIEFING_FILES = tuple(f"factory/briefs/{name}.py" for name in (
    "queue_state", "queue_settings", "brief_queue", "single_run", "run_record",
    "session_costs", "dead_letter", "queue_order", "early_setup"
)) + ("factory/briefs/queue.schema.json",)
PAIR_FILES = ("factory/base/pairing.py", "factory/rules/pairs.py", "factory/services/pair_evidence.py",
              "factory/services/pairs.py", ".itl/events/pairs.toml", "engine/python/itl_work.py",
              "factory/contracts/pairs_board_v2/board.schema.json", "factory/contracts/pairs_board_v2/SHA256SUMS",
              "factory/contracts/pairs_board_v2.sha256", "factory/services/pairs_provider.py")


# Where the listed files of a folder that moves whole will be (factory/base/layout.py, compared in factory/test_service_places.py).
# The files of factory/briefs, rules and services, jobs and llm-dlc/tools go to several places. The change that moves one names it here.
PLACES = (("engine/python/", "core/engine/python/"), ("factory/base/", "build/libs/"), ("factory/commands/", "build/commands/"),
          ("factory/landing/", "build/landing/"), ("factory/operational", "build/observability"), ("factory/run.py", "build/commands/run.py"),
          ("verification/layout.py", "build/jobs/layout.py"),
          *((f"llm-dlc/tools/{name}.py", f"build/libs/{name}.py") for name in ("git_objects", "local_tree")),
          ("jobs/project_inputs.py", "projects/java-proof-workflow/workloads/project_inputs.py"),
          *((f"factory/briefs/{name}", f"build/orchestration/queue/{name}") for name in (
              "queue_state.py", "queue_settings.py", "brief_queue.py", "dead_letter.py", "queue_order.py", "early_setup.py", "queue.schema.json")),
          *((f"factory/briefs/{name}.py", f"build/orchestration/runs/{name}.py") for name in ("single_run", "run_record", "session_costs")),
          ("factory/rules/pairs.py", "build/orchestration/pairs/rules/pairs.py"),
          *((f"factory/services/{name}.py", f"build/orchestration/pairs/{name}.py") for name in ("pair_evidence", "pairs", "pairs_provider")),
          *((path, "build/" + path) for path in ("jobs/records.py", *LOCAL_FILES) if path.startswith("jobs/") and path != "jobs/project_inputs.py"))
FOLDERS = ("factory/operational", "build/observability")
BUILD = ("build/__init__.py", "build/__main__.py")
MOVED = re.compile(rb'(?:#!.*\n)?"""Moved to ([\w./-]+\.py)\.')


def places(file):
    """A listed file today, and where its move puts it."""
    return (file, *(new + file.removeprefix(old) for old, new in PLACES if file.startswith(old)))


def both(files):
    """Each file at its place before the move and after it, with the packages that the move makes. An import runs their initializers.
    Readers on either side of a move then watch the same list."""
    moved = [new for file in files for new in places(file)[1:] if new.startswith("build/") and new not in FOLDERS]
    return tuple(dict.fromkeys((*(place for file in files for place in places(file)), *BUILD, *(package for new in moved for package in _packages(new)))))


def _packages(file):
    """The initializers between build/ and FILE. An import of it runs each of them."""
    folders = file.split("/")[:-1]
    return tuple("/".join(folders[:end]) + "/__init__.py" for end in range(len(folders), 1, -1))


def present(root, files):
    """The files to read, with the ones in a listed folder. Reading one that should be there and isn't fails.
    Imports use the old names. So those stay, and a new place may be empty only while no old name leads there."""
    def found(file):
        return (root / file).glob("*.py") if file in FOLDERS else (root / file,)

    def gone(file):    # a schema or another data file leaves no old name behind
        return not file.endswith(".py") and not os.path.lexists(root / file) and any((root / new).is_file() for new in places(file)[1:] if new not in FOLDERS)

    read = {path for file in files for path in found(file) if not (file.startswith(("build/", "core/", "projects/")) or gone(file)) or os.path.lexists(path)}
    forwards = {path.relative_to(root).as_posix(): target for path in read if (target := forward(path))}
    packages = {file for file in forwards if (root / file).with_name("__init__.py").is_file()}
    return sorted(read | {root / file for file in behind(forwards, packages)})


def checkpoint(root):
    """The code that an unfinished reading of the Pairs history depends on. The follower's other inputs don't touch it."""
    return present(root, both(FILES + PAIR_FILES))


def behind(forwards, packages):
    """The files that have to be there because old names lead to them. PACKAGES are the old names that lie in a Python package, as
    the code then does too. Refuse any place but the file's own: nobody would notice an edit of the code there."""
    needed = set()
    for old, new in forwards.items():
        if new not in places(old)[1:]:
            raise FileNotFoundError(f"{old} moved to a place that no list names: {new}")
        needed.add(new)
        if new.startswith("build/"):
            needed.update((BUILD[0], *(_packages(new) if old in packages else ())))
    return needed


def forward(path):
    """The file that an old name leads to, or None."""
    if path.suffix == ".py":
        with path.open("rb") as file:
            if target := MOVED.match(file.read(4096)):
                return target[1].decode()
    return None


def _git(root, *args):
    try:
        proc = git_objects.git(root, "--no-replace-objects", *args, timeout=5)
        if proc.returncode == 0:
            return proc.stdout.decode()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    raise database.Error("restart-required")


def _paths(*, local, briefing, pairs):
    paths = FILES
    if local or briefing:
        paths += LOCAL_FILES
    if briefing:
        paths += BRIEFING_FILES
    if pairs:
        paths += PAIR_FILES
    return both(paths)


def _code(root, tip, files):
    if root / ".git" != Path(_git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()):
        raise database.Error("integrated-checkout-required")

    def relevant(name):
        return not (Path(name).name.startswith("test_") or
                    name.startswith(tuple(folder + "/pairs" for folder in FOLDERS)) and PAIR_FILES[1] not in files)

    def read(name):    # as `present` reads a listed folder: the Python files in it and nothing below
        folder = next((folder for folder in FOLDERS if name.startswith(folder + "/")), None)
        return name in files or not folder or name.endswith(".py") and name.rpartition("/")[0] == folder

    landed = {}
    for row in _git(root, "ls-tree", "-r", tip, "--", *files).splitlines():
        details, name = row.split("\t", 1)
        if relevant(name) and read(name) and (name.endswith((".py", ".toml", ".json")) or name in PAIR_FILES):
            landed[name] = details.split()[2]
    try:
        local = {(item.relative_to(root)).as_posix(): git_objects.git_blob_id(item.read_bytes(), len(tip))
                 for item in present(root, files) if relevant(item.relative_to(root).as_posix()) and not item.is_symlink()}
    except OSError:
        raise database.Error("restart-required") from None
    if landed != local:
        raise database.Error("restart-required")
    return local


def _itl():
    from factory.operational.pairs_policy import Denied, tool
    try:
        return tool()
    except (Denied, OSError, TypeError, ValueError, RuntimeError):
        return "unavailable"


class Code:
    def __init__(self, root, *, local=False, briefing=False, pairs=False):
        self.root = root
        self.revision = _git(root, "rev-parse", LINE).strip()
        self.paths = _paths(local=local, briefing=briefing, pairs=pairs)
        self.itl = _itl() if pairs else None
        self.files = _code(root, self.revision, self.paths)
        self.checked = time.monotonic()

    def verify(self, *, force=False):
        if force or time.monotonic() - self.checked >= 1:
            if self.itl and _itl() != self.itl:
                raise database.Error("restart-required")
            if _code(self.root, _git(self.root, "rev-parse", LINE).strip(), self.paths) != self.files:
                raise database.Error("restart-required")
            self.checked = time.monotonic()


def readiness(root, tip, *, sources=()):
    """Check the declared inputs at the reported tip without probing the Pairs tool."""
    paths = _paths(local="local" in sources, briefing="briefing" in sources, pairs="pairs" in sources)
    try:
        _code(root, tip, paths)
        return "ready"
    except database.Error as error:
        return str(error)
