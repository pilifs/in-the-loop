"""Limit supervisor restarts to changes in the landed follower and the inputs to its decisions."""
import os
from pathlib import Path
import subprocess
import time

from factory.base.refs import LINE
import git_objects
from . import database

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


def both(files):
    """Name an engine file at its place before the move and after it. Either reader then watches the same list."""
    return tuple(place for file in files for place in ((file, "core/" + file) if file.startswith("engine/") else (file,)))


def present(root, files):
    """The files to read, with the ones in the package's folder. Reading one that should be there and isn't fails.
    Imports use the engine's old names. So those stay, and the new place may be empty only while no old name leads there."""
    for file in files:
        path = root / file
        if file == "factory/operational":
            yield from path.glob("*.py")
        elif not file.startswith("core/") or os.path.lexists(path) or _forwards(root, file):
            yield path


def _forwards(root, new):
    with (root / new.removeprefix("core/")).open("rb") as old:
        return old.readline().startswith(f'"""Moved to {new}.'.encode())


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
                    name.startswith("factory/operational/pairs") and PAIR_FILES[1] not in files)

    landed = {}
    for row in _git(root, "ls-tree", "-r", tip, "--", *files).splitlines():
        details, name = row.split("\t", 1)
        if relevant(name) and (name.endswith((".py", ".toml", ".json")) or name in PAIR_FILES):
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
    from .pairs_policy import Denied, tool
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
