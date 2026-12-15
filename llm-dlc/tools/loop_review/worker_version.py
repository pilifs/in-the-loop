"""Reconstruct the two recorded runner code layouts without loading their Python."""
import hashlib
import re
import subprocess


_EXTRA = tuple("llm-dlc/tools/" + name + ".py" for name in
               ("writer_staging", "writer_reviews", "review_preparation", "project_lean"))
_VERIFY = ("verification/pipeline.py", "verification/layout.py", "verification/capture.py")
_CORE = re.compile(r"jobs/(?:workloads/)?[^/]+\.py|(?:jobs|verification)/schema/[^/]+\.json")


def read(tree, commit):
    """Match jobs/pipeline.py code_files and code_digest before and after export qualification."""
    missing = dict(scheduler=None, digests=[])
    if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        return missing
    try:
        git = type(tree)(tree.repo_root, commit)
        if git.sha != commit:
            return missing
        listing = git._git_bytes("ls-tree", "-rlz", commit, "--", "jobs", "verification/schema", *_VERIFY, *_EXTRA)
        sizes = {}
        for row in filter(None, listing.split(b"\0")):
            meta, name = row.split(b"\t", 1)
            path = name.decode()
            if path not in _VERIFY + _EXTRA and (not _CORE.fullmatch(path) or path.rsplit("/", 1)[1].startswith("test_")):
                continue
            if not meta.startswith((b"100644 blob ", b"100755 blob ")) or "\n" in path:
                return missing
            sizes[path] = int(meta.split()[-1])
        if not {"jobs/pipeline.py", "jobs/scheduling.py"} <= sizes.keys() or sum(sizes.values()) > 8 << 20:
            return missing

        core, expanded = hashlib.sha256(), hashlib.sha256()
        scheduler = None
        paths = sorted(sizes)
        for i in range(0, len(paths), 8):
            batch = paths[i:i + 8]
            blobs = git.read_many(batch)
            for path in batch:
                data = blobs[path]
                if len(data) != sizes[path]:
                    return missing
                if path == "jobs/scheduling.py":
                    scheduler = hashlib.sha256(data).hexdigest()
                entry = f"{path}\0{len(data)}\0".encode() + data
                expanded.update(entry)
                if path not in _EXTRA:
                    core.update(entry)
        return dict(scheduler=scheduler, digests=sorted({core.hexdigest(), expanded.hexdigest()}))
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError):
        return missing
