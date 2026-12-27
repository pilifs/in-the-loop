"""Recover a private examples catalog at one ITL landing. See catalog.md."""

import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
sys.path[:0] = [str(TOOLS), str(ROOT)]
from factory.base.problem import Problem  # noqa: E402
from factory.base.refs import key, path_scope  # noqa: E402
from engine.python import itl_work  # noqa: E402
from catalog_landing import Source  # noqa: E402
from catalog_render import build, scaffold  # noqa: E402
import git_objects  # noqa: E402

OUTPUTS = ("README.md", "index.json", "gap-inventory.md")
SCHEMAS = ("example.schema.json", "target.schema.json", "target-claim.schema.json")
SHARED = "verification/merged-pr-links/s01-s50/fixtures"
MAX_FILES, MAX_BYTES, MAX_BLOB = 40_000, 800 << 20, 16 << 20


def sha(data):
    return hashlib.sha256(data).hexdigest()


def edition():
    """Include indirect readers, even ones that only some sidecars use."""
    paths = [p for p in TOOLS.rglob("*.py") if not p.name.startswith("test_")]
    paths += [ROOT / "lib/python/jvmcontract_io.py", *(ROOT / "examples/schema" / name for name in SCHEMAS)]
    return key([sys.version, version("jsonschema"), {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}])


def inputs(source, tree):
    # Never use archive, checkout or a worktree. Ignore export rules, filters,
    # replacement refs and the two wholly generated files in the selected tree.
    listing = source.call("ls-tree", "-rzl", tree, "--", "examples", SHARED)
    files, folders, size = {}, set(), 0
    for row in filter(None, listing.split(b"\0")):
        meta, raw = row.split(b"\t", 1)
        mode, kind, oid, length = meta.decode().split()
        path = raw.decode()
        if path in ("examples/index.json", "examples/gap-inventory.md"):
            continue
        if path.startswith("examples/"):
            name = path.split("/")[1]
            if re.match(r"^\d{3}-", name):
                folders.add(name)
            elif name not in ("README.md", "tags.json", "schema", "apps") and not path.startswith("examples/tools/contracts/"):
                continue
        if kind != "blob" or mode not in ("100644", "100755", "120000") or not length.isdecimal():
            raise ValueError(f"unreadable catalog input: {path}")
        size += int(length)
        if len(files) >= MAX_FILES or size > MAX_BYTES or int(length) > MAX_BLOB:
            raise ValueError("catalog exceeds private render bounds")
        files[path] = (mode, oid, int(length))
    path_scope(files)
    expected = {name[:3]: "examples/" + name for name in sorted(folders)}
    if not expected or len(expected) != len(folders):
        raise ValueError("empty catalog or duplicate example number")
    required = ["examples/README.md", "examples/tags.json", *(f"{path}/example.json" for path in expected.values()),
                *(f"examples/schema/{name}" for name in SCHEMAS)]
    for path in required:
        if path not in files or files[path][0] == "120000":
            raise ValueError(f"missing regular catalog input: {path}")
    return files, expected


def verified_blobs(source, files):
    """Read a subset of the bounded tree listing, verifying object and schema identity."""
    blobs = [(oid, size) for _, oid, size in files.values()]
    for path, (oid, size, data) in zip(files, git_objects.blobs(source.repo, blobs), strict=True):
        if len(data) != size or git_objects.git_blob_id(data, len(oid)) != oid:
            raise ValueError(f"incomplete Git blob: {path}")
        if path.startswith("examples/schema/") and Path(path).name in SCHEMAS and data != (ROOT / path).read_bytes():
            raise ValueError("schema differs from running renderer")
        yield path, data


def materialize(source, tree, root):
    files, expected = inputs(source, tree)
    digests, links = {}, {}
    for path, data in verified_blobs(source, files):
        mode = files[path][0]
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path == "examples/README.md":
            data = scaffold(data)
        digests[path] = (mode, sha(data))
        if mode == "120000":
            links[dest] = data.decode()
        else:
            dest.write_bytes(data)
            if mode == "100755":
                dest.chmod(0o700)
    # Some examples share caller fixtures. Admit only relative links directly
    # to ordinary, verified inputs. No selected path can redirect a write.
    for dest, target in links.items():
        resolved = (dest.parent / target).resolve()
        if (Path(target).is_absolute() or not resolved.is_relative_to(root)
                or not resolved.is_file() or resolved == root / "examples/README.md"):
            raise ValueError("unavailable or external fixture link")
    for dest, target in links.items():
        dest.symlink_to(target)
    return expected, key(digests)


def check(examples, expected, original):
    check_contents((examples / "README.md").read_bytes(), (examples / "index.json").read_bytes(),
                   expected, original, lambda path: (examples.parent / path).is_file())


def check_contents(page, raw, expected, original, present):
    """Both recovery and reopening compare the exact table and rows with the selected tree."""
    if scaffold(page) != original:
        raise ValueError("authored text changed")
    index = json.loads(raw)
    rows = [(row["id"], row["path"]) for row in index["examples"]]
    if index["schema"] != "examples-index/v2" or rows != sorted(expected.items()):
        raise ValueError("index does not cover exactly the selected examples")
    text = page.decode()
    (start, end), _ = build.router_regions(text)
    table = text[start:end]
    for row in index["examples"]:
        path = row["path"]
        pending = row["origin"] == "constructed" and not row["target"] and not present(path + "/result.json")
        page_name = "example.json" if pending and not present(path + "/README.md") else "README.md"
        link = f"| {row['id']} | [{row['title']}]({Path(path).name}/{page_name}) |"
        if link not in table:
            raise ValueError(f"missing example link: {row['id']}")
    return index["examples"]


def render(root):
    subprocess.run([sys.executable, "-IB", str(TOOLS / "catalog_render.py"), "--private-tree"], cwd=root,
                   env={"HOME": str(root), "PATH": "/usr/bin:/bin", "TMPDIR": str(root)},
                   check=True, timeout=45)


def recover(repo, work, repository, record, output, *, after=None):
    """One immutable destination. A retry must agree on the entire bundle."""
    source = Source(repo)
    dest = output.parent.resolve(strict=True) / output.name
    if dest.is_relative_to(source.repo) or dest.is_relative_to(ROOT) or dest.is_symlink():
        raise ValueError("choose a new private destination outside both checkouts")
    with git_objects.offline(), tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        pin = source.select(work, repository, record, after)
        code = edition()
        root = Path(scratch) / "inputs"
        expected, digest = materialize(source, pin["tree"], root)
        examples = root / "examples"
        original = (examples / "README.md").read_bytes()
        render(root)
        check(examples, expected, original)
        if edition() != code:
            raise ValueError("renderer changed while reading")
        ready = Path(scratch) / "complete"
        ready.mkdir(mode=0o700)
        hashes = {}
        for name in OUTPUTS:
            file = examples / name
            hashes[name] = sha(file.read_bytes())
            file.rename(ready / name)
        manifest = dict(schema="private-example-catalog/v1", selection=pin, inputs=digest,
                        renderer=code, outputs=hashes, count=len(expected))
        (ready / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        if dest.exists():
            if (not dest.is_dir() or set(p.name for p in dest.iterdir()) != {*OUTPUTS, "manifest.json"}
                    or any(p.is_symlink() or not p.is_file() or p.read_bytes() != (ready / p.name).read_bytes()
                           for p in dest.iterdir())):
                raise ValueError("different or incomplete destination")
        else:
            ready.rename(dest)
        return manifest


def work_reader(repo):
    program = shutil.which("itl")
    if not program or Path(program).resolve().is_relative_to(repo.resolve()):
        raise ValueError("put a trusted itl outside the source repository on PATH")
    for name in list(os.environ):
        if name.startswith("GIT_"):
            del os.environ[name]
    os.environ.update(ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                      GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="")
    return itl_work.Work(repo, program=str(Path(program).resolve()), attempts=1, timeout=10)


def summary(manifest):
    """Exactly the line printed by successful recovery, including its newline."""
    return (json.dumps(manifest, sort_keys=True) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="local disposable repository with its ITL relay")
    parser.add_argument("--repository", required=True, help="expected writer repository identity")
    parser.add_argument("--record", required=True, help="full Git ID of the relayed CommitLanded record")
    parser.add_argument("--after", help="previously checked record immediately before the bounded relay interval")
    parser.add_argument("--out", required=True, type=Path, help="new private directory outside both repositories")
    args = parser.parse_args()
    try:
        result = recover(args.repo, work_reader(args.repo), args.repository, args.record, args.out, after=args.after)
    except (Problem, OSError, KeyError, TypeError, ValueError, RuntimeError, itl_work.WorkError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    sys.stdout.write(summary(result).decode())


if __name__ == "__main__":
    main()
