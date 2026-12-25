"""Bounded reads and write-once private material for terminal dispatch."""
import os
from pathlib import Path
import stat
import uuid

from factory.base.problem import Problem
from factory.rules.pair_dispatch import PACKET, digest, identity, require

# Canonical JSON may expand non-ASCII characters. The document is still checked at input.
MAX_BLOB = 2 * 1024 * 1024


def read_file(path, limit=PACKET, *, private=False):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            meta = os.fstat(fd)
            # A crash after publication may leave the temporary hard link.
            # Only digest-checked vault blobs can have such a second name.
            require(stat.S_ISREG(meta.st_mode) and (private or meta.st_nlink == 1), "expected a regular file")
            if private:
                require(meta.st_uid == os.getuid() and not meta.st_mode & 0o077, "expected a private file")
            with open(fd, "rb", closefd=False) as stream:
                data = stream.read(limit + 1)
            require(len(data) <= limit, "dispatch file is too large")
            return data
        finally:
            os.close(fd)
    except OSError:
        raise Problem("cannot open dispatch file safely") from None


class Vault:
    def __init__(self, folder):
        self.folder = Path(folder).absolute()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.check()

    def check(self):
        info = self.folder.lstat()
        require(self.folder.resolve() == self.folder and stat.S_ISDIR(info.st_mode)
                and info.st_uid == os.getuid() and not info.st_mode & 0o077, "unsafe dispatch directory")

    def read(self, ref):
        self.check()
        data = read_file(self.folder / identity(ref), MAX_BLOB, private=True)
        require(digest(data) == ref, "dispatch material changed")
        return data

    def save(self, data):
        require(0 < len(data) <= MAX_BLOB, "invalid dispatch file size")
        self.check()
        ref = digest(data)
        temp = self.folder / ("." + uuid.uuid4().hex)
        # Publish only complete data. Never replace an existing file or follow a link.
        with open(temp, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            try:
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
                try:
                    os.link(temp, self.folder / ref)
                except FileExistsError:
                    pass
            finally:
                temp.unlink()
        directory = os.open(self.folder, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        require(self.read(ref) == data, "dispatch file changed during write")
        return ref
