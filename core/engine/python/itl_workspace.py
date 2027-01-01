"""Local files for catalog commands. The checkout supplies only inert data."""
from contextlib import contextmanager
import fcntl
from hashlib import file_digest
import os
from os import fsync
from pathlib import Path
import re
import stat

from itl_inference import Ledger, decode, encode, require

LIMIT = 1024 * 1024
SLUG = re.compile("[a-z][a-z0-9-]*")


def slug(value):
    require(isinstance(value, str) and SLUG.fullmatch(value),
            "expected a lowercase name starting with a letter, using only letters, digits and hyphens")
    return value


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "invalid SHA-256")
    return value


def _private(fd):
    info = os.fstat(fd)
    require(info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0, "expected owner-only private storage")


@contextmanager
def directory(path, *, create=False, private_from=None):
    """Walk absolute paths one open directory at a time, refusing all symlinks."""
    require(path.is_absolute() and ".." not in path.parts, "expected an absolute path without '..'")
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for index, part in enumerate(path.parts[1:], 1):
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                else:
                    if private_from:
                        fsync(fd)
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            if private_from and index >= len(private_from.parts) - 1:
                _private(fd)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _private_output(parent, name, *, replace=False):
    """Stage replacements and keep exclusive creation for new private names."""
    entry = name
    if replace:
        from secrets import token_hex  # only a replacing write loads it
        entry = ".pending-" + token_hex(12)
    fd = os.open(entry, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            _check_file(fd, True)
            yield stream
            stream.flush()
            fsync(fd)
        if replace:
            os.replace(entry, name, src_dir_fd=parent, dst_dir_fd=parent)
    except BaseException:
        os.unlink(entry, dir_fd=parent)
        raise
    # A failed directory sync leaves durability uncertain. Keep the complete file.
    fsync(parent)


def _check_file(fd, private):
    info = os.fstat(fd)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "expected an unshared regular file")
    if private:
        _private(fd)


@contextmanager
def opened(path, *, write=False, private_from=None):
    with directory(path.parent, create=write, private_from=private_from) as parent:
        if write and private_from:
            with _private_output(parent, path.name) as stream:
                yield stream
            return
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL if write else os.O_RDONLY | os.O_NONBLOCK
        fd = os.open(path.name, flags | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        with os.fdopen(fd, "wb" if write else "rb") as stream:
            _check_file(fd, private_from)
            yield stream


def read(path, private_from=None, limit=LIMIT):
    with opened(path, private_from=private_from) as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "file too large")
    return data


def write(path, data, private_from=None):
    with opened(path, write=True, private_from=private_from) as stream:
        stream.write(data)


def inventory(path, expected):
    with opened(path) as stream:
        return Ledger.read(stream, expected=digest(expected))


class Workspace:
    """Use the existing worktree identity. No private paths come from a question."""
    def __init__(self, root, journal, *, binary=None):
        self.root = Path(root)
        self.itl = self.root / ".itl"
        self.journal = Path(journal) if journal else None
        self.binary = binary

    def private(self, purpose):
        require(self.journal is not None, "configure private XDG state outside the worktree")
        if purpose == "work":
            home = os.environ.get("XDG_DATA_HOME") or (
                os.path.join(os.environ["HOME"], ".local/share") if os.environ.get("HOME") else "")
            base = Path(home) / "itl"
        else:
            base = self.journal.parent
        require(base.is_absolute() and ".." not in base.parts and not base.is_relative_to(self.root),
                "private storage must be absolute and outside the worktree")
        return base / purpose / self.journal.name

    def draft(self, name, experiment):
        scope, key = name.split("/")
        return self.private("work") / slug(experiment) / slug(scope) / (slug(key) + ".json")

    def answer(self, name):
        return self.private("answers") / (slug(name) + ".json")

    def private_files(self, purpose, errors):
        """Enumerate only our existing answer names or trial/scope/question triples."""
        require(purpose in ("answers", "work"), "expected answers or work")
        try:
            root = self.private(purpose)
        except ValueError as exc:
            errors.append(f"{purpose} · {exc}")
            return
        base = self.journal.parent if purpose == "answers" else root.parents[1]

        def descend(path, levels):
            try:
                with directory(path, private_from=base) as fd:
                    names = sorted(os.listdir(fd))
            except FileNotFoundError:
                return
            except (OSError, ValueError) as exc:
                reason = exc.strerror if isinstance(exc, OSError) else str(exc)
                errors.append(f"{purpose}/{path.relative_to(root)} · {reason}")
                return
            for name in names:
                if levels:
                    if SLUG.fullmatch(name):
                        yield from descend(path / name, levels - 1)
                elif name.endswith(".json") and SLUG.fullmatch(name[:-5]):
                    yield path / name, base

        yield from descend(root, 2 if purpose == "work" else 0)

    def projection(self, expected):
        return self.private("inventories") / (digest(expected) + ".jsonl")

    def projected(self, expected):
        try:
            with opened(self.projection(expected), private_from=self.journal.parent) as stream:
                return Ledger.read(stream, expected=expected)
        except FileNotFoundError:
            raise ValueError("missing private journal projection · supply --inventory FILE") from None

    def keep_projection(self, history):
        """Share one complete, pinned export between answers at the same head."""
        path = self.projection(history.revision)
        with directory(path.parent, create=True, private_from=self.journal.parent) as parent:
            # Serialize publication in this worktree only. A matching digest
            # suffices here because we already hold the complete checked rows.
            fcntl.flock(parent, fcntl.LOCK_EX)
            try:
                with opened(path, private_from=self.journal.parent) as stream:
                    require(file_digest(stream, "sha256").hexdigest() == history.revision,
                            "private journal projection pin mismatch")
                return
            except FileNotFoundError:
                pass
            with _private_output(parent, path.name, replace=True) as stream:
                history.write(stream)

    def binding(self, project, slot="default"):
        folder = self.private("bindings")
        if slot == "default":
            return folder / (slug(project) + ".json")
        return folder / slug(project) / (slug(slot) + ".json")

    def bind(self, project, config, path, *, slot="default", replace=False):
        require("fixture" not in config, "a portable fixture cannot be overridden")
        require("sha256" in config, "declare the expected sha256 before binding a private source")
        path = path.absolute()
        require(not path.is_relative_to(self.root), "choose a private input outside the worktree")
        inventory(path, config["sha256"])
        raw = encode(dict(path=str(path), source=config.get("source", project), sha256=config["sha256"]))
        binding = self.binding(project, slot)
        if not replace:
            write(binding, raw, self.journal.parent)
            return
        # Verify the replacement before switching the local pointer. Require
        # an existing private binding and keep it intact on a failed write.
        read(binding, self.journal.parent)
        with directory(binding.parent, private_from=self.journal.parent) as parent:
            with _private_output(parent, binding.name, replace=True) as stream:
                stream.write(raw)

    def source(self, project, config, slot="default"):
        if "fixture" in config:
            return self.itl / "projects" / project / "fixtures" / config["fixture"]
        try:
            record = decode(read(self.binding(project, slot), self.journal.parent))
        except FileNotFoundError:
            option = "" if slot == "default" else f" --input {slot}"
            raise ValueError(f"no private binding for {project}/{slot} · use itl questions bind {project} FILE{option}") from None
        require(record["source"] == config.get("source", project) and record["sha256"] == config.get("sha256"),
                "private binding does not match this source and pin")
        path = Path(record["path"])
        require(path.is_absolute() and not path.is_relative_to(self.root), "invalid private location")
        return path
