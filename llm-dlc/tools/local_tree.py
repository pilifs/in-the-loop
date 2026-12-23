"""Read exact files from one commit of the local Git store. Never fetches, never runs what it reads."""
import hashlib

from factory.base.git_pinned import GitPinned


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
