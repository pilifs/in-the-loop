"""Recover the local runner's two code inventories without importing historical code.

All paths and lengths use the jobs/pipeline.py code_digest format. One batch
owns its caches. Only a complete checked Git object can be reused.
"""
from dataclasses import dataclass
import hashlib
import re
import subprocess


_EXTRA = tuple("llm-dlc/tools/" + name + ".py" for name in
               ("writer_staging", "writer_reviews", "review_preparation", "project_lean"))
_VERIFY = ("verification/pipeline.py", "verification/layout.py", "verification/capture.py")
_CORE = re.compile(r"jobs/(?:workloads/)?[^/]+\.py|(?:jobs|verification)/schema/[^/]+\.json")
_MAX_SOURCE = 8 << 20
_MAX_CACHE = 32 << 20
NO_MARKER = object()


@dataclass(frozen=True)
class Inventory:
    core: str
    expanded: str
    gate: str
    recorded: str
    files: dict[str, str]

    @property
    def digests(self):
        return sorted({self.core, self.expanded})


def _layout(tree, commit):
    listing = tree._git_bytes("ls-tree", "-rlz", commit, "--", "jobs", "verification/schema", *_VERIFY, *_EXTRA)
    if not listing.endswith(b"\0"):
        raise ValueError("incomplete runner tree")
    files = {}
    total = 0
    for row in listing[:-1].split(b"\0"):
        meta, name = row.split(b"\t", 1)
        path = name.decode()
        if path not in _VERIFY + _EXTRA and (not _CORE.fullmatch(path) or path.rsplit("/", 1)[1].startswith("test_")):
            continue
        mode, kind, oid, size = meta.split()
        if (kind != b"blob" or mode not in (b"100644", b"100755") or not re.fullmatch(rb"[0-9a-f]{40}", oid)
                or not size.isdigit() or b"\n" in name or b"\r" in name or path in files):
            raise ValueError("unexpected runner source entry")
        length = int(size)
        total += length
        if total > _MAX_SOURCE or len(files) >= 8192:
            raise ValueError("oversized runner inventory")
        files[path] = oid, length
    if "jobs/pipeline.py" not in files:
        raise ValueError("missing runner source")
    return tuple(sorted(files.items()))


def _fetch(tree, needed):
    """The tree already supplied exact sizes. Do not trust framing from a second command."""
    raw = tree._git_bytes("cat-file", "--batch", input_bytes=b"\n".join(needed) + b"\n")
    pos, batch = 0, {}
    for oid, size in needed.items():
        length = str(size).encode()
        header = oid + b" blob " + length + b"\n"
        start = pos + len(header)
        end = start + size
        if not raw.startswith(header, pos) or raw[end:end + 1] != b"\n":
            raise ValueError("incomplete runner blob")
        data = raw[start:end]
        # Git uses SHA-1 object identifiers in these histories. The caller's
        # runner commitment is still SHA-256 over paths, lengths and bytes.
        check = hashlib.sha1(b"blob " + length + b"\0", usedforsecurity=False)
        check.update(data)
        if check.hexdigest().encode() != oid:
            raise ValueError("runner blob identity differs")
        batch[oid] = data
        pos = end + 1
    if pos != len(raw):
        raise ValueError("unexpected trailing runner data")
    return batch


def _inventory(layout, blobs, sources):
    core, gate, recorded = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    expanded, files = None, {}
    for path, (oid, size) in layout:
        data = blobs[oid]
        if len(data) != size:
            raise ValueError("runner source length mismatch")
        if path in sources:
            files[path] = hashlib.sha256(data).hexdigest()
        # Share the entire jobs/ prefix before the inventories first diverge.
        targets = []
        if path in _EXTRA:
            if expanded is None:
                expanded = core.copy()
        else:
            targets.append(core)
        if expanded is not None:
            targets.append(expanded)
        if path == "jobs/pipeline.py" or path.startswith("jobs/workloads/"):
            targets.extend((gate, recorded))
        elif path in ("jobs/runner_capacity.py", "jobs/worker_slots.py"):
            targets.append(recorded)
        header = f"{path}\0{size}\0".encode()
        for target in targets:
            target.update(header)
            target.update(data)
    return Inventory(core.hexdigest(), (expanded or core).hexdigest(), gate.hexdigest(), recorded.hexdigest(), files)


def read(tree, commits, *, sources=(), marker=None):
    """Use a local-only tree. Omit unavailable commits, even if others succeed.

    If marker is requested, a tree without that file gets NO_MARKER. This lets
    the time audit recognize older layouts before asking Git for their blobs.
    """
    sources = frozenset(sources)
    candidates = list(dict.fromkeys(c for c in commits if isinstance(c, str) and re.fullmatch("[0-9a-f]{40}", c)))
    results, inventories, blobs = {}, {}, {}
    cached = 0
    for i in range(0, len(candidates), 1024):
        group = candidates[i:i + 1024]
        try:
            raw = tree._git_bytes("cat-file", "--batch-check=%(objectname) %(objecttype)",
                                  input_bytes="".join(c + "\n" for c in group).encode())
        except (OSError, subprocess.CalledProcessError):
            continue
        if not raw.endswith(b"\n") or raw.count(b"\n") != len(group):
            continue
        for commit, row in zip(group, raw[:-1].split(b"\n"), strict=True):
            if row != (commit + " commit").encode():
                continue
            try:
                layout = _layout(tree, commit)
                if marker is not None and not any(path == marker for path, _ in layout):
                    results[commit] = NO_MARKER
                    continue
                if layout not in inventories:
                    # Even when every path is new, at most one 8 MiB inventory
                    # is requested at once. Limit metadata for empty files too.
                    if cached + sum(n for _, (_, n) in layout) > _MAX_CACHE or len(blobs) > 32768:
                        blobs.clear()
                        cached = 0
                    needed = {oid: size for _, (oid, size) in layout if oid not in blobs}
                    if needed:
                        batch = _fetch(tree, needed)
                        blobs.update(batch)
                        cached += sum(map(len, batch.values()))
                    if len(inventories) >= 128:
                        inventories.clear()
                    inventories[layout] = _inventory(layout, blobs, sources)
                results[commit] = inventories[layout]
            except (ValueError, OSError, subprocess.CalledProcessError):
                continue
    return results
