"""Search a verified private catalog. Pass the SHA-256 of trusted recovery stdout as --pin."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402
import find  # noqa: E402
import git_objects  # noqa: E402


def read(folder, name):
    """Read the checked bytes once. Never hand the reader a path to reopen."""
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > catalog.MAX_BLOB:
            raise ValueError(f"invalid catalog file: {name}")
        data = handle.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise ValueError(f"catalog file changed: {name}")
        return data


def bundle(directory, pin):
    folder = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if set(os.listdir(folder)) != {*catalog.OUTPUTS, "manifest.json"}:
            raise ValueError("incomplete or mixed catalog")
        raw = read(folder, "manifest.json")
        manifest = json.loads(raw)
        if (manifest.get("schema") != "private-example-catalog/v1"
                or catalog.sha(catalog.summary(manifest)) != pin
                or raw != (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()):
            raise ValueError("catalog does not match the trusted recovery pin")
        outputs = {name: read(folder, name) for name in catalog.OUTPUTS}
        if {name: catalog.sha(data) for name, data in outputs.items()} != manifest["outputs"]:
            raise ValueError("catalog output digest mismatch")
        return manifest, outputs
    finally:
        os.close(folder)


def reopen(repo, work, directory, pin):
    """Recheck the relay and tree. The independent pin binds all original input and output digests."""
    manifest, outputs = bundle(directory, pin)
    if manifest["renderer"] != catalog.edition():
        raise ValueError("incompatible renderer edition")
    selected = manifest["selection"]
    source = catalog.Source(repo)
    with git_objects.offline():
        actual = source.select(work, selected["repository"], selected["record"], selected["after"])
        if actual != selected:
            raise ValueError("different landing selection")
        files, expected = catalog.inputs(source, selected["tree"])
        if manifest["count"] != len(expected):
            raise ValueError("incomplete catalog selection")
        # Reuse the checked blob reader, but leave evidence and application sources in Git.
        paths = ["examples/tags.json", "examples/README.md", *("examples/schema/" + s for s in catalog.SCHEMAS)]
        data = dict(catalog.verified_blobs(source, {path: files[path] for path in paths}))
    rows = catalog.check_contents(outputs["README.md"], outputs["index.json"], expected,
                                  catalog.scaffold(data["examples/README.md"]), files.__contains__)
    vocabulary = json.loads(data["examples/tags.json"])
    pages = {path for path in expected.values() if path + "/README.md" in files}
    return selected["revision"], (rows, vocabulary, pages.__contains__)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", required=True, type=Path, help="same disposable source Git and ITL repository")
    parser.add_argument("--catalog", required=True, type=Path, help="directory returned by catalog.py")
    parser.add_argument("--pin", required=True, help="SHA-256 of the separately retained catalog.py output line")
    parser.add_argument("query", nargs=argparse.REMAINDER, help="-- followed by the ordinary find.py arguments")
    args = parser.parse_args(argv)
    try:
        revision, data = reopen(args.repo, catalog.work_reader(args.repo), args.catalog, args.pin)
    except (catalog.Problem, OSError, KeyError, TypeError, AttributeError, ValueError, RuntimeError, SystemExit,
            catalog.itl_work.WorkError, subprocess.SubprocessError) as exc:
        parser.exit(3, f"Private catalog unavailable: {exc}\n")
    print(f"Catalog revision {revision}", file=sys.stderr)
    query = args.query[1:] if args.query[:1] == ["--"] else args.query
    return find.main(query, catalog=data)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
