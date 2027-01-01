"""A checkout's live inputs to Factory's open-job report. No job decisions or writes here."""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import itertools
import os
from pathlib import Path
import re
import socket
import stat

from factory.base import brief_paths
from factory.base.refs import key, OID
import job_report
from records import layout
from factory.operational import database, observe, wake


@dataclass(frozen=True)
class Cut:
    heads: tuple[str, ...]
    sides: tuple[str, ...]
    changes: dict[str, str]  # head -> jj change for the ordered subset that can own receipts
    state: Path
    stamp: str
    paths: list[Path]
    # All inputs except what the briefing can re-evaluate before rendering.
    fixed_inputs: str | None = None


def _info(path):
    """In-place writes and same-size replacements must both count. Reads never do."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise database.Error("local-unavailable")
    return info.st_mode, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _nearest(path):
    while not path.parent.is_dir() and path != path.parent:
        path = path.parent
    return path


def _pid(pid):
    """A runner can die or its PID can be reused without any further write to its claim."""
    if not pid or not str(pid).isdigit():
        return None
    folder = Path(f"/proc/{pid}")
    try:
        started = int((folder / "stat").read_bytes().rpartition(b")")[2].split()[19])
        return pid, started, b"pipeline.py" in (folder / "cmdline").read_bytes()
    except FileNotFoundError:
        return None


def _locations(pipe, state, store):
    paths = [pipe.drain_file(state), pipe.permits_file(state), pipe.times_file(state),
             pipe.ROOT / pipe.PRIORITIES, pipe.ROOT / pipe.HERE / "pipeline.toml",
             pipe.ROOT / pipe.HERE / "pipeline.local.toml", state / pipe.NOT_COMMITTED]
    paths.extend(p for p in (pipe.machine_config(), pipe.fetch_grants_file()) if p)
    if custom := os.environ.get("VERIFY_CONFIG"):
        paths.append(Path(custom).absolute())
    roots, processes, notices = {pipe.ROOT: state}, [], []
    locations = {}
    if store:
        lock = store / "verification-runner.lock"
        paths.extend([lock, store / pipe.COLLECT_THROUGH, store / pipe.STAGED_ELSEWHERE,
                      store / pipe.staged_workspaces.INDEX])
        if _info(lock):
            named = re.fullmatch(r"pid (\d+), (.+)", lock.read_text().strip())
            if named:
                processes.append(_pid(int(named[1])))
                roots.setdefault(Path(named[2]).resolve(), None)
        for root, entry in pipe.staged_workspaces.entries(store).items():
            at = Path(root).resolve()
            roots.setdefault(at, None)
            locations[at] = Path(entry["state"])
    for root, here in roots.items():
        at = here or locations.get(root) or root / "verification/.state"
        paths.extend((at / "runner.lock", at / "runner.json"))
        notices.append(len(paths))  # Only this role. A configured input can have the same filename.
        paths.append(at / "scheduling.json")
        paths.extend(at / name for name in ("last-admission.json", "last-collect.json", "claims", "results"))
        paths.extend([root / pipe.JOB_FORMAT, root / "jobs/schema/job.schema.json"])
        if (at / "last-admission.json").is_file() and here is None:
            paths.extend(pipe.code_files(root))
        if here:
            processes.append(_pid(pipe.runner_pid(at)))
            claims = at / "claims"
            if claims.is_dir():
                for path in claims.iterdir():
                    if (seen := _info(path)) and (not stat.S_ISREG(seen[0]) or seen[3] > 65536):
                        raise database.Error("local-unavailable")
            for name, claim in sorted(pipe.live_claims(claims).items()):
                paths.append(at / "claims" / name)
                processes.append(_pid(claim.get("pid")))
        results = at / "results"
        if results.is_dir():
            for folder in sorted(results.iterdir()):
                if folder.is_dir():
                    paths.extend([folder / "result.json", folder / pipe.AWAITING_ADMISSION])
    return paths, processes, notices


def _refs(pipe):
    folders = pipe.git("rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir")
    here, common = map(Path, folders.stdout.splitlines())
    paths = [here / "HEAD", common / "packed-refs", common / "refs/heads", common / "refs/tags",
             common / "refs/itl/writer/v1/line", common / "refs/remotes/origin/develop"]
    if store := pipe.repo_store(pipe.ROOT):
        paths.extend([store / "op_heads/heads", pipe.ROOT / ".jj/working_copy/checkout"])
    return paths


def _inputs(pipe):
    runner = pipe.load_config()["runner"]
    store, state = pipe.repo_store(), runner["state_dir"]
    paths, processes, notices = _locations(pipe, state, store)
    receipts = runner["readiness_dir"] / "receipts"
    inventories = [(pipe.ROOT / layout.JOBS, "jobs"), (pipe.ROOT / layout.RESULTS, "results"),
                   (pipe.ROOT / pipe.readiness.FOLDER, "requests"),
                   (pipe.ROOT / pipe.readiness.FOLDER / "receipts", "receipts"),
                   (receipts, "receipts"), *((pipe.ROOT / folder, "briefs") for folder in brief_paths.ACCEPTED)]
    if volume := pipe.storage.Router.from_runner(runner):
        # Metadata only. Opening the proof journal, even read-only, can create sidecars.
        paths.extend([volume.binding, volume.root / ".volume", volume.dbfile, Path(str(volume.dbfile) + "-wal")])
        inventories.append((volume.root / "inputs/ordinary/readiness/receipts", "receipts"))
    return state, paths, processes, _refs(pipe), inventories, notices


@lru_cache(maxsize=4)
def _pipeline(root):
    # Only use this private module for read-only discovery. Reload machine settings on each probe.
    return observe.pipeline(root)


def watch(root: Path) -> list[Path]:
    """The transient inputs. A Tracker covers the large, mostly static checkout inventory."""
    try:
        state, paths, _, refs, _, _ = _inputs(_pipeline(root.resolve(strict=True)))
        return list(dict.fromkeys(_nearest(path) for path in [*paths, *refs, state / "nudge"]))
    except (Exception, SystemExit):
        raise database.Error("local-unavailable") from None


@lru_cache(maxsize=8)
def _additional(root, first, trees):
    """An unchanged result tree cannot acquire a new receipt. Compare immutable tree IDs only."""
    found = set()
    for group in itertools.batched(trees, 16):
        added = job_report._additions(root, layout.RESULTS, first, group)
        # A quoted name or an uncertain diff loses the shortcut. Keep that head's identity.
        found.update(tree for tree in group if tree not in added or layout.recorded(added[tree]))
    return found


def _owners(root, changes, *, facts=None):
    """Preserve which commit and jj change can be cited, in precedence order.

    An edit anywhere in a jj workspace changes a visible head. A head whose receipts
    are all already owned by the first tree cannot affect the report. Even where
    several heads have identical receipts, the first supplying one must stay exact.
    """
    trees = job_report._objects(root, changes, "tree", ":" + layout.RESULTS)
    if not changes or next(iter(changes)) not in trees:
        if facts is not None:
            facts.clear()
        return list(changes.items())
    owners = {}
    for head, change in changes.items():
        # A head without a results folder looks like an unreadable one. It alone keeps its identity. Giving up the
        # shortcut for all heads would list every result tree of the repository at each observation.
        owners.setdefault(trees.get(head, head), (head, change))
    first, known = next(iter(owners)), set(trees.values())
    # A negative answer is valid only for this pair of immutable trees. Resolve the actual
    # heads and their order on every change, even when every pair has already been checked.
    comparisons = facts if facts is not None else {}
    pairs = {(first, tree) for tree in known - {first}}
    for pair in comparisons.keys() - pairs:
        del comparisons[pair]
    missing = tuple(sorted(tree for _, tree in pairs - comparisons.keys()))
    if missing:
        extra = _additional(root, first, missing)
        comparisons.update({(first, tree): tree in extra for tree in missing})
    more = {tree for (_, tree), additional in comparisons.items() if additional}
    return [owner for tree, owner in owners.items() if tree == first or tree in more or tree not in known]


def _inventory(folders, arm):
    """Read directory entries and metadata only, arming each directory before listing its children."""
    digest = hashlib.sha256()

    def add(path):
        info = _info(path)
        if info:
            digest.update(os.fsencode(path) + b"\0" + str(info).encode() + b"\0")

    def visit(folder, kind, depth=0):
        if not _info(folder):
            first = _nearest(folder)
            arm(first.parent, first.name)
            if _info(first):
                # Creation may have raced registration. Never cache the old absence.
                raise database.Error("local-unavailable")
            return
        arm(folder, None)
        with os.scandir(folder) as entries:
            for entry in sorted(entries, key=lambda item: item.name):
                name = entry.name
                if kind in ("jobs", "results"):
                    if not depth and name == layout.UNDATED:
                        visit(folder / name, kind, 3)
                        continue
                    if depth < 3 and name.isdigit() and len(name) == (4 if not depth else 2):
                        visit(folder / name, kind, depth + 1)
                        continue
                    if depth in (1, 2):
                        continue
                    if kind == "results" and entry.is_symlink():
                        raise database.Error("local-unavailable")
                    if kind == "results" and entry.is_dir(follow_symlinks=False):
                        arm(folder / name, "result.json")
                        add(entry.path + "/result.json")
                        continue
                if name.endswith(".md" if kind == "briefs" else ".json") and (kind != "results" or name == "index.json"):
                    add(entry.path)

    for folder, kind in folders:
        visit(folder, kind)
    return digest.hexdigest()


class Tracker:
    """One follower's input subscriptions. Reset and recheck the inventory after overflow or loss."""
    def __init__(self, root: Path):
        self.root = root
        self.fd = None
        self._subscribed = False
        self._cached = self._heads = None
        self.result_owners = {}

    def __enter__(self):
        self._subscribed = True
        return self

    def _close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        self._cached = None

    def __exit__(self, *exc):
        self._close()
        self._subscribed = False

    def _arm(self, folder, name):
        if self.fd is not None:
            wd = self._libc.inotify_add_watch(self.fd, os.fsencode(folder), wake.CHANGED)
            if wd < 0:
                self._close()  # Watch quota or a disappearing folder. Fall back to a full check.
            else:
                self._names.setdefault(wd, set()).add(os.fsencode(name) if name else None)

    def _dirty(self):
        while self.fd is not None:
            try:
                if wake._relevant(self._names, os.read(self.fd, 65536)):
                    return True
            except BlockingIOError:
                return False
        return True

    def _worktree(self, folders):
        if self._cached and self._cached[0] == folders and not self._dirty():
            return self._cached[1]
        self._close()
        if self._subscribed:
            self._libc = ctypes.CDLL(None)
            self._names = {}
            if hasattr(self._libc, "inotify_init1") and hasattr(self._libc, "inotify_add_watch"):
                fd = self._libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
                self.fd = fd if fd >= 0 else None
        result = _inventory(folders, self._arm)
        if self.fd is not None:
            self._cached = folders, result
        return result

    def _revisions(self, pipe, refs):
        # jj updates its operation heads on a workspace change. Keep this hint out of
        # the stamp: only the ordered inputs to the lifecycle calculation count.
        def marker():
            return [_info(path) for path in refs]

        before = marker()
        store = pipe.repo_store(pipe.ROOT)
        can_reuse = store and (store / "op_heads/heads").is_dir()
        if self._heads and can_reuse and before == self._heads[0]:
            return self._heads[1]
        heads = tuple(pipe.queue_revs(strict=True))
        changes = pipe.result_heads(strict=True)
        if not heads or not all(re.fullmatch(OID, oid) for oid in (*heads, *changes)):
            raise database.Error("local-unavailable")
        current = heads, changes, _owners(pipe.ROOT, changes, facts=self.result_owners), pipe.starting_checkout()
        self._heads = (before, current) if before == marker() else None
        return current

    def probe(self) -> Cut:
        try:
            pipe = _pipeline(self.root.resolve(strict=True))
            state, paths, processes, refs, folders, notices = _inputs(pipe)
            heads, changes, owners, start = self._revisions(pipe, refs)
            paths.extend((start / pipe.JOB_FORMAT, start / "jobs/schema/job.schema.json"))
            entries = [(str(p), _info(p)) for p in paths]
            machine = socket.gethostname()
            code = [(str(p), _info(p)) for p in pipe.code_files()]
            worktree = self._worktree(folders)

            def stamp(revisions):
                return key([str(pipe.ROOT), str(state), revisions, owners, machine, processes, entries, code, worktree])

            exact = stamp(heads)
            # Preserve presence, path and mode. The briefing re-reads runner decisions
            # and all secondary queue heads, then requires the exact stamp before release.
            for i in notices:
                path, info = entries[i]
                if info and stat.S_ISREG(info[0]):
                    entries[i] = (path, info[0])
            return Cut(heads, tuple(changes), dict(owners), state, exact,
                       list(dict.fromkeys(_nearest(path) for path in [*paths, *refs, state / "nudge"])), stamp(heads[:1]))
        except (Exception, SystemExit):
            self._close()
            raise database.Error("local-unavailable") from None


def probe(root: Path) -> Cut:
    """A one-shot verification. Leave no monitoring descriptor behind."""
    return Tracker(root).probe()
