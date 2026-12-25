"""Limit supervisor restarts to changes in the landed follower and the inputs to its decisions."""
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
    "scheduling", "job_report", "setup_permits", "job_events", "storage", "job_times", "job_attention"
)) + ("engine/python/itl_events.py",)
BRIEFING_FILES = tuple(f"factory/briefs/{name}.py" for name in (
    "queue_state", "queue_settings", "brief_queue", "single_run", "run_record",
    "session_costs", "dead_letter", "queue_order", "early_setup"
)) + ("factory/briefs/queue.schema.json",)
PAIR_FILES = ("factory/base/pairing.py", "factory/rules/pairs.py", "factory/services/pair_evidence.py",
              "factory/services/pairs.py", ".itl/events/pairs.toml", "engine/python/itl_work.py",
              "factory/contracts/pairs_board_v2/board.schema.json", "factory/contracts/pairs_board_v2/SHA256SUMS",
              "factory/contracts/pairs_board_v2.sha256", "factory/services/pairs_provider.py")


def _git(root, *args):
    try:
        proc = git_objects.git(root, "--no-replace-objects", *args, timeout=5)
        if proc.returncode == 0:
            return proc.stdout.decode()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    raise database.Error("restart-required")


def _code(root, tip, files=FILES):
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
                 for file in files for item in ((root / file).glob("*.py") if file == "factory/operational" else [root / file])
                 if relevant(item.relative_to(root).as_posix()) and not item.is_symlink()}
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
        self.paths = FILES + LOCAL_FILES if local else FILES
        if briefing:
            self.paths += BRIEFING_FILES
        self.itl = None
        if pairs:
            self.paths += PAIR_FILES
            self.itl = _itl()
        self.files = _code(root, self.revision, self.paths)
        self.checked = time.monotonic()

    def verify(self, *, force=False):
        if force or time.monotonic() - self.checked >= 1:
            if self.itl and _itl() != self.itl:
                raise database.Error("restart-required")
            if _code(self.root, _git(self.root, "rev-parse", LINE).strip(), self.paths) != self.files:
                raise database.Error("restart-required")
            self.checked = time.monotonic()


def readiness(root, tip):
    """Whether the checked-out files can be used for the next supervised start."""
    try:
        _code(root, tip)
        return "ready"
    except database.Error as error:
        return str(error)
