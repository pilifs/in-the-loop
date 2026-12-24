"""Stage the test-cost projection's inputs from local Git, without running code from that revision."""
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


def _entries(stream):
    """Stream a NUL-delimited ls-tree listing, retaining only a partial row between reads."""
    tail = b""
    while chunk := stream.read(64 * 1024):
        rows = (tail + chunk).split(b"\0")
        tail = rows.pop()
        for row in rows:
            meta, path = row.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if mode in (b"100644", b"100755") and kind == b"blob":
                yield path.decode(), oid, mode
    if tail:
        raise ValueError("incomplete Git tree listing")


def _digest(oid, size):
    return hashlib.new("sha1" if len(oid) == 40 else "sha256", b"blob %d\0" % size, usedforsecurity=False)


def _verified(path, oid, size):
    digest = _digest(oid, size)
    with path.open("rb") as source:
        while block := source.read(64 * 1024):
            digest.update(block)
    return digest.hexdigest().encode() == oid


def _create(path):
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")


def _copy(batch, oid, target):
    """Verify the literal blob while copying. No checkout filters and no whole inventory in RAM."""
    batch.stdin.write(oid + b"\n")
    batch.stdin.flush()
    header = batch.stdout.readline().split()
    if len(header) != 3 or header[:2] != [oid, b"blob"] or not header[2].isdigit():
        raise ValueError("missing test-cost input in the local Git store")
    size = left = int(header[2])
    digest = _digest(oid, size)
    with _create(target) as output:
        while left:
            data = batch.stdout.read(min(left, 64 * 1024))
            if not data:
                raise ValueError("incomplete Git blob")
            digest.update(data)
            output.write(data)
            left -= len(data)
    if batch.stdout.read(1) != b"\n" or digest.hexdigest().encode() != oid:
        raise ValueError("test-cost input differs from its Git blob")
    return size


def _private(meta, directory=False):
    valid = stat.S_ISDIR(meta.st_mode) if directory else stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
    if not valid or meta.st_uid != os.geteuid() or meta.st_mode & 0o077:
        raise ValueError("expected private test-cost inputs owned by this user, with no links")


@contextmanager
def _store(root, cache):
    if cache is None:
        base = (Path.home() / ".cache/in-the-loop").resolve()
        if base.is_relative_to(root):
            raise ValueError("test-cost scratch must be outside the checkout")
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="cost-view-", dir=base) as tmp:
            yield Path(tmp)
        return
    cache = Path(cache).absolute()
    if cache.resolve() != cache or cache.is_relative_to(root):
        raise ValueError("use a private test-cost cache outside the checkout without symlinks")
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    _private(cache.lstat(), directory=True)
    base = cache / "inputs-v1"
    base.mkdir(mode=0o700, exist_ok=True)
    lock = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        _private(os.fstat(lock), directory=True)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("another test-cost comparison is using these inputs, retry later") from None
        yield base
    finally:
        os.close(lock)


def _parents(names):
    dirs = set()
    for name in names:
        folder = name.rpartition("/")[0]
        while folder and folder not in dirs:
            dirs.add(folder)
            folder = folder.rpartition("/")[0]
    return dirs


def _prepare(base, wanted, counts):
    """The roster records which paths we own. Only the fresh Git listing can select inputs."""
    folder, roster, stage = base / "tree", base / "paths", base / "paths.new"
    for path in base.iterdir():
        if path not in (folder, roster, stage):
            raise ValueError("unexpected entry in the test-cost input cache")
        _private(path.lstat(), directory=path == folder)
    # Establish ownership of the two staging names only in an empty
    # directory. The initial, empty roster survives a kill before first use.
    if not roster.exists():
        if stage.exists() or folder.exists():
            raise ValueError("unregistered entry in the test-cost input cache")
        roster.touch(mode=0o600, exist_ok=False)
    prior = set()
    if saved := roster.read_bytes():
        stamp, _, body = saved.partition(b"\n")
        if stamp != hashlib.sha256(body).hexdigest().encode():
            raise ValueError("damaged test-cost input roster")
        prior = set(body.decode().split("\n"))
    folder.mkdir(mode=0o700, exist_ok=True)
    allowed = _parents(prior)
    dirs, files, pending = set(), {}, [""]
    # Inspect every existing entry before removing anything. A rejected
    # directory may itself be a link, even under a formerly valid name.
    while pending:
        prefix = pending.pop()
        with os.scandir(folder / prefix) as entries:
            for entry in entries:
                name = prefix + entry.name
                meta = entry.stat(follow_symlinks=False)
                if name in allowed:
                    _private(meta, directory=True)
                    dirs.add(name)
                    pending.append(name + "/")
                elif name in prior:
                    _private(meta)
                    files[name] = meta
                else:
                    raise ValueError("unregistered path in the test-cost input cache")

    # A kill during removal leaves a subset of the old roster. Publish
    # the new roster before creating anything so an interrupted copy is
    # still a registered file. Hash it like every other file on next use.
    needed = _parents(wanted)
    for name in files.keys() - wanted.keys():
        (folder / name).unlink()
        counts["removed"] += 1
    for name in sorted(dirs - needed, reverse=True):
        (folder / name).rmdir()
    stage.unlink(missing_ok=True)
    if prior != wanted.keys():
        body = "\n".join(sorted(wanted)).encode()
        with _create(stage) as output:
            output.write(hashlib.sha256(body).hexdigest().encode() + b"\n" + body)
        os.replace(stage, roster)
    for name in sorted(needed - dirs):
        (folder / name).mkdir(mode=0o700)
    return folder, files


@contextmanager
def pinned(root: Path, revision: str, *, cache=None, stats=None):
    """Yield (scratch folder, commit, tree). Only the current checkout supplies the selector."""
    # Loading factory through jobs/factory does not install the flat tool paths.
    code = Path(__file__).resolve().parents[2]
    for path in (code, code / "llm-dlc/tools", code / "verification"):
        if str(path) not in sys.path:
            sys.path.append(str(path))
    from factory.base.refs import full_sha, path_scope
    import git_objects
    from writer_projections import test_cost_input

    root = root.resolve()
    git = [*git_objects.git_command(root), "--no-replace-objects"]
    env = dict(PATH=os.environ.get("PATH", os.defpath), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0", GIT_CEILING_DIRECTORIES=str(root.parent))

    def resolve(name):
        done = subprocess.run([*git, "rev-parse", "--verify", "--end-of-options", name],
                              env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
        if done.returncode:
            raise ValueError("cannot resolve the requested local Git revision")
        return full_sha(done.stdout.decode().strip())

    commit = resolve(revision + "^{commit}")
    tree = resolve(commit + "^{tree}")
    with _store(root, cache) as base:
        with subprocess.Popen([*git, "ls-tree", "-r", "-z", tree], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as listing:
            wanted = {name: (oid, mode) for name, oid, mode in _entries(listing.stdout) if test_cost_input(name)}
            if listing.wait():
                raise ValueError("could not finish listing test-cost inputs")
        path_scope(wanted)
        missing = {"lib/tools/test_costs.py", "verification/test-costs/baseline.json.gz"} - wanted.keys()
        if missing:
            raise ValueError("missing regular test-cost inputs: " + ", ".join(sorted(missing)))
        counts = dict(files=len(wanted), reused=0, copied=0, removed=0, bytesCopied=0, bytesChecked=0)
        folder, files = _prepare(base, wanted, counts)
        with subprocess.Popen([*git, "cat-file", "--batch"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as batch:
            for name, (oid, mode) in wanted.items():
                target = folder / name
                permissions = 0o700 if mode == b"100755" else 0o600
                if name in files:
                    meta = files[name]
                    counts["bytesChecked"] += meta.st_size
                    if _verified(target, oid, meta.st_size):
                        if stat.S_IMODE(meta.st_mode) != permissions:
                            target.chmod(permissions)
                        counts["reused"] += 1
                        continue
                    target.unlink()
                counts["bytesCopied"] += _copy(batch, oid, target)
                if permissions == 0o700:
                    target.chmod(permissions)
                counts["copied"] += 1
            batch.stdin.close()
            if batch.stdout.read(1) or batch.wait():
                raise ValueError("could not finish reading test-cost inputs")
        del wanted, files
        if stats is not None:
            stats.update(counts)
        yield folder, commit, tree
