"""Read exact files from one commit of the local Git store and its history. Never fetches, never runs what it reads."""
import hashlib
import re

from viewer_export.readers import GitPinned


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def blobs(tree, needed):
    """The tree already supplied exact sizes. Do not trust framing from a second command."""
    raw = tree._git_bytes("cat-file", "--batch", input_bytes=b"\n".join(needed) + b"\n")
    pos, batch = 0, {}
    for oid, size in needed.items():
        length = str(size).encode()
        header = oid + b" blob " + length + b"\n"
        start = pos + len(header)
        end = start + size
        if not raw.startswith(header, pos) or raw[end:end + 1] != b"\n":
            raise ValueError("incomplete Git blob")
        data = raw[start:end]
        # Git uses SHA-1 object identifiers in these histories. The caller
        # checks its own SHA-256 commitment separately.
        check = hashlib.sha1(b"blob " + length + b"\0", usedforsecurity=False)
        check.update(data)
        if check.hexdigest().encode() != oid:
            raise ValueError("Git blob identity differs")
        batch[oid] = data
        pos = end + 1
    if pos != len(raw):
        raise ValueError("unexpected trailing Git data")
    return batch


class LocalTree(GitPinned):
    """Source verification requires a local tree, even in a partial clone."""
    def _env(self):
        return {**super()._env(), "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}

    def version(self, path, expected, *, current=None):
        """Find exact bytes at this literal path in the pinned history.

        Supply current only from read_many on this same tree. Preserve Git's
        ordinary path order, as v1 receipts include the selected revision.
        Search merged side histories too when simplification omitted a
        replaced version. No rename guesses.
        """
        if not isinstance(path, str) or not path or any(c in path for c in "\r\n\0"):
            raise ValueError("invalid historical path")
        if not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected):
            raise ValueError("expected a historical content digest")
        if current is not None and digest(current) == expected:
            return self.sha, current
        seen = set()
        for mode in ((), ("--full-history",)):
            log = self._git_bytes("--literal-pathspecs", "log", *mode, "--format=%H", self.sha, "--", path)
            commits = log.splitlines()
            if any(not re.fullmatch(rb"[0-9a-f]{40}", rev) for rev in commits):
                raise ValueError("invalid revision in local path history")
            fresh = [rev for rev in commits if rev not in seen]
            for start in range(0, len(fresh), 128):
                page = fresh[start:start + 128]
                for rev, raw in self._versions(path, page):
                    if digest(raw) == expected:
                        return rev.decode(), raw
            seen.update(fresh)
        return None

    def _versions(self, path, commits):
        names = [rev + b":" + path.encode() for rev in commits]
        data = self._git_bytes("cat-file", "--batch-check", input_bytes=b"\n".join(names) + b"\n")
        if not data.endswith(b"\n") or data.count(b"\n") != len(commits):
            raise ValueError("incomplete historical object inventory")
        # One path can disappear, then be restored. Fetch each distinct blob
        # only once per page, keeping its first commit in traversal order.
        found = {}
        for rev, name, row in zip(commits, names, data[:-1].split(b"\n"), strict=True):
            if row == name + b" missing":
                continue
            match = re.fullmatch(rb"([0-9a-f]{40}) (blob|tree|commit) ([0-9]+)", row)
            if not match:
                raise ValueError("malformed historical object inventory")
            oid, kind, size = match.groups()
            if kind == b"blob":
                found.setdefault(oid, (rev, int(size)))
        # Bound each batch by bytes too. A larger single file travels alone.
        batch, total = {}, 0
        for oid, (_, size) in found.items():
            if batch and total + size > (8 << 20):
                for key, raw in blobs(self, batch).items():
                    yield found[key][0], raw
                batch, total = {}, 0
            batch[oid] = size
            total += size
        if batch:
            for key, raw in blobs(self, batch).items():
                yield found[key][0], raw
