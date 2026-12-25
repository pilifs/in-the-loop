"""Local recovery of an export from its exact commit, without any parent history.

Only the packer sees the original object store. Every reader starts empty.
Nothing here creates a ref in the source, stages an artifact or uses a transport.
"""
from __future__ import annotations

import contextlib
import fcntl
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import tempfile

import immutable
import storage

SCHEMA = "repository-copy/v3"
REF = "refs/heads/source"
COMMIT = re.compile("[0-9a-f]{40}")
BUNDLE = "source.bundle"
MODES = {"file": (0o644, 0o664, 0o600, 0o640), "executable": (0o755, 0o775, 0o700, 0o750),
         "directory": (0o755, 0o775, 0o700, 0o750)}


def environment():
    # In particular, do not inherit a Git directory, object store, alternates,
    # replacement refs, template directory, configuration or trace destination.
    return {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"}


def git(repo, *args, **extra):
    try:
        return subprocess.run(["git", "--no-replace-objects", "-c", "pack.threads=1", *args], cwd=repo,
                              env={**environment(), **extra}, capture_output=True, check=True).stdout
    except subprocess.CalledProcessError as exc:
        # Git's full diagnostic can include private paths and commit titles.
        reasons = {b"no space left": "out of space", b"permission denied": "permission denied",
                   b"missing": "missing object", b"bad object": "unreadable object", b"corrupt": "corrupt object"}
        for text, reason in reasons.items():
            if text in exc.stderr.lower():
                raise storage.Held(f"local recovery Git {args[0]} failed ({reason})") from exc
        raise


def shallow(repo, source):
    git(repo.parent, "init", "-q", "--bare", "--template=", repo)
    (repo / "shallow").write_text(source + "\n")


def pack(root, source, stage, bundle):
    """Make a depth-one bundle without writing even a temporary ref to the live repository."""
    objects = os.fsdecode(git(root, "rev-parse", "--path-format=absolute", "--git-path", "objects").rstrip(b"\n"))
    repo = stage / "packer"
    shallow(repo, source)
    (repo / REF).write_text(source + "\n")
    git(repo, "bundle", "create", bundle, REF, GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)
    bundle.chmod(0o600)
    with bundle.open("rb") as stream:
        os.fsync(stream.fileno())


def unpack(stage, bundle, source, *, first=False):
    """Index only these bytes. Check the full reachable object graph, including every blob."""
    repo = stage / "reader"
    shallow(repo, source)
    # The initial fsck is exhaustive. On digest-matched reuse, unbundle still
    # indexes the pack from scratch and recomputes every object's ID.
    verify = ("--full", "--strict") if first else ("--connectivity-only",)
    if (git(repo, "bundle", "unbundle", bundle) != f"{source} {REF}\n".encode()
            or git(repo, "cat-file", "-t", source) != b"commit\n"
            or git(repo, "fsck", *verify, "--no-reflogs", "--unreachable", source)):
        raise storage.Held("bundle does not hold just the exact source and its tree")
    return repo


def private(path, device, *, directory=False):
    info = path.lstat()
    expected = stat.S_IFDIR | 0o700 if directory else stat.S_IFREG | 0o600
    if (info.st_dev != device or info.st_uid != os.geteuid() or info.st_mode != expected
            or not directory and info.st_nlink != 1 or path in storage.mounts()):
        raise storage.Held("invalid private recovery file or directory")
    return info


def store(root, *, create=False):
    base = root / storage.EXPORT_BUNDLES
    for folder in (base.parent, base):
        if create:
            folder.mkdir(mode=0o700, exist_ok=True)
        private(folder, root.stat().st_dev, directory=True)
        if create:
            storage.sync_dir(folder.parent)
    return base


def abandoned(router, *, remove=False):
    """Count or remove idle trials after a hard kill. A live restore has its own directory lock."""
    count = size = 0
    if (router.root / storage.EXPORT_BUNDLES).exists():
        with storage.directory_lock(router.root, fcntl.LOCK_SH):
            router.verify()
            base = store(router.root)
            with storage.directory_lock(base):
                for path in base.glob(".trial-*"):
                    if not re.fullmatch(r"\.trial-[a-z0-9_]{8}", path.name):
                        continue
                    with contextlib.suppress(BlockingIOError, FileNotFoundError), storage.directory_lock(path):
                        private(path, base.stat().st_dev, directory=True)
                        if any(m.is_relative_to(path) for m in storage.mounts()):
                            raise storage.Held("mount inside a disposable bundle trial")
                        if remove:
                            shutil.rmtree(path)
                        else:
                            size += sum(st.st_blocks * 512 for st, _ in storage.members(path))
                        count += 1
    return {"count": count, "bytes": size}


@contextlib.contextmanager
def scratch(base):
    """Unwind a runner stop during a trial, deferring it across setup and teardown."""
    def stop(*_):
        # Both trim and restore must distinguish an interrupted operation from success.
        raise SystemExit(128 + signal.SIGTERM)

    with contextlib.ExitStack() as active:
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
        active.callback(signal.pthread_sigmask, signal.SIG_SETMASK, previous)
        with storage.directory_lock(base):
            stage = Path(tempfile.mkdtemp(prefix=".trial-", dir=base))
            active.enter_context(storage.directory_lock(stage))
            active.callback(shutil.rmtree, stage)
        handler = signal.signal(signal.SIGTERM, stop)
        try:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
            yield stage
        finally:
            signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
            signal.signal(signal.SIGTERM, handler)


def check_room(root, size, count, floor):
    # Allow a full pack, its independent import and a written trial, including
    # per-file block rounding, tree and pack metadata. No admission latch changes.
    fs = os.statvfs(root)
    if (fs.f_bavail * fs.f_frsize < floor[0] + size + (count + 1024) * 8192
            or fs.f_favail < floor[1] + count * 2 + 1024):
        raise storage.Held("insufficient room for independent bundle recovery")


def receipt(folder, source):
    device = folder.parent.stat().st_dev
    private(folder, device, directory=True)
    bundle = folder / BUNDLE
    info = private(bundle, device)
    value = {"source": source, "sha256": storage.digest_file(bundle), "bytes": info.st_size}
    if fingerprint(bundle.lstat()) != fingerprint(info):
        raise storage.Held("bundle changed during verification")
    marker = folder / "verified.json"
    private(marker, device)
    if marker.read_bytes() != immutable.encoded(value):
        raise storage.Held("local bundle differs from its written recovery trial")
    return value, fingerprint(info)


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size


def check(root, source, expected):
    if not COMMIT.fullmatch(source):
        raise storage.Held("invalid local source")
    value, verified = receipt(store(root) / source, source)
    if value != expected:
        raise storage.Held("local bundle differs from trim note")
    return verified


def unchanged(root, source, verified):
    folder = store(root) / source
    private(folder, root.stat().st_dev, directory=True)
    if fingerprint((folder / BUNDLE).lstat()) != verified:
        raise storage.Held("bundle changed before removal")


def prepare(root, router, source, files, floor, exercise, prior=None):
    """Rehearse a new bundle once on disk. Import and verify all objects on every reuse."""
    if not COMMIT.fullmatch(source):
        raise storage.Held("invalid local source")
    # Keep a volume switch out while packing, without blocking other work or
    # leasing the attempt. Admission is checked again under its own edit locks.
    with storage.directory_lock(router.root, fcntl.LOCK_SH):
        router.verify()
        base = store(router.root, create=prior is None)
        folder = base / source
        with scratch(base) as stage:
            if not folder.exists() and prior is None:
                check_room(base, 3 * sum(size for _, _, size in files.values()), len(files), floor)
                pending = stage / "pending"
                pending.mkdir(mode=0o700)
                bundle = pending / BUNDLE
                pack(root, source, stage, bundle)
                value = {"source": source, "sha256": storage.digest_file(bundle), "bytes": bundle.stat().st_size}
                exercise(unpack(stage, bundle, source, first=True), stage / "export")
                immutable.publish(pending / "verified.json", immutable.encoded(value))
                # The work-area lock serializes cleanup. Never repair an existing
                # entry in place: other attempts might already depend on it.
                if folder.exists() or folder.is_symlink():
                    raise storage.Held("local recovery directory already occupied")
                pending.rename(folder)
                storage.sync_dir(base)
            else:
                value, _ = receipt(folder, source)
                if prior is not None and value != prior:
                    raise storage.Held("interrupted trim has a different bundle")
                check_room(base, value["bytes"], 0, floor)
                exercise(unpack(stage, folder / BUNDLE, source), None)
                storage.sync_dir(base)
            return value


@contextlib.contextmanager
def reader(root, note):
    source = note["source"]
    check(root, source, note["localBundle"])
    base = store(root)
    with scratch(base) as stage:
        yield unpack(stage, base / source / BUNDLE, source)


def plan_digest(note):
    return immutable.digest(immutable.encoded({key: value for key, value in note.items() if key != "planSha256"}))


def validate(note):
    """A lost field must not turn a bundle restore into an ordinary live Git restore."""
    if note.get("schema") != SCHEMA and not note.keys() & {"localBundle", "planSha256", "modes"}:
        return
    try:
        if (note["schema"] == SCHEMA and COMMIT.fullmatch(note["source"])
                and note["localBundle"]["source"] == note["source"]
                and isinstance(note["modes"], dict) and all(v in MODES[k] for k, v in note["modes"].items())
                and note["planSha256"] == plan_digest(note)):
            return
    except (KeyError, TypeError):
        pass
    raise storage.Held("invalid local recovery plan")
