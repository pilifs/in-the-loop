"""Find the jj workspaces of this repository that are no longer used, and prove that deleting
them loses nothing. It only reports, and prints the command that deletes the safe ones, for a
person to run.

Usage: python3 llm-dlc/tools/prune_workspaces.py [--into REV] [--prefix PREFIX ...] [--older-than DAYS] [--json] [NAME|PATH ...]
       python3 llm-dlc/tools/prune_workspaces.py --delete [--into REV] NAME ...

Run from the default workspace. Without names it considers every workspace but the
default: the ones jj still lists, and the directories of forgotten ones, siblings of the
default workspace named REPO-* whose .jj/repo points at this repository.

A workspace is deleted only when all of these hold. Anything else blocks it, and the report
says why.

1. Nothing uses it: no process has its working directory, or a file open, inside it, and
   no unfinished loop owns it. A brief run as streams names its workspaces after itself
   (cleanup-native for llm-dlc/loops/cleanup.md), and its merge loop forgets them at the
   end, so they are kept while that brief's status is neither done nor blocked. An entry of
   the brief queue owns its workspaces until it is done, removed or archived. An open round
   of `factory pairs` owns those of both partners. If the queue, a run's record or the
   records of the pairs are damaged, any workspace may have an owner, and all are kept.
2. Its commits are merged (listed workspaces): every commit of `::WS@` that isn't in
   `::INTO` is empty and has no description. INTO is the default workspace's `@-` unless
   --into names another revset; several commits (a merge's parents) mean the union of
   their ancestors.
3. Every file in its directory, tracked, untracked or gitignored alike, is recoverable (the
   workspace's own metadata aside: .jj, and the `.git` pointer file jj writes into a newer
   workspace; a .git directory blocks):
   - a blob reachable from INTO has its exact content (it was committed at some path, at
     some point of INTO's history; a symlink compares by its target, as git stores it), or
   - a file in the default workspace has its exact content, at any path: a run record copied
     in, an identical .env, a job's work directory; or
   - it lies in a directory that is both gitignored there and one of the build outputs
     named in REGENERABLE (target/, build/, __pycache__/, ...), which a build makes again; or
   - the private archive holds its exact bytes in an occurrence it has verified in the store
     (artifacts.py: a job's work directory, a run's records, a transcript sealed before this),
     so it can be restored on any machine. A capture still waiting to be uploaded does not count.

   The check reads file contents, not jj's view of them, so edits jj never snapshotted (a
   stale or forgotten workspace's) count like any other. Gitignored files are never in
   history, so outside the build outputs they must match a file of the default workspace;
   llm-dlc/loop-summaries/, verification/.state/, .env files and the like usually do once a
   reconcile has copied them, and otherwise block. With --delete, give --archive a directory
   you choose. The tool shows its resolved path, copies the files under each workspace's name
   and verifies the copies before asking about deletion. Declining leaves the copies in place.

--delete is a person's, from their own terminal, as sync.py's `allow approve` is: it refuses
without a terminal, or in Claude Code's environment. It takes the workspaces by name, checks
them all again, lists the safe ones and asks to type "delete". Then, re-checking rule 1 just
before each, it removes the directory with its own Git entry and, for a listed workspace,
runs `jj workspace forget` last. The disposable campaign fixture also
locks out new reservations during copies and removal. Other owners can still appear between
the last check and removal. Session transcripts that Claude Code
filed under the directory (~/.claude/projects/...) are left alone and named in the report:
sync.py publishes from there. Exit status: 0 when every workspace considered is safe (or
was deleted), 1 when any is blocked or refused, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))    # for `engine`: started by its old name, only `factory` is found
from engine.python import itl_work  # noqa: E402
from factory.base import pairing  # noqa: E402
from factory.base.person import at_terminal as person_at_terminal
from factory.base.places import SHARED_WORKSPACE
from factory.base.problem import Problem
from factory.base.refs import key
import run_common

# Only the disposable campaign fixture binds this reader. Its marker outlives the binding.
CAMPAIGN_MARK = "campaign-retention"
campaign_source = ContextVar("campaign_source", default=None)
CAMPAIGN_GAP = "restore the campaign ownership reader and reconcile its reservations before cleanup"

# Directory names whose contents a build makes again. One counts only where it is
# gitignored too, so a tracked directory of the same name is checked file by file.
REGENERABLE = {"target", "build", "out", ".gradle", "__pycache__", ".lake", "node_modules", ".pytest_cache"}


def run(cmd: list[str], cwd: Path | None = None, stdin: bytes | None = None) -> bytes:
    result = subprocess.run(cmd, cwd=cwd, input=stdin, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def jj(root: Path, *args: str) -> str:
    # --ignore-working-copy: never snapshot or touch another workspace's working copy.
    return run(["jj", "--ignore-working-copy", *args], cwd=root).decode()


def blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def file_blob(path: Path) -> str:
    if path.is_symlink():
        return blob_id(os.fsencode(os.readlink(path)))
    h = hashlib.sha1()
    h.update(b"blob %d\0" % path.stat().st_size)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class Workspace:
    name: str
    path: Path
    listed: bool  # jj still lists it (else a forgotten workspace's directory)
    problems: list[str] = field(default_factory=list)
    lost: list[tuple[str, int, bool]] = field(default_factory=list)  # (relative path, size, gitignored)
    files: int = 0
    archived: int = 0  # files whose only other copy is the private archive's, verified in the store
    regenerated: int = 0  # bytes in build outputs, not checked file by file
    total_bytes: int = 0  # total apparent bytes under the workspace directory (including metadata and build outputs)
    age_days: float = 0.0
    sessions: Path | None = None
    recovery_copies: int = 0  # files copied and verified by this invocation of --archive
    audited: run_common.SameFolder | None = None  # the folder whose files were checked


class Repo:
    def __init__(self, root: Path, into: str):
        self.root = root
        self.git_dir = root / ".git"
        out = jj(root, "log", "-r", into, "--no-graph", "-T", 'commit_id ++ "\\n"').split()
        if not out:
            raise RuntimeError(f"--into {into} names no commit")
        # Several commits (a merge's parents, say) mean the union of their ancestors.
        self.intos = out
        self.into = "|".join(out)
        self.into_label = into
        self._reachable: set[str] | None = None
        self._default_by_size: dict[int, list[Path]] | None = None
        self._default_hashed: dict[Path, str] = {}
        self._archived: dict[int, set[str]] | None = None

    def reachable(self) -> set[str]:
        """Every object id reachable from INTO, blobs included."""
        if self._reachable is None:
            out = run(["git", "--git-dir", str(self.git_dir), "rev-list", "--objects", *self.intos])
            self._reachable = {line.split(b" ", 1)[0].decode() for line in out.splitlines() if line}
        return self._reachable

    def archive_has(self, path: Path, size: int) -> bool:
        """Whether the private archive holds this file's exact bytes in an occurrence verified in the store. The
        archive is read once, and a file is hashed only when one of its length is there."""
        import artifacts
        if path.parent.name == "logs" and (log := re.fullmatch(r"([0-9a-f]{64})\.jsonl\.gz", path.name)):
            if artifacts.off() or path.is_symlink():
                return False
            for held in artifacts.ordinary_log_paths(log[1]):
                try:
                    if artifacts.verified_trace(held, log[1]) is not None and artifacts.sha256_file(held) == artifacts.sha256_file(path):
                        return True
                except OSError:
                    continue
            return False
        if self._archived is None:
            self._archived = {}
            try:
                if not artifacts.off():
                    archive = artifacts.Archive()
                    try:
                        for digest, length in archive.verified_files():
                            self._archived.setdefault(length, set()).add(digest)
                    finally:
                        archive.close()
            except Exception as e:  # no archive here, or one that cannot be read: nothing is taken as held
                print(f"note: the private archive was not consulted ({type(e).__name__})", file=sys.stderr)
        held = self._archived.get(size)
        if not held or path.is_symlink():
            return False
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest() in held

    def default_has(self, blob: str, size: int) -> bool:
        """Whether some file of the default workspace has this content. Files are hashed only
        when their size matches, so a large ignored tree costs a walk, not a read."""
        if self._default_by_size is None:
            self._default_by_size = {}
            for path in walk_files(self.root):
                try:
                    st = path.lstat()
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
                    key = len(os.fsencode(os.readlink(path))) if stat.S_ISLNK(st.st_mode) else st.st_size
                    self._default_by_size.setdefault(key, []).append(path)
        for path in self._default_by_size.get(size, []):
            if path not in self._default_hashed:
                try:
                    self._default_hashed[path] = file_blob(path)
                except OSError:
                    self._default_hashed[path] = ""
            if self._default_hashed[path] == blob:
                return True
        return False


def git_pointer(path: Path) -> bool:
    """Whether path is a `.git` file that only points at a git directory elsewhere (`gitdir: ...`), as
    jj writes into a secondary workspace of a colocated repository: metadata, like .jj."""
    try:
        return path.is_file() and not path.is_symlink() and path.stat().st_size < 4096 and path.read_text().startswith("gitdir: ")
    except (OSError, UnicodeDecodeError):
        return False


def metadata(top: Path, dirpath: str, name: str) -> bool:
    """The workspace's own metadata at its top level: .jj, and a .git pointer file."""
    return Path(dirpath) == top and (name == ".jj" or (name == ".git" and git_pointer(top / ".git")))


def walk_files(top: Path):
    """Every file and symlink under top, the workspace metadata excluded, not following symlinked directories."""
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = [d for d in dirnames if not metadata(top, dirpath, d)]
        for name in [f for f in filenames if not metadata(top, dirpath, f)] + [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]:
            yield Path(dirpath, name)


def ignored(repo: Repo, top: Path, rels: list[str]) -> set[str]:
    """Which of rels (relative to top) are gitignored, by the .gitignore files in top itself."""
    if not rels:
        return set()
    cmd = ["git", "--git-dir", str(repo.git_dir), "--work-tree", str(top), "check-ignore", "--no-index", "--stdin", "-z"]
    result = subprocess.run(cmd, cwd=top, input=b"\0".join(os.fsencode(r) for r in rels) + b"\0", capture_output=True)
    if result.returncode not in (0, 1):  # 1: none ignored
        raise RuntimeError(f"git check-ignore failed in {top}: {result.stderr.decode(errors='replace').strip()}")
    return {os.fsdecode(p) for p in result.stdout.split(b"\0") if p}


def users(path: Path) -> list[str]:
    """Processes whose working directory or an open file is inside path (those this user can see)."""
    found = []
    prefix = str(path.resolve()) + os.sep
    me = os.getpid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == me:
            continue
        links = [f"/proc/{pid}/cwd", f"/proc/{pid}/root"]
        try:
            links += [f"/proc/{pid}/fd/{fd}" for fd in os.listdir(f"/proc/{pid}/fd")]
        except OSError:
            pass
        for link in links:
            try:
                target = os.readlink(link)
            except OSError:
                continue
            if target.removesuffix(" (deleted)").startswith(prefix) or target == prefix[:-1]:
                try:
                    cmd = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
                except OSError:
                    cmd = "?"
                found.append(f"pid {pid} ({cmd[:80]})")
                break
    return found


def itself(path: Path) -> Path:
    """The path with every link on the way resolved, but not its last part. A link there has to stay visible."""
    return path.parent.resolve() / path.name


def discover(repo: Repo) -> list[Workspace]:
    spaces = []
    seen: set[Path] = set()
    out = jj(repo.root, "workspace", "list", "-T", 'name ++ "\\n"')
    for name in out.split():
        path = itself(Path(jj(repo.root, "workspace", "root", "--name", name).strip()))
        seen.add(path.resolve())
        if name != "default":
            spaces.append(Workspace(name, path, listed=True))
    stem = repo.root.name + "-"
    for path in sorted(repo.root.parent.iterdir()):
        if not path.name.startswith(stem) or path.resolve() in seen or not path.is_dir():
            continue
        pointer = path / ".jj" / "repo"
        if pointer.is_file():
            target = (path / ".jj" / pointer.read_text().strip()).resolve()
            if target == (repo.root / ".jj" / "repo").resolve():
                spaces.append(Workspace(path.name[len(stem):], itself(path), listed=False))
    return spaces


def unfinished_loop(root: Path, name: str) -> str | None:
    """The brief whose loop a workspace belongs to, while that loop is unfinished. A brief run as
    streams names its workspaces after itself (cleanup-native, cleanup-integration for
    llm-dlc/loops/cleanup.md), and its merge loop forgets them at the end; until its status
    (the last `- Status:` line, in the default workspace's copy) is done or blocked, they are its."""
    loops = root / "llm-dlc" / "loops"
    if not loops.is_dir():
        return None
    briefs = sorted((b for b in loops.glob("*.md") if name.startswith(b.stem + "-")), key=lambda b: -len(b.stem))
    for brief in briefs[:1]:
        status = ""
        for line in brief.read_text(errors="replace").splitlines():
            if line.lstrip("-* ").startswith("Status:"):
                status = line.lstrip("-* ").removeprefix("Status:").strip().strip("`")
        if not (status.startswith("done") or status.startswith("blocked")):
            return f"{brief.relative_to(root)} (status: {status or 'none'})"
    return None


PHASES = ("generate", "setup", "domain", "review", "final")   # of a queue entry's runs. A live entry is in one of them, or queued
OUTCOMES = ("recovered", "superseded", "policy-held", "successor-planned")   # of an archived one


@dataclass
class Owners:
    """The workspaces that the brief queue and the open pairs own, by name or by the key of their folder. While `unknown` gives a
    reason why the records can't tell, any other may have an owner too."""
    known: dict[str, str] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)
    campaigns: bool = False

    def add(self, name, label: str, *, required: bool = False) -> None:
        if isinstance(name, str) and name.strip():
            self.known.setdefault(name, label)
        elif required or name is not None:
            self.unknown.append(f"{label} doesn't say which workspace it uses")

    def problems(self, name: str, path: Path | None = None) -> list[str]:
        if owner := self.known.get(name) or (path and self.known.get(key(str(path.resolve())))):
            return [f"owned by {owner}"]
        if not self.unknown:
            return []
        more = f"; and {len(self.unknown) - 3} more" if len(self.unknown) > 3 else ""
        return ["its owner can't be established: " + "; ".join(self.unknown[:3]) + more]


def json_object(path: Path) -> tuple[dict | None, str | None]:
    """A record, and why it can't be read. Both are None where there is no such file."""
    try:
        data = json.loads(path.read_bytes())
    except FileNotFoundError:   # a folder that was moved to a drive which isn't there now is no missing file
        broken = any(part.is_symlink() and not part.exists() for part in (path, *path.parents))
        return None, "a link that leads nowhere" if broken else None
    except OSError as e:
        return None, e.strerror or type(e).__name__
    except (ValueError, RecursionError):
        return None, "no valid JSON"
    return (data, None) if isinstance(data, dict) else (None, "no JSON object")


def entry_owners(owners: Owners, folder: Path, entry: dict, data: dict) -> None:
    """Add the workspaces of one live entry: the one its settings lead to, that of its early setup, and those of its runs."""
    aside = "set-aside" if entry.get("deadLetter") else "active"
    name = str(entry.get("name") or "?")[:60]
    label = f"{aside} queue entry {name} ({str(entry.get('state') or 'unknown')[:20]})"
    if not isinstance(entry.get("name") or None, str) or entry.get("state") not in ("queued", *PHASES):
        owners.unknown.append(f"{label} has no name or no known state")

    def part(key, default):
        if isinstance(value := entry.get(key, default), dict):
            return value
        owners.unknown.append(f"the {key} of {label} can't be read")
        return {}

    settings, runs = part("settings", {}), part("runs", None if data.get("version") else {})
    # As `resolved` in factory/briefs/queue_settings.py: the entry's own, then what its admission pinned or else the queue's, then the built-in.
    by, admitted = entry.get("settingsBy"), entry.get("durableBrief")
    pinned = admitted.get("pinnedSettings") if isinstance(admitted, dict) else None
    for key, value, kind in (("settingsBy", by, str), ("durableBrief", admitted, dict), ("pinnedSettings", pinned, dict)):
        if value is not None and not isinstance(value, kind):
            owners.unknown.append(f"the {key} of {label} can't be read")
    usual = pinned if by == "durable" and isinstance(pinned, dict) else data.get("defaults")
    for given in (settings, usual if isinstance(usual, dict) else {}, {"workspace": SHARED_WORKSPACE}):
        if given.get("workspace") not in (None, ""):
            owners.add(given["workspace"], label)
            break
    if "preparation" in entry:
        early = part("preparation", None)
        owners.add(early.get("workspace"), f"active early setup {name}", required=True)
        if "generation" in early and early.get("workspace") != f"early-setup-{early['generation']}":
            owners.unknown.append(f"active early setup {name} names another one's workspace")
    for phase, run in runs.items():
        watch, why = json_object(folder / f"single-{run}" / "watch.json")
        record = f"the run record of {label}"
        if watch is None:   # a run is entered here only once it has a record
            owners.unknown.append(f"{record} is damaged ({why})" if why else f"{record} is missing")
            continue
        started = {} if watch.get("queue") is None else watch["queue"]   # older records don't say what they were started for
        if ("workspace" not in watch or phase not in PHASES or not isinstance(started, dict) or watch.get("name", run) != run
                or (started.get("entry", entry.get("name")), started.get("phase", phase)) != (entry.get("name"), phase)
                or watch.get("memberGeneration") not in (None, entry.get("generation") or 0)):
            owners.unknown.append(f"{record} is incomplete or belongs to another run")
        owners.add(watch.get("workspace"), label)   # a run in the default workspace has None there


def queue_owners(root: Path) -> Owners:
    """Workspaces currently owned by a live brief-queue entry, its early setup included.
    An entry set aside in the dead-letter list still owns its workspace until it is archived: a release resumes it there.
    No queue means no owner. A queue, an entry or a run's record that is there but can't be read may hide one. The shapes
    are those of the queue's own reader (factory/briefs/queue_state.py), which refuses the whole queue instead."""
    owners = Owners()
    folder = root / "llm-dlc/loop-summaries"
    data, why = json_object(folder / "queue.json")
    if why:
        owners.unknown.append(f"the brief queue can't be read ({why})")
    if data is None:
        return owners
    version = data.get("version", 0)
    if type(version) is not int or version not in (0, 1):
        owners.unknown.append("the brief queue has an unknown version")
    if not isinstance(data.get("defaults", None if version else {}), dict):   # the first version could leave these out
        owners.unknown.append("the brief queue's defaults can't be read")
    for place, entries in (("entries", data.get("entries", None if version else [])), ("deadLetter", data.get("deadLetter", []))):
        if not isinstance(entries, list):
            owners.unknown.append(f"the brief queue's {place} can't be read")
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                owners.unknown.append(f"one of the brief queue's {place} can't be read")
                continue
            if entry.get("state") in ("done", "removed"):
                continue
            aside = entry.get("deadLetter")
            archive = aside.get("archive") if isinstance(aside, dict) else None
            if (place == "deadLetter" and isinstance(archive, dict) and archive.get("outcome") in OUTCOMES
                    and isinstance(archive.get("reason"), str) and archive["reason"].strip()):
                continue
            if bool(aside) != (place == "deadLetter") or archive or not isinstance(aside, (dict, type(None))):
                owners.unknown.append(f"one of the brief queue's {place} is set aside or archived in a way that can't be read")
            entry_owners(owners, folder, entry, data)
    return owners


def all_owners(root: Path, work=None, *, spaces=(), expected=False) -> Owners:
    """The brief queue, open rounds and, in an enrolled rehearsal, retained campaign workspaces."""
    owners = queue_owners(root)
    source = campaign_source.get()
    owners.campaigns = expected or source is not None and source.root == root
    try:
        common = pairing.common_dir(root)
        marks = common / "itl"
        names = set(os.listdir(marks)) if os.path.lexists(marks) else set()
        owners.campaigns |= CAMPAIGN_MARK in names
        if owners.campaigns:
            if source is None or source.common != common or CAMPAIGN_MARK not in names:
                raise Problem(CAMPAIGN_GAP)
            work = itl_work.Work(root)
            for name, owner in source.snapshot(work, spaces).items():
                owners.known.setdefault(name, owner)
        elif work is None and not {"repository", "pairs"} & names:
            return owners
        for name, owner in pairing.open_workspaces(work or itl_work.Work(root)).items():
            owners.known.setdefault(name, owner)
    except (itl_work.WorkError, Problem, OSError, LookupError, TypeError, ValueError, AttributeError, RuntimeError):
        owners.unknown.append(CAMPAIGN_GAP if owners.campaigns else "the records of the pairs can't be read (`python3 factory pairs` says why)")
    return owners


@contextmanager
def guarded(root: Path, owners: Owners):
    """From before the fresh check through the effect. A busy or missing guard refuses the operation."""
    source = campaign_source.get()
    if not owners.campaigns and source is not None and source.root == root:
        yield ["campaign enrollment changed, repeat the audit"]
        return
    with ExitStack() as locks:
        if owners.campaigns:
            try:
                if source is None or source.root != root:
                    raise Problem(CAMPAIGN_GAP)
                locks.enter_context(source.guard())
            except (Problem, OSError):
                yield ["campaign workspace guard unavailable, check enrollment and retry when allocation is idle"]
                return
        yield []


def claims(root: Path, ws: Workspace, owners: Owners | None = None, *, expected=False) -> list[str]:
    """Who needs this workspace, or may need it. Without `owners` they are read now, after everything else."""
    here = users(ws.path)
    found = [f"its loop is unfinished: {loop}"] if (loop := unfinished_loop(root, ws.name)) else []
    found += (all_owners(root, spaces=[ws], expected=expected) if owners is None else owners).problems(ws.name, ws.path)
    return found + (["in use by " + "; ".join(here)] if here else [])


def workspace_age_days(path: Path, now: float | None = None) -> float:
    """Age in days since the newest mtime of the workspace root, its jj working-copy state, or its top-level entries."""
    now = time.time() if now is None else now
    newest = 0.0
    probes = [path, path / ".jj", path / ".jj/working_copy"]
    try:
        probes.extend(path.iterdir())
    except OSError:
        pass
    for probe in probes:
        try:
            newest = max(newest, probe.lstat().st_mtime)
        except OSError:
            pass
    return max(0.0, (now - newest) / 86400.0) if newest else 0.0


def workspace_total_bytes(path: Path) -> int:
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for name in filenames:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                pass
    return total


def sessions_dir(path: Path) -> Path | None:
    d = Path.home() / ".claude" / "projects" / str(path).replace("/", "-").replace(".", "-")
    return d if d.is_dir() else None


def recover(root: Path, ws: Workspace, owners: Owners, src: Path, dest: Path, blob: str) -> bool:
    """Check the source and destination inside the same guard as the copy."""
    with guarded(root, owners) as denied:
        if owners.campaigns and not denied:
            current = all_owners(root, spaces=[ws], expected=True)
            denied = current.problems(ws.name, ws.path)
            # Replacing a link touches its parent. A copy to a directory writes inside the target itself.
            locations = (dest.parent.resolve(), dest.resolve())
            if any(key(str(p)) in current.known for place in locations for p in (place, *place.parents)):
                denied.append("choose a recovery destination outside owned workspaces")
        if denied:
            ws.problems.extend(p for p in denied if p not in ws.problems)
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.is_symlink():
            if dest.is_symlink() or dest.exists():
                dest.unlink()
            os.symlink(os.readlink(src), dest)
        else:
            shutil.copy2(src, dest)
        if file_blob(dest) == blob:
            return True
        ws.problems.append(f"the archived copy of {src.relative_to(ws.path)} differs from it")
        return False


def check(repo: Repo, ws: Workspace, archive: Path | None, owners: Owners) -> None:
    ws.sessions = sessions_dir(ws.path)
    if ws.path.is_symlink():
        ws.problems.append("its path is a link, and nothing is read, copied or deleted through a link")
        return
    if not ws.path.is_dir():
        ws.problems.append(f"{ws.path} is not a directory")
        return
    ws.total_bytes = workspace_total_bytes(ws.path)
    ws.age_days = workspace_age_days(ws.path)
    if (ws.path / ".git").is_dir():
        ws.problems.append("it holds a .git directory, a git repository of its own: look at it by hand")
    ws.problems += claims(repo.root, ws, owners)
    if ws.listed:
        unmerged = jj(repo.root, "log", "-r", f'(::{ws.name}@ ~ ::({repo.into})) ~ (empty() & description(exact:""))', "--no-graph",
                      "-T", 'change_id.short(8) ++ " " ++ if(empty, "(empty) ", "") ++ description.first_line() ++ "\\n"').strip()
        if unmerged:
            lines = unmerged.splitlines()
            ws.problems.append(f"{len(lines)} commit(s) not in ::{repo.into_label}: " + "; ".join(lines[:5]) + (" ..." if len(lines) > 5 else ""))

    # Build outputs: directories named in REGENERABLE that are gitignored here.
    candidates = []
    for dirpath, dirnames, _ in os.walk(ws.path):
        dirnames[:] = [d for d in dirnames if not metadata(ws.path, dirpath, d)]
        for d in dirnames:
            if d in REGENERABLE:
                candidates.append(os.path.relpath(os.path.join(dirpath, d), ws.path) + "/")
        dirnames[:] = [d for d in dirnames if d not in REGENERABLE]
    outputs = ignored(repo, ws.path, candidates)
    skip = {ws.path / c.rstrip("/") for c in outputs}
    for c in outputs:
        for p in walk_files(ws.path / c.rstrip("/")):
            try:
                ws.regenerated += p.lstat().st_size
            except OSError:
                pass

    pending: list[tuple[str, Path, str, int]] = []
    for dirpath, dirnames, filenames in os.walk(ws.path):
        here_dir = Path(dirpath)
        dirnames[:] = [d for d in dirnames if not metadata(ws.path, dirpath, d) and here_dir / d not in skip]
        names = [f for f in filenames if not metadata(ws.path, dirpath, f)] + [d for d in dirnames if os.path.islink(os.path.join(dirpath, d))]
        for name in names:
            p = here_dir / name
            rel = os.path.relpath(p, ws.path)
            st = p.lstat()
            if not (stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode)):
                ws.problems.append(f"{rel} is a special file (socket, fifo or device)")
                continue
            ws.files += 1
            blob = file_blob(p)
            if blob in repo.reachable():
                continue
            size = len(os.fsencode(os.readlink(p))) if stat.S_ISLNK(st.st_mode) else st.st_size
            if repo.default_has(blob, size):
                continue
            if repo.archive_has(p, size):
                ws.archived += 1
                continue
            pending.append((rel, p, blob, size))

    flags = ignored(repo, ws.path, [rel for rel, *_ in pending])
    for rel, p, blob, size in pending:
        if archive is not None and recover(repo.root, ws, owners, p, archive / ws.name / rel, blob):
            ws.recovery_copies += 1
            continue
        ws.lost.append((rel, size, rel in flags))
    if ws.lost:
        ws.problems.append(f"{len(ws.lost)} file(s) recoverable from nowhere (listed below)")


def human(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


CONFIRMATION = "delete"


def report(ws: Workspace) -> None:
    kind = "listed" if ws.listed else "forgotten"
    size_age = f", {human(ws.total_bytes)}, {ws.age_days:.1f}d old" if ws.total_bytes or ws.age_days else ""
    print(f"\n{ws.name} ({kind}, {ws.path}{size_age}): {'BLOCKED' if ws.problems else 'safe to delete'}")
    elsewhere = "" if ws.lost or ws.archived or ws.recovery_copies else ", each in history or the default workspace"
    print(f"  {ws.files} file(s) checked{elsewhere}")
    if ws.recovery_copies:
        print(f"  Recovery files copied and verified  {ws.recovery_copies}")
    if ws.archived:
        print(f"  {ws.archived} of them are kept by the private archive alone, verified in the store (artifacts.py list, fetch)")
    if ws.regenerated:
        print(f"  {human(ws.regenerated)} of gitignored build output not checked (regenerable)")
    for p in ws.problems:
        print(f"  - {p}")
    for rel, size, ign in ws.lost[:50]:
        print(f"    {rel} ({human(size)}{', gitignored' if ign else ''})")
    if len(ws.lost) > 50:
        print(f"    ... and {len(ws.lost) - 50} more")
    if ws.sessions:
        print(f"  its Claude Code sessions stay in {ws.sessions}")


def as_json(ws: Workspace) -> dict:
    return {"name": ws.name, "path": str(ws.path), "listed": ws.listed, "safe": not ws.problems,
            "bytes": ws.total_bytes, "regeneratedBytes": ws.regenerated, "ageDays": round(ws.age_days, 2),
            "files": ws.files, "archived": ws.archived, "problems": list(ws.problems),
            "lostCount": len(ws.lost), "lost": [{"path": r, "bytes": s, "gitignored": ign} for r, s, ign in ws.lost[:50]]}


def command(names: list[str], into: str) -> str:
    parts = ["python3", "llm-dlc/tools/prune_workspaces.py", "--delete"]
    if into != "@-":
        parts += ["--into", shlex.quote(into)]
    return " ".join(parts + [shlex.quote(n) for n in names])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workspaces", nargs="*", help="names or directories; default: every workspace but the default")
    ap.add_argument("--into", default="@-", help="the revision a workspace's work must be merged into (default: the default workspace's @-)")
    ap.add_argument("--prefix", action="append", default=[], help="only consider workspaces whose name starts with PREFIX (repeatable, e.g. early-setup-)")
    ap.add_argument("--older-than", type=float, default=None, metavar="DAYS", help="only consider workspaces at least DAYS old")
    ap.add_argument("--json", action="store_true", help="emit a dry-run JSON audit report (cannot be combined with --delete)")
    ap.add_argument("--delete", action="store_true", help="forget and delete the named workspaces that are safe: a person only, from their own terminal")
    ap.add_argument("--archive", metavar="PATH", help="with --delete, choose a recovery directory outside the selected workspaces. "
                    "Files are copied and verified before confirmation and remain if you decline deletion.")
    args = ap.parse_args(argv)
    if args.older_than is not None and args.older_than < 0:
        print("--older-than must be non-negative", file=sys.stderr)
        return 2
    if args.json and args.delete:
        print("--json is for dry-run reporting only and cannot be combined with --delete", file=sys.stderr)
        return 2
    if args.archive is not None and not args.delete:
        print("--archive writes files, so it goes with --delete only; without it the script only reports", file=sys.stderr)
        return 2
    if args.archive == "DIR":
        print("Choose a recovery directory for --archive. The bare placeholder DIR is refused.", file=sys.stderr)
        return 2
    if args.delete and not args.workspaces:
        print("--delete takes the workspaces to delete by name, as the report's command lists them", file=sys.stderr)
        return 2
    if args.delete and not person_at_terminal():
        print("refused: a person must delete workspaces, from their own terminal. Ask them to run this command.", file=sys.stderr)
        return 1

    try:
        root = Path(run(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"]).decode().strip()).resolve()
    except RuntimeError as e:
        print(f"not in a jj repository with a default workspace: {e}", file=sys.stderr)
        return 2
    here = Path(run(["jj", "--ignore-working-copy", "workspace", "root"]).decode().strip()).resolve()
    if here != root:
        print(f"run this from the default workspace ({root}), not {here}", file=sys.stderr)
        return 2
    repo = Repo(root, args.into)
    spaces = discover(repo)
    if args.prefix:
        spaces = [s for s in spaces if any(s.name.startswith(p) for p in args.prefix)]
    if args.workspaces:
        wanted = []
        for w in args.workspaces:
            match = [s for s in spaces if s.name == w or s.path == Path(w).resolve()]
            if not match:
                print(f"{w}: no such workspace or workspace directory (the default is never one)", file=sys.stderr)
                return 2
            wanted += match
        spaces = wanted
    if args.older_than is not None:
        now = time.time()
        spaces = [s for s in spaces if workspace_age_days(s.path, now) >= args.older_than]
    if args.archive is not None:
        args.archive = Path(args.archive).resolve()
        if any(args.archive == s.path or s.path in args.archive.parents for s in spaces):
            print("--archive must be outside the workspaces it may delete", file=sys.stderr)
            return 2

    owners = all_owners(root, spaces=spaces)
    if not args.json:
        print(f"merged means reachable from {args.into} ({', '.join(c[:12] for c in repo.intos)})")
    if args.archive is not None:
        print(f"Recovery destination  {args.archive}\nFiles are copied under each workspace name before you confirm deletion.", flush=True)
    for ws in spaces:
        ws.audited = run_common.SameFolder(ws.path) if ws.path.is_dir() and not ws.path.is_symlink() else None
        check(repo, ws, args.archive, owners)
        if not args.json:
            report(ws)
    safe = [ws for ws in spaces if not ws.problems]
    blocked = [ws for ws in spaces if ws.problems]
    total_bytes = sum(ws.total_bytes for ws in spaces)
    reclaimable = sum(ws.total_bytes for ws in safe)
    if args.json:
        print(json.dumps({"into": args.into, "commits": repo.intos, "prefixes": args.prefix,
                          "olderThanDays": args.older_than, "totalBytes": total_bytes, "reclaimableBytes": reclaimable,
                          "safeCount": len(safe), "blockedCount": len(blocked),
                          "deleteCommand": command([ws.name for ws in safe], args.into) if safe else None,
                          "workspaces": [as_json(ws) for ws in spaces]}, indent=2))
        return 1 if blocked else 0
    print(f"\n{len(spaces)} workspace(s): {len(safe)} safe to delete ({human(reclaimable)} reclaimable of {human(total_bytes)}), {len(blocked)} blocked")

    if not args.delete:
        if safe:
            print("\nTo delete the safe ones, run this yourself, in your own terminal (it asks to confirm):")
            print(f"  {command([ws.name for ws in safe], args.into)}")
        keep = [ws for ws in blocked if ws.lost and all(p.startswith(f"{len(ws.lost)} file(s)") for p in ws.problems)]
        if keep:
            print("Blocked only by files found nowhere else  " + shlex.join([ws.name for ws in keep]))
            print("Choose a recovery directory outside the selected workspaces. In your terminal, run this tool with "
                  "--delete and give --archive the quoted path, followed by the workspace names above.")
            if args.into != "@-":
                print(f"Keep --into {shlex.quote(args.into)}.")
            print("Copies are made and verified before deletion confirmation. They remain if you decline.")
        return 1 if blocked else 0

    if not safe:
        print("nothing to delete")
        return 1
    print("\nTo forget and delete: " + ", ".join(f"{ws.name} ({ws.path})" for ws in safe))
    if args.archive is not None:
        copied = sum(ws.recovery_copies for ws in spaces)
        noun = "file" if copied == 1 else "files"
        print(f"Already copied and verified {copied} recovery {noun} under {args.archive}. Copies remain if you decline.")
    if input(f'Type "{CONFIRMATION}" to delete {len(safe)} workspace(s): ').strip() != CONFIRMATION:
        print("nothing deleted")
        return 1
    failed = len(blocked)
    for ws in safe:
        def still_wrong() -> list[str]:
            """Who owns it now, and last whether it is the folder that was checked."""
            return claims(root, ws, expected=owners.campaigns) or ([] if ws.audited else [f"{ws.path} is no longer the folder that was checked"])

        with guarded(root, owners) as denied:
            now = denied or still_wrong()
            if not now:
                try:
                    import recording_archive
                    recording_archive.preserve(root, ws.path)
                except Exception as exc:
                    print(f"{ws.name}: not deleted, ITL snapshot could not be verified ({type(exc).__name__})")
                    failed += 1
                    continue
                now = still_wrong()   # the snapshot can take a while
            if now:
                print(f"{ws.name}: not deleted, {'; '.join(now)}")
                failed += 1
                continue
            # One deletion of the very folder that was checked, and the name goes last. While it is taken, no tool of ours makes a workspace
            # here. And once the folder's link to Git is gone, jj leaves the entries of workspaces alone that are out of sight.
            link, why = ws.path / ".git", ""
            if git_pointer(link) and (link.parent / link.read_text().removeprefix("gitdir: ").strip()).is_dir():
                # Git deletes the folder and the entry of this confirmed workspace, and twice --force because it can be locked.
                try:
                    run(["git", "--git-dir", str(repo.git_dir), "worktree", "remove", "--force", "--force", str(ws.path)])
                except RuntimeError as exc:
                    why = str(exc)
            else:
                try:
                    shutil.rmtree(ws.path)
                except OSError as exc:
                    why = str(exc)
            if why:
                print(f"{ws.name}: {ws.path} is left over, {why}")
                failed += 1
                continue
            if ws.listed:
                try:
                    jj(root, "workspace", "forget", ws.name)
                except RuntimeError as exc:
                    print(f"{ws.name}: deleted, but jj still lists it, {exc}")
                    failed += 1
                    continue
            print(f"{ws.name}: {'forgotten and deleted' if ws.listed else 'deleted'}")
    return 1 if failed else 0


def start() -> int:
    """This file as the command `prune_workspaces.py`."""
    try:
        return main(sys.argv[1:])
    except RuntimeError as e:
        print(f"prune_workspaces.py: {e}", file=sys.stderr)
        return 2
