"""Inspect Git objects as data, using only the integration checkout's guard reader."""
import json
import os
from pathlib import Path
import resource
import sys

if __name__ == "__main__":
    # The caller uses isolated mode. Neither the producer nor the temporary tree is on sys.path.
    here = str(Path(__file__).resolve().parent)
    if sys.path[:1] == [here]:
        sys.path.pop(0)
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "llm-dlc/tools")]

import git_objects
from build.checks import escapes, guard_links


def _local(name):
    return all(part not in ("", ".", "..", ".git", ".jj") for part in name.split("/"))


def _read(repo, *args, data=None):
    result = git_objects.git(repo, *args, data=data, timeout=6)
    if result.returncode:
        raise ValueError("object unavailable")
    return result.stdout


def _files(repo, tree, *, records_only=False):
    """Project regular source and metadata blobs. No checkout, filters, archive attributes or links."""
    paths = ("--", escapes.FOLDER) if records_only else ()
    listing = _read(repo, "ls-tree", "-rz", tree, *paths)
    selected = {}
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        info, name = entry.split(b"\t", 1)
        name = name.decode()
        mode, kind, oid = info.split()
        if name in ("llm-dlc", escapes.FOLDER, escapes.FOLDER + "/strategies"):
            raise ValueError("guard directory is not a tree")
        record = name.startswith(escapes.FOLDER + "/") and name.endswith(".json")
        if records_only:
            if not record or Path(name).parent != Path(escapes.FOLDER):
                continue
        elif not (record or name.endswith((".py", ".rs")) or name == "lib/tests/costs.json"
                  or name.startswith("replays/") and name.endswith(".json")):
            continue
        if mode == b"120000" and name.endswith((".py", ".rs")):
            # A selector requiring the symlink will fail the reader's ordinary missing-source check.
            continue
        if not _local(name) or mode not in (b"100644", b"100755") or kind != b"blob":
            raise ValueError("expected an ordinary file")
        selected[name] = oid.decode()
    if not selected:
        return
    # Bound the projection before writing anything, including many names for the same large blob.
    sizes = _read(repo, "cat-file", "--batch-check", data="".join(oid + "\n" for oid in selected.values()).encode())
    todo = []
    for expected, header in zip(selected.values(), sizes.splitlines(), strict=True):
        sha, kind, size = header.decode().split()
        if sha != expected or kind != "blob":
            raise ValueError("missing blob")
        todo.append((sha, int(size)))
    if len(todo) > 16000 or sum(size for _, size in todo) > 96 << 20:
        raise ValueError("guard preview too large")
    for name, (_, _, content) in zip(selected, git_objects.blobs(repo, todo), strict=True):
        yield name, content


def preview(repo, folder, old, candidate):
    header = _read(repo, "cat-file", "commit", candidate).partition(b"\n\n")[0].splitlines()
    tree = header[0].split()[1].decode()
    parents = [line.split()[1].decode() for line in header if line.startswith(b"parent ")]
    for name, content in _files(repo, tree):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name == "lib/tests/costs.json":
            costs = json.loads(content)
            if not all(_local(row["file"]) for lang in ("python", "rust") for row in costs.get(lang, [])):
                raise ValueError("invalid test path")
        with path.open("xb") as stream:
            stream.write(content)

    previous = {}
    history = "checked"
    for parent in dict.fromkeys([old, *parents]):
        try:
            for name, content in _files(repo, parent, records_only=True):
                if not escapes.valid(json.loads(content), Path(name).stem):
                    raise ValueError("invalid parent record")
                previous[parent, name] = content
        except (OSError, ValueError, RuntimeError, TypeError, KeyError):
            history = "unknown"
    try:
        paths = _read(repo, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--name-only",
                      "-z", old, tree, "--").decode().split("\0")
        changed = [name for name in paths if name]
    except ValueError:
        # Missing base history still permits a check of every guard in the combined tree.
        changed, history = [], "unknown"

    issues = []
    seen = set()

    def report(key, selector, reason):
        if (key, selector, reason) not in seen:
            seen.add((key, selector, reason))
            issues.append(dict(escape=key, selector=selector, reason=reason))

    extra = {}

    def report_strategy():
        extra["strategyIssue"] = "Check test strategy declarations and references."

    errors = guard_links.validate(folder, changed, (), previous=previous, report=report, report_strategy=report_strategy)
    status = "issues" if errors else "unknown" if history == "unknown" else "clean"
    return dict(state=status, tree=tree, history=history, issues=issues, errors=len(errors), **extra)


if __name__ == "__main__":
    # A malformed or oversized input can at worst make the advisory unavailable.
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    # Git inherits the address-space cap. Its default pack window can exceed the whole
    # budget. Leave room for indexes and object reads in both single and batch commands.
    settings = (("core.packedGitWindowSize", "16m"), ("core.packedGitLimit", "64m"),
                ("core.deltaBaseCacheLimit", "32m"))
    start = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    for index, (key, value) in enumerate(settings, start):
        os.environ[f"GIT_CONFIG_KEY_{index}"] = key
        os.environ[f"GIT_CONFIG_VALUE_{index}"] = value
    os.environ["GIT_CONFIG_COUNT"] = str(start + len(settings))
    with git_objects.offline():
        print(json.dumps(preview(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])))
